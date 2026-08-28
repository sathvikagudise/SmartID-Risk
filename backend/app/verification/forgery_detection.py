"""
Forgery detection pipeline — multi-technique ensemble.

Heuristics:
  - JPEG quality estimation
  - Laplacian blur/sharpness
  - Noise std deviation
  - EXIF metadata analysis
  - SIFT keypoint matching (copy-move)

ML Classifier:
  - ResNet-50 CNN (PyTorch) trained on real vs forged documents
  - Falls back to heuristic-only scoring when model weights absent

Ensemble: weighted average of heuristic suspicion + ML confidence.
"""
import logging
import os
import pickle
import json
from typing import Dict, Optional

import cv2
import numpy as np
from PIL import Image, ImageStat, ExifTags

logger = logging.getLogger("smartid")

MODEL_PATH = os.path.join(os.path.dirname(__file__), "..", "..", "..", "models", "forgery_model.pkl")
MODEL_PATH = os.path.normpath(MODEL_PATH)

# ---------------------------------------------------------------------------
# SIFT Copy-Move Detection
# ---------------------------------------------------------------------------
def _sift_copy_move(path: str) -> Dict:
    """
    Detect copy-move forgeries using SIFT feature matching.
    High match ratio between different regions suggests cloning.
    """
    try:
        img = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_COLOR)
        if img is None:
            return {"copy_move_score": 0.0}
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        sift = cv2.SIFT_create()
        kp, des = sift.detectAndCompute(gray, None)
        if des is None or len(kp) < 10:
            return {"copy_move_score": 0.0}

        # FLANN matcher for SIFT
        FLANN_INDEX_KDTREE = 1
        index_params = dict(algorithm=FLANN_INDEX_KDTREE, trees=5)
        search_params = dict(checks=50)
        flann = cv2.FlannBasedMatcher(index_params, search_params)
        matches = flann.knnMatch(des, des, k=2)

        # Lowe's ratio test
        good = []
        for m, n in matches:
            if m.distance < 0.75 * n.distance:
                good.append(m)

        ratio = len(good) / max(1, len(matches))
        score = min(1.0, ratio * 2.0)
        return {"copy_move_score": round(score, 4), "sift_matches": len(good)}
    except Exception as e:
        logger.debug("SIFT copy-move failed: %s", e)
        return {"copy_move_score": 0.0}


# ---------------------------------------------------------------------------
# Existing heuristics (preserved and enhanced)
# ---------------------------------------------------------------------------
def _jpeg_quality_hint(path):
    try:
        img = Image.open(path)
        info = img.info
        q = info.get("quality", None)
        quant = info.get("quantization", None)
        if quant:
            avg = float(np.mean(list(quant.values())[0])) if isinstance(quant, dict) else None
            return {"quality_est": q or avg}
        return {"quality_est": q}
    except Exception as e:
        logger.debug("jpeg hint failed: %s", e)
        return {"quality_est": None}


def _blur_score_cv(path):
    try:
        img = cv2.imdecode(np.fromfile(path, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
        if img is None:
            return {"lap_var": None}
        lap = cv2.Laplacian(img, cv2.CV_64F)
        var = lap.var()
        return {"lap_var": float(var)}
    except Exception as e:
        logger.debug("blur score fail: %s", e)
        return {"lap_var": None}


def _noise_estimate(path):
    try:
        img = Image.open(path).convert("L")
        arr = np.array(img).astype(np.float32)
        std = float(arr.std())
        return {"noise_std": std}
    except Exception as e:
        logger.debug("noise estimate fail: %s", e)
        return {"noise_std": None}


def _exif_info(path):
    try:
        img = Image.open(path)
        exif = {}
        info = img._getexif() or {}
        for k, v in info.items():
            key = ExifTags.TAGS.get(k, k)
            exif[key] = v
        return {"exif": exif}
    except Exception as e:
        logger.debug("exif read fail: %s", e)
        return {"exif": None}


# ---------------------------------------------------------------------------
# ML Classifier (ResNet-50 stub with real loading)
# ---------------------------------------------------------------------------
_RESNET_AVAILABLE = False
_torch = None
_nn = None
_models = None
_transforms = None
_PIL = None

try:
    import torch as _torch
    import torch.nn as _nn
    import torchvision.models as _models
    import torchvision.transforms as _transforms
    import PIL as _PIL
    _RESNET_AVAILABLE = True
except Exception:
    pass


def _load_classifier() -> Optional[object]:
    """Load trained ResNet-50 or return None."""
    if not os.path.exists(MODEL_PATH):
        logger.info("No forgery model found at %s – using heuristic-only scoring", MODEL_PATH)
        return None
    try:
        with open(MODEL_PATH, "rb") as f:
            model_data = pickle.load(f)
        if isinstance(model_data, dict) and model_data.get("architecture") == "resnet50" and _RESNET_AVAILABLE:
            model = _models.resnet50(pretrained=False)
            num_ftrs = model.fc.in_features
            model.fc = _nn.Linear(num_ftrs, 2)
            model.load_state_dict(model_data["state_dict"])
            model.eval()
            logger.info("Loaded ResNet-50 forgery classifier from %s", MODEL_PATH)
            return model
        # fallback: if it's a simple sklearn model or placeholder
        if "model" in model_data:
            return model_data["model"]
        return model_data  # raw pickle
    except Exception as e:
        logger.warning("Failed to load forgery model: %s", e)
        return None


def _ml_classify(path: str, classifier) -> Dict:
    """Run classifier inference and return ML-based forgery score."""
    if classifier is None:
        return {"ml_score": 0.0, "ml_note": "no model loaded"}

    # if it's a dict-based placeholder
    if isinstance(classifier, dict):
        return {"ml_score": 0.0, "ml_note": classifier.get("note", "placeholder")}

    # ResNet-50 inference
    if _RESNET_AVAILABLE and isinstance(classifier, _nn.Module):
        try:
            transform = _transforms.Compose([
                _transforms.Resize((224, 224)),
                _transforms.ToTensor(),
                _transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
            ])
            img = _PIL.Image.open(path).convert("RGB")
            tensor = transform(img).unsqueeze(0)
            with _torch.no_grad():
                output = classifier(tensor)
                probs = _torch.softmax(output, dim=1)
                forgery_prob = float(probs[0][1])  # class 1 = forged
            return {"ml_score": round(forgery_prob, 4)}
        except Exception as e:
            logger.warning("ML classification failed: %s", e)
            return {"ml_score": 0.0, "ml_note": f"error: {e}"}

    return {"ml_score": 0.0, "ml_note": "unrecognised model type"}


# ---------------------------------------------------------------------------
# Heuristic scoring (same logic as before, extracted)
# ---------------------------------------------------------------------------
def _compute_heuristic_score(details: Dict) -> float:
    lap = details.get("lap_var")
    lap_susp = 0.0
    if lap is not None and lap < 50:
        lap_susp = min(1.0, (50 - lap) / 50)

    noise = details.get("noise_std")
    noise_susp = 0.0
    if noise is not None:
        noise_susp = max(0.0, min(1.0, (noise - 40) / 60))

    cm_ratio = details.get("copy_move_score") or 0.0
    cm_susp = max(0.0, min(1.0, cm_ratio * 2.0))

    q_est = details.get("quality_est")
    q_susp = 0.0
    if q_est is None:
        q_susp = 0.2
    else:
        try:
            qval = float(q_est)
            if qval < 50:
                q_susp = min(1.0, (50 - qval) / 50)
        except Exception:
            q_susp = 0.1

    exif = details.get("exif") or {}
    exif_susp = 0.0
    if not exif:
        exif_susp = 0.2

    weights = {"lap": 0.20, "noise": 0.15, "copy_move": 0.30, "quality": 0.20, "exif": 0.15}
    combined = (
        lap_susp * weights["lap"]
        + noise_susp * weights["noise"]
        + cm_susp * weights["copy_move"]
        + q_susp * weights["quality"]
        + exif_susp * weights["exif"]
    )
    return max(0.0, min(1.0, combined))


# ---------------------------------------------------------------------------
# Placeholder model generator (fixes broken train.py import)
# ---------------------------------------------------------------------------
def train_placeholder() -> str:
    """Create a minimal placeholder model artifact at MODEL_PATH."""
    os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
    placeholder = {
        "architecture": "resnet50",
        "note": "placeholder — replace with a trained ResNet-50 model",
        "trainable": False,
    }
    with open(MODEL_PATH, "wb") as f:
        pickle.dump(placeholder, f)
    logger.info("Wrote placeholder forgery model to %s", MODEL_PATH)
    return MODEL_PATH


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
_classifier_cache = None


def analyze_image_forgery(path: str) -> Dict:
    """
    Run full forgery analysis pipeline.
    Returns:
      {
        "forgery_score": float (0..1, higher = more suspicious),
        "ml_score": float,
        "heuristic_score": float,
        "details": {...},
        "verdict": "authentic" | "suspicious" | "forged"
      }
    """
    global _classifier_cache

    # Gather heuristic data
    details = {}
    q = _jpeg_quality_hint(path)
    bv = _blur_score_cv(path)
    n = _noise_estimate(path)
    ex = _exif_info(path)
    cm = _sift_copy_move(path)
    details.update(q)
    details.update(bv)
    details.update(n)
    details.update(ex)
    details.update(cm)

    heuristic_score = _compute_heuristic_score(details)

    # ML classifier (lazy-loaded)
    if _classifier_cache is None:
        _classifier_cache = _load_classifier()
    ml_result = _ml_classify(path, _classifier_cache)
    ml_score = ml_result.get("ml_score", 0.0)

    # Ensemble: weighted combination
    ml_weight = 0.5 if _classifier_cache is not None and not isinstance(_classifier_cache, dict) else 0.0
    heuristic_weight = 1.0 - ml_weight
    combined = heuristic_score * heuristic_weight + ml_score * ml_weight
    combined = max(0.0, min(1.0, round(combined, 4)))

    # Verdict
    if combined < 0.3:
        verdict = "authentic"
    elif combined < 0.6:
        verdict = "suspicious"
    else:
        verdict = "forged"

    return {
        "forgery_score": combined,
        "heuristic_score": round(heuristic_score, 4),
        "ml_score": round(ml_score, 4),
        "ml_note": ml_result.get("ml_note", ""),
        "details": details,
        "verdict": verdict,
    }
