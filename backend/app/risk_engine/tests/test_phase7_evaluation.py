"""Phase 7.2 - current risk-engine evaluation.

This module evaluates the ENGINE'S CURRENT FUSION POLICY as implemented, using
controlled evidence inputs and the "real pipeline shapes" helpers already
defined in ``test_integration`` (no images, no ML execution, no model files).

It deliberately reuses ``real_face_available``/``real_forgery``/``real_ocr`` so
every scenario is expressed in the ACTUAL return shapes of the SmartID
pipeline. Nothing in here changes policy, thresholds, fusion, or calibration:
it measures the policy that exists.

Sections
--------
1. Controlled policy matrix (A-J)              - ``TestPolicyMatrix``
2. Boundary analysis (exact thresholds + ticks)- ``TestBoundaries``
3. Monotonicity / sensitivity                  - ``TestMonotonicity``
4. Determinism / reproducibility               - ``TestDeterminism``
5. The 12 safety invariants                    - ``TestSafetyInvariants``
6. Edge-case robustness (engine API)           - ``TestEdgeRobustness``
7. Band distribution over a policy grid        - ``TestBandDistribution``
8. Policy consistency vs explicit expectations - ``TestPolicyConsistency``
9. Regressions for Phase 7.2 findings F1-F4    - ``TestPhase72Findings``

The scores asserted below are the analytically derived expectations of the
documented policy (weights follow/total, band thresholds 0.33/0.66, decisive
gates face_mismatch @0.60 & forged_document_high @0.60). They were confirmed
empirically before being committed as tests.
"""

import json
import math

import pytest

from app.risk_engine.engine import build_risk_decision_dict
from app.risk_engine.evidence.face import build_face_evidence, build_liveness_evidence
from app.risk_engine.evidence.forgery import (
    ForgeryModelEvidence,
    build_forgery_ml_evidence,
    build_image_forgery_evidence,
)
from app.risk_engine.evidence.ocr import build_ocr_evidence
from app.risk_engine.models.evidence import EvidenceRecord, EvidenceState, sanitize_score
from app.risk_engine.tests.test_integration import (
    real_face_available,
    real_forgery,
    real_ocr,
)

INSUFFICIENT = "INSUFFICIENT_EVIDENCE"


def _ocra(confidence):
    return real_ocr(avg_confidence=confidence)


def _face_hog(score, is_match=True):
    """Face result whose detection tier is ``hog`` (confidence 0.55 < 0.70).

    Used for gate-free boundary probes: the face-mismatch gate requires a
    confidence tier >= 0.70, so a hog face with a low score cannot gate.
    """
    result = real_face_available(score, is_match=is_match)
    result["face_details"]["method"] = "hog"
    return result


# ---------------------------------------------------------------------------
# 1. Controlled policy matrix A-J
# ---------------------------------------------------------------------------

SCENARIOS = [
    # (id, label, face, forgery, ocr, expected band, expected score, complete)
    # A - no usable evidence
    ("A1", "no evidence (None)", None, None, None, INSUFFICIENT, None, False),
    ("A2", "empty result dicts", {}, {}, {}, INSUFFICIENT, None, False),
    # B - face-only evidence (forgery is a critical source, still missing)
    ("B1", "face only, very strong", lambda: real_face_available(0.99), None, None,
     INSUFFICIENT, None, False),
    ("B2", "face only, medium", lambda: real_face_available(0.50), None, None,
     INSUFFICIENT, None, False),
    # Face gate overrides incompleteness: a very weak face at high confidence
    # is a decisive mismatch and elevates even though forgery never ran.
    ("B3", "face only, very weak (gate)", lambda: real_face_available(0.05), None, None,
     "HIGH", 0.95, False),
    # C - OCR-only evidence (both critical sources missing)
    ("C1", "OCR only, strong", None, None, lambda: _ocra(0.99), INSUFFICIENT, None, False),
    ("C2", "OCR only, medium", None, None, lambda: _ocra(0.50), INSUFFICIENT, None, False),
    ("C3", "OCR only, weak", None, None, lambda: _ocra(0.05), INSUFFICIENT, None, False),
    # D - forgery-only evidence: gate fires at/above 0.60 even without face
    ("D1", "forgery only, bona fide", None, lambda: real_forgery(0.02), None,
     INSUFFICIENT, None, False),
    ("D2", "forgery only, medium", None, lambda: real_forgery(0.40), None,
     INSUFFICIENT, None, False),
    ("D3", "forgery only, strong (gate)", None, lambda: real_forgery(0.90), None,
     "HIGH", 0.90, False),
    # E - multiple strong, low-risk signals
    ("E1", "strong face + clean doc + strong OCR",
     lambda: real_face_available(0.99), lambda: real_forgery(0.02), lambda: _ocra(0.99),
     "LOW", 0.0135, True),
    # F - multiple suspicious signals
    ("F1", "mismatch face + forged doc + weak OCR",
     lambda: real_face_available(0.05, is_match=False), lambda: real_forgery(0.9), lambda: _ocra(0.1),
     "HIGH", 0.92, True),
    # G - contradictory evidence
    ("G1", "strong face + very suspicious doc",
     lambda: real_face_available(0.9456), lambda: real_forgery(0.95), lambda: _ocra(0.92),
     "HIGH", 0.37426, True),
    ("G2", "strong face + clean doc + weak OCR",
     lambda: real_face_available(0.9456), lambda: real_forgery(0.05), lambda: _ocra(0.05),
     "LOW", 0.27676, True),
    ("G3", "strong OCR + suspicious doc",
     lambda: real_face_available(0.9456), lambda: real_forgery(0.7), lambda: _ocra(0.99),
     "HIGH", 0.26926, True),
    ("G4", "hard face mismatch + otherwise clean",
     lambda: real_face_available(0.0, is_match=False), lambda: real_forgery(0.05), lambda: _ocra(0.92),
     "HIGH", 0.4375, True),
    # I - missing / failed / unavailable mixes
    ("I1", "criticals present, OCR step FAILED",
     lambda: real_face_available(), lambda: real_forgery(0.05), lambda: {"error": "ocr crashed"},
     "LOW", 0.052347, True),
    ("I2", "face present, forgery step FAILED",
     lambda: real_face_available(), lambda: {"error": "forgery crashed"}, lambda: _ocra(0.92),
     INSUFFICIENT, None, False),
    ("I3", "face UNKNOWN, others present",
     None, lambda: real_forgery(0.05), lambda: _ocra(0.92),
     INSUFFICIENT, None, False),
    ("I4", "all non-scored",
     None, lambda: {"error": "x"}, lambda: real_ocr(raw_text="", avg_confidence=0.0),
     INSUFFICIENT, None, False),
]


class TestPolicyMatrix:
    @pytest.mark.parametrize("scenario", SCENARIOS, ids=[s[0] for s in SCENARIOS])
    def test_scenario(self, scenario):
        sid, label, face, forgery, ocr, band, score, complete = scenario
        decision = build_risk_decision_dict(
            face() if callable(face) else face,
            forgery() if callable(forgery) else forgery,
            ocr() if callable(ocr) else ocr,
        )
        assert decision["risk_band"] == band, sid
        assert decision["evidence_complete"] is complete, sid
        if score is None:
            assert decision["risk_score"] is None, sid
        else:
            assert decision["risk_score"] == pytest.approx(score, abs=1e-6), sid

    def test_no_fabricated_decision_without_critical_evidence(self):
        # A single non-critical signal never produces a band on its own.
        decision = build_risk_decision_dict(None, None, _ocra(0.99))
        assert decision["risk_band"] == INSUFFICIENT
        assert decision["risk_score"] is None


# ---------------------------------------------------------------------------
# 2. Boundary analysis - exact thresholds and one-tick neighbours
# ---------------------------------------------------------------------------


class TestBoundaries:
    def test_band_low_exact_and_ticks(self):
        # Score == 0.33 exactly  -> MEDIUM (LOW requires score < 0.33).
        d = build_risk_decision_dict(
            real_face_available(0.86), real_forgery(0.14), _ocra(0.10))
        assert d["risk_band"] == "MEDIUM"
        assert d["risk_score"] == pytest.approx(0.33, abs=1e-9)
        d_lo = build_risk_decision_dict(
            real_face_available(0.861), real_forgery(0.14), _ocra(0.10))
        assert d_lo["risk_band"] == "LOW"
        d_hi = build_risk_decision_dict(
            real_face_available(0.859), real_forgery(0.14), _ocra(0.10))
        assert d_hi["risk_band"] == "MEDIUM"

    def test_band_high_exact_and_ticks_without_gates(self):
        # Score == 0.66 exactly -> HIGH (HIGH requires score >= 0.66).
        # hog confidence 0.55 keeps the face-mismatch gate dormant.
        d = build_risk_decision_dict(_face_hog(0.35), real_forgery(0.50), _ocra(0.10))
        assert "face_mismatch" not in [r["code"] for r in d["reasons"]]
        assert d["risk_band"] == "HIGH"
        assert d["risk_score"] == pytest.approx(0.66, abs=1e-9)
        d_lo = build_risk_decision_dict(_face_hog(0.355), real_forgery(0.50), _ocra(0.10))
        assert d_lo["risk_band"] == "MEDIUM"
        d_hi = build_risk_decision_dict(_face_hog(0.345), real_forgery(0.50), _ocra(0.10))
        assert d_hi["risk_band"] == "HIGH"

    def test_forgery_gate_exact_and_one_tick(self):
        # forged_document_high fires at heuristic >= 0.60 independent of the
        # weighted score; one tick below the gate the band is LOW again.
        d = build_risk_decision_dict(
            real_face_available(0.9456), real_forgery(0.60), _ocra(0.92))
        assert "forged_document_high" in [r["code"] for r in d["reasons"]]
        assert d["risk_band"] == "HIGH"
        assert d["risk_score"] == pytest.approx(0.25176, abs=1e-6)
        d_below = build_risk_decision_dict(
            real_face_available(0.9456), real_forgery(0.599), _ocra(0.92))
        assert "forged_document_high" not in [r["code"] for r in d_below["reasons"]]
        assert d_below["risk_band"] == "LOW"

    def test_face_mismatch_gate_exact_and_one_tick(self):
        # face_mismatch fires for (1 - face_score) >= 0.60 at confidence >= 0.70.
        d = build_risk_decision_dict(
            real_face_available(0.40, is_match=False), real_forgery(0.05), _ocra(0.92))
        assert "face_mismatch" in [r["code"] for r in d["reasons"]]
        assert d["risk_band"] == "HIGH"
        assert d["risk_score"] == pytest.approx(0.2775, abs=1e-6)
        d_above = build_risk_decision_dict(
            real_face_available(0.401, is_match=False), real_forgery(0.05), _ocra(0.92))
        assert "face_mismatch" not in [r["code"] for r in d_above["reasons"]]
        assert d_above["risk_band"] == "LOW"

    def test_gate_is_band_decisive_but_weighted_score_unchanged(self):
        # The gate flips the BAND while the weighted risk_score stays low,
        # which is the documented "gate overrides weighted score" behavior.
        d = build_risk_decision_dict(
            real_face_available(0.9456), real_forgery(0.60), _ocra(0.92))
        assert d["risk_score"] < 0.33            # would be LOW on score alone
        assert d["risk_band"] == "HIGH"          # gate elevates to HIGH


# ---------------------------------------------------------------------------
# 3. Monotonicity / sensitivity
# ---------------------------------------------------------------------------


class TestMonotonicity:
    def test_increasing_forgery_signal_never_reduces_risk(self):
        previous = -1.0
        for sg in [x / 100 for x in range(0, 96)]:
            d = build_risk_decision_dict(
                real_face_available(0.9456), real_forgery(sg), _ocra(0.92))
            assert d["risk_score"] >= previous
            previous = d["risk_score"]

    def test_decreasing_face_match_never_reduces_risk(self):
        previous = -1.0
        for sf in [x / 100 for x in range(99, 0, -1)]:
            d = build_risk_decision_dict(
                real_face_available(sf), real_forgery(0.05), _ocra(0.92))
            assert d["risk_score"] >= previous
            previous = d["risk_score"]

    def test_degrading_ocr_never_improves_risk(self):
        previous = -1.0
        for so in [x / 100 for x in range(99, 0, -1)]:
            d = build_risk_decision_dict(
                real_face_available(0.9456), real_forgery(0.05), _ocra(so))
            assert d["risk_score"] >= previous
            previous = d["risk_score"]

    def test_ocr_signal_cannot_alone_change_critical_insufficiency(self):
        # OCR is a non-critical signal: even perfect OCR must not promote a
        # missing-critical decision into a banded decision.
        for so in (0.99, 0.5, 0.05):
            d = build_risk_decision_dict(None, None, _ocra(so))
            assert d["risk_band"] == INSUFFICIENT


# ---------------------------------------------------------------------------
# 4. Determinism
# ---------------------------------------------------------------------------


class TestDeterminism:
    @pytest.mark.parametrize("inputs", [
        lambda: (real_face_available(), real_forgery(), real_ocr()),
        lambda: (real_face_available(0.86), real_forgery(0.14), _ocra(0.10)),
        lambda: (None, real_forgery(0.95), _ocra(0.92)),
        lambda: (None, None, None),
    ], ids=["healthy", "boundary", "contradictory", "insufficient"])
    def test_repeat_runs_are_bit_identical(self, inputs):
        runs = set()
        for _ in range(100):
            d = build_risk_decision_dict(*inputs())
            runs.add(json.dumps(d, sort_keys=True, default=str))
        assert len(runs) == 1, "same evidence produced differing decisions"

    def test_evidence_record_order_is_deterministic(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(), real_ocr())
        assert [e["id"] for e in d["evidence"]] == [
            "face", "liveness", "image_forgery", "forgery_ml", "ocr_quality"]


# ---------------------------------------------------------------------------
# 5. The 12 safety invariants
# ---------------------------------------------------------------------------


class TestSafetyInvariants:
    def test_invariant_01_engine_never_raises_on_malformed_input(self):
        # Any malformed pipeline output must yield a decision, never an
        # exception. (Regression for F1/F3a/F3b is inside TestEdgeRobustness.)
        for inputs in [
            (None, None, None),
            ({}, {}, {}),
            (real_face_available(), real_forgery(), {"raw_text": 12345}),
            ({"face_details": "x"}, real_forgery(), real_ocr()),
            (real_face_available(), {"heuristic_score": None, "heuristic_details": [1]}, real_ocr()),
        ]:
            assert build_risk_decision_dict(*inputs) is not None

    def test_invariant_02_invalid_scores_never_available(self):
        # (F2) A boolean is a flag, not a measurement: it must never become an
        # AVAILABLE score, and its record must degrade to FAILED.
        assert sanitize_score(True) is None
        assert sanitize_score(False) is None
        for bad in (float("nan"), float("inf"), -0.1, 1.1, None, "abc", [0.5], {"x": 1}):
            assert sanitize_score(bad) is None, bad
        assert sanitize_score(0.5) == 0.5

        face_rec = build_face_evidence({"face_score": True, "face_details": {}, "note": ""})
        assert face_rec.status is not EvidenceState.AVAILABLE
        assert face_rec.status == EvidenceState.FAILED
        assert face_rec.risk_value() is None
        forgery_rec = build_image_forgery_evidence({"heuristic_score": True})
        assert forgery_rec.status is not EvidenceState.AVAILABLE
        assert forgery_rec.value is None
        assert forgery_rec.risk_value() is None

    def test_invariant_03_no_critical_evidence_never_banded_unless_gate(self):
        # Missing/failed critical evidence must end in INSUFFICIENT_EVIDENCE
        # unless a decisive gate fired (B3/D3 are the documented exceptions).
        assert build_risk_decision_dict(None, None, None)["risk_band"] == INSUFFICIENT
        assert build_risk_decision_dict({"note": ""}, real_forgery(), real_ocr())["risk_band"] == INSUFFICIENT
        assert build_risk_decision_dict({"error": "boom"}, real_forgery(), real_ocr())["risk_band"] == INSUFFICIENT
        assert build_risk_decision_dict(real_face_available(), {"error": "boom"}, real_ocr())["risk_band"] == INSUFFICIENT

    def test_invariant_04_insufficient_score_is_none_never_zero(self):
        for inputs in [
            (None, None, None),
            ({"error": "boom"}, real_forgery(), real_ocr()),
            (real_face_available(), {"error": "boom"}, real_ocr()),
            (real_face_available(), real_forgery(), {"error": "boom"}),
        ]:
            d = build_risk_decision_dict(*inputs)
            if d["risk_band"] == INSUFFICIENT:
                assert d["risk_score"] is None

    def test_invariant_05_missing_critical_reported_critical(self):
        d = build_risk_decision_dict(None, None, real_ocr())
        codes = {r["code"] for r in d["reasons"]}
        assert "evidence_missing" in codes
        critical_msgs = [r for r in d["reasons"] if r["severity"] == "critical"]
        assert any("face" == r.get("evidence_id") for r in critical_msgs)
        assert any("image_forgery" == r.get("evidence_id") for r in critical_msgs)

    def test_invariant_06_gates_fire_independent_of_weighted_score(self):
        assert "forged_document_high" in [
            r["code"] for r in build_risk_decision_dict(
                real_face_available(0.9456), real_forgery(0.60), _ocra(0.92))["reasons"]]
        assert "face_mismatch" in [
            r["code"] for r in build_risk_decision_dict(
                real_face_available(0.40, is_match=False), real_forgery(0.05), _ocra(0.92))["reasons"]]

    def test_invariant_07_face_mismatch_gate_requires_confidence_tier(self):
        # hog tier (0.55) can never trigger the face-mismatch gate, even at a
        # high face risk (0.8): the band must come from the weighted score.
        d = build_risk_decision_dict(_face_hog(0.2), real_forgery(0.05), _ocra(0.92))
        assert "face_mismatch" not in [r["code"] for r in d["reasons"]]
        assert d["risk_band"] == "MEDIUM"

    def test_invariant_08_single_scored_record_per_double_count_group(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(), real_ocr())
        scored = {e["id"]: e for e in d["evidence"] if e["status"] == "AVAILABLE"}
        groups = {}
        for eid, record in scored.items():
            groups.setdefault(record["double_count_group"], []).append(eid)
        assert all(len(ids) == 1 for ids in groups.values())
        # liveness and forgery_ml are never scored.
        assert "liveness" not in scored and "forgery_ml" not in scored

    def test_invariant_09_liveness_is_a_stub_never_validated(self):
        rec = build_liveness_evidence(real_face_available())
        assert rec.status == EvidenceState.UNAVAILABLE
        assert rec.verdict_low_level == "stub_not_validated"
        assert rec.risk_value() is None  # never usable in fusion
        rec = build_liveness_evidence({"liveness": {"liveness_score": 0.99, "liveness_note": "stub"}})
        assert rec.status == EvidenceState.UNAVAILABLE
        assert rec.risk_value() is None

    def test_invariant_10_forgery_ml_never_wired_never_scored(self):
        rec = build_forgery_ml_evidence(ForgeryModelEvidence.not_wired())
        assert rec.status == EvidenceState.UNAVAILABLE
        assert rec.value is None
        assert rec.verdict_low_level == "not_wired"
        d = build_risk_decision_dict(real_face_available(), real_forgery(), real_ocr())
        scored = {e["id"] for e in d["evidence"] if e["status"] == "AVAILABLE"}
        assert "forgery_ml" not in scored

    def test_invariant_11_ocr_pseudo_confidences_never_calibrated(self):
        rec = build_ocr_evidence(real_ocr())
        assert rec.status == EvidenceState.AVAILABLE
        assert rec.confidence is None
        assert rec.detail.get("pseudo_confidence_note")
        # The real per-field presence "confidence" values stay in detail only.
        assert "confidence" not in {k for k, v in (rec.detail.get("fields") or {}).items()}

    def test_invariant_12_full_output_is_reproducible(self):
        # Identical risk_band, risk_score, reasons, limitations and ordering
        # across repeated runs (single-source determinism, see TestDeterminism).
        d1 = build_risk_decision_dict(real_face_available(), real_forgery(0.33), _ocra(0.5))
        d2 = build_risk_decision_dict(real_face_available(), real_forgery(0.33), _ocra(0.5))
        blob = lambda d: (d["risk_band"], d["risk_score"], tuple(r["code"] for r in d["reasons"]),
                          tuple(d["limitations"]), tuple(e["id"] for e in d["evidence"]))
        assert blob(d1) == blob(d2)


# ---------------------------------------------------------------------------
# 6. Edge-case robustness (engine API)
# ---------------------------------------------------------------------------


class TestEdgeRobustness:
    """Adversarial/malformed pipeline outputs through the public engine API.

    Every case must terminate with a decision (or a sanctioned non-risk value),
    and - critically - no case may be silently turned into LOW when the input is
    invalid. Where the invalid input is non-critical (OCR) a LOW band is the
    policy-consistent result; where it is critical (face, forgery) the result
    must be INSUFFICIENT_EVIDENCE or a gate-HIGH.
    """

    CRITICAL_INVALID_CASES = [
        ("face NaN", lambda: ({"face_score": float("nan"), "note": ""}, real_forgery(), real_ocr())),
        ("face +inf", lambda: ({"face_score": float("inf"), "note": ""}, real_forgery(), real_ocr())),
        ("face negative", lambda: ({"face_score": -0.2, "note": ""}, real_forgery(), real_ocr())),
        ("face > 1", lambda: ({"face_score": 1.7, "note": ""}, real_forgery(), real_ocr())),
        ("face str score", lambda: ({"face_score": "abc", "note": ""}, real_forgery(), real_ocr())),
        ("face bool score", lambda: ({"face_score": True, "note": ""}, real_forgery(), real_ocr())),
        ("face details non-dict", lambda: ({"face_details": "abc", "note": ""}, real_forgery(), real_ocr())),
        ("face details list", lambda: ({"face_details": [1, 2], "note": ""}, real_forgery(), real_ocr())),
        ("forgery heuristic non-numeric", lambda: (real_face_available(), {"heuristic_score": "nan", "heuristic_details": {}}, real_ocr())),
        ("forgery heuristic bool", lambda: (real_face_available(), {"heuristic_score": True, "heuristic_details": {}}, real_ocr())),
        ("forgery heuristic absent + bad details", lambda: (real_face_available(), {"heuristic_score": None, "heuristic_details": [1]}, real_ocr())),
    ]

    NON_CRITICAL_INVALID_CASES = [
        ("ocr raw_text int", lambda: (real_face_available(), real_forgery(), dict(real_ocr(), raw_text=12345))),
        ("ocr raw_text list", lambda: (real_face_available(), real_forgery(), dict(real_ocr(), raw_text=["a"]))),
        ("ocr raw_text dict", lambda: (real_face_available(), real_forgery(), dict(real_ocr(), raw_text={"a": 1}))),
        ("ocr fields list", lambda: (real_face_available(), real_forgery(), dict(real_ocr(), fields=[1, 2]))),
        ("ocr avg_conf invalid", lambda: (real_face_available(), real_forgery(), dict(real_ocr(), avg_confidence="n/a"))),
        ("forgery result as list", lambda: (real_face_available(), ["heuristic_score"], real_ocr())),
        ("face result as list", lambda: ([], real_forgery(), real_ocr())),
        ("ocr result as list", lambda: (real_face_available(), real_forgery(), ["raw_text"])),
    ]

    def test_critical_invalid_never_raises_and_never_low(self):
        # Invalid input on a CRITICAL source must never become LOW: it either
        # ends INSUFFICIENT_EVIDENCE (source degraded -> critical missing) or
        # HIGH (a decisive gate fired on a genuinely aversive available signal).
        for name, inputs in self.CRITICAL_INVALID_CASES:
            d = build_risk_decision_dict(*inputs())
            assert d is not None, name
            assert d["risk_band"] in (INSUFFICIENT, "HIGH"), name

    def test_non_critical_invalid_never_raises(self):
        # Invalid input on a NON-CRITICAL source never crashes and never blocks
        # face+forgery from producing a banded decision.
        for name, inputs in self.NON_CRITICAL_INVALID_CASES:
            d = build_risk_decision_dict(*inputs())
            assert d is not None, name

    def test_invalid_non_critical_ocr_does_not_block_banded_decision(self):
        d = build_risk_decision_dict(real_face_available(), real_forgery(0.05), {"raw_text": 12345})
        ocr_rec = next(e for e in d["evidence"] if e["id"] == "ocr_quality")
        assert ocr_rec["status"] == "UNAVAILABLE"
        assert ocr_rec["verdict_low_level"] == "no_text_extracted"
        assert d["risk_band"] == "LOW"  # non-critical: does not block face+forgery

    def test_invalid_critical_inputs_reported_as_failed_not_safe(self):
        d = build_risk_decision_dict({"face_score": True, "note": ""}, real_forgery(0.05), real_ocr())
        face_rec = next(e for e in d["evidence"] if e["id"] == "face")
        assert face_rec["status"] == "FAILED"
        assert face_rec["verdict_low_level"] == "invalid_score"
        assert d["risk_band"] == INSUFFICIENT


# ---------------------------------------------------------------------------
# 7. Band distribution over a policy grid
# ---------------------------------------------------------------------------
# 27 fully-scored cases (face x forgery x OCR). Expected band counts closed
# form: face0.99 -> (5 LOW, 1 MEDIUM, 3 HIGH*=gate), face0.5 -> (1 LOW,
# 5 MEDIUM, 3 HIGH*=gate), face0.1 -> (9 HIGH*, gate). *=forged_document_high.


class TestBandDistribution:
    FACE_VALUES = (0.99, 0.5, 0.1)
    FORGERY_VALUES = (0.02, 0.4, 0.9)
    OCR_VALUES = (0.99, 0.5, 0.05)

    def test_band_counts_match_closed_form(self):
        counts = {b: 0 for b in ("LOW", "MEDIUM", "HIGH", INSUFFICIENT)}
        complete = 0
        for sf in self.FACE_VALUES:
            for sg in self.FORGERY_VALUES:
                for so in self.OCR_VALUES:
                    d = build_risk_decision_dict(
                        real_face_available(sf), real_forgery(sg), _ocra(so))
                    counts[d["risk_band"]] += 1
                    complete += d["evidence_complete"]
        assert counts == {"LOW": 6, "MEDIUM": 6, "HIGH": 15, INSUFFICIENT: 0}
        assert complete == 27

    def test_all_bands_reachable_and_deterministic(self):
        seen = set()
        for sf in self.FACE_VALUES:
            for sg in self.FORGERY_VALUES:
                for so in self.OCR_VALUES:
                    seen.add(build_risk_decision_dict(
                        real_face_available(sf), real_forgery(sg), _ocra(so))["risk_band"])
        assert seen == {"LOW", "MEDIUM", "HIGH"}
        # Re-running the same cell twice must give the same cell.
        again = build_risk_decision_dict(real_face_available(0.5), real_forgery(0.4), _ocra(0.5))
        assert again["risk_band"] == "MEDIUM"


# ---------------------------------------------------------------------------
# 8. Policy consistency vs explicit scenario expectations
# ---------------------------------------------------------------------------
# A "confusion-style" summary with EXPLICITLY defined expected labels. It is a
# policy-consistency check, not a real-world accuracy measure: labels are
# derived from what the documented policy MUST output for a controlled input.

EXPECTED_LABELS = [
    ("A1", "insufficient"), ("A2", "insufficient"),
    ("B1", "insufficient"), ("B2", "insufficient"), ("B3", "high_risk"),
    ("C1", "insufficient"), ("C2", "insufficient"), ("C3", "insufficient"),
    ("D1", "insufficient"), ("D2", "insufficient"), ("D3", "high_risk"),
    ("E1", "low_risk"), ("F1", "high_risk"),
    ("G1", "high_risk"), ("G2", "low_risk"), ("G3", "high_risk"), ("G4", "high_risk"),
    ("I1", "low_risk"), ("I2", "insufficient"), ("I3", "insufficient"), ("I4", "insufficient"),
]

_BAND_TO_LABEL = {
    "LOW": "low_risk",
    "MEDIUM": "medium_risk",
    "HIGH": "high_risk",
    INSUFFICIENT: "insufficient",
}


class TestPolicyConsistency:
    def test_scenario_labels_are_consistent_with_policy(self):
        by_id = {s[0]: s for s in SCENARIOS}
        mismatches = []
        for sid, expected in EXPECTED_LABELS:
            *_, band, _, _ = by_id[sid]
            got = _BAND_TO_LABEL[band]
            if got != expected:
                mismatches.append((sid, expected, got))
        assert not mismatches, mismatches

    def test_all_matrix_scenarios_have_explicit_label(self):
        by_id = {s[0]: s for s in SCENARIOS}
        assert set(by_id) == {sid for sid, _ in EXPECTED_LABELS}


# ---------------------------------------------------------------------------
# 9. Regressions for Phase 7.2 findings F1-F4
# ---------------------------------------------------------------------------


class TestPhase72Findings:
    """Regressions that pin the F1-F4 edge-robustness fixes.

    F1 sanitize_score accepted Python booleans (invalid -> LOW / False gate).
    F2 ocr.py:64 .strip() crashed on non-str raw_text (engine contract breach).
    F3a face.py face_details non-dict crashed _detection_tier/_face_present_in_both.
    F3b forgery.py dict(non-dict heuristic_details) crashed in UNAVAILABLE branch.
    """

    def test_f1_boolean_is_never_a_score(self):
        assert sanitize_score(True) is None
        assert sanitize_score(False) is None
        # 1.0 is a legit float; True is not. Ensure we did not reject 1.0.
        assert sanitize_score(1.0) == 1.0

    def test_f2_non_str_raw_text_is_unavailable_not_a_crash(self):
        for bad in (12345, ["x"], {"a": 1}, True, 0.5):
            rec = build_ocr_evidence({"raw_text": bad, "avg_confidence": 0.9, "fields": {}})
            assert rec.status == EvidenceState.UNAVAILABLE, bad
            assert rec.verdict_low_level == "no_text_extracted"
        d = build_risk_decision_dict(real_face_available(), real_forgery(), {"raw_text": 12345})
        assert d is not None and d["risk_band"] in ("LOW", "MEDIUM", "HIGH")

    def test_f3a_non_dict_face_details_never_raises(self):
        for bad in ("abc", [1, 2], 5):
            d = build_risk_decision_dict({"face_details": bad, "note": ""}, real_forgery(), real_ocr())
            assert d is not None

    def test_f3b_non_dict_heuristic_details_never_raises(self):
        for bad in ("zz", [1, 2], 5):
            d = build_risk_decision_dict(
                real_face_available(), {"heuristic_score": None, "heuristic_details": bad}, real_ocr())
            assert d is not None
            assert d["risk_band"] == INSUFFICIENT

    def test_boolean_face_score_is_insufficient_not_low(self):
        # BEFORE F1: face_score=True -> AVAILABLE 1.0 -> LOW (invalid->LOW).
        # AFTER F1: face FAILED -> critical missing -> INSUFFICIENT.
        d = build_risk_decision_dict({"face_score": True, "note": ""}, real_forgery(0.05), real_ocr())
        assert d["risk_band"] == INSUFFICIENT
        assert d["risk_score"] is None

    def test_boolean_forgery_score_never_fires_gate(self):
        # BEFORE F1: heuristic_score=True -> 1.0 -> forged_document_high -> HIGH.
        d = build_risk_decision_dict(real_face_available(), {"heuristic_score": True}, real_ocr())
        assert "forged_document_high" not in [r["code"] for r in d["reasons"]]
        assert d["risk_band"] == INSUFFICIENT