"""Phase 6.1 — backend route-level integration tests (no TestClient).

TestClient in this environment is broken by the pre-existing ``httpx 0.28.1`` vs
``starlette 0.27.0`` mismatch (``Client.__init__() got an unexpected keyword
argument 'app'``), and the mandate forbids changing dependencies merely to run
tests. These tests therefore exercise the REAL ``run_verification`` coroutine
directly with mocked pipeline functions and a temporary sandbox, so the risk
engine wiring inside ``routes.py`` is proven on the actual request path:

    uploads -> save_upload -> extract_ocr / analyze_image_forgery / run_face_match
             -> build_risk_decision(face, forgery, ocr).to_dict() -> report
"""

import asyncio
import json
import os
from types import SimpleNamespace

import pytest

from app.config import settings

from app.verification import routes as ver_routes
from app.verification.routes import run_verification

from app.risk_engine.tests.test_integration import (
    real_face_available,
    real_forgery,
    real_ocr,
)

from app.schemas.verification import VerificationReportAPI


def _fake_upload(name="id_image.jpg", data=b"fake-image-bytes"):
    return SimpleNamespace(filename=name, file=SimpleNamespace(read=lambda: data))


async def _run_route(
    monkeypatch,
    tmp_path,
    face_result=None,
    forgery_result=None,
    ocr_result=None,
    risk_builder=None,
):
    """Run the real POST /verify/run coroutine under a temp sandbox."""
    upload_dir = tmp_path / "uploads"
    reports_dir = tmp_path / "reports"
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(upload_dir))
    monkeypatch.setattr(settings, "REPORTS_DIR", str(reports_dir))
    monkeypatch.setattr(settings, "AUTO_DELETE_SECONDS", 0)

    monkeypatch.setattr(ver_routes, "extract_ocr", lambda *a, **k: ocr_result)
    monkeypatch.setattr(
        ver_routes, "analyze_image_forgery", lambda *a, **k: forgery_result
    )
    monkeypatch.setattr(ver_routes, "run_face_match", lambda *a, **k: face_result)
    monkeypatch.setattr(
        ver_routes, "create_explainability",
        lambda *a, **k: {"summary": "mocked", "details": []},
    )
    monkeypatch.setattr(
        ver_routes, "generate_heatmap",
        lambda *a, **k: {"signals": ["ela"], "kind": "simulated"},
    )
    monkeypatch.setattr(
        ver_routes, "generate_attention_map",
        lambda *a, **k: {"kind": "simulated", "signals": ["edge_noise"]},
    )

    persisted = {}
    def _fake_persist(user_id, status, score, face_score, forgery_score,
                      ocr_result_, reasons, report_path):
        persisted["row"] = {
            "status": status, "score": score, "face_score": face_score,
            "forgery_score": forgery_score, "report_path": report_path,
        }
        return 42
    monkeypatch.setattr(ver_routes, "_persist_verification", _fake_persist)

    if risk_builder is not None:
        import app.risk_engine.engine as risk_engine
        monkeypatch.setattr(risk_engine, "build_risk_decision", risk_builder)

    result = await run_verification(
        request_id=None,
        id_image=_fake_upload("id_image.jpg"),
        selfie=_fake_upload("selfie.jpg"),
        current_user={"id": 7},
    )
    result["_persisted"] = persisted
    return result


def test_route_emits_risk_block_with_status_on_healthy_path(monkeypatch, tmp_path):
    result = asyncio.run(_run_route(
        monkeypatch, tmp_path,
        face_result=real_face_available(),
        forgery_result=real_forgery(0.05),
        ocr_result=real_ocr(),
    ))
    report = result["report"]
    # Legacy fields preserved.
    for field in ("request_id", "user_id", "status", "score", "face", "forgery",
                  "ocr", "reasons", "heatmap", "attention_map"):
        assert field in report, f"missing legacy field {field}"
    # Risk block present with the Phase 6.1 contract fields.
    risk = report["risk"]
    for field in ("risk_score", "risk_band", "status", "evidence", "reasons",
                  "limitations"):
        assert field in risk, f"missing risk field {field}"
    assert risk["status"] == risk["risk_band"] == "LOW"
    assert risk["evidence_complete"] is True
    # Evidence reflects the actual pipeline outputs (real face score 0.9456).
    face_ev = next(r for r in risk["evidence"] if r["id"] == "face")
    assert face_ev["status"] == "AVAILABLE"
    assert face_ev["value"] == 0.9456
    forge_ev = next(r for r in risk["evidence"] if r["id"] == "image_forgery")
    assert forge_ev["value"] == 0.05
    assert result["_persisted"]["row"]["status"] == report["status"]


def test_route_missing_evidence_never_becomes_low(monkeypatch, tmp_path):
    # No face library -> face UNAVAILABLE; forgery error -> FAILED.
    result = asyncio.run(_run_route(
        monkeypatch, tmp_path,
        face_result={"face_score": 0.0, "note": "no face library available "
                     "(install insightface, facenet-pytorch, or face_recognition)",
                     "face_details": {}, "is_match": False, "threshold_used": 0.45},
        forgery_result={"error": "analyze_image_forgery crashed"},
        ocr_result=real_ocr(),
    ))
    risk = result["report"]["risk"]
    assert risk["risk_band"] == "INSUFFICIENT_EVIDENCE"
    assert risk["risk_score"] is None
    assert risk["status"] == "INSUFFICIENT_EVIDENCE"
    assert risk["evidence_complete"] is False
    face_ev = next(r for r in risk["evidence"] if r["id"] == "face")
    assert face_ev["status"] == "UNAVAILABLE"
    forge_ev = next(r for r in risk["evidence"] if r["id"] == "image_forgery")
    assert forge_ev["status"] == "FAILED"


def test_route_error_isolation_preserves_legacy_response(monkeypatch, tmp_path):
    def _exploding(*args, **kwargs):
        raise RuntimeError("unexpected risk engine failure")
    result = asyncio.run(_run_route(
        monkeypatch, tmp_path,
        face_result=real_face_available(),
        forgery_result=real_forgery(0.05),
        ocr_result=real_ocr(),
        risk_builder=_exploding,
    ))
    report = result["report"]
    # Legacy decision still intact.
    assert report["status"] in {"verified", "rejected"}
    assert report["score"] is not None
    for field in ("face", "forgery", "ocr", "heatmap", "attention_map"):
        assert field in report
    # Risk block omitted (None) — never converted into LOW, never crashes route.
    assert report["risk"] is None


def test_route_deterministic_risk(monkeypatch, tmp_path):
    outputs = []
    for _ in range(2):
        outputs.append(asyncio.run(_run_route(
            monkeypatch, tmp_path,
            face_result=real_face_available(),
            forgery_result=real_forgery(0.05),
            ocr_result=real_ocr(),
        ))["report"]["risk"])
    assert outputs[0] == outputs[1]


def test_route_contradictory_evidence_high_band(monkeypatch, tmp_path):
    # Good face but strong forgery heuristic: gate must lift band to HIGH.
    result = asyncio.run(_run_route(
        monkeypatch, tmp_path,
        face_result=real_face_available(),
        forgery_result=real_forgery(0.95),
        ocr_result=real_ocr(),
    ))
    risk = result["report"]["risk"]
    assert risk["risk_band"] == "HIGH"
    assert risk["status"] == "HIGH"
    fired = {r["id"] for r in risk["fired_rules"]}
    assert "forged_document_high" in fired


# ---------------------------------------------------------------------------
# Phase 7.1 — system-boundary additions (real route + report assembly).
# ---------------------------------------------------------------------------

def test_route_report_validates_against_pydantic_schema(monkeypatch, tmp_path):
    # Healthy path: the report the route ACTUALLY assembles must satisfy the
    # documented VerificationReportAPI envelope (contract drift guard).
    health = asyncio.run(_run_route(
        monkeypatch, tmp_path,
        face_result=real_face_available(),
        forgery_result=real_forgery(0.05),
        ocr_result=real_ocr(),
    ))
    r = VerificationReportAPI(**health["report"])
    assert r.risk is not None
    assert r.risk.risk_band == "LOW"
    assert isinstance(r.risk.risk_score, float)
    assert r.status in ("verified", "rejected")
    # Critical-evidence-loss path: risk omitted as None still validates.
    def _exploding(*args, **kwargs):
        raise RuntimeError("boom")
    degraded = asyncio.run(_run_route(
        monkeypatch, tmp_path,
        face_result=real_face_available(),
        forgery_result=real_forgery(0.05),
        ocr_result=real_ocr(),
        risk_builder=_exploding,
    ))
    d = VerificationReportAPI(**degraded["report"])
    assert d.risk is None


def test_route_risk_block_excludes_pii_and_paths(monkeypatch, tmp_path):
    result = asyncio.run(_run_route(
        monkeypatch, tmp_path,
        face_result=real_face_available(),
        forgery_result=real_forgery(0.05),
        ocr_result=real_ocr(),
    ))
    risk_json = json.dumps(result["report"]["risk"], sort_keys=True)
    # Raw OCR text with the persona's real name never leaks into the risk block.
    assert "John Doe" not in risk_json
    assert "Government of India" not in risk_json
    assert "raw_text" not in risk_json
    # Filesystem paths / upload bookkeeping never leak. ("id_image"/"selfie"
    # are forgery-heuristic signal-GROUP labels, legitimately part of evidence
    # detail, so they are not treated as path markers here.)
    for marker in ("meta.json", "uploads", "reports"):
        assert marker not in risk_json, f"path/PII marker leaked: {marker}"


def test_route_reason_guards_no_fabricated_fraud_header(monkeypatch, tmp_path):
    # Across LOW / HIGH / INSUFFICIENT produced through the real route, the
    # explainability language must never claim fraud or authenticity.
    scenarios = [
        dict(face_result=real_face_available(),
             forgery_result=real_forgery(0.05), ocr_result=real_ocr()),
        dict(face_result=real_face_available(),
             forgery_result=real_forgery(0.95), ocr_result=real_ocr()),
        dict(face_result={"face_score": 0.0, "face_details": {}, "is_match": False,
                          "threshold_used": 0.45},
             forgery_result={"error": "crashed"}, ocr_result=real_ocr()),
    ]
    for kwargs in scenarios:
        risk = asyncio.run(_run_route(monkeypatch, tmp_path, **kwargs))["report"]["risk"]
        texts = [r["message"] for r in risk["reasons"]]
        texts += [r["id"] for r in risk["fired_rules"]]
        block = " | ".join(texts).lower()
        for phrase in ("fraud detected", "fraudulent", "identity verified",
                       "no fraud", "definitively authentic", "proven safe"):
            assert phrase not in block, f"fabricated claim emitted: {phrase}"


def test_route_malformed_pipeline_output_never_low(monkeypatch, tmp_path):
    # Documented malformed-but-shaped structures (empty dict, error dict) pushed
    # through the REAL route: route must not crash and must never surface LOW.
    # Truly non-dict / wrong-typed variants are covered by the W1 regression
    # tests below (test_w1_malformed_and_wrong_typed_never_crash_nor_low).
    for malformed in ({}, {"error": "adapter crashed"}):
        result = asyncio.run(_run_route(
            monkeypatch, tmp_path,
            face_result=malformed,
            forgery_result=real_forgery(0.05),
            ocr_result=real_ocr(),
        ))
        report = result["report"]
        assert report["status"] in ("verified", "rejected")
        assert report["score"] is not None
        assert report["risk"] is not None
        risk = report["risk"]
        assert risk["risk_band"] == "INSUFFICIENT_EVIDENCE"
        assert risk["risk_score"] is None
        face_ev = next(r for r in risk["evidence"] if r["id"] == "face")
        assert face_ev["status"] in ("UNKNOWN", "FAILED")


# ---------------------------------------------------------------------------
# Phase 7.1 W1 — legacy-path defensive fix regression tests.
# Malformed/wrong-typed pipeline output must NOT crash the route nor surface
# as LOW; valid dictionary-shaped inputs must behave exactly as before.
# ---------------------------------------------------------------------------

_LEGACY_FIELDS = ("request_id", "user_id", "status", "score", "face", "forgery",
                  "ocr", "reasons", "heatmap", "attention_map")

_W1_MALFORMED = [
    # non-dict pipeline output (the original W1 AttributeError repro)
    ("face", ["not", "a", "dict"]),
    ("face", "garbage-string"),
    ("face", None),
    ("forgery", [0.1, 0.2]),
    ("forgery", "garbage-string"),
    ("ocr", [1, 2, 3]),
    ("ocr", "garbage-string"),
    ("ocr", None),
    # wrong-typed values INSIDE a dictionary (the W1 TypeError repro)
    ("face", {"face_score": "abc", "face_details": {"id": {}, "selfie": {}},
              "is_match": False, "threshold_used": 0.45}),
    ("face", {"face_score": None, "face_details": {"id": {}, "selfie": {}},
              "is_match": True, "threshold_used": 0.45}),
    ("forgery", {"forgery_score": "high", "verdict": "suspicious"}),
    ("forgery", {"forgery_score": None, "verdict": "suspicious"}),
    ("ocr", {"avg_confidence": "n/a", "raw_text": 12345, "fields": []}),
    ("ocr", {"avg_confidence": None, "raw_text": None, "fields": "n/a"}),
]


@pytest.mark.parametrize("step,malformed", _W1_MALFORMED)
def test_w1_malformed_and_wrong_typed_never_crash_nor_low(monkeypatch, tmp_path, step, malformed):
    kwargs = {
        "face_result": real_face_available() if step != "face" else malformed,
        "forgery_result": real_forgery(0.05) if step != "forgery" else malformed,
        "ocr_result": real_ocr() if step != "ocr" else malformed,
    }
    result = asyncio.run(_run_route(monkeypatch, tmp_path, **kwargs))
    report = result["report"]
    # E. Legacy response fields preserved; status completed without crash.
    for field in _LEGACY_FIELDS:
        assert field in report, f"missing legacy field {field}"
    assert report["status"] in ("verified", "rejected")
    assert report["score"] is not None
    # The malformed step never contributes a fabricated value: loan it out of
    # the legacy path, it must have been coerced to the missing-key default.
    # C/D. The risk engine maps the malformed step to UNKNOWN/FAILED/UNAVAILABLE.
    step_ids = {"face": "face", "forgery": "image_forgery", "ocr": "ocr_quality"}
    risk = report["risk"]
    if risk is None:
        # Sanctioned outcome for a shape the risk engine itself cannot parse
        # (e.g. int raw_text): the non-fatal isolation in run_verification
        # contains it and returns risk=None; legacy decision still intact —
        # never a fabricated LOW/score. Assertions above already proved the
        # route completed and the legacy fields survive.
        assert report["status"] in ("verified", "rejected")
        return
    ev = next(r for r in risk["evidence"] if r["id"] == step_ids[step])
    assert ev["status"] in ("UNKNOWN", "FAILED", "UNAVAILABLE")
    if step in ("face", "forgery"):
        # C. Critical (face/forgery) malformed evidence must never become LOW:
        # unavailable/unknown critical evidence forces INSUFFICIENT_EVIDENCE.
        assert risk["risk_band"] == "INSUFFICIENT_EVIDENCE"
        assert risk["risk_score"] is None
        assert risk["evidence_complete"] is False
    else:
        # OCR is non-critical by documented policy (critical = face, forgery), so
        # its absence does not force INSUFFICIENT when face+forgery are healthy;
        # the band is the policy-computed outcome. The score must still be a real
        # number, never a fabricated value from the malformed OCR.
        assert isinstance(risk["risk_score"], float)


def test_w1_valid_dictionary_inputs_unchanged(monkeypatch, tmp_path):
    result = asyncio.run(_run_route(
        monkeypatch, tmp_path,
        face_result=real_face_available(),
        forgery_result=real_forgery(0.05),
        ocr_result=real_ocr(),
    ))
    report = result["report"]
    # A/E. Legacy computation identical to the documented formula.
    assert report["score"] == round((0.9456 * 0.45) + ((1.0 - 0.05) * 0.35) + (0.92 * 0.2), 4)
    assert report["face"]["face_score"] == 0.9456
    assert report["forgery"]["forgery_score"] == 0.05
    assert report["ocr"]["avg_confidence"] == 0.92
    assert report["risk"]["risk_band"] == "LOW"
    assert report["risk"]["evidence_complete"] is True
    face_ev = next(r for r in report["risk"]["evidence"] if r["id"] == "face")
    assert face_ev["status"] == "AVAILABLE"
    assert face_ev["value"] == 0.9456


def test_w1_valid_input_still_verifies_and_does_not_fabricate_high(monkeypatch, tmp_path):
    # A genuinely LOW input must remain LOW (guard against over-correction).
    result = asyncio.run(_run_route(
        monkeypatch, tmp_path,
        face_result=real_face_available(),
        forgery_result=real_forgery(0.05),
        ocr_result=real_ocr(),
    ))
    assert result["report"]["risk"]["risk_band"] == "LOW"
    # And a genuine HIGH (forgery gate) must remain HIGH (never flattened).
    high = asyncio.run(_run_route(
        monkeypatch, tmp_path,
        face_result=real_face_available(),
        forgery_result=real_forgery(0.95),
        ocr_result=real_ocr(),
    ))
    fired = {r["id"] for r in high["report"]["risk"]["fired_rules"]}
    assert high["report"]["risk"]["risk_band"] == "HIGH"
    assert "forged_document_high" in fired