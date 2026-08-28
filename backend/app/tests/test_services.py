"""
Unit tests for individual service modules (OCR, forgery, face, explainability, privacy).
"""
import os
import tempfile
from PIL import Image
import numpy as np

# ---------- OCR ----------
from app.verification.ocr_extract import extract_ocr, extract_fields


def test_extract_fields():
    text = "Name: John Doe\nDOB: 01/01/1990\nID Number: ABC12345"
    fields = extract_fields(text)
    assert fields["name"]["value"] == "John Doe"
    assert fields["date_of_birth"]["value"] == "01/01/1990"
    assert fields["id_number"]["value"] != ""


def test_extract_ocr_no_image():
    result = extract_ocr("nonexistent.jpg")
    assert result["raw_text"] == ""
    assert result["avg_confidence"] == 0.0


def test_extract_ocr_with_generated_image():
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
        tmp_path = f.name
    try:
        img = Image.new("RGB", (200, 50), color="white")
        img.save(tmp_path)
        result = extract_ocr(tmp_path)
        assert "avg_confidence" in result
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


# ---------- Forgery ----------
from app.verification.forgery_detection import analyze_image_forgery


def test_forgery_no_image():
    result = analyze_image_forgery("nonexistent.jpg")
    assert "forgery_score" in result
    assert result["forgery_score"] >= 0.0


def test_forgery_with_generated_image():
    with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as f:
        tmp_path = f.name
    try:
        img = np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8)
        cv2 = __import__("cv2")
        cv2.imwrite(tmp_path, img)
        result = analyze_image_forgery(tmp_path)
        assert 0.0 <= result["forgery_score"] <= 1.0
        assert result["verdict"] in ("authentic", "suspicious", "forged")
    finally:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)


# ---------- Face (basic wiring) ----------
from app.verification.face_match import run_face_match


def test_face_match_invalid_paths():
    result = run_face_match("nonexistent1.jpg", "nonexistent2.jpg")
    assert "face_score" in result
    assert result["face_score"] == 0.0


# ---------- Explainability ----------
from app.verification.explainability import create_explainability, generate_heatmap


def test_create_explainability():
    face = {"face_score": 0.85, "adjusted_face_score": 0.8, "is_match": True, "liveness": {"liveness_score": 0.9}}
    forgery = {"forgery_score": 0.15, "heuristic_score": 0.2, "ml_score": 0.1, "verdict": "authentic", "details": {}}
    ocr = {"raw_text": "John Doe", "avg_confidence": 0.95, "fields": {}}
    reasons = create_explainability(face, forgery, ocr, 0.85, "verified")
    assert "summary" in reasons
    assert "action_recommendation" in reasons
    assert len(reasons["rationale"]) > 0


def test_heatmap_no_image():
    hm = generate_heatmap("nonexistent.jpg")
    assert "heatmap_b64" in hm
    assert hm["method"] in ("gradcam", "simulated")


# ---------- Privacy ----------
from app.utils.privacy import redact_pii


def test_redact_email():
    assert "u***@domain.com" in redact_pii("user@domain.com")


def test_redact_phone():
    assert "***-***-7890" in redact_pii("123-456-7890")


def test_redact_aadhaar():
    assert "XXXX XXXX 1234" in redact_pii("1234 5678 1234")


# ---------- Encryption ----------
from app.utils.encryption import encrypt_bytes, decrypt_bytes


def test_encrypt_decrypt_bytes():
    original = b"Hello, Smart ID Verification!"
    encrypted = encrypt_bytes(original)
    assert encrypted != original
    decrypted = decrypt_bytes(encrypted)
    assert decrypted == original
