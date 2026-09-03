# Phase 5.3 — Risk Engine Review & Validation Report

- **Phase**: 5.3 (strict code-level and behavioral review/validation of the Phase 5.2 risk engine)
- **Date**: 2026-09-02
- **Status**: **APPROVED WITH WARNINGS** (0 BLOCKER, 4 WARNING, 3 PASS-with-note, 2 documentation observations)
- **Scope constraint honored**: No new features, no training, no EXP004, no checkpoint/experiment modification, no commits/pushes.

---

## 1. Scope & Method

Reviewed the Phase 5.2 risk-engine implementation (`backend/app/risk_engine/` plus the additive
`routes.py` wiring) against the 12-point Phase 5.3 checklist. Method:

1. Read every `risk_engine` source file and the modified `routes.py` region.
2. Re-read the approved design (`phase5_risk_engine_design.md`) §2/§8/§11/§12 and the Phase 5.2
   implementation report.
3. Verified adapter wiring against the **real** pipeline return shapes by reading
   `face_match.py`, `forgery_detection.py`, and `ocr_extract.py`, then ran the engine end-to-end
   with real-shaped dictionaries.
4. Repo-wide searches for the untrained artifact (`forgery_model.pkl`, `ml_score`, model/forgery
   probability); verified the `risk_engine` never imports a model loader.
5. Computed the real SHA-256 of the EXP003 checkpoint and compared against code + design metadata.
6. Verified Phase 4 integrity (directory listing, mtimes, `git status`, EXP004 absence).
7. Independently re-ran the full test suite and separated PASS / PRE-EXISTING FAILURE / NEW REGRESSION.
8. Categorized the 57 tests and inventoried claimed-but-missing coverage.

The engine was exercised at runtime with real-shaped pipeline outputs:
healthy pipeline, face library absent, face not detected, untrained-ML-only forgery, and a
contradictory (good face + high forgery) case. All checks passed (see §6 evidence).

---

## 2. Review Checklist Mapping (12 points)

| # | Mandate point | Result | Evidence |
|---|---|---|---|
| 1 | Evidence-state safety | **PASS** | §4 |
| 2 | Untrained model never trustworthy evidence | **PASS** | §5 |
| 3 | Liveness/OCR not presented as validated | **PASS** | §5 |
| 4 | Fusion logic (no wrap/rename, no double count, bounded, deterministic) | **PASS** | §6 |
| 5 | Policy separate from ML threshold, no overclaim | **PASS** | §7 |
| 6 | INSUFFICIENT_EVIDENCE = real state, never LOW | **PASS** | §8 |
| 7 | API contract (additive, serializable, `status` field) | **PASS with WARNING F1** | §9 |
| 8 | Test categorization + claimed-but-missing | **PASS** | §10 |
| 9 | Independent re-run, PASS / PRE-EXISTING / NEW | **PASS** | §11 |
| 10 | EXP001/2/3 + Phase-4 reports + checkpoints unchanged, no EXP004 | **PASS** | §12 |
| 11 | Docs accuracy, no overclaims | **PASS with notes** | §13 |
| 12 | Review report + findings + verdict | **COMPLETE** | this doc |

---

## 3. Artifacts under Review

- `backend/app/risk_engine/` — full package (models, evidence, fusion, policies, engine, tests).
- `backend/app/verification/routes.py` — +9 additive lines (`report["risk"]`, non-fatal try/except).
- `evaluation/reports/phase5_risk_engine_implementation_report.md` — Phase 5.2 report (doc accuracy, §13).

---

## 4. Evidence-State Safety (point 1)

Each adapter produces exactly one of `AVAILABLE / UNAVAILABLE / UNKNOWN / FAILED`, matched to the
real pipeline output, and **absence is never converted into a low/safe signal**:

- **Face (`evidence/face.py`)**: `face_score` present & in [0,1] → AVAILABLE. `"no face library
  available"` note or `face_details.{id,selfie}.num_faces == 0` → UNAVAILABLE (actual pipeline
  returns `face_score: 0.0` in these cases — verified the adapter ignores that 0.0 and uses num_faces).
  Confidence below `gate_face_confidence_min` (0.7) properly fails the `face_mismatch` gate. `error`
  key → FAILED; missing/non-dict → UNKNOWN. Invalid/out-of-range `face_score` → sanity check
  degrades to FAILED (verified `test_face_out_of_range_degrades_to_failed`, and runtime check: a
  `face_score` string or >1 cannot reach fusion).
- **Forgery (`evidence/forgery.py`)**: heuristic only. Missing `heuristic_score` → UNAVAILABLE
  (critical) — never LOW (verified `test_no_heuristic_means_unavailable`, `test_missing_forgery_cannot_be_low`).
- **OCR (`evidence/ocr.py`)**: `error` → FAILED; empty `raw_text` → UNAVAILABLE; text present →
  AVAILABLE with `confidence=None` (uncalibrated by design).
- **Liveness**: always UNAVAILABLE (stub documented, never validated, never fused).
- **Contradictory evidence is deterministic and conservative**: good face + high forgery → HIGH gate
  (`forged_document_high`); high-confidence face mismatch → HIGH (`face_mismatch`); a *low-confidence*
  mismatch is deliberately not decisive (direction tested by
  `test_unconfident_face_mismatch_is_not_decisive`).

**VERDICT: PASS.** No code path converts any non-AVAILABLE state into a low/verified signal.

---

## 5. Untrained-Model Containment, Liveness & OCR Honesty (points 2, 3)

### 5.1 `forgery_model.pkl` / `ml_score` (point 2)

Repo-wide search (`forgery_model.pkl`, `ml_score`, `model_probab`, `forgery_probab`, `probability`)
within `backend/app/risk_engine/` returns **zero model loads**: no `pickle`, no `load_state_dict`,
no `joblib` anywhere in the package. The only `ml_score` references are documentation strings and
`detail["ml_score_ignored"]` (a debugging mirror). The untrained `ml_score` and the blended legacy
`forgery_score` are **never** used as evidence or inside the fused score:

- Legacy `forgery_detection.py` still blends `forgery_score = 0.5*heuristic + 0.5*ml` (pre-existing,
  out of Phase 5.3 scope) — but the risk engine reads only `heuristic_score`, verified by:
  - static reading (`evidence/forgery.py:90` uses only `heuristic_score`, `forgery_score`/`ml_score`
    appear only as `*_ignored` detail fields);
  - live run: `{"forgery_score":0.99,"ml_score":0.99,"ml_note":"untrained..."}` + clean face/OCR →
    `image_forgery` = **UNAVAILABLE**, overall `INSUFFICIENT_EVIDENCE`;
  - tests `test_ml_score_and_blended_score_ignored`, `test_untrained_ml_score_does_not_increase_risk`,
    `test_risk_score_unchanged_by_presenting_untrained_score`.
- `ForgeryModelEvidence` is metadata-only and always `UNAVAILABLE` until an explicit Phase-6 wiring.
- The placeholder artifact itself: `pickle.load(models/forgery_model.pkl)` → dict with
  `note: "ResNet-50 with ImageNet V2 pretrained weights + untrained 2-class head..."` — confirmed untrained.

**VERDICT: PASS — containment is complete at the risk-engine boundary.**

### 5.2 Liveness & OCR calibration (point 3)

- Liveness stub is rendered UNAVAILABLE (never fused) and the module docstring + limitations say
  "Liveness component is a stub and is not used for risk assessment." No validated-liveness claim.
- OCR: per-field `confidence` (regex-presence `0.8/0.0`) is stored in `detail` only; the record's
  `confidence` is `None`; limitations state "Average OCR confidence is uncalibrated (tesseract)..."
  and "Per-field pseudo-confidences ... never presented as calibrated." The averaged `avg_confidence`
  is used as a study-quality signal with weight 0.25 and never described as a probability.

**VERDICT: PASS.**

---

## 6. Fusion Logic (point 4)

Reviewed `fusion/fusion.py` (Candidate B per design §9):

- **No wrap/rename of legacy weights**: legacy 0.45/0.35/0.20 remain untouched in `routes.py`
  (`final_score`); the engine uses its own weights `{face:0.40, image_forgery:0.35, ocr_quality:0.25}`
  inside a policy object, and `test_legacy_weights_not_copied` asserts they are not the legacy set.
- **No double-counting**: group keys (`face_group`, `id_image_group`, `ocr_group`) guarantee one
  record per group; `forgery_ml` (ID-image group) can never stack with the heuristic `image_forgery`
  record. `test_one_record_per_group_only` covers, and the design's §8.2 weighted-vote intent is
  honoured (single-count groups).
- **Unavailable evidence never lowers risk**: weighted score only over complete/AVAILABLE groups;
  unavailable/unknown/failed groups carry a 0 contribution while still gating completeness. Confirmed
  at runtime (`ocr_missing_still_scoreable`, `test_unknown_face_is_insufficient`,
  `test_failed_forgery_is_insufficient`).
- **Invalid scores rejected**: `sanitize_score` (non-numeric or out-of-range → None → FAILED/
  UNKNOWN); fusion rejects policies with invalid weights/bands (`TestPolicyValidation`).
- **Deterministic**: pure functions, stable ordering, no set iteration; runtime re-run produced
  byte-identical dicts (`d1 == d2` True).
- **Bounded**: risk_score ∈ [0,1] (weighted convex combination of sanitized values; verified with
  perfect-low/perfect-high and boundary tests); gates only raise to HIGH.

Runtime behavioral checks (real-shaped dictionaries) — all passed:
healthy → LOW 0.13 (all AVAILABLE except liveness/forgery_ml UNAVAILABLE); face-lib-absent →
INSUFFICIENT_EVIDENCE score None; face-not-detected (pipeline `face_score=0.0`) → UNAVAILABLE +
INSUFFICIENT_EVIDENCE; untrained-ML-only forgery → UNAVAILABLE + INSUFFICIENT_EVIDENCE;
contradictory face+forgery → HIGH with `forged_document_high` gate.

**VERDICT: PASS.**

---

## 7. Policy vs ML Threshold Separation (point 5)

- Band boundaries (`band_low=0.33`, `band_high=0.66`) live in the `RiskPolicy`.
- The ML operating threshold (design-frozen **0.435**) is MODEL property, `ml_operating_threshold`
  field, currently `null` because no ML model is wired; gates (`forged_document_high`, `face_mismatch`,
  both 0.6) are policy gates distinct from both the bands and the ML threshold.
- The serialized `policy.note` is explicit: *"DEVELOPMENT-POLICY DEFAULTS - not empirically
  validated, not production-certified..."*. No calibration claim anywhere.

**VERDICT: PASS.**

---

## 8. INSUFFICIENT_EVIDENCE Semantics (point 6)

Zero evidence, all-critical-missing, only-unavailable / only-unknown / failed evidence → band
`INSUFFICIENT_EVIDENCE` with `risk_score = None` (JSON `null`), `evidence_complete=false`. It is a
real operational state: distinct from LOW and never surfaced as a low-risk verdict
(`test_insufficient_has_null_score_not_zero`, `test_zero_evidence`, `test_all_critical_missing`,
`test_unknown_face_never_low`). Design §12's "no new transport-level 4xx; state lives in payload"
is respected — the state is carried in the payload band.

**VERDICT: PASS.**

---

## 9. API Contract & Serialization (point 7) — WARNING F1

Live-verified `RiskDecision.to_dict()` round-trips cleanly through `json.dumps` (no numpy/pathlib/
sets); order-stable; evidence records expose `{id, source, metric, value|null, status, confidence,
verdict_low_level, detail}`; `reasons` are `{code, evidence_id, message, severity}`; `warnings`
derived from warning-severity reasons; legacy five top-level keys untouched (additive).

**F1 (WARNING) — `status` missing from the risk block per the Phase 5.3 field list.**
`to_dict()` emits `{risk_score, risk_band, evidence_complete, evidence, fired_rules, policy,
reasons, limitations, warnings}` — the *approved* design §12 contract is
`{risk_score, risk_band, evidence_complete, evidence, fired_rules, policy, warnings}`, which also
excludes a top-level `status` (design §11.1: binary `status` stays at the legacy top level). The
implementation is a **superset** of §12 (adds `reasons`, `limitations`) but omits the `status` key
expected by this review's field list. This is a documentation/contract ambiguity between the two
governing documents, **not a functional gap**: per-record `status` is present, and the decision
state is fully expressed by `risk_band` (incl. `INSUFFICIENT_EVIDENCE`). Runtime check:
`"status" in risk_dict` → `False`.
**Remediation (future phase, not during review):** either add a top-level `status` mirroring
`risk_band`, or amend the Phase 5.3 field list / design §12 to state explicitly that `status`
remains top-level-only. Either way the contract must be written down in one place.

---

## 10. Test Coverage — Categorization & Claimed-but-Missing (point 8)

Independent `--collect-only` inventory of all 57 tests, categorized:

| Category | Class/File | Count |
|---|---|---|
| Evidence-state | `test_evidence.py` (face 8, liveness 1, forgery 6, ocr 4) | 19 |
| Fusion | `test_fusion.py` fusion/gate/invalid-score/boundary/insufficient/determinism/double-count | 23 |
| Policy/risk-band | `TestRiskBandBoundary` (4) + `TestPolicyValidation` (2) | 6 |
| Safety | `test_safety.py` | 10 |
| API/route (dict-shape only) | `test_api_compat.py` (`TestRiskBlockShape` 4 + `TestOldFieldsPreserved` 1) | 5 |
| Determinism | `TestDeterministicRepeat` (2) | 2 |
| Regression/legacy | `TestOldFieldsPreserved` (1) + `TestRiskBlendNeverUsed` (1) | 2 |

File totals 19+23+10+5 = **57** ✓

**Claimed-but-missing / weak tests (disclosed; no new tests added per stay-review-scope):**
1. **No endpoint-level (TestClient) test** of `report["risk"]` wiring — categorically blocked by the
   pre-existing httpx 0.28.1 / starlette 0.27.0 `TestClient(app=)` collection error (§11). Remediation:
   pin fastapi/starlette/httpx to a compatible set, then add one route test.
2. **`TestOldFieldsPreserved` is weak/trivial** — asserts five keys exist in a hand-built synthetic
   report dict; does not exercise `run_verification` or assert the additive insertion itself.
3. Minor: no non-dict garbage-input tests (engine guards with `isinstance`, verified in `base.py`
   and at runtime, but unasserted); no `json.dumps` round-trip assertion in the suite (verified
   manually here — §9); no monotonicity property test (raising one AVAILABLE signal never lowers
   the score).

**VERDICT: PASS with disclosed gaps** (all minor or pre-existing-environment-blocked).

---

## 11. Independent Re-run (point 9)

Fresh run, TH-clean, from repo root with `PYTHONPATH=backend`:

| Suite | Result | Classification |
|---|---|---|
| `backend/app/risk_engine/tests` | **57 passed** | PASS |
| `backend/app/tests/test_services.py` | 10 passed / 2 failed | 2 PRE-EXISTING FAILURES |
| `backend/app/tests/test_verification.py` + `test_auth.py` | 0 collected / 2 errors | PRE-EXISTING env break |

PRE-EXISTING FAILURE details (modules untouched by Phase 5.2 — `git diff` shows only `routes.py`
modified):
- `test_extract_fields`: expects `fields["name"]["value"] == "John Doe"`; real regex yields
  `"John Doe\nDOB"` (multi-line greediness) — legacy regex/tests drift in `ocr_extract.py`.
- `test_heatmap_no_image`: expects `hm["method"] in ("gradcam","simulated")`; code returns
  `"forgery_ensemble"` — legacy test drift in `explainability.py`.
- API suites fail at **collection** in the venv (`httpx 0.28.1` removed `Client(app=)` used by
  `starlette 0.27.0` `TestClient`); unrelated to Phase 5.2.

**NEW REGRESSION: none.**

---

## 12. Phase 4 Integrity & No EXP004 (point 10)

- `find experiments models -newermt "2026-09-02"` → no files modified this phase/session.
- EXP003 checkpoint real SHA-256 = `e7b3a5c5...df3f8` = design-doc-cited value ⇒ frozen artifact
  unchanged. EXP001/EXP002 result/report mtimes all 2026-09-01 (Phase-4 era), untouched today.
- **EXP004 was NOT created or run**: no results directory exists; no training executed; only a stale
  pre-Phase-4 planning stub `experiments/configs/EXP004_efficientnet_b2.json` (mtime 08-28) remains
  alongside EXP005/006 stubs — planning leftovers, not an experiment (left untouched per scope).
- Phase-4 reports unchanged today; today's only writes: `risk_engine/` (new), `routes.py` (+9),
  implementation report, review report, sample images.

**VERDICT: PASS.**

---

## 13. Documentation Accuracy (point 11)

Checked the Phase 5.2 implementation report against code + runtime:
- "57 tests pass" ✓ re-verified; "routes additive +9 lines" ✓; "legacy decision untouched" ✓
  (routes L99-105 byte-identical to pre-Phase update); "forgery engine uses heuristic only" ✓;
  "no EXP004" ✓.
- OBSERVED / IMPLEMENTED / TESTED / PROPOSED / NOT VALIDATED distinctions are respected: policy note
  labels dev-defaults "not empirically validated"; fusion limitations carry the claim-boundary footer
  ("...does not constitute identity verification, cannot certify that a document is authentic...");
  no production-fraud, calibrated-probability, or identity-authenticity overclaims found.

**F2 (WARNING) — wrong embedded checkpoint hash.**
`ForgeryModelEvidence.not_wired()` sets `checkpoint_hash="e7b3ee26c9a1f5fc6517d0a9a4a800e0"`
(32-hex, not a SHA-256). The real SHA-256 of the only existing EXP003 artifact
(`EXP003_GPU_resnet18_224_safeaug/best_checkpoint.pt`) is `e7b3a5c5...df3f8` and matches the design
doc. The embedded literal matches neither. Metadata only — never consumed by fusion — but it is
factually incorrect code documentation and would mislead any Phase-6 wiring review.
**Remediation:** replace the literal with `e7b3a5c52bfa3a16794b1e3c7582d166f773cd5f2a8ba6b48161cafc288df3f8`
during a maintenance pass (not during this review).

**F3 (WARNING) — dead `heuristic_verdict` key.**
`build_image_forgery_evidence` reads `forgery_result.get("heuristic_verdict")` (forgery.py:108), but
real `analyze_image_forgery` emits `verdict`, never `heuristic_verdict` → `verdict_low_level` is
always None in the real path (harmless; no scoring impact). Rename to `verdict` in a maintenance pass.

**F5 (OBSERVATION) — state-name drift.** Design §11/§12 sketched lowercase three-state
`{available, absent, error}`; implementation (per the Phase 5.2 instruction) exposes uppercase
four-state `{AVAILABLE, UNAVAILABLE, UNKNOWN, FAILED}`. Behavior is governed by the Phase 5.2
mandate; the contract docs should be harmonized to the four-state vocabulary.

**F7 (OBSERVATION) — `detail["details"]` stringification.** The heuristic sub-signal dict is
stringified and truncated to 500 chars into `detail`. This adds no new exposure beyond the legacy
`report["forgery"]["details"]` already persisted; fine to keep, but note for the future.

---

## 14. Findings Register

| ID | Classification | Summary | Impact |
|---|---|---|---|
| F1 | **WARNING** | risk block has no top-level `status` (approved design §12 also omits it; review field list includes it) | Contract-doc ambiguity; zero functional defect |
| F2 | **WARNING** | embedded `checkpoint_hash` ≠ real artifact SHA-256 (metadata only) | Incorrect code documentation |
| F3 | **WARNING** | `heuristic_verdict` key mismatch → `verdict_low_level` always None in real path | Dead field; no scoring impact |
| F4 | **WARNING** | `TestOldFieldsPreserved` weak/trivial + no endpoint-level risk test (env-blocked) | Coverage gap, disclosed |
| F5 | OBSERVATION | state vocabulary naming drift vs design sketch | Doc harmonization |
| F7 | OBSERVATION | stringified/truncated details in `detail` | Acceptable; no PII added |
| F8 | **PASS** | policy dev-defaults labeled not-validated; `ml_operating_threshold: null` | — |

BLOCKERs: **none.**

---

## 15. Verdict & Next Steps

The Phase 5.2 risk engine is safe to proceed with — pass the blocker by the design's intent,
from the approved design (additive `report["risk"]`), deterministic, bounded, evidence-state-honest,
and fully contained from the untrained forgery model. All findings are documentation/coverage level;
none affect risk computation.

**Recommended actions before Phase 6 (human-owner, outside this review):**
1. Resolve F1 (`status` field contract) by amending the field list or design §12.
2. Correct F2/F3 literals in `evidence/forgery.py` during a maintenance pass.
3. Pin fastapi/starlette/httpx and add an endpoint-level risk test (F4).

```
PHASE 5.3: REVIEW COMPLETE
RISK ENGINE: APPROVED WITH WARNINGS
ML EXPERIMENTATION: CLOSED
NEXT STEP: PENDING HUMAN REVIEW
```

---
*This is an internal evaluation artifact for the software-design conversation. It does not reflect
the views of any external organization and contains no production data.*