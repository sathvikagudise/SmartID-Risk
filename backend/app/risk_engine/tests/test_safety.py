"""Safety-focused tests (Phase 5.2).

These assert the hard safety properties rather than scoring quality:
missing evidence never becomes safe, the untrained artifact never contributes,
stub liveness is never validated, unknowns never resolve safely, and
pseudo-confidences are never presented as calibrated.
"""

import pytest

from app.risk_engine.engine import build_risk_decision
from app.risk_engine.models.decision import RiskStatus
from app.risk_engine.models.evidence import EvidenceState
from app.risk_engine.policies.bands import RiskPolicy

from app.risk_engine.tests.conftest import face_result, forgery_result, ocr_result


class TestMissingEvidenceIsNotSafety:
    def test_missing_face_cannot_be_low(self):
        decision = build_risk_decision(
            {"note": "no face library available"},
            forgery_result(heuristic_score=0.05),
            ocr_result(avg_confidence=0.95),
        )
        assert decision.risk_band != RiskStatus.LOW
        assert decision.risk_band == RiskStatus.INSUFFICIENT_EVIDENCE

    def test_missing_forgery_cannot_be_low(self):
        decision = build_risk_decision(
            face_result(face_score=0.95),
            {"ml_score": 0.99},  # heuristic absent -> UNAVAILABLE, ml ignored
            ocr_result(avg_confidence=0.95),
        )
        assert decision.risk_band != RiskStatus.LOW
        assert decision.risk_band == RiskStatus.INSUFFICIENT_EVIDENCE

    def test_failed_forgery_cannot_be_low(self):
        decision = build_risk_decision(
            face_result(face_score=0.95),
            {"error": "crashed"},
            ocr_result(avg_confidence=0.95),
        )
        forge_ev = next(r for r in decision.evidence if r.id == "image_forgery")
        assert forge_ev.status == EvidenceState.FAILED
        assert decision.risk_band == RiskStatus.INSUFFICIENT_EVIDENCE


class TestUntrainedModelNeverContributes:
    def test_untrained_ml_score_does_not_increase_risk(self):
        # ml_score=0.99 simulates the untrained forgery_model.pkl head; heuristic is clean.
        decision = build_risk_decision(
            face_result(face_score=0.95),
            forgery_result(heuristic_score=0.05, ml_score=0.99, forgery_score=0.52),
            ocr_result(avg_confidence=0.95),
        )
        forge_ev = next(r for r in decision.evidence if r.id == "image_forgery")
        assert forge_ev.value == 0.05  # only the heuristic entered the record
        assert not any(rule.id == "forged_document_high" for rule in decision.fired_rules)
        assert decision.risk_band != RiskStatus.HIGH

    def test_forgery_ml_record_is_always_unavailable(self):
        decision = build_risk_decision(
            face_result(face_score=0.95),
            forgery_result(heuristic_score=0.99),
            ocr_result(avg_confidence=0.95),
        )
        ml = next(r for r in decision.evidence if r.id == "forgery_ml")
        assert ml.status == EvidenceState.UNAVAILABLE
        assert ml.value is None
        assert "untrained" in (ml.detail.get("reason") or "").lower()

    def test_risk_score_unchanged_by_presenting_untrained_score(self):
        clean = build_risk_decision(
            face_result(face_score=0.95),
            forgery_result(heuristic_score=0.05),
            ocr_result(avg_confidence=0.95),
        )
        tainted = build_risk_decision(
            face_result(face_score=0.95),
            forgery_result(heuristic_score=0.05, ml_score=1.0),
            ocr_result(avg_confidence=0.95),
        )
        assert clean.risk_score == tainted.risk_score
        assert clean.risk_band == tainted.risk_band


class TestUnknownIsNeverSafe:
    def test_unknown_face_never_low(self):
        decision = build_risk_decision(None, forgery_result(heuristic_score=0.05), ocr_result(avg_confidence=0.95))
        face_ev = next(r for r in decision.evidence if r.id == "face")
        assert face_ev.status == EvidenceState.UNKNOWN
        assert decision.risk_band == RiskStatus.INSUFFICIENT_EVIDENCE
        assert decision.risk_score is None


class TestStubLivenessNeverValidated:
    def test_liveness_record_is_stub_and_ignored(self):
        base = dict(
            face_result=face_result(face_score=0.95),
            forgery_result=forgery_result(heuristic_score=0.05),
            ocr_result=ocr_result(avg_confidence=0.95),
        )
        decision = build_risk_decision(**base)
        liveness_ev = next(r for r in decision.evidence if r.id == "liveness")
        assert liveness_ev.status == EvidenceState.UNAVAILABLE
        assert liveness_ev.verdict_low_level == "stub_not_validated"
        assert liveness_ev.risk_value() is None
        # Prove the weighted score is exactly the three valid records (stub excluded).
        available = {r.id: r for r in decision.evidence if r.status == EvidenceState.AVAILABLE}
        assert set(available) == {"face", "image_forgery", "ocr_quality"}
        assert "liveness" not in available
        expected = round(
            0.40 * available["face"].risk_value()
            + 0.35 * available["image_forgery"].risk_value()
            + 0.25 * available["ocr_quality"].risk_value(),
            6,
        )
        assert decision.risk_score == expected


class TestPseudoConfidenceNotCalibrated:
    def test_ocr_confidence_is_none_and_flagged(self):
        decision = build_risk_decision(
            face_result(face_score=0.95),
            forgery_result(heuristic_score=0.05),
            ocr_result(
                avg_confidence=0.9,
                field_names=("name", "aadhaar", "dob"),
                raw_text="John Doe\n1234 5678",
            ),
        )
        ocr_ev = next(r for r in decision.evidence if r.id == "ocr_quality")
        assert ocr_ev.status == EvidenceState.AVAILABLE
        assert ocr_ev.confidence is None
        assert ocr_ev.detail.get("pseudo_confidence_note")
        # The pseudo field confidences do not appear in the serialised evidence.
        serialised = ocr_ev.to_dict()
        assert "field_confidence" not in serialised.get("detail", {})


class TestClaimBoundaryPresent:
    def test_claim_boundary_in_limitations(self):
        decision = build_risk_decision(
            face_result(face_score=0.95),
            forgery_result(heuristic_score=0.05),
            ocr_result(avg_confidence=0.95),
        )
        assert any("identity verification" in item or "AI-assisted" in item
                   for item in decision.limitations)