"""
Explainability module — Grad-CAM heatmaps + textual rationale.

Grad-CAM:
  - Generates heatmap overlay highlighting regions the forgery classifier focuses on.
  - Falls back to a simulated heatmap (Laplacian edge variance) when model unavailable.
  - Heatmap returned as base64 PNG for API transport.

Textual rationale:
  - Combines OCR, face, and forgery results into human-readable explanation.
  - Includes action recommendations.
"""
import base64
import io
import logging
import os
from typing import Dict, Optional

import cv2
import numpy as np
from PIL import Image

logger = logging.getLogger("smartid")

# ---------------------------------------------------------------------------
# Grad-CAM
# ---------------------------------------------------------------------------
_GRADCAM_AVAILABLE = False
_torch = None
_nn = None

try:
    import torch as _torch
    import torch.nn as _nn
    import torchvision.transforms as _transforms
    import torchvision.models as _models

    _GRADCAM_AVAILABLE = True
except Exception:
    pass


def _gradcam_heatmap_torch(image_path: str, model_path: Optional[str] = None) -> Optional[np.ndarray]:
    """
    Generate Grad-CAM heatmap using the forgery ResNet-50 classifier.
    Returns a 224x224 float array (0..1) or None on failure.
    """
    if not _GRADCAM_AVAILABLE:
        return None

    try:
        if model_path and not os.path.exists(model_path):
            return None

        # load model
        import pickle

        if model_path:
            with open(model_path, "rb") as f:
                data = pickle.load(f)
            if not isinstance(data, dict) or "state_dict" not in data:
                return None
            model = _models.resnet50(pretrained=False)
            model.fc = _nn.Linear(model.fc.in_features, 2)
            model.load_state_dict(data["state_dict"])
        else:
            # use pretrained as proxy
            model = _models.resnet50(pretrained=True)
            model.fc = _nn.Linear(model.fc.in_features, 1000)

        model.eval()

        # target layer
        target_layer = model.layer4[-1]

        # hooks
        activations = {}
        gradients = {}

        def forward_hook(module, input, output):
            activations["value"] = output

        def backward_hook(module, grad_in, grad_out):
            gradients["value"] = grad_out[0]

        fwd_handle = target_layer.register_forward_hook(forward_hook)
        bwd_handle = target_layer.register_backward_hook(backward_hook)

        # transform
        transform = _transforms.Compose([
            _transforms.Resize((224, 224)),
            _transforms.ToTensor(),
            _transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ])
        img_pil = Image.open(image_path).convert("RGB")
        input_tensor = transform(img_pil).unsqueeze(0)

        # forward
        output = model(input_tensor)
        if output.shape[1] == 2:
            target_idx = 1  # "forged" class
        else:
            target_idx = output.argmax().item()
        model.zero_grad()
        output[0, target_idx].backward()

        fwd_handle.remove()
        bwd_handle.remove()

        # compute heatmap
        act = activations["value"].detach().squeeze(0)  # C x H x W
        grad = gradients["value"].detach().squeeze(0)  # C x H x W
        weights = grad.mean(dim=(1, 2), keepdim=True)  # C x 1 x 1
        cam = (weights * act).sum(dim=0)
        cam = _torch.relu(cam)
        cam = cam - cam.min()
        if cam.max() > 0:
            cam = cam / cam.max()
        return cam.cpu().numpy()

    except Exception as e:
        logger.warning("Grad-CAM failed: %s", e)
        return None


def _ela_heatmap(image_path: str) -> Optional[np.ndarray]:
    """
    Error Level Analysis — re-saves as JPEG at quality 90 and measures pixel loss.
    Tampered regions have different compression artifacts than the original,
    so they show higher error.
    """
    try:
        img = Image.open(image_path).convert("RGB")
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=90)
        buf.seek(0)
        reloaded = Image.open(buf).convert("RGB")
        arr_orig = np.array(img, dtype=np.float32)
        arr_reload = np.array(reloaded, dtype=np.float32)
        diff = np.abs(arr_orig - arr_reload).max(axis=2)
        diff = cv2.resize(diff, (224, 224))
        diff = (diff - diff.min()) / max(1e-8, diff.max() - diff.min())
        return diff.astype(np.float32)
    except Exception as e:
        logger.debug("ELA failed: %s", e)
        return None


def _sift_match_heatmap(image_path: str) -> Optional[np.ndarray]:
    """
    Spatial heatmap from SIFT copy-move keypoint matches.
    Dense match clusters suggest duplicated regions (copy-move forgery).
    """
    try:
        img = cv2.imdecode(np.fromfile(image_path, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        if img is None:
            return None
        h, w = img.shape[:2]
        sift = cv2.SIFT_create()
        kp, des = sift.detectAndCompute(img, None)
        if des is None or len(kp) < 10:
            return None

        FLANN_INDEX_KDTREE = 1
        flann = cv2.FlannBasedMatcher(dict(algorithm=FLANN_INDEX_KDTREE, trees=5), dict(checks=50))
        matches = flann.knnMatch(des, des, k=2)

        good = []
        for m, n in matches:
            if m.distance < 0.75 * n.distance:
                good.append(m)

        if len(good) < 5:
            return None

        heatmap = np.zeros((h, w), dtype=np.float32)
        for m in good:
            pt = kp[m.queryIdx].pt
            x, y = int(pt[0]), int(pt[1])
            if 0 <= x < w and 0 <= y < h:
                heatmap[y, x] += 1.0

        heatmap = cv2.GaussianBlur(heatmap, (31, 31), 8)
        heatmap = cv2.resize(heatmap, (224, 224))
        heatmap = (heatmap - heatmap.min()) / max(1e-8, heatmap.max() - heatmap.min())
        return heatmap.astype(np.float32)
    except Exception as e:
        logger.debug("SIFT heatmap failed: %s", e)
        return None


def _edge_noise_heatmap(image_path: str) -> np.ndarray:
    """
    Edge variance + noise inconsistency map.
    Tampering often leaves unnatural edges or inconsistent noise patterns.
    """
    try:
        img = cv2.imdecode(np.fromfile(image_path, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        if img is None:
            return np.zeros((224, 224), dtype=np.float32)
        img = cv2.resize(img, (224, 224))

        lap = cv2.Laplacian(img, cv2.CV_64F)
        edge_mag = np.abs(lap)
        edge_mag = (edge_mag - edge_mag.min()) / max(1e-8, edge_mag.max() - edge_mag.min())

        smoothed = cv2.GaussianBlur(img.astype(np.float32), (5, 5), 0)
        noise_map = np.abs(img.astype(np.float32) - smoothed)
        noise_map = (noise_map - noise_map.min()) / max(1e-8, noise_map.max() - noise_map.min())

        combined = edge_mag * 0.6 + noise_map * 0.4
        combined = combined / max(1e-8, combined.max())
        return combined.astype(np.float32)
    except Exception as e:
        logger.debug("Edge/noise heatmap failed: %s", e)
        return np.zeros((224, 224), dtype=np.float32)


def _attention_edge(image_path: str) -> np.ndarray:
    """
    Attention-style map using smoothed edge variance.
    Highlights structural boundaries — useful for noticing layout anomalies.
    """
    try:
        img = cv2.imdecode(np.fromfile(image_path, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        if img is None:
            return np.zeros((224, 224), dtype=np.float32)
        img = cv2.resize(img, (224, 224))
        lap = cv2.Laplacian(img, cv2.CV_64F)
        attn = np.abs(lap)
        attn = cv2.GaussianBlur(attn.astype(np.float32), (7, 7), 2)
        attn = (attn - attn.min()) / max(1e-8, attn.max() - attn.min())
        return attn.astype(np.float32)
    except Exception as e:
        logger.debug("Attention edge failed: %s", e)
        return np.zeros((224, 224), dtype=np.float32)


def generate_heatmap(image_path: str, model_path: Optional[str] = None) -> Dict:
    """
    Generate a heatmap as base64 PNG using multiple forgery-relevant signals:

      1. Error Level Analysis (ELA) — compression inconsistency
      2. SIFT copy-move match density — duplicated regions
      3. Edge variance + noise inconsistency — unnatural boundaries

    Each available signal contributes equally to the final map.

    Returns:
      {
        "heatmap_b64": "...",   # base64-encoded PNG
        "method": "forgery_ensemble",
        "signals": ["ela", "sift_copymove", "edge_noise"],
        "width": 224,
        "height": 224
      }
    """
    maps = []
    signals = []

    ela = _ela_heatmap(image_path)
    if ela is not None:
        maps.append(ela)
        signals.append("ela")

    sift = _sift_match_heatmap(image_path)
    if sift is not None:
        maps.append(sift)
        signals.append("sift_copymove")

    edge = _edge_noise_heatmap(image_path)
    maps.append(edge)
    signals.append("edge_noise")

    cam = np.mean(maps, axis=0)
    cam = (cam - cam.min()) / max(1e-8, cam.max() - cam.min())

    cam_img = (cam * 255).astype(np.uint8)
    cam_colored = cv2.applyColorMap(cam_img, cv2.COLORMAP_JET)
    cam_colored = cv2.cvtColor(cam_colored, cv2.COLOR_BGR2RGB)

    pil_img = Image.fromarray(cam_colored)
    buf = io.BytesIO()
    pil_img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("utf-8")

    h, w = cam.shape[:2]
    return {"heatmap_b64": b64, "method": "forgery_ensemble", "signals": signals, "width": w, "height": h}


# ---------------------------------------------------------------------------
# Attention Map — feature activation visualization
# ---------------------------------------------------------------------------
def _attention_map_torch(image_path: str, model_path: Optional[str] = None) -> Optional[np.ndarray]:
    """
    Generate an attention map by averaging activations from the final
    convolutional layer of ResNet-50.  Serves as a proxy for "where the
    model is looking" — analogous to attention in transformer architectures.
    Returns a 224x224 float array (0..1) or None on failure.
    """
    if not _GRADCAM_AVAILABLE:
        return None

    try:
        import pickle

        if model_path and not os.path.exists(model_path):
            return None

        if model_path:
            with open(model_path, "rb") as f:
                data = pickle.load(f)
            if not isinstance(data, dict) or "state_dict" not in data:
                return None
            model = _models.resnet50(pretrained=False)
            model.fc = _nn.Linear(model.fc.in_features, 2)
            model.load_state_dict(data["state_dict"])
        else:
            model = _models.resnet50(pretrained=True)
            model.fc = _nn.Linear(model.fc.in_features, 1000)

        model.eval()

        # Hook into the final conv layer (layer4[-1]) to capture activations
        activations = {}

        def hook_fn(module, input, output):
            activations["value"] = output

        handle = model.layer4[-1].register_forward_hook(hook_fn)

        transform = _transforms.Compose([
            _transforms.Resize((224, 224)),
            _transforms.ToTensor(),
            _transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ])
        img_pil = Image.open(image_path).convert("RGB")
        input_tensor = transform(img_pil).unsqueeze(0)

        with _torch.no_grad():
            _ = model(input_tensor)

        handle.remove()

        act = activations["value"].detach().squeeze(0)  # C x H x W
        # Average over all channels → spatial attention map
        attn = act.mean(dim=0)
        attn = attn - attn.min()
        if attn.max() > 0:
            attn = attn / attn.max()
        return attn.cpu().numpy()

    except Exception as e:
        logger.warning("Attention map failed: %s", e)
        return None


def generate_attention_map(image_path: str, model_path: Optional[str] = None) -> Dict:
    """
    Generate an attention map as base64 PNG using ELA + edge variance.

    Returns:
      {
        "attention_b64": "...",
        "method": "attention_ensemble",
        "signals": ["ela", "edge"],
        "width": 224,
        "height": 224
      }
    """
    maps = []
    signals = []

    ela = _ela_heatmap(image_path)
    if ela is not None:
        maps.append(ela)
        signals.append("ela")

    edge = _attention_edge(image_path)
    maps.append(edge)
    signals.append("edge")

    attn = np.mean(maps, axis=0)
    attn = (attn - attn.min()) / max(1e-8, attn.max() - attn.min())

    attn_img = (attn * 255).astype(np.uint8)
    attn_colored = cv2.applyColorMap(attn_img, cv2.COLORMAP_INFERNO)
    attn_colored = cv2.cvtColor(attn_colored, cv2.COLOR_BGR2RGB)

    pil_img = Image.fromarray(attn_colored)
    buf = io.BytesIO()
    pil_img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode("utf-8")

    h, w = attn.shape[:2]
    return {"attention_b64": b64, "method": "attention_ensemble", "signals": signals, "width": w, "height": h}


# ---------------------------------------------------------------------------
# Textual rationale
# ---------------------------------------------------------------------------
def create_explainability(
    face_result: Dict,
    forgery_result: Dict,
    ocr_result: Dict,
    final_score: float,
    status: str,
) -> Dict:
    """
    Build human-readable explanation of the verification decision.
    """
    face_score = face_result.get("face_score", 0.0)
    forgery_score = forgery_result.get("forgery_score", 0.0)
    ocr_conf = ocr_result.get("avg_confidence", 0.0)
    ocr_fields = ocr_result.get("fields", {})

    rationale = []

    # Face analysis
    if face_score < 0.4:
        rationale.append({
            "component": "face",
            "severity": "high",
            "message": "Face similarity very low — ID photo and selfie likely do not match.",
            "score": face_score,
        })
    elif face_score < 0.6:
        rationale.append({
            "component": "face",
            "severity": "medium",
            "message": "Face similarity moderate — review recommended.",
            "score": face_score,
        })
    else:
        rationale.append({
            "component": "face",
            "severity": "low",
            "message": "Face similarity within acceptable range.",
            "score": face_score,
        })

    # Forgery analysis
    verdict = forgery_result.get("verdict", "unknown")
    if verdict == "forged":
        rationale.append({
            "component": "forgery",
            "severity": "high",
            "message": "Document shows strong indicators of tampering or forgery.",
            "score": forgery_score,
        })
    elif verdict == "suspicious":
        rationale.append({
            "component": "forgery",
            "severity": "medium",
            "message": "Document has some suspicious features. Manual review advised.",
            "score": forgery_score,
        })
    else:
        rationale.append({
            "component": "forgery",
            "severity": "low",
            "message": "No significant forgery indicators detected.",
            "score": forgery_score,
        })

    # OCR analysis
    if ocr_conf < 0.3:
        rationale.append({
            "component": "ocr",
            "severity": "high",
            "message": "OCR confidence very low — document text may be unclear or tampered.",
            "score": ocr_conf,
        })
    elif ocr_conf < 0.6:
        rationale.append({
            "component": "ocr",
            "severity": "medium",
            "message": "OCR confidence moderate. Some fields may be inaccurate.",
            "score": ocr_conf,
        })
    else:
        rationale.append({
            "component": "ocr",
            "severity": "low",
            "message": "OCR extraction completed with good confidence.",
            "score": ocr_conf,
        })

    # Extract field confidence
    field_summary = {}
    for field_name, field_data in ocr_fields.items():
        if isinstance(field_data, dict):
            field_summary[field_name] = {
                "value": field_data.get("value", ""),
                "confidence": field_data.get("confidence", 0.0),
            }

    # Action recommendation
    if status == "verified":
        recommendation = "APPROVE — All checks passed."
    elif status == "rejected" and forgery_score > 0.6:
        recommendation = "REJECT — Likely forged document detected."
    elif status == "rejected" and face_score < 0.4:
        recommendation = "REJECT — Face mismatch between ID and selfie."
    else:
        recommendation = "REVIEW — Manual verification required."

    return {
        "summary": f"Status: {status}, confidence_score: {final_score:.4f}",
        "action_recommendation": recommendation,
        "rationale": rationale,
        "field_summary": field_summary,
        "face": {
            "face_score": face_score,
            "adjusted_score": face_result.get("adjusted_face_score"),
            "is_match": face_result.get("is_match"),
            "details": face_result.get("face_details"),
            "liveness": face_result.get("liveness"),
        },
        "forgery": {
            "forgery_score": forgery_score,
            "heuristic_score": forgery_result.get("heuristic_score"),
            "ml_score": forgery_result.get("ml_score"),
            "verdict": verdict,
            "details": forgery_result.get("details"),
        },
        "ocr": {
            "avg_confidence": ocr_conf,
            "fields": field_summary,
            "raw_snippet": (ocr_result.get("raw_text") or "")[:300],
        },
    }
