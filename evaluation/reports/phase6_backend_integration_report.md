# Phase 6.1 - Backend Application Integration Report

Status: READY WITH WARNINGS (see section 13 / section 17)
Date: 2026-09-02

This report documents how the Phase 5 risk engine is integrated into the real
FastAPI verification application, what was changed in Phase 6.1, how each part
of the mandate was addressed, and what could not be validated in this
environment. Sections use the labels `OBSERVED`, `IMPLEMENTED`, `TESTED`,
`NOT VALIDATED`, and `LIMITATION` as required.

---

## 1. Objective

`OBSERVED` - Phase 6.1 integrates the validated Phase 5 risk engine into the
real `POST /verify/run` path of the SmartID backend:

    request -> upload -> OCR / forgery / face pipeline -> risk engine
             -> legacy decision -> report

The integration must (a) be additive, (b) reuse already-computed evidence,
(c) never crash the endpoint, (d) not weaken input validation, (e) keep the
security/privacy bar, (f) be covered by tests that run in this environment,
and (g) not modify the frozen Phase-4 experiments or ML artifacts.

## 2. Current backend flow (mapped from source)

`OBSERVED` - The backend lives in `backend/app/`:

- `main.py` creates the FastAPI app, mounts the `/auth` and `/verify`
  routers, enables CORS, and exposes a root endpoint.
- `auth/utils.py` provides `get_current_user(authorization: str = Header(None))`,
  used as a `Depends` guard on every verification route.
- `verification/routes.py` implements the endpoints:
  - `POST /verify/upload` - saves `id_image` + `selfie`, writes `meta.json`.
  - `POST /verify/run` - the core pipeline (see section 3).
  - `GET /verify/report/{request_id}` - stored JSON + DB row.
  - `GET /verify/heatmap/{request_id}` - stored heatmap.
  - `GET /verify/history` - paginated per-user history.
- Pipeline steps are `ocr_extract.extract_ocr`,
  `forgery_detection.analyze_image_forgery`, `face_match.run_face_match`, and
  `explainability.{create_explainability, generate_heatmap,
  generate_attention_map}`.
- Persistence is via `_persist_verification` into the `verifications` table
  (MySQL with SQLite fallback, `db/connection.py`).

## 3. Integration point and evidence reuse

`OBSERVED` - The integration point is the smallest possible: lines 90-96 of
`backend/app/verification/routes.py`. After the three pipeline calls produce
`face_result`, `forgery_result`, `ocr_result`, the route builds the risk block
from those exact dicts:

```python
try:
    from app.risk_engine.engine import build_risk_decision
    risk = build_risk_decision(face_result, forgery_result, ocr_result).to_dict()
except Exception:
    logger.exception("Risk engine failed (non-fatal); risk block omitted")
    risk = None
```

`IMPLEMENTED` - The risk block is additive: the legacy decision
(`final_score`, `status` verified/rejected, `face`, `forgery`, `ocr`,
`reasons`, `heatmap`, `attention_map`) is untouched. Evidence is reused, never
recomputed; the engine consumes the pipeline's own return values through the
evidence adapters. No image file is re-read and no second model inference runs.

## 4. Real-path risk output

`TESTED` - Route-level tests call the real `run_verification` coroutine
directly (mocked pipeline functions, temporary upload/report sandbox, no
`TestClient`) and assert:

- healthy path: `report["risk"]` present with `risk_score`, `risk_band`,
  `status`, `evidence`, `reasons`, `limitations`; band `LOW`; the `face`
  evidence record carries the pipeline's actual value `0.9456` and
  `image_forgery` the heuristic `0.05` - the block is derived from real
  evidence, not fabricated defaults.
- missing evidence (no face library): band `INSUFFICIENT_EVIDENCE`,
  `risk_score` is `None`, `evidence_complete` is `False`, `face` is
  `UNAVAILABLE` - missing evidence never becomes safe.
- contradictory evidence (good face + strong forgery): band `HIGH`,
  `forged_document_high` fired.

Tests: `backend/app/risk_engine/tests/test_backend_route_integration.py`.

`LIMITATION` - These tests exercise the exact route coroutine but bypass HTTP
parsing (multipart boundaries, auth header) because `TestClient` is
environment-blocked (section 10).

## 5. Error isolation

`OBSERVED` - The risk engine is wrapped in its own `try/except`, non-fatal to
the endpoint: on failure it logs the full exception (`logger.exception`, no
stack trace reaches the client) and sets `risk = None`, so the legacy response
is returned unchanged and the failure is never converted into a LOW band.

`TESTED` - A route test forces `build_risk_decision` to raise and asserts the
response still contains the legacy decision (`status`, `score`, `face`,
`forgery`, `ocr`, `heatmap`, `attention_map`) and `report["risk"] is None`.

`LIMITATION` - `risk = None` is an explicit "not assessed" signal rather than
a richer error object. This was deliberately chosen to stay inside the band
vocabulary and avoid inventing a new "ERROR" band.

## 6. Input validation

`OBSERVED` - Route-level validation is unchanged: `POST /verify/run` raises
`400` when neither a `request_id` nor both files are supplied and `404` when a
`request_id` has no `meta.json`; `get_current_user` guards every endpoint.
Within the risk engine, evidence adapters still degrade a
malformed/non-finite/out-of-range value to `FAILED` (`models/evidence.py`
`sanitize_score`) and a non-dict result to `UNKNOWN`, so the engine never
trusts a bogus score. Input validation was neither bypassed nor weakened.

## 7. API contract

`OBSERVED` - There is no Pydantic response model for the verification
endpoints; routes return plain dictionaries serialized as JSON. The mandate
requires the risk block to carry `risk_score`, `risk_band`, `evidence`,
`reasons`, `limitations`, and `status`. Phase 5.3 warning item 1 was that
`to_dict()` omitted a top-level `status`.

`IMPLEMENTED` - Added a top-level `"status"` to `RiskDecision.to_dict()`
(`backend/app/risk_engine/models/decision.py`), equal to the band value
(`LOW` / `MEDIUM` / `HIGH` / `INSUFFICIENT_EVIDENCE`). This is the smallest
change satisfying the contract, introduces no new vocabulary, and is additive.

`TESTED` - `test_api_compat.py::test_api_compat_field_presence` (via
`EXPECTED_KEYS` in `test_api_compat.py`) now requires `status`;
`test_top_level_status_mirrors_band` asserts `status == risk_band` for both a
LOW and an INSUFFICIENT_EVIDENCE decision. The route-level tests additionally
assert `status` appears in a real `report["risk"]`.

## 8. Performance

`IMPLEMENTED` - The integration reuses each pipeline result exactly once: OCR,
forgery, and face analysis run a single time in the route, and the risk engine
only normalizes those already-computed dictionaries. No duplicate
face/OCR/forgery execution and no second model inference was introduced.

## 9. Security and privacy

`OBSERVED` - Risk evidence records store only field names, field counts,
numeric scores, method names, and short truncated notes - never raw OCR text,
image bytes or paths, or user identifiers (`evidence/ocr.py`,
`evidence/face.py`, `evidence/forgery.py`). No tokens, secrets, or PII reach
the risk block, and the engine never logs raw evidence.

`TESTED` - `test_integration.py::test_ocr_pseudo_confidence_not_calibrated`
asserts raw OCR text and per-field confidence are not leaked into the
serialized record.

`LIMITATION` - The legacy top-level `report["ocr"]`/`face`/`forgery` dicts in
`routes.py` still embed `raw_text` and full pipeline output (pre-existing,
unchanged, out of scope for Phase 6.1).

## 10. API testing (environment limitations)

`LIMITATION` - FastAPI `TestClient` is broken in this environment: the
installed `httpx 0.28.1` removed the `app=` keyword that `starlette 0.27.0`
`TestClient` passes, raising
`TypeError: Client.__init__() got an unexpected keyword argument 'app'`
at import/collection time. Per the mandate, dependencies were NOT changed.
The pre-existing API suites `backend/app/tests/test_verification.py` and
`backend/app/tests/test_auth.py` still fail to collect with this exact
`TypeError` - this matches the baseline (2 pre-existing collection errors; no
new regression).

`IMPLEMENTED` - To still test the real backend path without `TestClient`, the
route-level integration tests call the actual `run_verification` coroutine
directly with mocked pipeline functions and a temporary sandbox
(`test_backend_route_integration.py`) - the mandated lightweight
route/function test approach.

`NOT VALIDATED` - Full HTTP round trips (multipart upload encoding, auth
header parsing) could not be exercised in this environment.

## 11. Backward compatibility

`TESTED` - `test_integration.py::test_legacy_fields_remain_present` asserts
the legacy report keys remain a strict subset once the additive `risk` block
(now including `status`) is added. The route-level healthy test asserts
`request_id`, `user_id`, `status`, `score`, `face`, `forgery`, `ocr`,
`reasons`, `heatmap`, and `attention_map` are all still present in a real
`run_verification` response.

## 12. Risk safety through the backend

`TESTED` (route-level):
- missing / UNKNOWN / FAILED evidence never becomes `LOW`;
- the legacy decision is preserved when the risk engine raises;
- decisions are deterministic (two identical runs produce identical risk
  blocks);
- contradictory evidence (good face + forged document) produces `HIGH`, not
  `LOW`.

`TESTED` (engine-level, carried from Phase 5, still green): liveness stub
always `UNAVAILABLE`; placeholder `forgery_model.pkl` never consumed; invalid
scores never `LOW`; band-boundary semantics; insufficient-evidence
propagation. See section 14.

## 13. Phase 5.3 warnings - disposition

`OBSERVED` - The Phase 5.3 review listed four warnings:

1. Missing top-level `status` in the risk block - now `IMPLEMENTED` and
   `TESTED` (section 7). This was the only warning the Phase 6.1 contract
   requires fixing.
2. Checkpoint metadata literal mismatch - `ForgeryModelEvidence.not_wired()`
   carries a checkpoint hash that does not equal the real EXP003 sha256.
   `LIMITATION` - deliberately NOT modified: it is descriptive metadata only,
   never used in decisions, and the mandate forbids changing it unless the
   integration requires it. It remains a documented inconsistency.
3. Dead `heuristic_verdict` key - already fixed in Phase 5.4.
4. Weak route / old-field testing - partially addressed: old-field presence is
   now additionally asserted at the real-route level (section 11), and
   route-level tests now run at all (sections 4 and 10).

## 14. Test execution summary vs baseline

`TESTED` - All results below were produced in this session.

| Suite | Result |
|---|---|
| `backend/app/risk_engine/tests` (unit + integration + scenario + api-compat + route) | **91 passed** (baseline 85 -> +6: 5 route-level + 1 status-contract) |
| `backend/app/tests/test_services.py` (legacy) | 10 passed, **2 pre-existing failures** (`test_extract_fields`, `test_heatmap_no_image`) - unchanged |
| `backend/app/tests/test_verification.py` + `test_auth.py` (API) | **2 pre-existing collection errors** (`TestClient`/`httpx` mismatch) - unchanged |
| `compileall` over `backend/app` | OK |

`OBSERVED` - No new regressions were introduced. The two failing legacy tests
and the two API collection errors exist identically in the baseline.

## 15. Phase 4 integrity

`TESTED` - Verified in this session:
- No files under `experiments/` or `models/` are newer than 2026-09-02.
- `experiments/results/` still contains exactly EXP001, EXP002, EXP003 (plus
  smoke reports); **no EXP004 directory exists**.
- SHA-256 of `experiments/results/EXP003_GPU_resnet18_224_safeaug/best_checkpoint.pt`
  = `e7b3a5c52bfa3a16794b1e3c7582d166f773cd5f2a8ba6b48161cafc288df3f8`
  (unchanged, matches the design doc).

`LIMITATION` - Full byte-level re-verification of EXP001/EXP002 checkpoints
was not repeated; `git status` shows no tracked experiment files modified.

## 16. Phase 5 integrity

`TESTED` - All five Phase 5 reports (`phase5_risk_engine_design.md`,
`_implementation_report.md`, `_review.md`, `_integration_report.md`,
`_scenario_validation_report.md`) are present under `evaluation/reports/`.
The policy numbers (weights 0.40/0.35/0.25, bands 0.33/0.66, gates 0.6/0.6,
face-confidence min 0.7, method tiers 0.95/0.80/0.60) and the four-state
evidence vocabulary are unchanged and preserved in `policies/bands.py`.

`LIMITATION` - `git status` shows `backend/app/verification/routes.py` as
modified (the Phase 5.2/6.1 risk wiring) and `backend/app/risk_engine/` as
untracked; these are the working integration changes reviewed here. No
commits were made, as mandated.

## 17. Overall limitations / not validated

- `NOT VALIDATED` - Real HTTP round trips (multipart encoding, auth-header
  parsing) via `TestClient` in this environment (section 10).
- `NOT VALIDATED` - Live OCR/heuristic/face execution on real images inside
  the route (pipeline functions were mocked; their true runtime shapes are
  documented from Phase 5.4 `test_integration.py` and pinned in the tests).
- `LIMITATION` - F2 checkpoint-metadata mismatch persists (documented, section
  13); it does not affect decisions.
- `LIMITATION` - `risk = None` on engine failure is an explicit but terse
  "not assessed" signal (section 5).
- `OBSERVED` - No claims of production readiness are made for the risk block;
  it is an additive, tested advisory alongside the legacy decision.

## 18. Conclusion

`OBSERVED` - Phase 6.1 is complete at the implementation, integration-testing,
and reporting level. The risk engine runs on the real verification path from
already-computed pipeline evidence, is additive and non-fatal, exposes the
mandated risk fields (including the newly added `status`), and matches all
baselines with no new regressions. All 18 sections are covered; the two
environment-level gaps (`TestClient` and live image execution) are documented
as `NOT VALIDATED` rather than hidden.