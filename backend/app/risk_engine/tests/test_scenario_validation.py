"""Phase 5.5 — scenario-level validation of the integrated risk engine.

Covers scenario matrix rows not already pinned by the Phase 5.2/5.4 suites
(test_fusion.py, test_integration.py), plus the mandated cross-cutting
validations: risk-band boundary +/-epsilon semantics, explainability
traceability, double-counting, and full determinism (score, band, reasons and
limitations ordering, serialization). Inputs are deterministic mocked pipeline
outputs in the REAL observed shapes; no images are processed and no policy
values are changed.
"""

import json

import pytest

from app.risk_engine.engine import build_risk_decision
from app.risk_engine.fusion.fusion import fuse
from app.risk_engine.models.decision import RiskStatus
from app.risk_engine.models.evidence import EvidenceRecord, EvidenceState
from app.risk_engine.policies.bands import (
    GROUP_ID_IMAGE,
    GROUP_OCR_PASS,
    GROUP_SELFIE,
    RiskPolicy,
)

from app.risk_engine.tests.conftest import face_result, forgery_result, ocr_result
from app.risk_engine.tests.test_integration import (
    real_face_available,
    real_forgery,
    real_ocr,
)


def raw_face(face_score, num_faces=1, method="insightface_arcface"):
    """Real-shaped run_face_match dict, tolerant of deliberately invalid scores."""
    return {
        "face_score": face_score,
        "is_match": False,
        "threshold_used": 0.45,
        "face_details": {
            "id": {"num_faces": num_faces},
            "selfie": {"num_faces": num_faces},
            "method": method,
        },
        "note": "",
    }


# ---------------------------------------------------------------------------
# SCENARIO A — no usable evidence (mixed UNKNOWN / FAILED / UNKNOWN)
# ---------------------------------------------------------------------------


def test_scenario_a_no_usable_evidence():
    decision = build_risk_decision(None, {"error": "detector crashed"}, None)
    states = {r.id: r.status for r in decision.evidence}
    assert states["face"] == EvidenceState.UNKNOWN
    assert states["image_forgery"] == EvidenceState.FAILED
    assert states["ocr_quality"] == EvidenceState.UNKNOWN
    assert decision.risk_band == RiskStatus.INSUFFICIENT_EVIDENCE
    assert decision.risk_band != RiskStatus.LOW
    assert decision.risk_score is None
    assert decision.evidence_complete is False
    codes = {r.code for r in decision.reasons}
    assert "insufficient_evidence" in codes
    assert "evidence_missing" in codes
    assert any("AI-assisted" in item for item in decision.limitations)


# ---------------------------------------------------------------------------
# SCENARIO G — partial evidence: face available, everything else unavailable
# ---------------------------------------------------------------------------


def test_scenario_g_face_only_partial_evidence():
    decision = build_risk_decision(
        real_face_available(), {"ml_score": 0.99}, real_ocr(raw_text="")
    )
    states = {r.id: r.status for r in decision.evidence}
    assert states["face"] == EvidenceState.AVAILABLE
    assert states["image_forgery"] == EvidenceState.UNAVAILABLE
    assert states["ocr_quality"] == EvidenceState.UNAVAILABLE
    assert states["liveness"] == EvidenceState.UNAVAILABLE
    # image_forgery is critical under the existing policy -> no meaningful band.
    assert decision.risk_band == RiskStatus.INSUFFICIENT_EVIDENCE
    assert decision.risk_score is None
    assert decision.evidence_complete is False
    # Reasons must say why, without silent assumptions.
    missing_forgery = [
        r for r in decision.reasons
        if r.code == "evidence_missing" and r.evidence_id == "image_forgery"
    ]
    assert missing_forgery
    assert "not evidence of safety" in (missing_forgery[0].message or "")


# ---------------------------------------------------------------------------
# SCENARIO H — OCR failure surfaced (not silently clean)
# ---------------------------------------------------------------------------


def test_scenario_h_ocr_failure_surfaced():
    decision = build_risk_decision(
        real_face_available(), real_forgery(0.05), {"error": "tesseract failed"}
    )
    ocr_ev = next(r for r in decision.evidence if r.id == "ocr_quality")
    assert ocr_ev.status == EvidenceState.FAILED
    assert "tesseract failed" in (ocr_ev.detail.get("error") or "")
    assert any("uncalibrated" in item for item in decision.limitations)
    # OCR is non-critical: face+forgery suffice for a band, but the record stays FAILED.
    assert any(r.id == "ocr_quality" and r.status == EvidenceState.FAILED
               for r in decision.evidence)


# ---------------------------------------------------------------------------
# SCENARIO K — invalid / malformed scores are rejected, never folded into LOW
# ---------------------------------------------------------------------------


def test_scenario_k_invalid_scores_never_low():
    # (a) invalid critical FACE score -> FAILED -> INSUFFICIENT, never LOW.
    d_face = build_risk_decision(
        raw_face(float("nan")), forgery_result(), ocr_result()
    )
    assert next(r for r in d_face.evidence if r.id == "face").status == EvidenceState.FAILED
    assert d_face.risk_band == RiskStatus.INSUFFICIENT_EVIDENCE
    assert d_face.risk_band != RiskStatus.LOW

    # (b) invalid FORGERY heuristic (non-finite) -> not usable -> INSUFFICIENT.
    d_forgery = build_risk_decision(
        real_face_available(), {"heuristic_score": float("nan")}, real_ocr()
    )
    forge_ev = next(r for r in d_forgery.evidence if r.id == "image_forgery")
    assert forge_ev.status in (EvidenceState.UNAVAILABLE, EvidenceState.FAILED)
    assert d_forgery.risk_band == RiskStatus.INSUFFICIENT_EVIDENCE

    # (c) negative, >1, NaN, +/-inf, malformed string, None — never LOW.
    for bad in ("abc", None, -0.2, 1.7, float("inf"), float("-inf"), float("nan")):
        d = build_risk_decision(raw_face(bad), forgery_result(), ocr_result())
        assert d.risk_band == RiskStatus.INSUFFICIENT_EVIDENCE
        assert d.risk_band != RiskStatus.LOW

    # (d) invalid OCR avg_confidence -> FAILED record; bad value never treated as safe.
    d_ocr = build_risk_decision(
        face_result(face_score=0.9),
        forgery_result(heuristic_score=0.05),
        {"raw_text": "x", "avg_confidence": float("inf"), "fields": {}},
    )
    ocr_ev = next(r for r in d_ocr.evidence if r.id == "ocr_quality")
    assert ocr_ev.status == EvidenceState.FAILED
    assert "invalid_value_note" in ocr_ev.detail
    available = {r.id: r for r in d_ocr.evidence if r.status == EvidenceState.AVAILABLE}
    assert set(available) == {"face", "image_forgery"}
    expected = round(
        (0.40 * available["face"].risk_value() + 0.35 * available["image_forgery"].risk_value())
        / 0.75,
        6,
    )
    assert d_ocr.risk_score == pytest.approx(expected)


# ---------------------------------------------------------------------------
# RISK-BAND BOUNDARIES — threshold - eps / threshold / threshold + eps
# (thresholds are inspected policy values: band_low 0.33, band_high 0.66)
# ---------------------------------------------------------------------------


class TestRiskBandBoundaryFull:
    def _decision_at_risk(self, risk_value):
        # Gates disabled (>=1.0) so band transitions are isolated from gates.
        policy = RiskPolicy(gate_forgery_high=1.0, gate_face_mismatch=1.0)
        records = [
            EvidenceRecord(id="face", source="t", metric="m", status=EvidenceState.AVAILABLE,
                           value=1.0 - risk_value, risk_orientation="low",
                           double_count_group=GROUP_SELFIE),
            EvidenceRecord(id="image_forgery", source="t", metric="m",
                           status=EvidenceState.AVAILABLE, value=risk_value,
                           risk_orientation="high", double_count_group=GROUP_ID_IMAGE),
            EvidenceRecord(id="ocr_quality", source="t", metric="m",
                           status=EvidenceState.AVAILABLE, value=1.0 - risk_value,
                           risk_orientation="low", double_count_group=GROUP_OCR_PASS),
        ]
        return fuse(records, policy)

    def test_low_median_boundary_full(self):
        assert self._decision_at_risk(0.32).risk_band == RiskStatus.LOW      # below 0.33
        assert self._decision_at_risk(0.33).risk_band == RiskStatus.MEDIUM    # == 0.33
        assert self._decision_at_risk(0.34).risk_band == RiskStatus.MEDIUM    # above 0.33

    def test_median_high_boundary_full(self):
        assert self._decision_at_risk(0.65).risk_band == RiskStatus.MEDIUM    # below 0.66
        assert self._decision_at_risk(0.66).risk_band == RiskStatus.HIGH      # == 0.66
        assert self._decision_at_risk(0.67).risk_band == RiskStatus.HIGH      # above 0.66


# ---------------------------------------------------------------------------
# DOUBLE-COUNTING — duplicate groups / repeated ids never inflate the score
# ---------------------------------------------------------------------------


def test_duplicate_group_and_repeated_id_never_inflate():
    policy = RiskPolicy(gate_forgery_high=1.0, gate_face_mismatch=1.0)

    def face(value=0.1, confidence=0.95):
        return EvidenceRecord(id="face", source="t", metric="m",
                              status=EvidenceState.AVAILABLE, value=value,
                              risk_orientation="low", confidence=confidence,
                              double_count_group=GROUP_SELFIE)

    def forge(value=0.2):
        return EvidenceRecord(id="image_forgery", source="t", metric="m",
                              status=EvidenceState.AVAILABLE, value=value,
                              risk_orientation="high", double_count_group=GROUP_ID_IMAGE)

    plain = fuse([face(), forge()], policy)

    # (a) a second AVAILABLE record sharing the 'id_image' group (e.g. a forged
    # 'forgery_ml' duplicate) must not inflate the fused score.
    dup = fuse([face(), forge(),
                EvidenceRecord(id="forgery_ml", source="t", metric="m",
                               status=EvidenceState.AVAILABLE, value=0.99,
                               risk_orientation="high", double_count_group=GROUP_ID_IMAGE)],
               policy)
    assert dup.risk_score == plain.risk_score
    assert any(r.code == "double_count_blocked" and "id_image" in r.message
               for r in dup.reasons)

    # (b) two AVAILABLE records with the same id+group are not additive
    # (single-counted by id in _select_scored_evidence; no inflated score).
    repeated = fuse([face(), face(), forge()], policy)
    assert repeated.risk_score == plain.risk_score
    fused_face = next(r for r in repeated.evidence if r.id == "face")
    assert fused_face.status == EvidenceState.AVAILABLE


# ---------------------------------------------------------------------------
# EXPLAINABILITY — reasons trace to real evidence; nothing fabricated
# ---------------------------------------------------------------------------


def test_explainability_reasons_trace_to_evidence():
    decisions = [
        build_risk_decision(real_face_available(), real_forgery(0.05), real_ocr()),          # LOW
        build_risk_decision(real_face_available(0.9), real_forgery(0.95), real_ocr()),       # HIGH gate
        build_risk_decision(None, {"error": "crashed"}, real_ocr()),                          # INSUFFICIENT
    ]
    for decision in decisions:
        ids = {r.id for r in decision.evidence}
        for reason in decision.reasons:
            assert reason.evidence_id is None or reason.evidence_id in ids

    low = decisions[0]
    assert low.risk_band == RiskStatus.LOW
    assert any(r.code == "evidence_available" for r in low.reasons)

    high = decisions[1]
    assert any(r.code == "forged_document_high" for r in high.reasons)

    insufficient = decisions[2]
    assert any(r.code == "insufficient_evidence" for r in insufficient.reasons)
    assert any("not evidence of safety" in (r.message or "") for r in insufficient.reasons)
    assert any("AI-assisted" in item for item in insufficient.limitations)


# ---------------------------------------------------------------------------
# SCENARIO L — full determinism (score, band, reasons/limitations order, JSON)
# ---------------------------------------------------------------------------


def test_scenario_l_full_determinism():
    def snapshot():
        decision = build_risk_decision(real_face_available(), real_forgery(), real_ocr())
        return (
            decision.risk_score,
            decision.risk_band,
            [(r.code, r.evidence_id, r.message) for r in decision.reasons],
            tuple(decision.limitations),
            json.dumps(decision.to_dict(), sort_keys=True),
        )

    assert snapshot() == snapshot()