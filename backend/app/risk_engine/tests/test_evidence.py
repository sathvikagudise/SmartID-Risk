"""Evidence adapter unit tests (Phase 5.2)."""

import pytest

from app.risk_engine.evidence.face import (
    build_face_evidence,
    build_liveness_evidence,
)
from app.risk_engine.evidence.forgery import (
    build_forgery_ml_evidence,
    build_image_forgery_evidence,
)
from app.risk_engine.evidence.ocr import build_ocr_evidence
from app.risk_engine.models.evidence import EvidenceState


class TestFaceEvidence:
    def test_face_available(self):
        record = build_face_evidence(
            {"face_score": 0.9, "is_match": True,
             "face_details": {"method": "insightface_arcface",
                              "id": {"num_faces": 1}, "selfie": {"num_faces": 1}}}
        )
        assert record.status == EvidenceState.AVAILABLE
        assert record.value == 0.9
        assert record.critical is True
        assert record.risk_value() == pytest.approx(0.1)

    def test_face_unavailable_no_library(self):
        record = build_face_evidence({"note": "no face library available", "face_details": {}})
        assert record.status == EvidenceState.UNAVAILABLE
        assert record.value is None
        assert record.risk_value() is None

    def test_face_unavailable_no_detection(self):
        record = build_face_evidence(
            {"face_details": {"id": {"num_faces": 0}, "selfie": {"num_faces": 0}}}
        )
        assert record.status == EvidenceState.UNAVAILABLE
        assert record.value is None

    def test_face_unavailable_not_safe(self):
        record = build_face_evidence({"note": "face not detected in one or both images"})
        # EvidenceState.UNAVAILABLE must not be interpreted as "safe".
        assert record.status == EvidenceState.UNAVAILABLE
        assert not EvidenceState.is_usable(record.status)

    def test_face_failed(self):
        record = build_face_evidence({"error": "boom"})
        assert record.status == EvidenceState.FAILED

    def test_face_unknown_when_none(self):
        record = build_face_evidence(None)
        assert record.status == EvidenceState.UNKNOWN

    def test_face_invalid_score(self):
        record = build_face_evidence(
            {"face_score": float("nan"),
             "face_details": {"method": "insightface_arcface",
                              "id": {"num_faces": 1}, "selfie": {"num_faces": 1}}}
        )
        assert record.status == EvidenceState.FAILED
        assert record.value is None

    def test_face_out_of_range_degrades_to_failed(self):
        record = build_face_evidence(
            {"face_score": 1.5,
             "face_details": {"method": "insightface_arcface",
                              "id": {"num_faces": 1}, "selfie": {"num_faces": 1}}}
        )
        assert record.status == EvidenceState.FAILED


class TestLivenessStub:
    def test_liveness_is_stub_never_validated(self):
        record = build_liveness_evidence(
            {"liveness": {"liveness_score": 0.9, "liveness_note": "stub"}}
        )
        assert record.status == EvidenceState.UNAVAILABLE
        assert record.verdict_low_level == "stub_not_validated"
        assert record.value is not None  # raw stub value preserved for transparency
        assert record.risk_value() is None  # but never used


class TestForgeryEvidence:
    def test_heuristic_available(self):
        record = build_image_forgery_evidence({"heuristic_score": 0.15, "ml_score": 0.9})
        assert record.status == EvidenceState.AVAILABLE
        assert record.value == 0.15

    def test_ml_score_and_blended_score_ignored(self):
        # forgery_score blends the UNTRAINED ml_score; the engine must only use heuristic.
        record = build_image_forgery_evidence(
            {"heuristic_score": 0.15, "ml_score": 0.95, "forgery_score": 0.55}
        )
        assert record.value == 0.15
        assert record.detail["forgery_score_ignored"] == 0.55
        assert record.detail["ml_score_ignored"] == 0.95

    def test_forgery_ml_never_available(self):
        record = build_forgery_ml_evidence()
        assert record.status == EvidenceState.UNAVAILABLE
        assert record.value is None
        assert "untrained" in record.detail["reason"].lower()

    def test_forgery_failed(self):
        record = build_image_forgery_evidence({"error": "detector failed"})
        assert record.status == EvidenceState.FAILED

    def test_forgery_unknown_when_none(self):
        record = build_image_forgery_evidence(None)
        assert record.status == EvidenceState.UNKNOWN

    def test_no_heuristic_means_unavailable(self):
        record = build_image_forgery_evidence({"ml_score": 0.9})
        assert record.status == EvidenceState.UNAVAILABLE


class TestOcrEvidence:
    def test_ocr_available(self):
        record = build_ocr_evidence(
            {"raw_text": "John Doe", "avg_confidence": 0.85, "fields": {"name": {"value": "x", "confidence": 0.8}}}
        )
        assert record.status == EvidenceState.AVAILABLE
        assert record.value == 0.85
        # pseudo-confidence must NOT be presented as a calibrated confidence.
        assert record.confidence is None
        assert record.detail["pseudo_confidence_note"]

    def test_ocr_failed(self):
        record = build_ocr_evidence({"error": "tesseract not found"})
        assert record.status == EvidenceState.FAILED

    def test_ocr_no_text_is_unavailable_not_safe(self):
        record = build_ocr_evidence({"raw_text": "", "avg_confidence": 0.0})
        assert record.status == EvidenceState.UNAVAILABLE
        assert record.value is None
        assert not EvidenceState.is_usable(record.status)

    def test_ocr_unknown_when_none(self):
        record = build_ocr_evidence(None)
        assert record.status == EvidenceState.UNKNOWN