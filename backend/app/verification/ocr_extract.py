"""
OCR pipeline: preprocess → detect → recognise → extract fields → return structured result.

Field extraction supports Aadhaar, PAN, Driver's License, and generic ID formats via regex.
"""
import re
import logging
import cv2
import numpy as np
from PIL import Image, ImageEnhance, ImageFilter
from typing import Dict, List, Optional

from .text_detector import detect_text_regions
from .text_recognizer import recognize_text

logger = logging.getLogger("smartid")

# ---------------------------------------------------------------------------
# Preprocessing
# ---------------------------------------------------------------------------
def preprocess_image(image_path: str) -> np.ndarray:
    """
    Apply deskewing, denoising, contrast enhancement, and binarization.
    Returns RGB numpy array.
    """
    img = cv2.imdecode(np.fromfile(image_path, dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None:
        pil_img = Image.open(image_path).convert("RGB")
        img = np.array(pil_img)
        img = cv2.cvtColor(img, cv2.COLOR_RGB2BGR)

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # deskew
    coords = np.column_stack(np.where(gray > 0))
    if len(coords) > 0:
        angle = cv2.minAreaRect(coords)[-1]
        if angle < -45:
            angle = 90 + angle
        if abs(angle) > 0.5:
            h, w = img.shape[:2]
            center = (w // 2, h // 2)
            M = cv2.getRotationMatrix2D(center, angle, 1.0)
            img = cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)

    # light contrast enhancement (no denoising — CRAFT/CRNN handle noise natively)
    pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    enhancer = ImageEnhance.Contrast(pil)
    pil = enhancer.enhance(1.2)
    enhancer = ImageEnhance.Sharpness(pil)
    pil = enhancer.enhance(1.15)

    return np.array(pil)


# ---------------------------------------------------------------------------
# Field Extraction Patterns
# ---------------------------------------------------------------------------
FIELD_PATTERNS = {
    "name": [
        re.compile(r"(?:name|full\s*name|holder)\s*[:;\-]?\s*([a-z\s\.]+)", re.IGNORECASE),
        re.compile(r"^(?:[a-z]{3,5}\s+)?([a-z]{3,}\s+[a-z]{3,}\s+[a-z]{3,})$", re.MULTILINE),
    ],
    "date_of_birth": [
        re.compile(r"(?:dob|date\s*of\s*birth|birth|born)\s*[:;\-]?\s*(\d{1,4}[\-\/\s\.]\d{1,2}[\-\/\s\.]\d{1,4})", re.IGNORECASE),
        re.compile(r"\b(\d{1,2}\s+[a-z]{3,}\s+\d{4})\b"),
    ],
    "id_number": [
        re.compile(r"(?:id|number|document\s*no|aadhaar|pan|ssn|no)\s*[:;\-]?\s*([a-z0-9\-]+)", re.IGNORECASE),
        re.compile(r"^[a-z]\s+no\s+([a-z0-9]+)$", re.MULTILINE),
    ],
    "expiry_date": [
        re.compile(r"(?:exp|expiry|expiration|valid\s*until|valid\s*thru)\s*[:;\-]?\s*(\d{1,4}[\-\/\s\.]\d{1,2}[\-\/\s\.]\d{1,4})", re.IGNORECASE),
        re.compile(r"^expiry\s+date\s+[a-z]+\s+(\d{3,4}[a-z]?)$", re.MULTILINE),
    ],
    "address": [
        re.compile(r"(?:address|addr)\s*[:;\-]?\s*(.+?)(?:\d{5,6})", re.IGNORECASE),
    ],
    "gender": [
        re.compile(r"(?:gender|sex)\s*[:;\-]?\s*(male|female|m|f)", re.IGNORECASE),
    ],
    "nationality": [
        re.compile(r"(?:nationality|citizenship)\s*[:;\-]?\s*([a-z]+)", re.IGNORECASE),
        re.compile(r"^[a-z]+\s+([a-z]+)$", re.MULTILINE),
    ],
}


def extract_fields(raw_text: str) -> Dict:
    """
    Apply regex patterns against raw OCR text to extract structured fields.
    Returns dict of field -> {"value": str, "confidence": float}
    """
    extracted = {}
    for field, patterns in FIELD_PATTERNS.items():
        found = None
        for pat in patterns:
            m = pat.search(raw_text)
            if m:
                try:
                    found = m.group(1).strip()
                except IndexError:
                    found = m.group(0).strip()
                break
        extracted[field] = {
            "value": found or "",
            "confidence": 0.8 if found else 0.0,
        }
    return extracted


# ---------------------------------------------------------------------------
# OCR Confidence Aggregation
# ---------------------------------------------------------------------------
def _aggregate_confidence(regions: List[Dict]) -> float:
    confs = [r.get("confidence", 0) for r in regions if r.get("confidence")]
    if not confs:
        return 0.0
    # weighted by text length
    total_len = sum(len(r.get("text", "")) for r in regions if r.get("text"))
    if total_len == 0:
        return float(np.mean(confs))
    weighted = sum(
        r.get("confidence", 0) * len(r.get("text", ""))
        for r in regions if r.get("text")
    )
    return round(weighted / total_len, 4)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------
def extract_ocr(image_path: str, preprocess: bool = True) -> Dict:
    """
    Full OCR pipeline:
      1. Preprocess (deskew, denoise, contrast)
      2. Detect text regions (EAST / CRAFT / Tesseract)
      3. Recognise text in each region
      4. Extract structured fields via regex
      5. Compute aggregate confidence

    Returns:
      {
        "raw_text": "...",
        "avg_confidence": 0.92,
        "fields": {"name": {"value": "John Doe", "confidence": 0.95}, ...},
        "regions": [{"bbox": [...], "text": "...", "confidence": 0.99}, ...],
        "preprocessed": true
      }
    """
    try:
        img_arr = preprocess_image(image_path) if preprocess else np.array(Image.open(image_path).convert("RGB"))

        # save preprocessed temp for detection
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as tmp:
            Image.fromarray(img_arr).save(tmp.name)
            tmp_path = tmp.name

        regions = detect_text_regions(tmp_path)
        regions = recognize_text(tmp_path, regions)

        os.unlink(tmp_path)

        # group regions by text line (vertical proximity) and sort left-to-right
        if regions:
            y_centers = [(r["bbox"][1] + r["bbox"][3]) / 2 for r in regions]
            y_sorted = sorted(zip(regions, y_centers), key=lambda x: x[1])
            lines_grouped = []
            current_line = []
            current_y = None
            for r, yc in y_sorted:
                if current_y is None or abs(yc - current_y) > 12:
                    if current_line:
                        current_line.sort(key=lambda x: x["bbox"][0])
                        line_text = " ".join(
                            x.get("text", "").strip() for x in current_line if x.get("text", "").strip()
                        )
                        if line_text:
                            lines_grouped.append(line_text)
                    current_line = [r]
                    current_y = yc
                else:
                    current_line.append(r)
            if current_line:
                current_line.sort(key=lambda x: x["bbox"][0])
                line_text = " ".join(
                    x.get("text", "").strip() for x in current_line if x.get("text", "").strip()
                )
                if line_text:
                    lines_grouped.append(line_text)
            raw_text = "\n".join(lines_grouped)
        else:
            raw_text = ""

        # extract fields
        fields = extract_fields(raw_text)

        # aggregate confidence
        avg_conf = _aggregate_confidence(regions)

        return {
            "raw_text": raw_text,
            "avg_confidence": avg_conf,
            "fields": fields,
            "regions": regions,
            "preprocessed": preprocess,
        }
    except Exception as e:
        logger.exception("OCR extraction failed: %s", e)
        return {
            "raw_text": "",
            "avg_confidence": 0.0,
            "fields": {},
            "regions": [],
            "preprocessed": preprocess,
            "error": str(e),
        }


import os
