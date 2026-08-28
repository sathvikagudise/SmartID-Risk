"""
CRAFT: Character-Region Awareness For Text detection.

Implements the CRAFT text detector model and inference pipeline,
matching the official clovaai/CRAFT-pytorch architecture.
"""
import logging
import os
from typing import Dict, List, Optional, Tuple

import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from torchvision import models

logger = logging.getLogger("smartid")

MODEL_PATH = os.path.join(
    os.path.dirname(__file__), "..", "..", "..", "models", "craft_mlt_25k.pth"
)


# ---------------------------------------------------------------------------
# VGG-16 BN backbone (matches official basenet/vgg16_bn.py)
# ---------------------------------------------------------------------------

class VGG16BN(nn.Module):
    """Returns [fc7, relu5_3, relu4_3, relu3_2, relu2_2] (deepest -> shallowest)."""

    def __init__(self):
        super().__init__()
        vgg = models.vgg16_bn(weights=None).features

        self.slice1 = nn.Sequential(*vgg[:12])    # conv1 -> conv2_2: 128ch, stride 2
        self.slice2 = nn.Sequential(*vgg[12:19])   # maxpool -> conv3_2: 256ch, stride 4
        self.slice3 = nn.Sequential(*vgg[19:29])   # relu3_3 -> conv4_2: 512ch, stride 8
        self.slice4 = nn.Sequential(*vgg[29:39])   # relu4_3 -> conv5_2: 512ch, stride 16
        self.slice5 = nn.Sequential(
            nn.MaxPool2d(kernel_size=3, stride=1, padding=1),
            nn.Conv2d(512, 1024, kernel_size=3, padding=6, dilation=6),
            nn.Conv2d(1024, 1024, kernel_size=1),
        )

    def forward(self, x):
        h = self.slice1(x)
        h_relu2_2 = h
        h = self.slice2(h)
        h_relu3_2 = h
        h = self.slice3(h)
        h_relu4_3 = h
        h = self.slice4(h)
        h_relu5_3 = h
        h = self.slice5(h)
        h_fc7 = h
        return [h_fc7, h_relu5_3, h_relu4_3, h_relu3_2, h_relu2_2]


# ---------------------------------------------------------------------------
# Double conv block (matches official craft.py)
# ---------------------------------------------------------------------------

class DoubleConv(nn.Module):
    """1x1(in_ch+mid_ch->mid_ch) -> BN -> ReLU -> 3x3(mid_ch->out_ch) -> BN -> ReLU"""

    def __init__(self, in_ch, mid_ch, out_ch):
        super().__init__()
        self.conv = nn.Sequential(
            nn.Conv2d(in_ch + mid_ch, mid_ch, kernel_size=1),
            nn.BatchNorm2d(mid_ch),
            nn.ReLU(inplace=True),
            nn.Conv2d(mid_ch, out_ch, kernel_size=3, padding=1),
            nn.BatchNorm2d(out_ch),
            nn.ReLU(inplace=True),
        )

    def forward(self, x):
        return self.conv(x)


# ---------------------------------------------------------------------------
# CRAFT model (matches official craft.py)
# ---------------------------------------------------------------------------

class CRAFT(nn.Module):
    def __init__(self):
        super().__init__()
        self.basenet = VGG16BN()
        self.upconv1 = DoubleConv(1024, 512, 256)
        self.upconv2 = DoubleConv(512, 256, 128)
        self.upconv3 = DoubleConv(256, 128, 64)
        self.upconv4 = DoubleConv(128, 64, 32)
        self.conv_cls = nn.Sequential(
            nn.Conv2d(32, 32, kernel_size=3, padding=1),
            nn.ReLU(inplace=True),
            nn.Conv2d(32, 32, kernel_size=3, padding=1),
            nn.ReLU(inplace=True),
            nn.Conv2d(32, 16, kernel_size=3, padding=1),
            nn.ReLU(inplace=True),
            nn.Conv2d(16, 16, kernel_size=1),
            nn.ReLU(inplace=True),
            nn.Conv2d(16, 2, kernel_size=1),
        )

    def forward(self, x):
        sources = self.basenet(x)  # [fc7, relu5_3, relu4_3, relu3_2, relu2_2]

        y = torch.cat([sources[0], sources[1]], dim=1)
        y = self.upconv1(y)

        y = F.interpolate(y, size=sources[2].shape[2:], mode="bilinear", align_corners=False)
        y = torch.cat([y, sources[2]], dim=1)
        y = self.upconv2(y)

        y = F.interpolate(y, size=sources[3].shape[2:], mode="bilinear", align_corners=False)
        y = torch.cat([y, sources[3]], dim=1)
        y = self.upconv3(y)

        y = F.interpolate(y, size=sources[4].shape[2:], mode="bilinear", align_corners=False)
        y = torch.cat([y, sources[4]], dim=1)
        y = self.upconv4(y)

        return self.conv_cls(y)


# ---------------------------------------------------------------------------
# Image preprocessing
# ---------------------------------------------------------------------------

def _normalize(image: np.ndarray) -> np.ndarray:
    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    std = np.array([0.229, 0.224, 0.225], dtype=np.float32)
    return (image.astype(np.float32) / 255.0 - mean) / std


def _resize_aspect_ratio(
    img: np.ndarray, canvas_size: int = 1280, mag_ratio: float = 1.0
) -> Tuple[np.ndarray, float]:
    h, w = img.shape[:2]
    target = min(canvas_size, max(h, w) * mag_ratio)
    ratio = target / max(h, w)
    nh, nw = int(h * ratio), int(w * ratio)
    nh = nh if nh % 32 == 0 else (nh // 32 + 1) * 32
    nw = nw if nw % 32 == 0 else (nw // 32 + 1) * 32
    resized = cv2.resize(img, (nw, nh), interpolation=cv2.INTER_LINEAR)
    return resized, ratio


# ---------------------------------------------------------------------------
# Post-processing
# ---------------------------------------------------------------------------

def _decode_text_boxes(
    score: np.ndarray,
    link_score: np.ndarray,
    text_threshold: float = 0.7,
    link_threshold: float = 0.4,
    low_text: float = 0.4,
) -> List[np.ndarray]:
    h, w = score.shape[:2]
    text_mask = score > low_text
    link_mask = link_score > link_threshold
    combined = text_mask | link_mask

    n_labels, labels = cv2.connectedComponents(combined.astype(np.uint8))

    boxes = []
    for label_id in range(1, n_labels):
        mask = labels == label_id
        if np.sum(mask) < 10:
            continue
        if np.mean(score[mask]) < text_threshold:
            continue

        ys, xs = np.where(mask)
        if len(xs) < 4:
            continue

        rect = cv2.minAreaRect(np.column_stack((xs, ys)))
        poly = cv2.boxPoints(rect)
        boxes.append(poly)

    return boxes


# ---------------------------------------------------------------------------
# Public inference interface
# ---------------------------------------------------------------------------

_model: Optional[CRAFT] = None
_device: Optional[torch.device] = None


def load_model() -> bool:
    global _model, _device
    if _model is not None:
        return True
    if not os.path.exists(MODEL_PATH):
        logger.warning("CRAFT model weights not found at %s", MODEL_PATH)
        return False

    try:
        _device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        _model = CRAFT().to(_device)
        state = torch.load(MODEL_PATH, map_location=_device, weights_only=True)
        state = {k.replace("module.", ""): v for k, v in state.items()}
        _model.load_state_dict(state, strict=False)
        _model.eval()
        logger.info("CRAFT text detector loaded (device=%s)", _device)
        return True
    except Exception as e:
        logger.warning("Failed to load CRAFT model: %s", e)
        _model = None
        return False


def detect_text_regions(
    image_path: str,
    text_threshold: float = 0.7,
    low_text: float = 0.4,
    link_threshold: float = 0.4,
    canvas_size: int = 1280,
) -> List[Dict]:
    if _model is None:
        if not load_model():
            return []

    img = cv2.imread(image_path)
    if img is None:
        logger.warning("CRAFT: cannot read image %s", image_path)
        return []

    orig_h, orig_w = img.shape[:2]

    resized, ratio = _resize_aspect_ratio(img, canvas_size)
    normalized = _normalize(resized)
    tensor = (
        torch.from_numpy(normalized).permute(2, 0, 1).unsqueeze(0).float().to(_device)
    )

    with torch.no_grad():
        out = _model(tensor)
        if isinstance(out, tuple):
            out = out[0]
        score = torch.sigmoid(out[0, 0]).cpu().numpy()
        link_score = torch.sigmoid(out[0, 1]).cpu().numpy()

    boxes = _decode_text_boxes(
        score, link_score, text_threshold, link_threshold, low_text
    )

    results = []
    for poly in boxes:
        poly = poly / ratio
        poly[:, 0] = np.clip(poly[:, 0], 0, orig_w)
        poly[:, 1] = np.clip(poly[:, 1], 0, orig_h)

        x_min, y_min = poly.min(axis=0)
        x_max, y_max = poly.max(axis=0)
        bw, bh = x_max - x_min, y_max - y_min
        if bw < 10 or bh < 10:
            continue
        if bw > orig_w * 0.95 or bh > orig_h * 0.95:
            continue

        results.append({
            "bbox": [int(x_min), int(y_min), int(x_max), int(y_max)],
            "confidence": 0.8,
            "text": "",
        })

    logger.debug("CRAFT detected %d text regions", len(results))
    return results
