# Phase 7.2 — Risk Engine (Current Policy) Evaluation Report

**Project:** SmartID Risk Verification
**Phase:** 7.2 — Risk Engine Evaluation (policy layer; NOT the forgery ML model)
**Date:** 2026-09-02
**Status:** RISK ENGINE EVALUATION COMPLETE
**Scope discipline:** This phase evaluates the *current* risk engine with controlled,
synthetic evidence inputs under the *current* policy. It did **not** train or retrain any
model, did **not** create or run EXP004, did **not** change weights/bands/gates/fusion
semantics or the evidence state vocabulary, and did **not** touch the nested
`smartidverification/` repository. Findings F1–F4 below are edge-robustness hardening
of the input-normalisation layer (absent a fix the engine violated its own documented
"never raises" contract and, in one case, silently converted invalid input into LOW).
All four fixes were verified to be behaviour-identical for every valid pipeline shape.

---

## 1. Objective

Quantitatively and behaviourally evaluate the current risk engine (`backend/app/risk_engine/`)
as implemented in Phases 5.2–5.5: fusion weights, band thresholds, decisive gates, the
insufficient-evidence rule, determinism, safety invariants, and edge-case robustness —
using controlled evidence inputs and the real SmartID pipeline return shapes. The ML
forgery checkpoint (EXP003) is **never** executed here; `forgery_ml` is evaluated only as
the statically-wired UNAVAILABLE interface it is.

## 2. Scope

| In scope | Out of scope |
|---|---|
| Fusion policy as implemented (`policies/bands.py`, `fusion/fusion.py`) | Phase 7.3 held-out ML evaluation |
| Evidence normalisation (adapters `face/forgery/ocr`, `models/evidence.py`) | Any training / retraining |
| Engine API `build_risk_decision[_dict]` | EXP004 or any new experiment |
| Route-level integration already covered by Phase 7.1 (not re-run here) | Policy, threshold, fusion or evidence-semantics changes |
| Edge-robustness hardening **found by this evaluation** (F1–F4, approved) | Legacy `routes.py` scoring (W1, closed in Phase 7.1) |

## 3. Current policy definition (source-derived, unchanged)

Table below is transcribed from `policies/bands.py`, `fusion/fusion.py` and the adapters,
then cross-checked against `phase5_risk_engine_scenario_validation_report.md` §"Policy
numbers" and `phase5_risk_engine_review.md` (all numbers match exactly).

| Element | Value |
|---|---|
| Evidence states | `AVAILABLE`, `UNAVAILABLE`, `UNKNOWN`, `FAILED` (only `AVAILABLE` fuses) |
| Evidence order | `face` → `liveness` → `image_forgery` → `forgery_ml` → `ocr_quality` (deterministic) |
| Double-count groups | `selfie`: face (priority), liveness · `id_image`: image_forgery (priority), forgery_ml · `ocr_pass`: ocr_quality |
| Critical evidence ids | `("face", "image_forgery")` |
| Weights (dev policy) | `face 0.40`, `image_forgery 0.35`, `ocr_quality 0.25` (renormalised over scored records) |
| Band thresholds | `band_low = 0.33` (LOW `< 0.33`), `band_high = 0.66` (HIGH `>= 0.66`) |
| Decisive gates | `forged_document_high`: heuristic forgery `>= 0.60` → HIGH |
| | `face_mismatch`: `(1 − face_score) >= 0.60` **and** confidence tier `>= 0.70` → HIGH |
| Confidence tiers (gate routing only) | `insightface_arcface 0.95`, `mtcnn 0.80`, `insightface 0.80`, `face_recognition 0.60`, `hog 0.55`, default `0.50` |
| Insufficient rule | a critical source not `AVAILABLE` and no gate fired → `INSUFFICIENT_EVIDENCE`, `risk_score = None` (never `0.0`) |
| Non-usable criticals | reported as `evidence_missing`, severity `critical` (never "safe") |
| OCR | `confidence=None`, `risk_orientation="low"`; pseudo-confidences never calibrated |
| Forgery ML / liveness | always `UNAVAILABLE` (`not_wired` / `stub_not_validated`); never fuse |
| ML threshold | `ml_operating_threshold = None` — EXP003's `0.435` deliberately kept out of policy |

## 4. Methodology

1. **Source-first.** Policy transcribed from code, cross-checked against Phase 5 reports
   (§3). No report value was trusted without a code reference.
2. **Real shapes.** Every scenario is expressed using the exact pipeline return shapes
   reused from `test_integration.py` (`real_face_available`, `real_forgery`, `real_ocr`).
   No image files, no model execution, no network.
3. **Analytic expectations first.** Expected band/score/`complete` values were derived by
   hand from the policy, then confirmed by execution before being committed as tests.
4. **Test plans fixed in advance per scenario class A–J**, boundary ticks (±1e-3 around
   every threshold), monotonicity sweeps, determinism with 100 repetitions, 12 named
   safety invariants, adversarial edge battery, 27-point band grid, and a labelled
   policy-consistency table.

## 5. Controlled policy scenario matrix (A–J)

`S=score`, `B=band`, `EVC=evidence_complete`. All scores confirmed by execution.

| ID | Evidence | Policy output (actual) |
|---|---|---|
| A1 | no evidence (`None`) | `INSUFFICIENT_EVIDENCE`, S=None, EVC=False |
| A2 | empty result dicts | `INSUFFICIENT_EVIDENCE`, S=None, EVC=False |
| B1 | only face, very strong (0.99) | `INSUFFICIENT_EVIDENCE`, S=None, EVC=False (forgery critical missing) |
| B2 | only face, medium (0.50) | `INSUFFICIENT_EVIDENCE`, S=None, EVC=False |
| B3 | only face, very weak (0.05, is_match=True) | **HIGH**, S=0.95, EVC=False — `face_mismatch` gate fires from the score (confidence 0.95); gate overrides incompleteness. The `is_match` flag does **not** drive the gate. |
| C1–C3 | only OCR (0.99 / 0.50 / 0.05) | `INSUFFICIENT_EVIDENCE`, S=None — OCR is non-critical and can never promote a missing-critical decision |
| D1 | only forgery bona fide (0.02) | `INSUFFICIENT_EVIDENCE` (face missing) |
| D2 | only forgery medium (0.40) | `INSUFFICIENT_EVIDENCE` |
| D3 | only forgery strong (0.90) | **HIGH**, S=0.90 — `forged_document_high` gate fires despite absent face |
| E1 | all strong/clean (face 0.99, forgery 0.02, OCR 0.99) | **LOW**, S=0.0135, EVC=True |
| F1 | all suspicious (face 0.05 mismatch, forgery 0.90, OCR 0.10) | **HIGH**, S=0.92, EVC=True — both gates |
| G1 | strong face + very suspicious doc | **HIGH**, S=0.37426 (gate) |
| G2 | strong face + clean doc + weak OCR | **LOW**, S=0.27676 |
| G3 | strong OCR + suspicious doc | **HIGH**, S=0.26926 (gate) |
| G4 | hard face mismatch + otherwise clean | **HIGH**, S=0.4375 (face gate) |
| I1 | criticals present, OCR step `FAILED` | **LOW**, S=0.052347, EVC=True (OCR non-critical; weights renormalised face≈0.5333/forgery≈0.4667) |
| I2 | face present, forgery step `FAILED` | `INSUFFICIENT_EVIDENCE` |
| I3 | face `UNKNOWN`, others present | `INSUFFICIENT_EVIDENCE` |
| I4 | all non-scored (`UNKNOWN`/`FAILED`/empty-text) | `INSUFFICIENT_EVIDENCE` |
| J | invalid scores (NaN/±inf/>1/negative/non-numeric/bool) | critical → record `FAILED` (`invalid_score`) → `INSUFFICIENT_EVIDENCE` or gate-HIGH; non-critical → degraded record, banded decision (§10) |

**Key behavioural findings (matrix):**
- Single-modality (face-only or OCR-only) evidence is **never** banded unless a decisive
  gate fires (B3, D3). This is the documented "no critical evidence → not a decision"
  invariant, stronger than simply refusing low scores.
- The gates override both incompleteness (B3, D3) and the weighted score (G1–G4: band
  HIGH while the score is < 0.33).

## 6. Boundary analysis (all thresholds, ±1e-3 ticks)

| Probe | Inputs (face / forgery / OCR) | Score | Band |
|---|---|---|---|
| `band_low` at 0.33 | 0.86 / 0.14 / 0.10 | 0.33 | MEDIUM (LOW requires `< 0.33`) |
| `band_low` −1e-3 | 0.861 / 0.14 / 0.10 | 0.3296 | LOW |
| `band_low` +1e-3 | 0.859 / 0.14 / 0.10 | 0.3304 | MEDIUM |
| `band_high` at 0.66 (gate-free via hog) | 0.35(hog) / 0.50 / 0.10 | 0.66 | HIGH (`>= 0.66`); no gate fired |
| `band_high` −1e-3 | 0.355(hog) / 0.50 / 0.10 | 0.658 | MEDIUM |
| `band_high` +1e-3 | 0.345(hog) / 0.50 / 0.10 | 0.662 | HIGH |
| `forged_document_high` at 0.60 | 0.9456 / 0.60 / 0.92 | 0.25176 | HIGH (gate) |
| `forged_document_high` −1e-3 | 0.9456 / 0.599 / 0.92 | 0.25141 | LOW |
| `face_mismatch` at 0.40 (arcface) | 0.40(mismatch) / 0.05 / 0.92 | 0.2775 | HIGH (gate) |
| `face_mismatch` +1e-3 | 0.401(mismatch) / 0.05 / 0.92 | 0.2771 | LOW |

- Each gate is a **documented discrete transition**: a one-tick change in the raw signal
  (score movement ≈ 0.0004) flips the *band* LOW→HIGH while the weighted score stays
  continuous and monotone. This is by design ("gate overrides weighted score").
- `band_low`/`band_high` treat the exact boundary as MEDIUM/HIGH respectively; both
  directions were probed to ±1e-3 with no off-by-one.

## 7. Monotonicity / sensitivity

Three monotonicity clauses were asserted across 95-sample sweeps (each source swept
while the other two are held constant):

| Clause | Window | Result |
|---|---|---|
| Increasing suspicious forgery signal never reduces risk | forgery 0.00→0.95 | PASS (score non-decreasing incl. across the 0.60 gate) |
| Decreasing face-match quality never reduces risk | face 0.99→0.01 | PASS |
| Degrading OCR quality never improves risk | OCR 0.99→0.01 | PASS |

- The weighted **risk_score** is monotone non-decreasing in all three risk directions by
  construction (positive weights). The **band** is non-monotone only at the two gate points,
  which are discrete high-trust overrides — documented behaviour, not a defect.
- OCR alone can never change a missing-critical decision (non-critical by policy).

## 8. Determinism

- 4 corpora (healthy, boundary, contradictory-with-gate, insufficient) × 100 runs each:
  `json.dumps(decision, sort_keys=True)` was **bit-identical** across all repetitions.
- Evidence ordering is invariant: `face, liveness, image_forgery, forgery_ml, ocr_quality`.
- Sources of variance (model stochastics, time, hashing) are absent from the engine API;
  determinism holds at the single-decision level.

## 9. The 12 safety invariants — all PASS

1. Engine never raises on malformed input (adversarial battery, §10).
2. Invalid scores are never `AVAILABLE`; booleans are not scores (F1).
3. No critical evidence → `INSUFFICIENT_EVIDENCE` unless a gate fired.
4. `INSUFFICIENT_EVIDENCE` ⇒ `risk_score is None`, never `0.0`.
5. Missing critical evidence is reported `evidence_missing`, severity `critical` (face + image_forgery), never "safe".
6. Gates fire independently of the weighted score.
7. `face_mismatch` requires confidence tier ≥ 0.70 (hog @0.55 cannot gate).
8. Single scored record per double-count group; `liveness`/`forgery_ml` never scored.
9. Liveness is a stub: always `UNAVAILABLE` / `stub_not_validated`, `risk_value() is None`.
10. `forgery_ml` is always `UNAVAILABLE` / `not_wired`, never fused (ML excluded).
11. OCR pseudo-confidences never presented as calibrated (`confidence=None`).
12. Full decision output (band, score, reasons, limitations, ordering) is reproducible.

## 10. Edge-case robustness (engine API)

Adversarial battery of **20 cases** through `build_risk_decision_dict`:

- **12 critical-source cases** (`NaN`, `±inf`, negative, >1, non-numeric string, `bool`,
  non-dict `face_details`, non-numeric/missing heuristic, non-dict `heuristic_details`):
  all **non-crashing**; result is `INSUFFICIENT_EVIDENCE` or gate-HIGH — **never LOW**.
- **8 non-critical/synthetic-shape cases** (int/list/dict `raw_text`, list `fields`,
  invalid `avg_confidence`, pipeline result as list):
  all **non-crashing**; OCR degrades to `UNAVAILABLE / no_text_extracted` and does not
  block face+forgery from producing a banded decision.
- Regression check: `face_score=True` must **not** end LOW (was: AVAILABLE 1.0 → LOW
  before F1), `heuristic_score=True` must **not** fire the forgery gate.

## 11. Band distribution over a policy grid

Fully-scored grid `face × forgery × OCR` = `{0.99,0.5,0.1} × {0.02,0.4,0.9} × {0.99,0.5,0.05}`
= 27 controlled cases. Band counts (closed-form expectation, confirmed by execution):

| Band | Count | Notes |
|---|---|---|
| LOW | 6 | face 0.99/0.5 with clean forgery; face 0.99 + medium forgery |
| MEDIUM | 6 | all face 0.5 non-gate, non-LOW combinations |
| HIGH | 15 | any forgery 0.90 (gate) or any face 0.1 (face gate) |
| INSUFFICIENT | 0 | grid is fully scored by construction |
| `evidence_complete` | True on all 27 | — |

All three decision bands are reachable within the policy.

## 12. Policy consistency (confusion-style, explicitly labelled)

This is NOT a real-world accuracy measure. Labels are **policy expectations**: for a
controlled input, the policy *must* output a given band ("the conjunction of the policy's
rules applied to the input"). 21 labelled matrix scenarios (§5) → 3 classes.

| Row label | Expected | Actual (policy band) | Result |
|---|---|---|---|
| low_risk (3) | LOW | LOW | consistent |
| high_risk (6) | HIGH | HIGH | consistent |
| medium_risk (0) | MEDIUM | — (boundary tests §6 cover MEDIUM) | consistent |
| insufficient (12) | INSUFFICIENT_EVIDENCE | INSUFFICIENT_EVIDENCE | consistent |
| **Total** | **21** | | **0 mismatches** |

## 13. Test results (regression, all suites)

| Suite | Result |
|---|---|
| Risk-engine suite (incl. route integration file) | **225 passed** (163 pre-existing + 62 new Phase 7.2 evaluation tests), 0 failures |
| Legacy service tests | 10 passed + **2 pre-existing failures** (`test_extract_fields`, `test_heatmap_no_image`) — unchanged |
| Legacy API tests | **2 pre-existing collection ERRORS** (`TestClient`/httpx 0.28.1 vs starlette 0.27.0) — environment-blocked, unchanged |
| Frontend tests | NOT RUNNABLE in current environment — vitest absent from `node_modules` and from `devDependencies` (no DOM/component test invocation possible). No frontend files were touched in Phase 7.2. |

Frontend executability is tracked as W3; the absent vitest dependency is now confirmed to
be a committed-dependency gap, not a transient environment misconfiguration.

## 14. New tests added

`backend/app/risk_engine/tests/test_phase7_evaluation.py` — **62 tests**:

- `TestPolicyMatrix` — 21-scenario matrix A–J (band + exact score + `evidence_complete`),
  parametrised with real pipeline shapes.
- `TestBoundaries` — 4 tests incl. ±1e-3 ticks on 0.33/0.66 and both gates.
- `TestMonotonicity` — 4 tests, 95 sample points per sweep.
- `TestDeterminism` — 5 tests, 100 repetitions × 4 corpora, bit-identical.
- `TestSafetyInvariants` — the 12 invariants (§9) as named tests.
- `TestEdgeRobustness` — 20-case battery (never-raises, never-LOW for critical-invalid).
- `TestBandDistribution` — closed-form 27-cell grid counts.
- `TestPolicyConsistency` — 21 labelled expectations, explicit expected-label mapping.
- `TestPhase72Findings` — regressions pinning F1–F4 (§phase-linked comments in the module).

New tests deliberately reuse real pipeline return shapes and avoid duplicating the 163
pre-existing tests; where an invariant overlaps an existing test it is asserted in one
place (this module) for the Phase 7.2 review trail.

## 15. Versions / artifacts touched (Phase 7.2)

| Artifact | Change |
|---|---|
| `backend/app/risk_engine/models/evidence.py` | F1 fix — `sanitize_score` rejects Python `bool` |
| `backend/app/risk_engine/evidence/ocr.py` | F2 fix — non-str `raw_text` → `UNAVAILABLE` (was `AttributeError`) |
| `backend/app/risk_engine/evidence/face.py` | F3 fix — non-dict `face_details` guarded at 3 sites (was `AttributeError`) |
| `backend/app/risk_engine/evidence/forgery.py` | F4 fix — non-dict `heuristic_details` guarded (was `ValueError`/`TypeError`) |
| `backend/app/risk_engine/tests/test_phase7_evaluation.py` | new (62 tests) |
| This report | new |

No policy numbers, thresholds, weights, evidence states, fusion algorithm, or reports from
prior phases were modified. `routes.py` untouched in this phase (W1 already closed).

## 16. Evaluation limitations

- **Synthetic inputs only**: all scenarios use constructed pipeline-shaped dicts; no real
  image/data distribution is represented. Everything here is *policy behaviour*, never a
  real-world accuracy figure.
- **ML deliberately excluded**: `forgery_ml` evaluated only as the static UNAVAILABLE
  interface; no EXP003 checkpoint execution (Phase 7.3 territory).
- **Single-call determinism**: determinism was verified for individual decisions; no
  multi-request concurrency or persistence test was performed.
- **Boundary arithmetic**: scores are compared at 1e-6 tolerance (engine rounds to 6 dp);
  display-level rounding could hide sub-1e-6 band-edge noise at exactly 0.33/0.66 (both
  probes landed exactly as specified).
- **Frontend not runnable** (vitest absence) — frontend regression out of reach this phase.
- **No load/performance characterisation** of fusion.

## 17. Warnings

- **W2** (carried, Phase 7.1): live-image end-to-end verification not validated (no
  `TestClient`; no image dataset; downloads forbidden).
- **W3** (carried + strengthened): DOM/component test automation unavailable; vitest is now
  confirmed absent from `devDependencies` as well as `node_modules`.
- **W4** (carried): legacy `test_services.py` 2 failures + legacy API 2 collection errors,
  both pre-existing and environment-bound (must not alter deps).
- **NEW W5**: the two decisive gates create *discrete band jumps* (LOW→HIGH for a raw-signal
  change of ≈0.0004 at forgery 0.60 / face 0.40). Intended (gate-overrides), but operational
  users near these thresholds should expect step, not gradual, band movement.

## 18. Blockers

**NEW BLOCKERS: 0.** Findings F1–F4 (below) were genuine engine-contract defects discovered
during §10; they were fixed in this phase under the approved genuine-blocker provision of the
Phase 7.2 mandate, each with a dedicated regression test, and validated to be behaviour-identical
for all valid inputs.

1. **F1 — booleans were scores.** `sanitize_score(True)` → `1.0`; `face_score=True` produced
   band **LOW** (invalid input silently converted into the safest outcome) and
   `heuristic_score=True` falsely fired `forged_document_high`. Fixed: `bool ⇒ None` →
   record `FAILED` → `INSUFFICIENT_EVIDENCE`.
2. **F2 — non-str `raw_text` crashed the engine.** `(12345 or "").strip()` raised
   `AttributeError` inside `build_ocr_evidence`, violating the engine's "never raises"
   contract (route layer was already isolated by the Phase 7.1 W1 guard). Fixed: non-str →
   `UNAVAILABLE / no_text_extracted`.
3. **F3 — non-dict `face_details` crashed** three sites (`_detection_tier`,
   `_face_present_in_both`, `build_face_evidence`). Fixed with `isinstance` guards.
4. **F4 — non-dict `heuristic_details` crashed** the UNAVAILABLE branch of
   `build_image_forgery_evidence` (`dict("zz")` → `ValueError`). Fixed with an `isinstance` guard.

## 19. Interpretation

- The policy behaves **exactly as designed**: weighted hybrid + renormalisation +
  decisive gates + insufficient-evidence rule, with every threshold probed at ±1e-3 and
  every transition explained.
- The strongest safety property is the insufficient-evidence rule extended to *all*
  missing-critical inputs: no single non-critical signal, and no partially-critical
  input, can produce a banded "safe" decision; only a decisive gate or full critical
  scoring can.
- The single genuine safety concern found (valid-but-invalid input → LOW, F1) was caused
  by Python's `bool ⊆ int` typing, not by policy intention; it is now closed and pinned.
- Gate-vs-score interplay (band jumps) is the one place where "score moves a little, band
  moves a lot"; this is deliberate high-trust behaviour, not instability.

## 20. What these results DO prove

- The current engine, exactly as shipped, satisfies its own safety invariants for the full
  adversarial input corpus tested (no crashes, no invalid→LOW, no fabricated bands).
- Fused risk is monotone in each source, deterministic to the bit across 400 repeated
  calls, and reproducible end-to-end (ordering, reasons, limitations).
- Weakest-case banding requires either both criticals scored or a decisive gate — by design
  conservative — so the engine never declares LOW without critical face+forgery evidence.
- Boundary semantics (0.33→MEDIUM inclusive of lower edge, 0.66→HIGH inclusive of lower
  edge, gates at ≥0.60 with face-gate confidence ≥0.70) are exact as coded.

## 21. What these results DO NOT prove

- They do **not** estimate real-world fraud-detection performance, accuracy, precision,
  or prevalence. "Policy-scenario consistency" ≠ "fraud detected". No claim that HIGH
  means a document is forged or LOW means a person is honest is made or implied.
- They do not validate the **face similarity measurement** itself (library- and
  calibration-dependent; flagged in evidence limitations), nor the heuristic forgery
  signal's realism, nor OCR confidence calibration.
- They do not evaluate the **ML forgery model** (untrained head / EXP003) in any capacity.
- They do not cover live network/two-image E2E, concurrency, or persistence.

## 22. Next phase

**Phase 7.3 — Held-out ML evaluation** of the EXP003 forgery checkpoint against a held-out
set with the explicit Phase-6 wiring review, incorporating: W1's residual (OCR hardening
is now complete at engine level, so W1 is fully closed), and keeping the engine's policy
untouched unless a genuine blocker demands otherwise.

---

## Final status

```
PHASE 7.2: RISK ENGINE EVALUATION COMPLETE
CONTROLLED POLICY EVALUATION: COMPLETE
SAFETY INVARIANTS: PASS
DETERMINISM: PASS
NEW BLOCKERS: 0
REMAINING WARNINGS: 4 (W2, W3 + vitest-dependency gap, W4, W5)
PHASE 5: COMPLETE
PHASE 6: COMPLETE
PHASE 7.1: COMPLETE
ML EXPERIMENTATION: CLOSED
NEXT PHASE: PHASE 7.3 — HELD-OUT ML EVALUATION
STOP.
```