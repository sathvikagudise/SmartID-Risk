"""Shared fixtures building realistic pipeline result dicts (no images needed)."""

import pytest

from app.risk_engine.policies.bands import RiskPolicy


def face_result(
    face_score=0.9,
    method="insightface_arcface",
    num_faces=1,
    note="",
    liveness_note="stub",
    error_marker=False,
):
    result = {
        "face_score": face_score,
        "adjusted_face_score": face_score,
        "is_match": face_score >= 0.5,
        "threshold_used": 0.5,
        "method": method,
        "note": note,
        "liveness": {"liveness_score": 0.9, "liveness_note": liveness_note},
        "face_details": {
            "method": method,
            "cosine_similarity": face_score,
            "id": {"num_faces": num_faces, "face_detection": True},
            "selfie": {"num_faces": num_faces, "face_detection": True},
        },
    }
    if error_marker:
        result = {"error": "face library failed"}
    return result


def forgery_result(
    heuristic_score=0.2,
    ml_score=0.0,
    details=None,
    error_marker=False,
    forgery_score=None,
    verdict=None,
):
    """
    Mirrors the REAL ``analyze_image_forgery`` return shape:
    {forgery_score, heuristic_score, ml_score, ml_note, details, verdict}.

    Today the placeholder ``forgery_model.pkl`` loads as a *dict*, which makes
    ``ml_weight = 0`` (forgery_detection.py:308), so the blended ``forgery_score``
    equals the heuristic and ``ml_score`` carries 0.0. ``verdict`` is derived from
    the blended score exactly as the pipeline does (<0.3 authentic, <0.6
    suspicious, else forged). NOTE: the blend of an *untrained* ML head is never
    consumed by the risk engine; ``ml_score`` is test-only adversarial input.
    """
    blended = forgery_score if forgery_score is not None else round(heuristic_score, 4)
    if verdict is None:
        if blended < 0.3:
            verdict = "authentic"
        elif blended < 0.6:
            verdict = "suspicious"
        else:
            verdict = "forged"
    if details is None:
        details = {
            "quality_est": 97.0,
            "lap_var": 120.5,
            "noise_std": 8.7,
            "exif": {"Make": "Apple"},
            "copy_move_score": 0.0,
            "sift_matches": 3,
        }
    result = {
        "forgery_score": blended,
        "heuristic_score": heuristic_score,
        "ml_score": ml_score,
        "ml_note": "placeholder untrained-head; not a real signal",
        "details": details,
        "verdict": verdict,
    }
    if error_marker:
        result = {"error": "forgery detector failed"}
    return result


def ocr_result(
    avg_confidence=0.85,
    raw_text="John Doe\nAadhaar 1234",
    field_names=("name", "aadhaar"),
    error_marker=False,
):
    fields = {
        name: {"value": name, "confidence": 0.0 if name == "aadhaar" else 0.8}
        for name in field_names
    }
    result = {
        "raw_text": raw_text,
        "avg_confidence": avg_confidence,
        "fields": fields,
        "regions": [{"text": "John Doe", "confidence": 0.86}],
        "preprocessed": True,
    }
    if error_marker:
        result = {"error": "tesseract failed"}
    return result


@pytest.fixture
def policy():
    return RiskPolicy()


@pytest.fixture
def healthy_pipeline():
    """Everything available and consistent (should land LOW/MEDIUM)."""
    return face_result(face_score=0.95), forgery_result(heuristic_score=0.15), ocr_result(avg_confidence=0.9)