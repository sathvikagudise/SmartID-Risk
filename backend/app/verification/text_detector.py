"""
Text detection module. Supports EAST / CRAFT deep detectors with Tesseract fallback.

Interface:
  detect_text_regions(image_path) -> List[Dict]  # each: {bbox, confidence}

When model weights are not present, falls back to Tesseract's built-in detection.
"""
import logging
import os
import numpy as np
from typing import List, Dict

# Auto-configure pytesseract path on Windows
import pytesseract
if os.name == "nt":
    possible_paths = [
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ]
    for p in possible_paths:
        if os.path.exists(p):
            pytesseract.pytesseract.tesseract_cmd = p
            break

logger = logging.getLogger("smartid")

# ---------- EAST placeholder (PyTorch) ----------
_EAST_AVAILABLE = False
try:
    import torch
    _EAST_AVAILABLE = False  # set True when model weights are placed in models/
except Exception:
    pass


def _detect_east(image: np.ndarray) -> List[Dict]:
    """EAST text detector stub. Replace with real EAST inference when model available."""
    logger.debug("EAST detector called – returning empty (model not loaded)")
    return []


# ---------- CRAFT detector (PyTorch) ----------
from . import craft_detector as _craft

_CRAFT_AVAILABLE = _craft.load_model()


def _detect_craft(image: np.ndarray) -> List[Dict]:
    """CRAFT text detector."""
    import tempfile, os
    # CRAFT expects a file path; save temporarily
    tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    try:
        from PIL import Image
        Image.fromarray(image).save(tmp.name)
        regions = _craft.detect_text_regions(tmp.name)
        return regions
    except Exception as e:
        logger.warning("CRAFT detection failed: %s", e)
        return []
    finally:
        try:
            os.unlink(tmp.name)
        except Exception:
            pass


# ---------- Tesseract fallback ----------
import pytesseract


def _detect_tesseract(image: np.ndarray) -> List[Dict]:
    """Use Tesseract's TSV output to get bounding boxes."""
    try:
        tsv = pytesseract.image_to_data(image, output_type=pytesseract.Output.DICT)
        regions = []
        n = len(tsv.get("text", []))
        for i in range(n):
            text = (tsv["text"][i] or "").strip()
            if not text:
                continue
            conf = int(tsv["conf"][i]) if tsv["conf"][i] != "-1" else 0
            x, y, w, h = tsv["left"][i], tsv["top"][i], tsv["width"][i], tsv["height"][i]
            if w > 0 and h > 0:
                regions.append({
                    "bbox": [int(x), int(y), int(x + w), int(y + h)],
                    "text": text,
                    "confidence": max(0, min(100, conf)) / 100.0,
                })
        return regions
    except Exception as e:
        logger.warning("Tesseract detection failed: %s", e)
        return []


# ---------- Public API ----------
def detect_text_regions(image_path: str, method: str = "auto") -> List[Dict]:
    """
    Detect text regions in an image.
    method: "east", "craft", "tesseract", or "auto" (tries CRAFT first, falls back)
    """
    from PIL import Image
    img = Image.open(image_path).convert("RGB")
    arr = np.array(img)

    if method == "east" and _EAST_AVAILABLE:
        regions = _detect_east(arr)
        if regions:
            return regions

    if method in ("craft", "auto") and _CRAFT_AVAILABLE:
        regions = _detect_craft(arr)
        if regions:
            return regions

    return _detect_tesseract(arr)
