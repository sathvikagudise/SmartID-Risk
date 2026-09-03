"""Phase 5.4 — real-evidence integration tests.

These validate that the risk engine consumes the ACTUAL return shapes of the
SmartID pipeline (``face_match.run_face_match``, ``forgery_detection.analyze_image_forgery``,
``ocr_extract.extract_ocr``) through the evidence adapters — without duplicating
any verification algorithm — and that the mandated scenarios A–G behave correctly.

The ``real_*`` helpers rebuild the exact return dicts read from the pipeline
source; no image files are processed. Scenario mapping:
  A, B -> test_insufficient_evidence_propagates
  C    -> test_scenario_c_face_available_forgery_unavailable
  D    -> test_scenario_d_strong_forgery_heuristic_elevates_risk
  E    -> test_scenario_e_face_mismatch_is_elevated
  F    -> test_ocr_error_failed
  G    -> test_liveness_stub_not_validated
"""

import json
from pathlib import Path

from app.risk_engine.engine import build_risk_decision, build_risk_decision_dict
from app.risk_engine.evidence.face import build_face_evidence
from app.risk_engine.evidence.forgery import build_image_forgery_evidence
from app.risk_engine.evidence.ocr import build_ocr_evidence
from app.risk_engine.models.decision import RiskStatus
from app.risk_engine.models.evidence import EvidenceState

from app.risk_engine.tests.conftest import face_result, forgery_result, ocr_result


# ---------------------------------------------------------------------------
# Exact pipeline return shapes (read from the real modules during Phase 5.4)
# ---------------------------------------------------------------------------


def real_face_available(face_score=0.9456, cosine=0.8912, is_match=True):
    return {
        "face_score": round(face_score, 4),
        "adjusted_face_score": round(face_score * 0.8, 4),
        "face_details": {
            "id": {"num_faces": 1, "note": ""},
            "selfie": {"num_faces": 1, "note": ""},
            "method": "insightface_arcface",
            "cosine_similarity": cosine,
            "adjusted_score": round(face_score * 0.8, 4),
        },
        "liveness": {"liveness_score": 0.8, "liveness_note": "stub \u2013 not implemented"},
        "is_match": is_match,
        "threshold_used": 0.45,
        "note": "",
    }


def real_face_no_detection():
    return {
        "face_score": 0.0,
        "face_details": {
            "id": {"num_faces": 0, "note": "no face detected by RetinaFace"},
            "selfie": {"num_faces": 0, "note": "no face detected by RetinaFace"},
        },
        "liveness": {"liveness_score": 0.0},
        "is_match": False,
        "threshold_used": 0.45,
        "note": "face not detected in one or both images",
    }


def real_face_no_library():
    return {
        "face_score": 0.0,
        "face_details": {},
        "liveness": {"liveness_score": 0.0},
        "is_match": False,
        "threshold_used": 0.45,
        "note": "no face library available (install insightface, facenet-pytorch, or face_recognition)",
    }


def real_forgery(heuristic_score=0.05):
    # Today the placeholder forgery_model.pkl loads as a *dict*, so ml_weight = 0
    # (forgery_detection.py:308) and forgery_score == heuristic.
    return {
        "forgery_score": round(heuristic_score, 4),
        "heuristic_score": round(heuristic_score, 4),
        "ml_score": 0.0,
        "ml_note": "placeholder untrained-head; not a real signal",
        "details": {
            "quality_est": 97.0,
            "lap_var": 120.5,
            "noise_std": 8.7,
            "exif": {"Make": "Apple"},
            "copy_move_score": 0.0,
            "sift_matches": 3,
        },
        "verdict": (
            "authentic"
            if heuristic_score < 0.3
            else "suspicious"
            if heuristic_score < 0.6
            else "forged"
        ),
    }


def real_ocr(raw_text="Government of India\nJohn Doe\nID: 1234 5678", avg_confidence=0.92):
    return {
        "raw_text": raw_text,
        "avg_confidence": round(avg_confidence, 4),
        "fields": {
            "name": {"value": "John Doe", "confidence": 0.8},
            "id": {"value": "1234 5678", "confidence": 0.0},
        },
        "regions": [{"bbox": [0, 0, 100, 20], "text": "John Doe", "confidence": 0.99}],
        "preprocessed": True,
    }


# ---------------------------------------------------------------------------
# 1. Real face output -> correct EvidenceRecord
# ---------------------------------------------------------------------------


def test_real_face_output_maps_to_evidence_record():
    record = build_face_evidence(real_face_available())
    assert record.status == EvidenceState.AVAILABLE
    assert record.value == 0.9456
    assert record.verdict_low_level is True          # pipeline is_match preserved
    assert record.detail["face_details"]["method"] == "insightface_arcface"
    assert record.detail["threshold_used"] == 0.45
    assert record.confidence == 0.95                 # documented insightface tier


# ---------------------------------------------------------------------------
# 2. Face unavailable -> UNAVAILABLE (never score 0 / never safe)
# ---------------------------------------------------------------------------


def test_face_unavailable_no_library():
    record = build_face_evidence(real_face_no_library())
    assert record.status == EvidenceState.UNAVAILABLE
    assert record.value is None
    assert record.verdict_low_level == "no face library available"
    assert record.risk_value() is None


def test_face_unavailable_not_detected():
    record = build_face_evidence(real_face_no_detection())
    assert record.status == EvidenceState.UNAVAILABLE
    assert record.value is None
    assert record.verdict_low_level == "face not detected in one or both images"
    assert record.risk_value() is None


# ---------------------------------------------------------------------------
# 3. Face failure -> FAILED
# ---------------------------------------------------------------------------


def test_face_failure_failed():
    decision = build_risk_decision(
        {"error": "face library failed"}, forgery_result(heuristic_score=0.05), real_ocr()
    )
    face_ev = next(r for r in decision.evidence if r.id == "face")
    assert face_ev.status == EvidenceState.FAILED
    assert face_ev.value is None
    assert decision.risk_band == RiskStatus.INSUFFICIENT_EVIDENCE


# ---------------------------------------------------------------------------
# 4. Real OCR output -> correct EvidenceRecord
# ---------------------------------------------------------------------------


def test_real_ocr_output_maps_to_evidence_record():
    record = build_ocr_evidence(real_ocr())
    assert record.status == EvidenceState.AVAILABLE
    assert record.value == 0.92
    assert record.detail["field_count"] == 2
    assert record.detail["fields_with_value"] == 2
    assert set(record.detail["field_names_present"]) == {"name", "id"}


# ---------------------------------------------------------------------------
# 5. OCR empty -> UNAVAILABLE (empty is never "clean")
# ---------------------------------------------------------------------------


def test_ocr_empty_unavailable():
    record = build_ocr_evidence(real_ocr(raw_text="", avg_confidence=0.0))
    assert record.status == EvidenceState.UNAVAILABLE
    assert record.value is None
    assert record.verdict_low_level == "no_text_extracted"
    assert record.risk_value() is None


# ---------------------------------------------------------------------------
# 6. OCR error -> FAILED  (scenario F: explicit failure, never silently clean)
# ---------------------------------------------------------------------------


def test_ocr_error_failed():
    record = build_ocr_evidence({"error": "tesseract failed"})
    assert record.status == EvidenceState.FAILED
    assert record.value is None


# ---------------------------------------------------------------------------
# 7. OCR pseudo-confidence is not treated as calibrated probability
# ---------------------------------------------------------------------------


def test_ocr_pseudo_confidence_not_calibrated():
    decision = build_risk_decision(real_face_available(), real_forgery(), real_ocr())
    ocr_ev = next(r for r in decision.evidence if r.id == "ocr_quality")
    assert ocr_ev.status == EvidenceState.AVAILABLE
    assert ocr_ev.confidence is None                       # never marked calibrated
    assert ocr_ev.detail.get("pseudo_confidence_note")
    serialised = ocr_ev.to_dict()
    assert "field_confidence" not in serialised.get("detail", {})
    assert "name" in serialised["detail"]["field_names_present"]


# ---------------------------------------------------------------------------
# 8. Real forgery heuristic output -> correct EvidenceRecord (verdict preserved)
# ---------------------------------------------------------------------------


def test_real_forgery_heuristic_output_maps_to_evidence_record():
    raw = real_forgery(heuristic_score=0.55)               # blended 0.55 -> "suspicious"
    record = build_image_forgery_evidence(raw)
    assert record.status == EvidenceState.AVAILABLE
    assert record.value == 0.55                            # heuristic only
    assert record.verdict_low_level == "suspicious"        # real verdict preserved
    assert record.detail["forgery_score_ignored"] == 0.55  # blended score NOT used
    assert record.detail["ml_score_ignored"] == 0.0
    assert "copy_move_score" in record.detail["details"]   # heuristic sub-signals kept


# ---------------------------------------------------------------------------
# 9. Placeholder forgery model is never consumed
# ---------------------------------------------------------------------------


def test_placeholder_forgery_model_never_consumed():
    raw = dict(real_forgery(heuristic_score=0.05), ml_score=0.99, forgery_score=0.52)
    decision = build_risk_decision(real_face_available(), raw, real_ocr())
    forge_ev = next(r for r in decision.evidence if r.id == "image_forgery")
    ml_ev = next(r for r in decision.evidence if r.id == "forgery_ml")
    assert forge_ev.value == 0.05                          # heuristic only
    assert ml_ev.status == EvidenceState.UNAVAILABLE
    assert "untrained" in (ml_ev.detail.get("reason") or "").lower()

    # Static guard: the risk engine must never load the placeholder artifact.
    risk_root = Path(__file__).resolve().parents[1]        # .../risk_engine
    for source in (
        "evidence/forgery.py", "evidence/base.py", "evidence/face.py",
        "evidence/ocr.py", "evidence/registry.py", "fusion/fusion.py",
    ):
        text = (risk_root / source).read_text(encoding="utf-8")
        assert "pickle.load" not in text
        assert "load_state_dict" not in text
        assert "joblib" not in text

    # Behavioural guard: identical heuristic but a different untrained ml_score
    # must yield byte-identical decisions.
    clean = build_risk_decision(real_face_available(), real_forgery(0.05), real_ocr())
    assert clean.risk_score == decision.risk_score
    assert clean.risk_band == decision.risk_band


# ---------------------------------------------------------------------------
# 10. Liveness stub is not treated as validated evidence  (scenario G)
# ---------------------------------------------------------------------------


def test_liveness_stub_not_validated():
    decision = build_risk_decision(real_face_available(), real_forgery(), real_ocr())
    liveness_ev = next(r for r in decision.evidence if r.id == "liveness")
    assert liveness_ev.status == EvidenceState.UNAVAILABLE
    assert liveness_ev.verdict_low_level == "stub_not_validated"
    assert liveness_ev.risk_value() is None
    assert any(
        "Validated liveness evidence is not currently available." in item
        for item in liveness_ev.limitations
    )
    available = {r.id for r in decision.evidence if r.status == EvidenceState.AVAILABLE}
    assert "liveness" not in available


# ---------------------------------------------------------------------------
# 11. Missing evidence does not become low risk
# ---------------------------------------------------------------------------


def test_missing_evidence_does_not_become_low_risk():
    decision = build_risk_decision(
        None, forgery_result(heuristic_score=0.0), ocr_result(avg_confidence=0.99)
    )
    assert decision.risk_band != RiskStatus.LOW
    assert decision.risk_band == RiskStatus.INSUFFICIENT_EVIDENCE
    assert decision.risk_score is None


# ---------------------------------------------------------------------------
# 12. Insufficient evidence propagates  (scenarios A & B)
# ---------------------------------------------------------------------------


def test_insufficient_evidence_propagates():
    # A. No usable evidence at all.
    a = build_risk_decision(
        {"face_details": {}, "note": "no face library available"},
        {"ml_score": 0.99},
        {"raw_text": "", "avg_confidence": 0.0, "fields": {}},
    )
    assert a.risk_band == RiskStatus.INSUFFICIENT_EVIDENCE
    assert a.risk_score is None
    assert a.evidence_complete is False

    # B. Face + OCR + forgery all unavailable (absent, not failed).
    b = build_risk_decision(real_face_no_library(), {"ml_score": 0.99}, real_ocr(raw_text=""))
    assert b.risk_band == RiskStatus.INSUFFICIENT_EVIDENCE
    assert b.risk_score is None
    assert any(r.code == "insufficient_evidence" for r in b.reasons)


# ---------------------------------------------------------------------------
# 13. Existing risk fusion receives adapter-produced evidence
# ---------------------------------------------------------------------------


def test_fusion_receives_adapter_produced_evidence():
    decision = build_risk_decision(real_face_available(), real_forgery(0.05), real_ocr())
    assert [r.id for r in decision.evidence] == [
        "face", "liveness", "image_forgery", "forgery_ml", "ocr_quality",
    ]
    assert decision.evidence_complete is True
    assert decision.risk_band == RiskStatus.LOW
    available = {r.id: r for r in decision.evidence if r.status == EvidenceState.AVAILABLE}
    assert set(available) == {"face", "image_forgery", "ocr_quality"}
    expected = round(
        0.40 * available["face"].risk_value()
        + 0.35 * available["image_forgery"].risk_value()
        + 0.25 * available["ocr_quality"].risk_value(),
        6,
    )
    assert decision.risk_score == expected


# ---------------------------------------------------------------------------
# 14. Deterministic integration
# ---------------------------------------------------------------------------


def test_deterministic_integration():
    def render():
        return json.dumps(
            build_risk_decision_dict(real_face_available(), real_forgery(), real_ocr()),
            sort_keys=True,
            ensure_ascii=False,
        )

    assert render() == render()


# ---------------------------------------------------------------------------
# 15. Legacy response fields remain present (additive risk block)
# ---------------------------------------------------------------------------


def test_legacy_fields_remain_present():
    report = {
        "request_id": "req-1",
        "user_id": "u1",
        "status": "verified",
        "score": 0.88,
        "face": real_face_available(),
        "forgery": real_forgery(),
        "ocr": real_ocr(),
        "reasons": ["legacy reasons"],
        "heatmap": {"method": "forgery_ensemble", "heatmap_b64": "b64:"},
        "attention_map": {"method": "forgery_ensemble", "attention_b64": "b64:"},
    }
    legacy_keys = set(report.keys())
    report["risk"] = build_risk_decision_dict(
        report["face"], report["forgery"], report["ocr"]
    )
    assert set(report.keys()) == legacy_keys | {"risk"}
    assert report["status"] == "verified" and report["score"] == 0.88
    assert set(report["risk"].keys()) == {
        "risk_score", "risk_band", "status", "evidence_complete", "evidence",
        "fired_rules", "reasons", "warnings", "limitations", "policy",
    }


# ---------------------------------------------------------------------------
# Mandated scenarios C, D, E
# ---------------------------------------------------------------------------


def test_scenario_c_face_available_forgery_unavailable():
    # Scenario C: face + OCR available but forgery unavailable -> the fusion
    # policy marks image_forgery critical, so no meaningful band is produced.
    decision = build_risk_decision(real_face_available(), {"ml_score": 0.99}, real_ocr())
    forge_ev = next(r for r in decision.evidence if r.id == "image_forgery")
    assert forge_ev.status == EvidenceState.UNAVAILABLE
    assert decision.risk_band == RiskStatus.INSUFFICIENT_EVIDENCE
    assert decision.risk_score is None


def test_scenario_d_strong_forgery_heuristic_elevates_risk():
    # Scenario D: strong heuristic forgery evidence -> elevated risk per policy.
    decision = build_risk_decision(
        real_face_available(0.9), real_forgery(heuristic_score=0.95), real_ocr()
    )
    forge_ev = next(r for r in decision.evidence if r.id == "image_forgery")
    assert forge_ev.verdict_low_level == "forged"
    assert any(r.id == "forged_document_high" for r in decision.fired_rules)
    assert decision.risk_band == RiskStatus.HIGH


def test_scenario_e_face_mismatch_is_elevated():
    # Scenario E: both faces genuinely detected but similarity is ~0 -> the
    # high-confidence face_mismatch gate fires. Detection is NOT conflated with
    # "low similarity" (the pipeline even reports face_score 0.0 here).
    mismatch = real_face_available(face_score=0.0, cosine=-1.0, is_match=False)
    decision = build_risk_decision(mismatch, real_forgery(0.05), real_ocr())
    face_ev = next(r for r in decision.evidence if r.id == "face")
    assert face_ev.status == EvidenceState.AVAILABLE   # detected, genuinely mismatched
    assert face_ev.value == 0.0
    assert any(r.id == "face_mismatch" for r in decision.fired_rules)
    assert decision.risk_band == RiskStatus.HIGH