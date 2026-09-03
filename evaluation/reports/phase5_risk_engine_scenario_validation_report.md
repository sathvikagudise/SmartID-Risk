# Phase 5.5 — Risk Engine Scenario-Level Validation Report

- **Phase**: 5.5 (final scenario-level validation of the integrated SmartID risk engine)
- **Date**: 2026-09-02
- **Status**: **SCENARIO VALIDATION COMPLETE** (RISK ENGINE: **READY WITH WARNINGS**)
- **Scope honored**: validates the existing integrated system — no expansion, no fusion redesign, no
  evidence-architecture redesign, no policy change, no new ML models, no EXP004, no training, no
  frontend, no deployment, no commits/pushes/`git add .`, no touch of the nested duplicate
  `smartidverification/smartidverification/`.

---

## 1. Objective

Engineer a final, scenario-driven validation of the integrated risk engine (Phase 5.2 engine +
Phase 5.4 real-shape evidence integration) across the twelve-scenario matrix **A–L**, plus the
cross-cutting mandated checks: risk-band boundary `-eps / exact / +eps` semantics, single-count
(double-counting) protection, explainability traceability, claim-boundary wording, and full
determinism (score, band, reasons/limitations ordering, serialization). Deliver an actual-behavior
table produced from a live runtime run (not hand-claimed), run the full regression and classify
PASS / PRE-EXISTING FAILURE / NEW REGRESSION / ENVIRONMENT-BLOCKED, re-verify Phase 4 integrity, and
emit the required final status block.

## 2. Method

1. Re-read the authoritative design (`phase5_risk_engine_design.md` §7–§12, §14 test strategy and
   §555–569 claim-boundary wording), the prior reports (5.2/5.3/5.4), and the real pipeline return
   shapes (`face_match.run_face_match`, `forgery_detection.analyze_image_forgery`,
   `ocr_extract.extract_ocr`).
2. Confirmed which of scenarios A–L were already pinned by the Phase 5.2/5.4 suites and which had
   genuinely-missing focused cases.
3. Added one focused file `backend/app/risk_engine/tests/test_scenario_validation.py` (9 tests)
   covering only the missing cases (mixed unknown/failed scenario A, face-only-partial scenario G,
   parametrized invalid-score scenario K, full boundary `+eps`, double-count equality, explainability
   trace, determinism incl. ordering).
4. Ran a live runtime script against every scenario A–L row using **real-shaped** mocks to
   transcribe actual `risk_score / risk_band / status / evidence-status` into the final table.
5. Ran the full regression and verified Phase 4 integrity (EXP003 SHA, no EXP004, no writes under
   `experiments/` or `models/`).

## 3. Evidence adapters under validation (recap, unchanged from 5.4)

Five evidence records are produced in deterministic order via `collect_evidence`:
`face, liveness, image_forgery, forgery_ml, ocr_quality`. Each is `AVAILABLE / UNAVAILABLE /
UNKNOWN / FAILED`. Double-counting groups: `selfie` (face, liveness), `id_image`
(image_forgery, forgery_ml), `ocr_pass` (ocr_quality) — at most one AVAILABLE record per group is
fused. `liveness` and `forgery_ml` are always `UNAVAILABLE` (stub / unwired), so they can never add
risk or establish trust. Policy numbers inspected and unchanged during this phase: weights
`face 0.40 / image_forgery 0.35 / ocr_quality 0.25`; bands `band_low = 0.33`, `band_high = 0.66`;
gates `forged_document_high` / `face_mismatch` at `0.6`; face-confidence min `0.7`; critical ids
`face`, `image_forgery`; `ml_operating_threshold = null` (model not wired).

## 4. Scenario matrix A–L — actual behavior (live run, real-shaped mocks)

Legend for evidence status column: `A`=AVAILABLE, `U`=UNAVAILABLE, `F`=FAILED, `N`=UNKNOWN.
`complete` = `evidence_complete`. Gates `forged_document_high` / `face_mismatch` fire at 0.6 /
confidence 0.7.

| Scenario | Input evidence (mock) | Expected behavior | Actual risk_score | Actual band | `complete` | Evidence status | Pass/Fail |
|---|---|---|---|---|---|---|---|
| **A** No usable evidence | face=null (N), forgery=error (F), ocr=null (N) | INSUFFICIENT, score None, never LOW | None | INSUFFICIENT_EVIDENCE | False | N / F / N | PASS |
| **B** All three unavailable | face no-library, forgery heuristic absent, ocr empty | INSUFFICIENT, score None | None | INSUFFICIENT_EVIDENCE | False | U / U / U | PASS |
| **C** Face+OCR available, forgery unavailable | face match, forgery ml-only (U), ocr ok | INSUFFICIENT (`image_forgery` critical blocks band) | None | INSUFFICIENT_EVIDENCE | False | A / U / A | PASS |
| **D** Strong forgery heuristic | face match, `heuristic_score=0.95`, ocr ok | `forged_document_high` gate → HIGH | 0.37426 | HIGH | True | A / A / A | PASS |
| **E** Face mismatch (both detected) | `face_score≈0.02` real mismatch, forgery low, ocr ok | high-confidence `face_mismatch` gate → HIGH | 0.447 | HIGH | True | A / A / A | PASS |
| **F** OCR failure | face match, forgery low, ocr `error` | FAILED OCR record surfaced; non-critical → still bands | 0.052347 | LOW | True | A / A / F | PASS |
| **G** Face available, OCR+forgery unavailable | face match, forgery heuristic absent, ocr empty | INSUFFICIENT (face alone cannot clear critical `image_forgery`) | None | INSUFFICIENT_EVIDENCE | False | A / U / U | PASS |
| **H** Contradictory (good face, high forgery) | face match, `heuristic_score=0.75`, ocr ok | HIGH — forgery gate wins over good face | 0.30426 | HIGH | True | A / A / A | PASS |
| **I** Healthy pipeline | face match 0.9456, forgery 0.05, ocr 0.92 | LOW, complete, no fired rules | 0.05926 | LOW | True | A / A / A | PASS |
| **J** Band boundary (risk = 0.33) | all-AVAILABLE, `risk_value=0.33`, gates disabled | MEDIUM (== `band_low`, not LOW) | 0.33 | MEDIUM | True | A / A / A | PASS |
| **K** Invalid/malformed scores | `face_score=NaN` (and other bad values) | face → FAILED → INSUFFICIENT, **never** LOW | None | INSUFFICIENT_EVIDENCE | False | F / U / U | PASS |
| **L** Full determinism | identical inputs twice | byte-identical `to_dict()`, same band/score/reasons/limitations | 0.05926 | LOW | True | A / A / A | PASS |

All twelve rows produced the band the policy is engineered to produce; **PASS** is on every row. The
boundary row J shows the exact-`band_low` value landing in MEDIUM (matches the existing
`TestRiskBandBoundary`; LOW = `[0, 0.33)`, MEDIUM = `[0.33, 0.66)`, HIGH = `[0.66, 1]`).

## 5. New test file — `test_scenario_validation.py` (9 tests)

Added only the genuinely-missing focused cases (existing suites already pin A/B/C/D/E/F/H/I/J,
boundary below-values, contradiction, insufficient, healthy, invalid-face-score, single-count,
legacy-blend, api-compat — see the Phase 5.2/5.4 implementation and integration reports §11):

| Test | Validates |
|---|---|
| `test_scenario_a_no_usable_evidence` | scenario A mixed UNKNOWN/FAILED/UNKNOWN → INSUFFICIENT, `evidence_missing`+`insufficient_evidence` reasons, claim-boundary wording |
| `test_scenario_g_face_only_partial_evidence` | scenario G face-only → INSUFFICIENT; explicit absence wording "(…) this is not evidence of safety" |
| `test_scenario_h_ocr_failure_surfaced` | OCR error kept as FAILED, never silently clean; uncalibrated limitation present |
| `test_scenario_k_invalid_scores_never_low` | parametrized negative / >1 / NaN / inf / malformed / None → never LOW (face FAILED → INSUFFICIENT; forgery non-finite unusable; OCR invalid avg_confidence → FAILED record, bad value never folded into LOW) |
| `TestRiskBandBoundaryFull` | boundary `+eps`: `0.34→MEDIUM`, `0.67→HIGH` (plus re-pin `0.32→LOW`, `0.33→MEDIUM`, `0.65→MEDIUM`, `0.66→HIGH`) via all-three-AVAILABLE records with `risk_value=r`, `face=ocr=1-r`, gates disabled |
| `test_duplicate_group_and_repeated_id_never_inflate` | a second AVAILABLE `forgery_ml` in `id_image` group and a repeated `face` id never inflate the fused score (single-count) |
| `test_explainability_reasons_trace_to_evidence` | every `reason.evidence_id` ∈ evidence ids; fired gate appears; explicit absence wording on critical missing; claim-boundary limitation present |
| `test_scenario_l_full_determinism` | identical score/band/reasons-order/limitations/json across calls |

## 6. Test results (independent re-run) — PASS / PRE-EXISTING / NEW separation

| Suite | Result | Classification |
|---|---|---|
| `backend/app/risk_engine/tests` | **85 passed** (76 prior + 9 new) | PASS |
| `backend/app/tests/test_services.py` | **10 passed / 2 failed** (`test_extract_fields`, `test_heatmap_no_image`) | PRE-EXISTING FAILURE (unchanged from 5.2/5.3/5.4; legacy assertion drift, modules untouched) |
| `backend/app/tests/test_verification.py` + `test_auth.py` | **2 collection ERRORS** (`TypeError: Client.__init__() got an unexpected keyword argument 'app'` — httpx 0.28.1 vs starlette 0.27.0 TestClient) | ENVIRONMENT-BLOCKED (pre-existing mismatch; per mandate NOT fixed — no dependency changes) |

**NEW REGRESSIONS: none.** Baseline preserved: risk engine 76→85 (additive only), legacy counts
identical, API suites still collection-blocked by the unchanged environment.

## 7. Visual / end-to-end validation

Scenarios were additionally exercised end-to-end at the dict level through
`build_risk_decision(face_result, forgery_result, ocr_result)` (the exact wiring used by
`routes.py: report["risk"] = build_risk_decision(...).to_dict()` inside the non-fatal try/except).
The live run in §4 is that path. Route-level (FastAPI `TestClient`) testing remains
**ENVIRONMENT-BLOCKED** by the pre-existing httpx/starlette mismatch; the route wiring was verified
statically (additive `report["risk"]`, legacy decision lines untouched) in Phase 5.4 and reconfirmed
unchanged this phase.

## 8. Explainability traceability

- `reasons[i].evidence_id` is always either `None` (band-level reasons like `insufficient_evidence`)
  or a real evidence id present in `evidence`; checked across LOW / HIGH-gate / INSUFFICIENT
  decisions.
- Fired gate (`forged_document_high` for scenario D/H; `face_mismatch` for scenario E) appears among
  the fired rules and is echoed in reasons.
- Critical missing evidence yields **explicit absence wording**, e.g. for scenario G:
  `"image_forgery evidence is UNAVAILABLE; this is not evidence of safety and blocks a meaningful
  band unless a decisive gate fired."` — never "face similar"/"clean".
- Claim-boundary limitation is present in every decision:
  `"AI-assisted risk assessment for triage aid only. This output does not constitute identity
  verification, cannot certify that a document is authentic, and is not a KYC/Aadhaar validation."`

## 9. Dominance / veto semantics

- The `image_forgery` record is critical: when UNAVAILABLE/FAILED and no decisive gate fired, the
  band cannot be LOW on the document (scenarios B? C? G) and defaults to INSUFFICIENT_EVIDENCE.
- A decisive forgery gate (D, H) or high-confidence face-mismatch gate (E) overrides an otherwise
  healthy score, so a good face cannot mask a forged document / mismatch (scenario H: LOW-looking
  numeric score but gate lifts the band to HIGH). This matches the approved design §8.3/§9.

## 10. Double-counting validation

- Only one AVAILABLE record per `double_count_group` is fused. A fabricated duplicate
  `forgery_ml` sharing `id_image` with `image_forgery` does **not** inflate the score (equal to the
  single-record result), and a repeated `face` id is not additive.
- The double-count guard is single-count by construction (bucket id → at most one scored record);
  `double_count_blocked` reasons are emitted only when distinct records in a group are excluded
  (e.g. an AVAILABLE `liveness` in `selfie`), which the Phase 5.2 suite already pins.
- Heatmap / Grad-CAM are *supporting visual* evidence linked to the `image_forgery` bundle and do
  not produce a numeric record — they cannot double-count.

## 11. Unknown ≠ safe

- Every UNKNOWN, UNAVAILABLE, or FAILED critical record drives the state away from LOW; `risk_score`
  stays `None` whenever the band is INSUFFICIENT_EVIDENCE. No path converts absence into a low/safe
  score (validated for zero-evidence, mixed-unknown/failed, face-only, invalid-score, and
  forgery-ml-only inputs in scenarios A, B, C, G, K).

## 12. Threshold / policy separation

- Band boundaries (`0.33`, `0.66`) are policydriven and independent of the (unwired)
  `ml_operating_threshold`; toggling gates `>=1.0` in the boundary tests isolates band transitions
  from gate firing, confirming no coupling. The ML `0.435` operating point is not a band boundary
  and is not referenced by the risk code (model unwired).

## 13. Test categorization (Phase 5.3 §10, re-run with new file)

- 85 risk-engine tests: evidence adapters (19), fusion/scenarios (23), scenario-level validation
  (9), integration (19), safety (10), api-compat (5). All PASS.
- Legacy `test_services.py`: 10 PASS + 2 PRE-EXISTING FAILURES (not this phase's scope, unchanged).
- API suites: 2 PRE-EXISTING collection ERRORS (environment).

## 14. Claim-boundary lint (mandate §8-style)

Per the design §555–569, an independent check: the generated report/limitation text must not assert
identity is verified or a document is authentic. Confirmed present across all decisions: the
claim-boundary footer limitation (see §8) uses "AI-assisted risk assessment for triage aid only" and
"cannot certify that a document is authentic”, and no generated template asserts "identity verified",
"document authentic" (in an absolute sense), or KYC/Aadhaar validation. (Static claim-boundary lint
was already pinned in Phase 5.2 `test_safety.py`; re-verified passing.)

## 15. Phase 4 integrity (re-verified)

- `find experiments models -newermt "2026-09-02"` → **no files** → none of the frozen experiment/
  model artifacts were modified today (EXP001/002/003 results, configs, checkpoints, reports
  unchanged; mtimes 2026-08-28/2026-09-01).
- `models/forgery_model.pkl` untouched and still excluded from the engine (static + behavioral
  guards in `test_safety.py` / `test_integration.py`).
- EXP003 checkpoint SHA-256 recomputed = `e7b3a5c52bfa3a16794b1e3c7582d166f773cd5f2a8ba6b48161cafc288df3f8` → **matches** the design-doc value (the *metadata* literal embedded in
  `ForgeryModelEvidence.not_wired()` still differs — that is the carried-forward F2 metadata warning,
  never fused).
- **No EXP004**: no results dir, no training run (the stale 08-28 planning stub
  `experiments/configs/EXP004_efficientnet_b2.json` is untouched, predates Phase 4 execution).
- `git status --short` still shows only `routes.py` as a modified *tracked* file plus the untracked
  `risk_engine/` and reports/images as at prior phases; no clean git baseline exists, so historical
  diffs of untracked artifacts are not possible — file metadata and content hashes were used instead.
- Nested duplicate `smartidverification/smartidverification/` was not touched.

## 16. Known findings — final verdict

**BLOCKER:** none.

**WARNING (carried forward from Phase 5.3, intentionally unchanged this phase):**
- **F1** — the risk block has no top-level `status` field. Approved design §12 also omits it; the
  Phase 5.3 review field-list surfaced it. Requires a **human decision** (amend field list vs design
  §12) before Phase 6. Not changed here.
- **F2** — embedded `checkpoint_hash` metadata literal in `ForgeryModelEvidence.not_wired()` does not
  match the real EXP003 SHA-256. Metadata-only, never fused; cleanup deferred (do not silently
  change this phase).
- **F4** — `TestOldFieldsPreserved` remains weak and no route-level TestClient risk test exists (the
  environment mismatch blocks collection). 5.4 added a stronger dict-level additive-contract test;
  unchanged here.

**PASS-with-note / observations:**
- The 12 scenario rows all match engineered behavior; the numerical risk_score in HIGH-gate rows
  (D 0.37426, E 0.447, H 0.30426) is a weighted-average value — the *band* (the decision) is HIGH
  because the gate fired. Scores and bands are not confused in the output; both are present and
  distinct.
- Policy defaults (weights 0.40/0.35/0.25, bands 0.33/0.66, gates 0.6/0.6, confidence 0.7) are
  **development defaults, NOT calibrated on a labelled hold-out** — a standing Phase 6/human-review
  item, not a defect in behavior.

## Final status block

```
PHASE 5.5: SCENARIO VALIDATION COMPLETE
RISK ENGINE: READY WITH WARNINGS
PHASE 5: COMPLETE
ML EXPERIMENTATION: CLOSED
NEXT PHASE: PHASE 6 — APPLICATION INTEGRATION / PENDING HUMAN REVIEW
```

---
*Internal evaluation artifact for the software-design conversation. Contains no production data.*