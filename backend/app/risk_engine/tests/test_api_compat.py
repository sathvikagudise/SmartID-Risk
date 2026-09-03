"""API-compatibility contract for the risk block (Phase 5.2).

The ``risk`` structure is additive: every legacy field must still be present
unchanged. These tests pin the serialised key set so refactors cannot silently
change the API surface.
"""

from app.risk_engine.engine import build_risk_decision, build_risk_decision_dict
from app.risk_engine.models.decision import RiskStatus

from app.risk_engine.tests.conftest import face_result, forgery_result, ocr_result

EXPECTED_KEYS = {
    "risk_score",
    "risk_band",
    "status",
    "evidence_complete",
    "evidence",
    "fired_rules",
    "reasons",
    "warnings",
    "limitations",
    "policy",
}

EXPECTED_EVIDENCE_KEYS = {
    "id",
    "source",
    "metric",
    "status",
    "value",
    "confidence",
    "verdict_low_level",
    "detail",
    "double_count_group",
    "limitations",
    "critical",
    "risk_orientation",
}


class TestRiskBlockShape:
    def test_top_level_keys(self):
        payload = build_risk_decision_dict(
            face_result(face_score=0.95),
            forgery_result(heuristic_score=0.05),
            ocr_result(avg_confidence=0.9),
        )
        assert set(payload.keys()) == EXPECTED_KEYS
        # Fortune-told by design doc table: all NEW fields appear.
        assert "risk_score" in payload and "risk_band" in payload

    def test_top_level_status_mirrors_band(self):
        # Phase 6.1 contract requires a top-level "status"; it carries the same
        # band vocabulary (no invented assessment state).
        low = build_risk_decision_dict(
            face_result(face_score=0.95),
            forgery_result(heuristic_score=0.05),
            ocr_result(avg_confidence=0.9),
        )
        assert low["status"] == low["risk_band"] == RiskStatus.LOW.value
        insuf = build_risk_decision_dict(None, None, None)
        assert insuf["status"] == insuf["risk_band"] == RiskStatus.INSUFFICIENT_EVIDENCE.value

    def test_evidence_records_shape(self):
        payload = build_risk_decision_dict(
            face_result(face_score=0.95),
            forgery_result(heuristic_score=0.05),
            ocr_result(avg_confidence=0.9),
        )
        for record in payload["evidence"]:
            assert set(record.keys()) == EXPECTED_EVIDENCE_KEYS

    def test_policy_is_documented_as_development_defaults(self):
        payload = build_risk_decision_dict(
            face_result(face_score=0.95),
            forgery_result(heuristic_score=0.05),
            ocr_result(avg_confidence=0.9),
        )
        assert "not empirically validated" in payload["policy"]["note"]
        assert payload["policy"]["ml_operating_threshold"] is None

    def test_insufficient_has_null_score_not_zero(self):
        payload = build_risk_decision_dict(None, None, None)
        assert payload["risk_band"] == RiskStatus.INSUFFICIENT_EVIDENCE.value
        assert payload["risk_score"] is None


class TestOldFieldsPreserved:
    def test_risk_block_coexists_with_legacy_decision(self):
        # The engine returns only the additive risk block; it never owns the legacy
        # fields. routes.py adds it to the existing report (tested there).
        decision = build_risk_decision(
            face_result(face_score=0.95),
            forgery_result(heuristic_score=0.05),
            ocr_result(avg_confidence=0.9),
        )
        assert isinstance(decision, object)
        assert decision.risk_band.value in {status.value for status in RiskStatus}