"""Fusion layer unit tests (Phase 5.2): the 12 required scenarios."""

import pytest

from app.risk_engine.engine import build_risk_decision
from app.risk_engine.evidence.forgery import build_forgery_ml_evidence
from app.risk_engine.evidence.ocr import build_ocr_evidence
from app.risk_engine.fusion.fusion import fuse
from app.risk_engine.models.decision import RiskStatus
from app.risk_engine.models.evidence import EvidenceRecord, EvidenceState
from app.risk_engine.policies.bands import GROUP_OCR_PASS, GROUP_SELFIE, GROUP_ID_IMAGE, RiskPolicy

from app.risk_engine.tests.conftest import face_result, forgery_result, ocr_result


def scored_record(record_id, value, orientation, confidence=0.95, group=None, extra=None):
    if group is None:
        group = {"face": GROUP_SELFIE, "ocr_quality": GROUP_OCR_PASS,
                 "image_forgery": GROUP_ID_IMAGE}.get(record_id, "none")
    base = {"id": record_id, "source": "test", "metric": "test.metric",
            "status": EvidenceState.AVAILABLE, "value": value,
            "risk_orientation": orientation, "confidence": confidence,
            "double_count_group": group}
    if extra:
        base.update(extra)
    return EvidenceRecord(**base)


class TestAllEvidenceAvailable:
    def test_healthy_pipeline(self, healthy_pipeline):
        decision = build_risk_decision(*healthy_pipeline)
        assert decision.risk_band == RiskStatus.LOW
        assert decision.evidence_complete is True
        assert decision.risk_score is not None and 0.0 <= decision.risk_score <= 0.33
        assert len(decision.fired_rules) == 0
        usable = [r.id for r in decision.evidence if r.status == EvidenceState.AVAILABLE]
        assert {"face", "image_forgery", "ocr_quality"} <= set(usable)


class TestOneEvidenceUnavailable:
    def test_ocr_missing_still_scoreable(self, policy):
        decision = build_risk_decision(
            face_result(face_score=0.9),
            forgery_result(heuristic_score=0.15),
            ocr_result(raw_text="", avg_confidence=0.0),
            policy=policy,
        )
        # face + image_forgery critical evidence available -> a real band is produced.
        assert decision.risk_band in (RiskStatus.LOW, RiskStatus.MEDIUM, RiskStatus.HIGH)
        assert decision.evidence_complete is True
        ocr = next(r for r in decision.evidence if r.id == "ocr_quality")
        assert ocr.status == EvidenceState.UNAVAILABLE


class TestMultipleEvidenceUnavailable:
    def test_ocr_failed_and_liveness_stub(self, policy):
        decision = build_risk_decision(
            face_result(face_score=0.9),
            forgery_result(heuristic_score=0.15),
            ocr_result(error_marker=True),
            policy=policy,
        )
        assert decision.risk_band in (RiskStatus.LOW, RiskStatus.MEDIUM, RiskStatus.HIGH)
        states = {r.id: r.status for r in decision.evidence}
        assert states["ocr_quality"] == EvidenceState.FAILED
        assert states["liveness"] == EvidenceState.UNAVAILABLE


class TestUnknownEvidence:
    def test_unknown_face_is_insufficient(self, policy):
        decision = build_risk_decision(None, forgery_result(), ocr_result())
        assert decision.risk_band == RiskStatus.INSUFFICIENT_EVIDENCE
        assert decision.risk_score is None


class TestFailedEvidence:
    def test_failed_forgery_is_insufficient(self, policy):
        decision = build_risk_decision(
            face_result(face_score=0.9),
            {"error": "detector crashed"},
            ocr_result(),
        )
        assert decision.risk_band == RiskStatus.INSUFFICIENT_EVIDENCE
        assert decision.risk_score is None
        reasons_codes = {r.code for r in decision.reasons}
        assert "evidence_missing" in reasons_codes


class TestContradictoryEvidence:
    def test_good_face_but_high_forgery_is_high(self, policy):
        decision = build_risk_decision(
            face_result(face_score=0.95),
            forgery_result(heuristic_score=0.75, details="edge artifacts"),
            ocr_result(avg_confidence=0.9),
            policy=policy,
        )
        assert decision.risk_band == RiskStatus.HIGH
        assert any(rule.id == "forged_document_high" for rule in decision.fired_rules)

    def test_high_confidence_face_mismatch_is_high(self, policy):
        decision = build_risk_decision(
            face_result(face_score=0.15, method="insightface_arcface"),
            forgery_result(heuristic_score=0.1),
            ocr_result(avg_confidence=0.9),
            policy=policy,
        )
        assert decision.risk_band == RiskStatus.HIGH
        assert any(rule.id == "face_mismatch" for rule in decision.fired_rules)

    def test_unconfident_face_mismatch_is_not_decisive(self, policy):
        # face_recognition tier (confidence 0.6 < 0.70 gate) mismatch => not decisive.
        decision = build_risk_decision(
            face_result(face_score=0.15, method="face_recognition"),
            forgery_result(heuristic_score=0.1),
            ocr_result(avg_confidence=0.9),
            policy=policy,
        )
        assert not any(rule.id == "face_mismatch" for rule in decision.fired_rules)
        assert decision.risk_band != RiskStatus.HIGH


class TestInvalidScore:
    def test_invalid_face_score_degrades_to_insufficient(self, policy):
        decision = build_risk_decision(
            face_result(face_score=3.0),
            forgery_result(heuristic_score=0.15),
            ocr_result(),
            policy=policy,
        )
        face = next(r for r in decision.evidence if r.id == "face")
        assert face.status == EvidenceState.FAILED
        assert decision.risk_band == RiskStatus.INSUFFICIENT_EVIDENCE


class TestScoreBoundary:
    def test_perfect_low_gives_low(self, policy):
        decision = build_risk_decision(
            face_result(face_score=1.0),
            forgery_result(heuristic_score=0.0),
            ocr_result(avg_confidence=1.0),
            policy=policy,
        )
        assert decision.risk_score == 0.0
        assert decision.risk_band == RiskStatus.LOW

    def test_perfect_high_gives_high(self, policy):
        decision = build_risk_decision(
            face_result(face_score=0.0, method="insightface_arcface"),
            forgery_result(heuristic_score=1.0),
            ocr_result(avg_confidence=0.0),
            policy=policy,
        )
        assert decision.risk_score <= 1.0
        assert decision.risk_band == RiskStatus.HIGH


class TestInsufficientEvidence:
    def test_zero_evidence(self, policy):
        decision = build_risk_decision(None, None, None, policy=policy)
        assert decision.risk_band == RiskStatus.INSUFFICIENT_EVIDENCE
        assert decision.risk_score is None

    def test_all_critical_missing(self, policy):
        decision = build_risk_decision(
            {"note": "no face library available"},
            {"ml_score": 0.9},  # heuristic absent => UNAVAILABLE
            ocr_result(),
            policy=policy,
        )
        assert decision.risk_band == RiskStatus.INSUFFICIENT_EVIDENCE
        assert decision.risk_score is None


class TestDeterministicRepeat:
    def test_identical_outputs(self, healthy_pipeline, policy):
        first = build_risk_decision(*healthy_pipeline, policy=policy)
        second = build_risk_decision(*healthy_pipeline, policy=policy)
        assert first.to_dict() == second.to_dict()
        assert first.risk_score == second.risk_score

    def test_repeat_when_insufficient(self, policy):
        kwargs = dict(face_result=None, forgery_result=None, ocr_result=None)
        first = build_risk_decision(**kwargs, policy=policy)
        second = build_risk_decision(**kwargs, policy=policy)
        assert first.to_dict() == second.to_dict()


class TestDoubleCountingProtection:
    def test_one_record_per_group_only(self):
        face = scored_record("face", 0.1, "low")
        liveness_available = EvidenceRecord(
            id="liveness", source="test", metric="test", status=EvidenceState.AVAILABLE,
            value=1.0, risk_orientation="high", double_count_group=GROUP_SELFIE,
        )
        records = [
            face,
            liveness_available,
            scored_record("image_forgery", 0.1, "high"),
            build_forgery_ml_evidence(),
            build_ocr_evidence(ocr_result()),
        ]
        decision = fuse(records, RiskPolicy())
        # Only one record per double-count group is SCORED (face wins the 'selfie'
        # group in priority); the extra AVAILABLE liveness record is reported, not fused.
        scored_ids = {
            reason.evidence_id
            for reason in decision.reasons
            if reason.code == "evidence_available"
        }
        assert scored_ids == {"face", "image_forgery", "ocr_quality"}
        assert any(r.code == "double_count_blocked" for r in decision.reasons)
        blocked = next(r for r in decision.reasons if r.code == "double_count_blocked")
        assert "liveness" in blocked.message


class TestRiskBandBoundary:
    def _decision_at_risk(self, risk_value):
        # Gates disabled (>=1.0) so band transitions are isolated from gate firing.
        policy = RiskPolicy(gate_forgery_high=1.0, gate_face_mismatch=1.0)
        records = [
            scored_record("face", 1.0 - risk_value, "low"),
            scored_record("image_forgery", risk_value, "high"),
            EvidenceRecord(id="ocr_quality", source="t", metric="m", status=EvidenceState.AVAILABLE,
                           value=1.0 - risk_value, risk_orientation="low", double_count_group=GROUP_OCR_PASS),
        ]
        return fuse(records, policy)

    def test_exactly_low_threshold_is_medium_not_low(self):
        decision = self._decision_at_risk(0.33)
        assert decision.risk_score == pytest.approx(0.33)
        assert decision.risk_band == RiskStatus.MEDIUM  # < band_low is LOW; == is not

    def test_just_below_low_threshold_is_low(self):
        decision = self._decision_at_risk(0.32)
        assert decision.risk_band == RiskStatus.LOW

    def test_exactly_high_threshold_is_high(self):
        decision = self._decision_at_risk(0.66)
        assert decision.risk_band == RiskStatus.HIGH  # >= band_high is HIGH

    def test_just_below_high_threshold_is_medium(self):
        decision = self._decision_at_risk(0.60)
        assert decision.risk_band == RiskStatus.MEDIUM


class TestPolicyValidation:
    def test_invalid_weights_rejected(self):
        from app.risk_engine.policies.bands import RiskPolicy
        with pytest.raises(ValueError):
            RiskPolicy(weights={"face": 2.0})

    def test_invalid_band_rejected(self):
        from app.risk_engine.policies.bands import RiskPolicy
        with pytest.raises(ValueError):
            RiskPolicy(band_low=0.7, band_high=0.3)


class TestRiskBlendNeverUsed:
    def test_legacy_weights_not_copied(self):
        # The old pipeline weighted face 0.45 / forgery 0.35 / ocr 0.20.
        # Phase 5.2 must NOT silently copy that; the policy documents its own weights.
        from app.risk_engine.policies.bands import DEFAULT_WEIGHTS
        assert DEFAULT_WEIGHTS["face"] != 0.45
        assert DEFAULT_WEIGHTS["ocr_quality"] != 0.20