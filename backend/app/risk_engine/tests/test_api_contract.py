"""Phase 6.2 - API contract tests (section 15).

These pin the exact shape, types, and semantics of the risk block as it
appears on the real verification response, catching any accidental contract
drift. Tests use the real engine functions (not mocked routes) for precision.
"""

import json
import math

import pytest

from app.risk_engine.engine import build_risk_decision, build_risk_decision_dict
from app.risk_engine.models.decision import RiskDecision, RiskStatus
from app.risk_engine.models.evidence import EvidenceState
from app.risk_engine.tests.test_integration import (
    real_face_available,
    real_face_no_detection,
    real_face_no_library,
    real_forgery,
    real_ocr,
)
from app.schemas.verification import RiskBlockAPI, VerificationReportAPI


# ---------------------------------------------------------------------------
# 1. Healthy response contract
# ---------------------------------------------------------------------------

class TestHealthyContract:
    def test_top_level_keys(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        assert set(d.keys()) == {
            "risk_score", "risk_band", "status", "evidence_complete",
            "evidence", "fired_rules", "reasons", "warnings",
            "limitations", "policy",
        }

    def test_status_mirrors_risk_band(self):
        for band in ("LOW", "MEDIUM", "HIGH", "INSUFFICIENT_EVIDENCE"):
            d = build_risk_decision_dict(
                real_face_available(),
                real_forgery(0.95) if band == "HIGH" else real_forgery(0.05),
                real_ocr(),
            )
            if d["risk_band"] == band:
                assert d["status"] == band

    def test_risk_score_is_float_not_none(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        assert isinstance(d["risk_score"], float)
        assert 0.0 <= d["risk_score"] <= 1.0

    def test_evidence_complete_true_when_all_available(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        assert d["evidence_complete"] is True


# ---------------------------------------------------------------------------
# 2. INSUFFICIENT_EVIDENCE contract
# ---------------------------------------------------------------------------

class TestInsufficientContract:
    def test_score_none(self):
        d = build_risk_decision_dict(None, None, None)
        assert d["risk_score"] is None
        assert d["risk_band"] == "INSUFFICIENT_EVIDENCE"
        assert d["status"] == "INSUFFICIENT_EVIDENCE"
        assert d["evidence_complete"] is False

    def test_no_fired_rules(self):
        d = build_risk_decision_dict(None, None, None)
        assert d["fired_rules"] == []

    def test_insufficient_reason_code(self):
        d = build_risk_decision_dict(None, None, None)
        codes = [r["code"] for r in d["reasons"]]
        assert "insufficient_evidence" in codes

    def test_missing_critical_reason_severity_critical(self):
        d = build_risk_decision_dict(None, None, None)
        for r in d["reasons"]:
            if r["code"] == "evidence_missing" and r.get("evidence_id") in ("face", "image_forgery"):
                assert r["severity"] == "critical"


# ---------------------------------------------------------------------------
# 3. risk_score None contract
# ---------------------------------------------------------------------------

class TestRiskScoreNone:
    def test_none_on_all_null_inputs(self):
        d = build_risk_decision_dict(None, None, None)
        assert d["risk_score"] is None

    def test_none_on_all_error_inputs(self):
        d = build_risk_decision_dict(
            {"error": "fail"}, {"error": "fail"}, {"error": "fail"}
        )
        assert d["risk_score"] is None

    def test_none_when_nan_face(self):
        d = build_risk_decision_dict(
            {"face_score": float("nan"), "face_details": {}, "liveness": {"liveness_score": 0.8}, "is_match": False, "threshold_used": 0.45},
            real_forgery(0.05), real_ocr()
        )
        assert d["risk_score"] is None

    def test_none_when_inf_face(self):
        d = build_risk_decision_dict(
            {"face_score": float("inf"), "face_details": {}, "liveness": {"liveness_score": 0.8}, "is_match": True, "threshold_used": 0.45},
            real_forgery(0.05), real_ocr()
        )
        assert d["risk_score"] is None

    def test_valid_score_is_finite_float(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        assert isinstance(d["risk_score"], float)
        assert math.isfinite(d["risk_score"])


# ---------------------------------------------------------------------------
# 4. Status field contract
# ---------------------------------------------------------------------------

class TestStatusContract:
    def test_4_possible_assessed_values(self):
        assessed = set()
        # LOW
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        assessed.add(d["status"])
        # MEDIUM
        d = build_risk_decision_dict(
            {"face_score": 0.5, "adjusted_face_score": 0.5, "is_match": True,
             "threshold_used": 0.45, "note": "", "liveness": {"liveness_score": 0.8, "liveness_note": ""},
             "face_details": {"method": "arcface", "cosine_similarity": 0.5, "id": {"num_faces": 1}, "selfie": {"num_faces": 1}}},
            real_forgery(0.35), real_ocr()
        )
        assessed.add(d["status"])
        # HIGH
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.95), real_ocr())
        assessed.add(d["status"])
        # INSUFFICIENT
        d = build_risk_decision_dict(None, None, None)
        assessed.add(d["status"])
        assert assessed == {"LOW", "MEDIUM", "HIGH", "INSUFFICIENT_EVIDENCE"}

    def test_status_is_string(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        assert isinstance(d["status"], str)


# ---------------------------------------------------------------------------
# 5. risk_band values
# ---------------------------------------------------------------------------

class TestRiskBandContract:
    def test_band_is_string_enum_value(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        assert isinstance(d["risk_band"], str)
        assert d["risk_band"] in ("LOW", "MEDIUM", "HIGH", "INSUFFICIENT_EVIDENCE")


# ---------------------------------------------------------------------------
# 6. Evidence state serialization
# ---------------------------------------------------------------------------

class TestEvidenceContract:
    def test_evidence_always_5_records(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        assert len(d["evidence"]) == 5

    def test_evidence_ids_fixed_order(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        ids = [e["id"] for e in d["evidence"]]
        assert ids == ["face", "liveness", "image_forgery", "forgery_ml", "ocr_quality"]

    def test_evidence_record_keys(self):
        required = {
            "id", "source", "metric", "status", "value", "confidence",
            "verdict_low_level", "detail", "double_count_group",
            "limitations", "critical", "risk_orientation",
        }
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        for e in d["evidence"]:
            assert required.issubset(set(e.keys())), f"missing keys in {e['id']}: {required - set(e.keys())}"

    def test_evidence_status_is_4_state_enum(self):
        valid = {"AVAILABLE", "UNAVAILABLE", "UNKNOWN", "FAILED"}
        for band in (None, real_forgery(0.05), real_forgery(0.95)):
            inputs = (None, band, None) if band is None else (real_face_available(), band, real_ocr())
            d = build_risk_decision_dict(*inputs)
            for e in d["evidence"]:
                assert e["status"] in valid, f"{e['id']} has invalid status {e['status']}"

    def test_unavailable_never_contributes_score(self):
        d = build_risk_decision_dict(None, None, None)
        for e in d["evidence"]:
            if e["status"] in ("UNAVAILABLE", "UNKNOWN", "FAILED"):
                assert e["value"] is None or e["id"] == "liveness"

    def test_liveness_never_available(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        liv = next(e for e in d["evidence"] if e["id"] == "liveness")
        assert liv["status"] == "UNAVAILABLE"
        assert liv["verdict_low_level"] == "stub_not_validated"

    def test_forgery_ml_never_available(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        ml = next(e for e in d["evidence"] if e["id"] == "forgery_ml")
        assert ml["status"] == "UNAVAILABLE"
        assert ml["verdict_low_level"] == "not_wired"

    def test_no_raw_ocr_text_in_evidence(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        ocr = next(e for e in d["evidence"] if e["id"] == "ocr_quality")
        detail_str = json.dumps(ocr["detail"])
        assert "John Doe" not in detail_str
        assert "raw_text" not in ocr["detail"]

    def test_value_is_float_or_none(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        for e in d["evidence"]:
            assert e["value"] is None or isinstance(e["value"], float)


# ---------------------------------------------------------------------------
# 7. Reasons contract
# ---------------------------------------------------------------------------

class TestReasonsContract:
    def test_reasons_is_list_of_dicts(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        assert isinstance(d["reasons"], list)
        for r in d["reasons"]:
            assert set(r.keys()) == {"code", "message", "evidence_id", "severity"}

    def test_reason_code_is_string(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        for r in d["reasons"]:
            assert isinstance(r["code"], str)

    def test_all_available_reasons_have_evidence_id(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        for r in d["reasons"]:
            if r["code"] == "evidence_available":
                assert r["evidence_id"] is not None

    def test_missing_evidence_reasons_have_evidence_id(self):
        d = build_risk_decision_dict(None, None, None)
        for r in d["reasons"]:
            if r["code"] == "evidence_missing":
                assert r["evidence_id"] is not None

    def test_warnings_is_string_list(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        assert isinstance(d["warnings"], list)
        for w in d["warnings"]:
            assert isinstance(w, str)


# ---------------------------------------------------------------------------
# 8. Limitations contract
# ---------------------------------------------------------------------------

class TestLimitationsContract:
    def test_limitations_is_string_list(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        assert isinstance(d["limitations"], list)
        for item in d["limitations"]:
            assert isinstance(item, str)

    def test_claim_boundary_present(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        assert any("triage aid only" in item for item in d["limitations"])

    def test_limitations_deduplicated(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        assert len(d["limitations"]) == len(set(d["limitations"]))


# ---------------------------------------------------------------------------
# 9. Error behavior
# ---------------------------------------------------------------------------

class TestErrorBehavior:
    def test_all_errors_become_insufficient(self):
        d = build_risk_decision_dict({"error": "x"}, {"error": "y"}, {"error": "z"})
        assert d["risk_band"] == "INSUFFICIENT_EVIDENCE"
        assert d["risk_score"] is None

    def test_error_evidence_status_failed(self):
        d = build_risk_decision_dict({"error": "x"}, {"error": "y"}, {"error": "z"})
        statuses = {e["id"]: e["status"] for e in d["evidence"]}
        assert statuses["face"] == "FAILED"
        assert statuses["image_forgery"] == "FAILED"
        assert statuses["ocr_quality"] == "FAILED"

    def test_gates_override_insufficient_to_high(self):
        # Face mismatch gate fires even when ocr fails
        d = build_risk_decision_dict(
            real_face_available(0.0, cosine=-1.0, is_match=False),
            real_forgery(0.05),
            {"error": "tesseract crashed"},
        )
        assert d["risk_band"] == "HIGH"
        assert any(r["id"] == "face_mismatch" for r in d["fired_rules"])
        # Score still present (gate fired, so score computed from available)
        assert isinstance(d["risk_score"], float)


# ---------------------------------------------------------------------------
# 10. Backward compatibility
# ---------------------------------------------------------------------------

class TestBackwardCompatibility:
    def test_legacy_fields_in_report(self):
        """Replicates test_legacy_fields_remain_present from test_integration."""
        report = {
            "request_id": "req-1", "user_id": "u1", "status": "verified",
            "score": 0.88, "face": real_face_available(), "forgery": real_forgery(),
            "ocr": real_ocr(), "reasons": [], "heatmap": {}, "attention_map": {},
        }
        legacy_keys = set(report.keys())
        report["risk"] = build_risk_decision_dict(report["face"], report["forgery"], report["ocr"])
        assert set(report.keys()) == legacy_keys | {"risk"}

    def test_legacy_status_not_overwritten(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        # Legacy status is "verified"/"rejected", risk status is band name
        # They live in different report-level keys and don't conflict
        assert d["status"] in ("LOW", "MEDIUM", "HIGH", "INSUFFICIENT_EVIDENCE")


# ---------------------------------------------------------------------------
# 11. Deterministic serialization
# ---------------------------------------------------------------------------

class TestDeterministicSerialization:
    def test_identical_inputs_produce_identical_json(self):
        runs = set()
        for _ in range(20):
            d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
            runs.add(json.dumps(d, sort_keys=True, ensure_ascii=False))
        assert len(runs) == 1

    def test_evidence_order_stable(self):
        for _ in range(10):
            d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
            assert [e["id"] for e in d["evidence"]] == [
                "face", "liveness", "image_forgery", "forgery_ml", "ocr_quality",
            ]

    def test_reasons_order_stable(self):
        codes_seen = []
        for _ in range(5):
            d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
            codes_seen.append(tuple(r["code"] for r in d["reasons"]))
        assert len(set(codes_seen)) == 1

    def test_insufficient_deterministic(self):
        runs = set()
        for _ in range(10):
            d = build_risk_decision_dict(None, None, None)
            runs.add(json.dumps(d, sort_keys=True, ensure_ascii=False))
        assert len(runs) == 1


# ---------------------------------------------------------------------------
# 12. Fired rules contract
# ---------------------------------------------------------------------------

class TestFiredRulesContract:
    def test_fired_rules_is_list(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        assert isinstance(d["fired_rules"], list)

    def test_fired_rule_shape(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.95), real_ocr())
        for r in d["fired_rules"]:
            assert set(r.keys()) == {"id", "message", "severity", "evidence_ids"}
            assert isinstance(r["id"], str)
            assert isinstance(r["evidence_ids"], list)

    def test_no_fired_rules_when_healthy(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        assert d["fired_rules"] == []


# ---------------------------------------------------------------------------
# 13. Policy contract
# ---------------------------------------------------------------------------

class TestPolicyContract:
    def test_policy_keys(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        assert set(d["policy"].keys()) == {
            "weights", "band_low", "band_high", "gate_forgery_high",
            "gate_face_mismatch", "gate_face_confidence_min",
            "critical_evidence_ids", "note", "ml_operating_threshold",
        }

    def test_policy_thresholds_not_changed(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        assert d["policy"]["band_low"] == 0.33
        assert d["policy"]["band_high"] == 0.66
        assert d["policy"]["weights"] == {"face": 0.4, "image_forgery": 0.35, "ocr_quality": 0.25}
        assert d["policy"]["gate_forgery_high"] == 0.6
        assert d["policy"]["gate_face_mismatch"] == 0.6
        assert d["policy"]["gate_face_confidence_min"] == 0.7
        assert d["policy"]["ml_operating_threshold"] is None


# ---------------------------------------------------------------------------
# 14. Pydantic schema validation
# ---------------------------------------------------------------------------

class TestPydanticSchema:
    def test_healthy_validates(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        r = RiskBlockAPI(**d)
        assert r.risk_band in ("LOW", "MEDIUM", "HIGH", "INSUFFICIENT_EVIDENCE")

    def test_insufficient_validates(self):
        d = build_risk_decision_dict(None, None, None)
        r = RiskBlockAPI(**d)
        assert r.risk_score is None
        assert r.risk_band == "INSUFFICIENT_EVIDENCE"

    def test_high_validates(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.95), real_ocr())
        r = RiskBlockAPI(**d)
        assert r.risk_band == "HIGH"
        assert len(r.fired_rules) == 1

    def test_all_errors_validates(self):
        d = build_risk_decision_dict({"error": "x"}, {"error": "y"}, {"error": "z"})
        r = RiskBlockAPI(**d)
        assert r.risk_band == "INSUFFICIENT_EVIDENCE"

    def test_full_report_validates(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), real_ocr())
        report = {
            "request_id": "req-1", "user_id": 1, "status": "verified",
            "score": 0.88, "face": real_face_available(), "forgery": real_forgery(),
            "ocr": real_ocr(), "reasons": {"summary": "ok", "action_recommendation": "proceed",
            "rationale": [], "field_summary": {}}, "risk": d,
        }
        r = VerificationReportAPI(**report)
        assert r.status == "verified"
        assert r.risk is not None
        assert r.risk.risk_band == "LOW"
