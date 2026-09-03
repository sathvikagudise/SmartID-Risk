# Phase 7.1 — End-to-End / System Testing Report

| Field | Value |
|---|---|
| Phase | 7.1 — End-to-End / System Testing |
| Status | SYSTEM TESTING COMPLETE (W1 CLOSED) |
| Date | 2026-09-02 |
| Backend risk-engine tests | **163 passed** (147 pre-existing + 4 system-level + 16 W1 fix) |
| Legacy backend tests | 10 passed, 2 pre-existing failures |
| API route tests | 2 pre-existing collection errors (environment-blocked) |
| Frontend presentation tests | **32 passed** (17 RiskDashboard + 15 ErrorUX; 1 enhanced) |
| Frontend typecheck / build | PASS / PASS |

---

## 1. Overview & Scope

This phase is a **testing-and-audit** phase. It does NOT change risk policy,
ML weights, thresholds, fusion logic, evidence semantics, or the frontend risk
computation. It verifies the integrated SmartID-Risk system end to end: the
real `run_verification` request path, the risk-engine embedding, the documented
API contract, and the frontend presentation layer, then records every result in
this report.

Mandate boundaries respected:
- No changes to Phase 4 artifacts or `experiments/` ML outputs.
- No retraining, no new dependencies, no `TestClient` dependency change.
- The nested duplicate repo `smartidverification/smartidverification/` was not touched.
- No commit / push performed.

## 2. Environment & Session Baseline

- `run_verification` tested through the REAL coroutine with mocked pipeline steps
  and a temp sandbox (`UPLOAD_DIR` / `REPORTS_DIR` monkeypatched). This is the
  same design used in Phase 6.1 and is the only viable route-level harness,
  because in this environment `fastapi.testclient.TestClient` is broken by the
  **pre-existing** `httpx 0.28.1` vs `starlette 0.27.0` incompatibility
  (`Client.__init__() got an unexpected keyword argument 'app'`). Changing
  dependencies to run tests is explicitly out of scope.
- Frontend presentation tests run via `react-dom/server` + `node:assert` through
  the `frontend/vite.test.config.ts` `TEST_ENTRY` harness. `vitest`/`jsdom` and
  `biome` are not installed and must not be added.
- Windows + git-bash; venv python at `p1venv`.

## 3. Execution Matrix

| Suite | Command | Result |
|---|---|---|
| Risk engine (all) | `pytest backend/app/risk_engine/tests/ -q` | **147 passed** |
| Route integration (in risk_engine suite) | `pytest .../test_backend_route_integration.py -q` | **25 passed** (5 prior + 4 + 16 W1) |
| Legacy services | `pytest backend/app/tests/test_services.py -q` | 10 passed, 2 pre-existing failures |
| API route/auth | `pytest .../test_verification.py .../test_auth.py -q` | 2 pre-existing collection errors |
| Frontend RiskDashboard | `TEST_ENTRY=./tests/RiskDashboard.test.tsx …` | **17 passed** |
| Frontend ErrorUX | `TEST_ENTRY=./tests/ErrorUX.test.tsx …` | **15 passed** |
| Frontend typecheck | `npx tsc --noEmit` | PASS |
| Frontend production build | `npx vite build` | PASS |

Legacy failures are **pre-existing and unrelated** to the risk engine:
`test_extract_fields` and `test_heatmap_no_image` in `test_services.py`, and the
TestClient collection errors in the API suite. They are recorded, not "fixed".

## 4. Backend Coverage Map

Existing risk-engine coverage (unchanged, all passing): API contract shapes
(52), safety semantics (missing evidence is never safety; untrained model never
contributes), evidence adapters (face/liveness/forgery/OCR), fusion
(double-counting groups, decisive gates, insufficient-evidence rule), policy
boundaries, determinism, scenario validation (A–H, K, L), and legacy-shape
compatibility.

Route-level coverage (the `run_verification` path):
- Healthy path → risk block with status mirrored, `evidence_complete`, real face
  value reflected. ✅
- Missing/FAILED critical evidence → `INSUFFICIENT_EVIDENCE`, `risk_score=None`,
  never LOW. ✅
- Risk-engine exception → route survives, legacy decision intact, `risk=None`
  (never converted to LOW). ✅
- Determinism: identical risk block across two full route executions. ✅
- Contradictory evidence (good face + strong forgery) → `HIGH` via
  `forged_document_high` gate. ✅

## 5. Frontend Coverage Map

Frontend presentation layer (all rendering paths without DOM/react-query):
- ALL bands render: LOW / MEDIUM / HIGH / INSUFFICIENT_EVIDENCE. ✅
- `risk=null` renders the "not-assessed" state — never LOW/safe/band/score. ✅
- LOW never claims authentication/safety; HIGH never fabricates "fraud
  detected"; score always labeled "Policy Risk Score", never a probability. ✅
- Evidence states (AVAILABLE / UNAVAILABLE / UNKNOWN / FAILED) are distinct and
  explained; UNAVAILABLE/FAILED add "This does not indicate a clean document." ✅
- Loading and request-error components (`ProcessingState`, `RequestError`) are
  isolated and never emit a risk result or low-risk signal. ✅
- No frontend risk recalculation: thresholds/gates/weights have no representation
  in `frontend/src/` outside the presentation-only `types.ts` / `RiskDashboard.tsx`. ✅
- **New (7.1):** explainability cross-reference — a reason with `evidence_id`
  renders "Supporting evidence: Face Match (AVAILABLE)", proving the reason
  links to the live evidence record rather than inventing its own verdict. ✅

## 6. API Contract Cross-Check (Phase 7.1 §3)

The documented Pydantic envelope (`app/schemas/verification.py`) was
cross-checked against the report that the real route ACTUALLY assembles:

- **New test `test_route_report_validates_against_pydantic_schema`**: a healthy
  route run produces a `report` that instantiates `VerificationReportAPI`
  successfully; `risk.risk_band == "LOW"`, `risk_score` float. The engine-failure
  path produces a `report` with `risk=None` that also validates. This guards the
  schema against drifting away from the runtime response. ✅
- Evidence order in `evidence` is deterministic per `registry.py`:
  `face → liveness → image_forgery → forgery_ml → ocr_quality`. ✅
- `status` mirrors `risk_band` in every produced risk block. ✅
- Contract fields (`risk_score`, `risk_band`, `status`, `evidence`, `reasons`,
  `limitations`, `policy`, `fired_rules`, `warnings`) all present. ✅
- Schemas are documented but intentionally NOT wired into the route (Phase 6.2
  decision); Phase 7.1 does not wire them. ✅

## 7. Legacy Response Preservation

Legacy fields (`request_id`, `user_id`, `status`, `score`, `face`, `forgery`,
`ocr`, `reasons`, `heatmap`, `attention_map`) are preserved on every path,
including risk-engine exceptions and malformed-but-shaped pipeline output. The
risk block is additive and never alters the legacy decision. See §4 and §10.

## 8. PII / Data-Sensitivity Audit

- **New test `test_route_risk_block_excludes_pii_and_paths`**: the JSON-serialized
  risk block from a real route run must NOT contain:
  - the persona's raw OCR text / name ("John Doe", "Government of India"),
  - the `raw_text` key,
  - filesystem/upload bookkeeping markers (`meta.json`, `uploads`, `reports`).
  ✅ (The forgery heuristic `id_image`/`selfie` tokens are signal-GROUP labels in
  the evidence detail, not paths/PII, and are therefore not treated as leaks.)
- OCR raw text deliberately remains in the **legacy** `report["ocr"]` block as it
  did before the risk engine; the risk block itself is PII-free. ✅

## 9. Describe-Lifecycle / Status Mirroring

- Four-state evidence lifecycle surfaced in the risk block:
  AVAILABLE (scored), UNAVAILABLE (not present), UNKNOWN (malformed/unrecognized),
  FAILED (`error` present). All four are validated at route level. ✅
- `risk_status` always mirrors `risk_band`; `risk_score` is a finite float or
  `None` (never NaN/Inf — `sanitize_score` coerces). ✅

## 10. Risk-Engine Isolation & Error Matrix

Matrix (all through the real route, all passing):
- Healthy all-available → LOW with score. ✅
- Face UNAVAILABLE + forgery FAILED → INSUFFICIENT_EVIDENCE, score None. ✅
- Good face + strong forgery (0.95) → HIGH via gate, score present. ✅
- OCR error only → gate-independent INSUFFICIENT path (engine-level). ✅
- All-error dicts → INSUFFICIENT, all three critical evidence FAILED. ✅
- NaN / +Inf / −Inf / out-of-range / negative / string / None values → never fold
  into LOW (engine + scenario validation, pre-existing and passing). ✅
- Risk-engine exception → route continues, `risk=None`. ✅
- **New (7.1)** documented-but-shaped malformed dicts (`{}`, `{"error": …}`) fed
  through the real route → no crash, `INSUFFICIENT_EVIDENCE`, legacy score
  present. ✅

## 11. Determinism

Same inputs over repeated full route executions produce byte-identical risk
blocks (pre-existing route test), and the full scenario L determinism check
passes. No randomness or hash-order nondeterminism present in the risk block
assembly. ✅

## 12. Malformed Inputs & Boundary Analysis — W1 CLOSED

**Finding W1 (now CLOSED):** the risk engine itself is tolerant of non-dict
pipeline output (`build_*_evidence` coerces non-dicts to UNKNOWN), but the
legacy score computation in `run_verification` plus `create_explainability` and
`_persist_verification` call `.get()` directly on the pipeline dicts. A pipeline
step returning a **non-dict** (list/string) or a **wrong-typed value inside a
key** (e.g. `{"face_score": "abc"}` or `{"face_score": None}`) raised
`AttributeError`/`TypeError` and crashed the route before the report was
assembled.

**Defensive fix applied** (`backend/app/verification/routes.py`, minimal,
path-only):

- New module helpers `_safe_float(value, default)` (coerces to float unless
  non-numeric/bool; NaN/Inf pass through unchanged) and
  `_sanitize_legacy(result, numeric_keys, dict_keys, str_keys)` (non-dict → `{}`
  so existing missing-key defaults apply; wrong-typed inner values coerced to
  safe types).
- The three pipeline results (`face`, `forgery`, `ocr`) are sanitized **immediately
  after the risk engine consumes the raw values**, so:
  - the risk verdict for malformed evidence is unchanged (UNKNOWN/FAILED →
    INSUFFICIENT_EVIDENCE, or a contained engine failure → `risk=None`),
  - the legacy score/explainability/persist path can no longer crash,
  - valid dictionary-shaped inputs are provably unchanged (identity copy for
    floats/strings/dicts; verified by an exact-formula assertion in tests).

Safety invariants preserved: malformed evidence never becomes LOW or a
fabricated `verified`; when the risk engine cannot assess (e.g. an `int`
`raw_text` that its parser rejects), the non-fatal isolation already returns
`risk=None` with the legacy decision intact.

Known residual (out of scope, does not crash the route): an `int` `raw_text`
value raises inside `build_ocr_evidence` (`ocr.py:64`) — it is contained by the
existing exception isolation and yields `risk=None`. Hardening the risk-engine
parser itself would require a risk-engine change, which this phase must not
make.

## 13. Explainability & Language Guards

- **New test `test_route_reason_guards_no_fabricated_fraud_header`**: across LOW,
  HIGH, and INSUFFICIENT route outputs, reason/rule language never contains
  "fraud detected", "fraudulent", "identity verified", "no fraud",
  "definitively authentic", or "proven safe". ✅
- Frontend layer hardens the same boundary (HIGH + "This is a risk signal, not a
  definitive finding of fraud."; LOW + "does not verify identity"). ✅

## 14. Live-Image E2E Limitation

A true end-to-end run with real image files through the HTTP interface was NOT
performed, for two reasons:
1. The FastAPI `TestClient` is environment-blocked (see §2); driving the real
   ASGI app over HTTP is therefore not possible without changing dependencies.
2. No real ID/selfie image dataset exists in the repo to exercise face matching,
   and the mandate forbids downloading data for this phase.

Route-level pipeline behavior is instead proven by the 25 route-integration tests
that run the real `run_verification` coroutine with representative pipeline
outputs and a temp sandbox. This is recorded as a documented limitation, not a
manufactured result.

## 15. Environmental Blockers

| Blocker | Effect | Resolution |
|---|---|---|
| httpx 0.28.1 vs starlette 0.27.0 | TestClient unusable → real ASGI/HTTP tests impossible | Documented; dependency change out of scope |
| No vitest / jsdom | No DOM-interaction / React-Query automated testing | Loading + stale-clear paths validated by code review + SSR tests |
| No biome | `npm run lint` not runnable | Not installed; no `biome.json` present |
| No real image data | Live-image E2E not validated | Documented in §14 |

## 16. Integrity / Anti-Drift Verification

- `experiments/results/EXP003_GPU_resnet18_224_safeaug/best_checkpoint.pt`
  sha256 = `e7b3a5c52bfa3a16794b1e3c7582d166f773cd5f2a8ba6b48161cafc288df3f8`
  (unchanged). ✅
- No files under `experiments/results/` or `models/` newer than 2026-09-02. ✅
- `experiments/configs/EXP004_efficientnet_b2.json` remains an untouched,
  tracked, never-run pre-existing stub. ✅
- Policy numbers unchanged and asserted in contract tests: weights
  `{face:0.40, image_forgery:0.35, ocr_quality:0.25}`, `band_low=0.33`,
  `band_high=0.66`, gates 0.6/0.6, face-confidence min 0.7,
  `ml_operating_threshold=None`. ✅
- No new dependencies; no nested-repo changes; no commits. ✅
- `frontend/dist/` and `frontend/tsconfig.tsbuildinfo` build artifacts cleaned. ✅

## 17. New Additions in Phase 7.1

Backend (`backend/app/risk_engine/tests/test_backend_route_integration.py`):
1. `test_route_report_validates_against_pydantic_schema` — route report ↔
   `VerificationReportAPI` (healthy + `risk=None`).
2. `test_route_risk_block_excludes_pii_and_paths` — PII/path audit of serialized
   risk block.
3. `test_route_reason_guards_no_fabricated_fraud_header` — language guard across
   LOW/HIGH/INSUFFICIENT route outputs.
4. `test_route_malformed_pipeline_output_never_low` — documented malformed dicts
   through real route never crash / never surface LOW.
5. `test_w1_malformed_and_wrong_typed_never_crash_nor_low` (14 parametrized
   cases) — non-dict and wrong-typed analytical step output through the real
   route: no crash, legacy fields preserved, never LOW; risk mapped to
   UNKNOWN/FAILED/UNAVAILABLE (or contained `risk=None`).
6. `test_w1_valid_dictionary_inputs_unchanged` — valid inputs reproduce the exact
   legacy score formula and the same risk block (A/E evidence-preservation).
7. `test_w1_valid_input_still_verifies_and_does_not_fabricate_high` — genuine LOW
   stays LOW and genuine forgery-gate HIGH stays HIGH (no over-correction).

Frontend (`frontend/tests/RiskDashboard.test.tsx`):
- Enhanced "risk reasons render from backend" with the explainability
  cross-reference assertion (reason links to evidence record by id+state).

Each addition targets a previously-untested system boundary; none duplicates
existing unit or contract tests.

## 18. Findings, Warnings, Next Steps

Findings:
- All documented Phase 7.1 §3/§4 behaviors hold at the real route boundary,
  including malformed/wrong-typed analysis (W1 closed).
- Backend 163 + legacy 10 baseline hold; frontend 32 presentation tests + clean
  typecheck/build hold.

Warnings (remaining):
- **W1 — CLOSED:** defensive fix applied in `run_verification` (see §12). The
  only residual is an `int` `raw_text` value raising inside `build_ocr_evidence`
  itself; it is contained by the existing exception isolation (`risk=None`) and
  is out of strict scope because hardening it would change risk-engine code.
- **W2 (§14):** live-image E2E not validated (env + no data).
- **W3 (§15):** DOM-interaction tests not automated (no vitest/jsdom).
- **W4:** pre-existing, unrelated legacy failures (2) and API collection errors
  (2) remain recorded, not fixed.

Next steps:
- Proceed to **Phase 7.2 — Risk Engine Evaluation** (evaluation of the engine's
  risk outputs against scenario policy, distinct from this system-level test
  audit).

---

`PHASE 7.1 W1: CLOSED`
`DEFENSIVE FIX: APPLIED (backend/app/verification/routes.py — `_safe_float` + `_sanitize_legacy`)`
`NEW REGRESSION TESTS: 16 (14 parametrized + 2 valid-input guards)`
`TEST RESULTS: risk-engine 163 passed; legacy 10 passed + 2 pre-existing; API 2 env-blocked`
`NEW BLOCKERS: 0`
`REMAINING WARNINGS: 3 (W2 live-E2E, W3 DOM-tests, W4 pre-existing legacy)`
`PHASE 7.1: SYSTEM TESTING COMPLETE`
`NEXT PHASE: PHASE 7.2 — RISK ENGINE EVALUATION`