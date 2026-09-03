# Phase 5.4 — Real Evidence Integration Report

- **Phase**: 5.4 (safely integrate the REAL SmartID evidence sources into the Phase 5 risk engine)
- **Date**: 2026-09-02
- **Status**: **IMPLEMENTATION READY FOR REVIEW** (REAL EVIDENCE INTEGRATION: READY)

---

## 1. Objective

Wire the real SmartID evidence producers (`face_match.run_face_match`,
`forgery_detection.analyze_image_forgery`, `ocr_extract.extract_ocr`) into the Phase 5 risk engine
via the evidence-adapter abstraction, so the runtime flow is exactly:

```
real SmartID pipeline  →  evidence adapters  →  EvidenceRecord objects  →  risk fusion  →  RiskDecision
```

without duplicating any verification algorithm, without inventing signals, and without changing the
fusion policy. This is an **integration phase** — not new ML experimentation.

## 2. Scope

**In scope:** verify the actual return shapes of the three evidence producers (OBSERVED by reading
the committed pipeline source); confirm and (where strictly required) complete the adapter mapping
into the four-state evidence abstraction `AVAILABLE / UNAVAILABLE / UNKNOWN / FAILED`; add focused
integration tests proving the engine consumes real-shaped pipeline output; run full regression;
verify Phase 4 integrity; produce this report.

**Out of scope / untouched (non-negotiable):** no training, no EXP004, no modification of
EXP001/002/003, no checkpoint or experiment-config changes, `models/forgery_model.pkl` remains
excluded as evidence, no invented probabilities or calibrated OCR confidence, liveness stub remains
non-evidence, no fusion redesign, no risk-threshold tuning, no removal of legacy API fields, no
commits/pushes/`git add .`, no changes to the nested duplicate `smartidverification/smartidverification/`.

**Preservation of Phase 5.3 warnings (Section 9 of the mandate):**
- F1 (no top-level `status` risk field) — **not changed** (API structural compat upheld; left for the
  Phase 5.5 human decision).
- F2 (incorrect embedded `checkpoint_hash` metadata) — **not changed** (metadata only, never fused;
  left for the cleanup phase).
- F4 (weak `TestOldFieldsPreserved` / no route-level test) — **not changed** (route-level testing
  remains blocked by the pre-existing httpx/starlette environment mismatch). Phase 5.4 adds a
  dict-level additive-contract integration test instead (see §11).
- F3 (dead `heuristic_verdict` key) — **FIXED**, because Phase 5.4 requires it: §4 mandates
  preserving "other genuinely available heuristic evidence where appropriate", and the genuine
  `verdict` produced by `analyze_image_forgery` is exactly such evidence. The adapter now reads the
  real top-level key `verdict` (`["authentic"|"suspicious"|"forged"]`) and preserves it as
  `verdict_low_level` metadata. Scoring is unaffected (it never did — the value fused was always the
  heuristic; `verdict_low_level` is explainability metadata only). Documented here per the mandate.

## 3. Real evidence sources integrated

| Producer (OBSERVED from source) | Real return shape | Risk-engine consumption (IMPLEMENTED) |
|---|---|---|
| `face_match.run_face_match` | success: `{face_score, adjusted_face_score, face_details:{id,selfie,method,cosine_similarity,adjusted_score}, liveness:{liveness_score, liveness_note}, is_match, threshold_used, note:""}`; no-detection: `{face_score:0.0, face_details:{id:{num_faces:0,...}, selfie:{...}}, ... note:"face not detected in one or both images"}`; no-library: `{face_score:0.0, face_details:{}, ..., note:"no face library available (...)"}` | `build_face_evidence` / `build_liveness_evidence` |
| `forgery_detection.analyze_image_forgery` | `{forgery_score, heuristic_score, ml_score, ml_note, details, verdict}` where `forgery_score = heuristic*heuristic_weight + ml*ml_weight` with `ml_weight = 0` while the placeholder loads as a dict | `build_image_forgery_evidence` (heuristic_score + verdict) / `build_forgery_ml_evidence` (always UNAVAILABLE) |
| `ocr_extract.extract_ocr` | `{raw_text, avg_confidence, fields, regions, preprocessed}` or `{..., error}` on exception | `build_ocr_evidence` |

## 4. Face adapter behavior

- `AVAILABLE` when both faces are detected (`face_details.{id,selfie}.num_faces >= 1`) and
  `face_score` is a finite value in [0,1]. Value = `face_score`; method preserved in
  `detail.face_details.method` (`"insightface_arcface" | "mtcnn_arcface" | "face_recognition"` —
  OBSERVED literal strings); `threshold_used`, `is_match` (as `verdict_low_level`), and cosine
  similarity preserved in `detail`; `confidence` from the documented detection-tier ranking
  (0.95/0.80/0.60) — a **documented heuristic tier, NOT a calibrated probability** (noted in
  `detail.confidence_note`).
- `UNAVAILABLE` (value `None`, never a low score) when: no face library is installed
  (pipeline `note == "no face library available..."`), or a face was not detected in one or both
  images (`num_faces == 0`, pipeline `note == "face not detected in one or both images"`). The
  pipeline's fixed `face_score: 0.0` in these branches is **ignored** by the adapter — absence is
  never converted into "low similarity"/"safe" (TESTED §11).
- `FAILED` when the result carries an explicit `error` marker; `UNKNOWN` when it is missing/not a dict.
- LIMITATION carried: "Face similarity uses the installed library; absent a library, face is
  UNAVAILABLE and never treated as safe." + "Similarity scores are not calibrated probabilities."

## 5. OCR adapter behavior

- `AVAILABLE` when `raw_text` is non-empty; value = `avg_confidence` (weighted by region text length
  in the real `_aggregate_confidence`); `confidence = None` because average confidence is
  uncalibrated (tesseract/CRNN fallback). Per-field `0.8/0.0` regex pseudo-confidences are kept
  **only** in `detail` (field statistics: `field_count`, `fields_with_value`, `field_names_present`,
  `pseudo_confidence_note`) and never presented as calibrated (TESTED §11).
- `UNAVAILABLE` when `raw_text` is empty — empty OCR is **never** "clean"; it is explicit absence.
- `FAILED` when the pipeline returns an `error` key; `UNKNOWN` when the result is missing/not a dict.
- LIMITATION carried: uncalibrated average OCR confidence; per-field pseudo-confidences never
  presented as calibrated.

## 6. Forgery heuristic adapter behavior

- `AVAILABLE` when `heuristic_score` is present and valid; value = `heuristic_score` only. The
  blended `forgery_score` and the `ml_score` (from the untrained placeholder head) are recorded as
  `detail.forgery_score_ignored` / `detail.ml_score_ignored` and **never fused** (TESTED §11).
- The genuine `verdict` (`"authentic"|"suspicious"|"forged"`) is preserved as `verdict_low_level`
  (F3 fix, see §2) — metadata for explainability, not a fused quantity.
- `UNAVAILABLE` when `heuristic_score` is absent (e.g., only `ml_score` present) — critical
  (blocks a meaningful band). `FAILED` on explicit `error`; `UNKNOWN` when missing/not a dict.
- `forgery_ml` evidence record remains **UNAVAILABLE / not wired**: the untrained placeholder is
  excluded; EXP003 is NOT auto-integrated (this phase does not wire it; Phase 5.5 must decide).
- LIMITATION carried: `forgery_model.pkl (ResNet-50) has an untrained 2-class head and is explicitly
  excluded`; "Only the heuristic (non-ML) forgery signals are used until a trained model is
  explicitly plugged in."

## 7. Liveness handling

OBSERVED: `face_match._liveness_check` returns the constant `{"liveness_score": 0.8,
"liveness_note": "stub – not implemented"}` — a stub, never measured. IMPLEMENTED: the `liveness`
evidence record is always `UNAVAILABLE` with `verdict_low_level="stub_not_validated"`, a raw
`value` preserved strictly for transparency (`risk_value()` is `None`, so it can never lower risk or
establish trust), and LIMITATION "Liveness component is a stub and is not used for risk
assessment." + "Validated liveness evidence is not currently available." (Phase 5.4 §5 wording).

## 8. Evidence registry / runtime flow

`collect_evidence(face_result, forgery_result, ocr_result)` (registry.py) is the single instantiation
point producing exactly five records in deterministic order:
`face, liveness, image_forgery, forgery_ml, ocr_quality`. No verification algorithm is duplicated —
the adapters only normalise real pipeline dicts into `EvidenceRecord` objects (id, source, metric,
value, status, confidence, verdict_low_level, detail, double_count_group, limitations, critical,
risk_orientation). Double-counting groups: `selfie` (face, liveness), `id_image`
(image_forgery, forgery_ml), `ocr_pass` (ocr_quality) — at most one AVAILABLE record per group is
fused (TESTED).

## 9. Risk-engine wiring

Unchanged from Phase 5.2 (already additive and non-fatal in `routes.py`):

```
report["risk"] = build_risk_decision(face_result, forgery_result, ocr_result).to_dict()
```

The route passes the **actual** pipeline results; no evidence value is manufactured. Missing
evidence keeps its explicit state (`UNAVAILABLE`/`UNKNOWN`/`FAILED`) — the route does **not** fall
back to `face=0 / ocr=0 / liveness=0.8 / forgery=0` anywhere. The risk block is wrapped in a
non-fatal `try/except` so a risk-engine failure can never alter the legacy decision. Determinism is
unchanged (pure functions, stable ordering; TESTED §11).

## 10. Insufficient-evidence behavior (mandated scenarios A–G)

Full blame-free mapping (TESTED in `test_integration.py`, mocks = real pipeline shapes):

- **A. No usable evidence** → `INSUFFICIENT_EVIDENCE`, `risk_score=None`, `evidence_complete=False`.
- **B. Face + OCR + forgery all unavailable** → `INSUFFICIENT_EVIDENCE`, `risk_score=None`, with an
  `insufficient_evidence` reason.
- **C. Face available + forgery unavailable** → `INSUFFICIENT_EVIDENCE` (fusion policy marks
  `image_forgery` and `face` critical; no decisive gate fires). Policy unchanged — this is the
  design's intended behavior (§8.3: "image_forgery absent/error → band cannot be LOW on the
  document").
- **D. Strong forgery heuristic** (`heuristic_score=0.95`) → `forged_document_high` gate fires →
  `HIGH`.
- **E. Face mismatch** (both faces detected, similarity ≈ 0, `face_score=0.0` *from a real
  mismatch*, not from absence) → high-confidence `face_mismatch` gate → `HIGH`.
- **F. OCR failure** → explicit `FAILED` record with LIMITATION; never silently clean.
- **G. Liveness unavailable** → `UNAVAILABLE` with the explicit "Validated liveness evidence is not
  currently available." LIMITATION; never a positive trust signal.

No fusion-policy change was required (no integration incompatibility surfaced).

## 11. Tests added

Single new file `backend/app/risk_engine/tests/test_integration.py` (19 tests), using mocked
real-shaped pipeline dicts (no large images processed) and the existing `conftest` fixtures (which
were aligned to the real forgery return shape — §12). Coverage:

1. real face output → correct `EvidenceRecord` (value, method, threshold, tier) — *mandate #1*
2. face unavailable (no library) → `UNAVAILABLE`, never safe — *#2*
3. face unavailable (not detected) → `UNAVAILABLE` — *#2*
4. face failure → `FAILED` — *#3*
5. real OCR output → correct `EvidenceRecord` — *#4*
6. OCR empty → `UNAVAILABLE` — *#5*
7. OCR error → `FAILED` — *#6*
8. OCR pseudo-confidence not calibrated — *#7*
9. real forgery heuristic output → correct record, verdict preserved, blend ignored — *#8*
10. placeholder forgery model never consumed (behavioural + static source guard) — *#9*
11. liveness stub not validated — *#10*
12. missing evidence does not become low risk — *#11*
13. insufficient evidence propagates (A & B) — *#12*
14. fusion receives adapter-produced evidence (manual score recomputation) — *#13*
15. deterministic integration — *#14*
16. legacy response fields remain present (additive risk block) — *#15*
17–19. scenarios C, D, E (F and G covered by tests 7 and 11).

## 12. Test results (independent re-run)

| Suite | Result |
|---|---|
| `backend/app/risk_engine/tests` (57 prior + 19 integration) | **76 passed** |
| `backend/app/tests/test_services.py` | 10 passed / **2 pre-existing failures** (see §13) |
| `backend/app/tests/test_verification.py` + `test_auth.py` | 2 collection **errors**, pre-existing (see §13) |

PASS / PRE-EXISTING FAILURE / NEW REGRESSION separation: **no new regressions.**

One supporting change: `tests/conftest.py` `forgery_result` now mirrors the real
`analyze_image_forgery` return (top-level `verdict`, dict `details`, `forgery_score == heuristic`
while the placeholder head is excluded, `ml_score` as adversarial-only input). This is required so
the Phase 5.4 integration tests validate the genuine pipeline contract; all 57 prior tests pass
unchanged.

## 13. Existing / pre-existing failures (unchanged, NOT caused by Phase 5.4)

- `test_services.py::test_extract_fields` — legacy regex captures `"John Doe\nDOB"` instead of
  `"John Doe"` (multi-line greediness). Module `ocr_extract.py` untouched this phase.
- `test_services.py::test_heatmap_no_image` — expects `method in ("gradcam","simulated")`, code
  returns `"forgery_ensemble"`. Module `explainability.py` untouched this phase.
- `test_verification.py` / `test_auth.py` — collection errors: `httpx 0.28.1` removed the `app=`
  kwarg that `starlette 0.27.0` `TestClient` uses. Pre-existing environment mismatch, explicitly NOT
  "fixed" this phase. Consequence recorded: no endpoint-level (TestClient) risk test can be added
  while this mismatch persists.

## 14. Phase 4 integrity

- `find experiments models -newermt "2026-09-02"` → **no files modified today** (all EXP001/002/003
  results, configs, scripts, and reports unchanged; their mtimes are 2026-08-28 / 2026-09-01).
- `models/` unchanged; the placeholder `forgery_model.pkl` is read-only and excluded from the engine.
- **No EXP004**: no results directory, no training run. (A stale 08-28 planning stub
  `experiments/configs/EXP004_efficientnet_b2.json` predates Phase 4 execution and was left as-is.)
- `git status --short` shows the same root-level footprint as at Phase 5.2/5.3: `routes.py` modified
  (Phase 5.2 wiring), `risk_engine/` untracked, phase reports + sample images untracked. The repo
  has no clean baseline, so git diff cannot prove historical integrity for untracked artifacts;
  file metadata + content hashes were used where meaningful (EXP003 checkpoint SHA-256 matches the
  design-doc value). The nested duplicate repository was not touched.

## 15. Limitations

- Risk-engine policy (weights 0.40/0.35/0.25, bands 0.33/0.66, gates 0.6/0.6, confidence-tier 0.7)
  remains **development-policy defaults, NOT VALIDATED** — not calibrated on a labelled hold-out, no
  production-certified thresholds.
- Face similarity, OCR confidence, and forgery heuristics are **not calibrated probabilities**; no
  identity-authenticity, production-fraud-prevention, or universal-forgery-detection claims are made
  anywhere.
- OCR field pseudo-confidences and `avg_confidence` are uncalibrated; per-field presence is
  qualitative detail only.
- Liveness is a stub (OBSERVED constant 0.8) — no validated anti-spoofing evidence exists.
- Forgery ML is not wired; the frozen EXP003 checkpoint is intentionally not auto-integrated here and
  requires an explicit Phase 5.5/6 decision given its documented below-chance unseen-card ranking.
- Route-level (TestClient) integration tests remain impossible in this environment (pre-existing
  httpx/starlette mismatch); additive-contract behavior is covered at the dict level.
- Integration tests use mocked real-shaped pipeline outputs, not end-to-end image processing.

## 16. Known warnings (carried forward from Phase 5.3)

- F1 — no top-level `status` field on the risk block (approved design §12 also omits it; review
  field list includes it). Unchanged; requires a Phase 5.5 human decision.
- F2 — embedded `checkpoint_hash` metadata in `ForgeryModelEvidence.not_wired()` still does not match
  the real EXP003 artifact SHA-256. Metadata-only; never fused. Unchanged (cleanup phase).
- F4 — `TestOldFieldsPreserved` remains weak/trivial, and no route-level TestClient test exists due
  to the environment mismatch. Unchanged; Phase 5.4 added a stronger dict-level additive-contract
  test (§11 #16) without (re)introducing the weak assertions.
- F3 — dead `heuristic_verdict` key was **fixed** in Phase 5.4 (see §2) because real-evidence
  integration requires preserving the genuine `verdict`.

## 17. What remains for Phase 5.5

Open items for human review (no code changes beyond the mandate):
1. Resolve F1 (`status` field contract: amend field list vs design §12).
2. Correct F2 (`checkpoint_hash` literal) and drop/retire the weak `TestOldFieldsPreserved` during a
   cleanup pass; pin fastapi/starlette/httpx and add an endpoint-level risk test.
3. Decide whether/how to wire the frozen EXP003 forgery checkpoint into the `forgery_ml` evidence
   record (currently UNAVAILABLE by design), per the design §15 plan and its documented weaknesses.
4. Review/author development-policy defaults vs calibrated hold-out validation before any production
   enablement.
5. Future signals (cross-field consistency, issuance checks, validated liveness, anti-spoofing)
   remain reserved and NOT currently available.

---

```
PHASE 5.4:
IMPLEMENTATION READY FOR REVIEW

REAL EVIDENCE INTEGRATION:
READY

ML EXPERIMENTATION:
CLOSED

PHASE 5.5:
PENDING HUMAN REVIEW
```

---
*Internal evaluation artifact for the software-design conversation. Contains no production data.*