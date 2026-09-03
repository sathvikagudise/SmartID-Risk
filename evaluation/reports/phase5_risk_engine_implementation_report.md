# Phase 5.2 — Risk Engine / Evidence-Fusion Layer: Implementation Report

**Status:** IMPLEMENTATION COMPLETE — READY FOR HUMAN REVIEW (see final status block)
**Date:** 2026-09-02
**Companion design:** `evaluation/reports/phase5_risk_engine_design.md` (Phase 5.1, approved)
**ML experimentation:** CLOSED — no training, no exports, no EXP001/EXP002/EXP003 artifact changes.

---

## 1. Scope

This phase implements the Phase 5.1 design as an **additive, deterministic,
explainable risk-assessment layer** on top of the existing verification pipeline.
It does NOT:

- train or run any experiment (EXP004 does not exist),
- modify EXP001/EXP002/EXP003 checkpoints, predictions, metrics, configs, or reports,
- silently replace `models/forgery_model.pkl` with the EXP003 checkpoint or vice versa,
- change the legacy decision logic (`status`, `score`, `face`, `forgery`, `ocr`, `reasons`, `heatmap`, `attention_map`),
- redesign the frontend,
- add or alter any database table or API route.

---

## 2. Files — IMPLEMENTED vs PLANNED

| Path (relative to repo root) | Role | IMPLEMENTED |
|---|---|---|
| `backend/app/risk_engine/models/evidence.py` | EvidenceRecord schema, EvidenceState (AVAILABLE/UNAVAILABLE/UNKNOWN/FAILED), score sanitization | YES |
| `backend/app/risk_engine/models/decision.py` | RiskDecision, EvidenceReason, FiredRule, RiskStatus (LOW/MEDIUM/HIGH/INSUFFICIENT_EVIDENCE) | YES |
| `backend/app/risk_engine/policies/bands.py` | RiskPolicy (dev-policy weights, band & gate thresholds), double-count groups, critical evidence ids | YES |
| `backend/app/risk_engine/evidence/base.py` | Adapter helper (`record_from_dict`, invalid-score handling) | YES |
| `backend/app/risk_engine/evidence/face.py` | run_face_match normalizer + liveness-stub normalizer | YES |
| `backend/app/risk_engine/evidence/forgery.py` | image_forgery (heuristic-only) + forgery_ml (UNAVAILABLE) + ForgeryModelEvidence interface | YES |
| `backend/app/risk_engine/evidence/ocr.py` | ocr_extract normalizer (pseudo-confidence policy) | YES |
| `backend/app/risk_engine/evidence/registry.py` | `collect_evidence(...)` — single place that instantiates adapters | YES |
| `backend/app/risk_engine/fusion/fusion.py` | Candidate B: double-count control, gates, weighted score, bands, explanations | YES |
| `backend/app/risk_engine/engine.py` | `build_risk_decision(...)` public entry point | YES |
| `backend/app/risk_engine/tests/*` | 57 unit tests (see §9) | YES |
| `backend/app/verification/routes.py` | Additive `report["risk"]` wiring | YES (+9 lines) |
| DB columns (`verifications`) | Persist risk band for history | NO — deferred to Phase 6 (documented decision) |

Only `backend/app/verification/routes.py` was modified; every other change is a new
file under `backend/app/risk_engine/`.

---

## 3. Architecture

```
backend/app/risk_engine/
    __init__.py            public exports
    engine.py              build_risk_decision()  ->  RiskDecision
    models/                EvidenceRecord, EvidenceState,
                           RiskDecision, RiskStatus, EvidenceReason, FiredRule
    evidence/  registry -> face.py, liveness (stub), forgery.py (heuristic + ML UNUSED), ocr.py
    fusion/    candidate B: gates + weighted hybrid (+ double-count guard)
    policies/  RiskPolicy (development-policy thresholds, groups, critical sources)
    tests/     conftest + 5 test modules
    verification/routes.py   (modified) adds report["risk"] = build_risk_decision(...).to_dict()
```

Evidence → fusion → decision is a pure function of the three dictionary outputs the
pipeline already produces (`run_face_match`, `analyze_image_forgery`, `extract_ocr`).
The risk engine never reads image files, never runs OCR itself, and never logs raw
OCR text, image paths, or personal information.

---

## 4. Evidence abstraction and states

`EvidenceRecord` fields (design §8.1): `id, source, metric, value (nullable),
status, confidence (nullable), verdict_low_level, detail, double_count_group,
limitations, critical, risk_orientation, provenance`.

States are exactly the Phase 5.2 set:

| State | Meaning | Fusion effect |
|---|---|---|
| `AVAILABLE` | legitimate, non-degraded signal | may be fused |
| `UNAVAILABLE` | absent by design / stub / not produced (no face library, no detected face, no OCR text, ML not wired, liveness stub) | NEVER treated as safe; counted as missing evidence |
| `UNKNOWN` | pipeline did not run / malformed result | NEVER treated as safe |
| `FAILED` | ran but raised / returned `error` / value invalid | NEVER treated as safe |

Hard rules enforced in adapters (§5 safety contracts of Phase 5.2):

1. Missing/failed/unknown evidence is never converted to "safe".
2. The untrained `forgery_model.pkl` ML head never contributes (see §5).
3. Liveness (a stub constant) is never presented as validated liveness.
4. Pseudo-confidences (regex-presence field scores like `0.8/0.0`) are recorded in
   `detail` only; the OCR record's `confidence` is `None` and flagged uncalibrated.
5. A non-finite or out-of-`[0,1]` value degrades AVAILABLE → FAILED (`invalid_score`).

Face confidence is the documented detection-tier ranking (insightface ArcFace 0.95 >
MTCNN/ArcFace 0.80 > face_recognition 0.60); it is a documented heuristic used only
for gate routing, never invented per request.

---

## 5. Forgery evidence: honesty contract

`models/forgery_model.pkl` is a ResNet-50 whose final 2-class head was **never
trained**. Consequently:

- `ml_score`, and the blended `forgery_score` (50/50 heuristic+ML) returned by the
  pipeline, are **ignored** by this engine.
- `image_forgery` evidence uses **only** `heuristic_score` (a real signal).
- `forgery_ml` is a dedicated `ForgeryModelEvidence` interface record that is always
  **UNAVAILABLE** in Phase 5.2: it documents exactly what a future explicitly-wired
  trained checkpoint (e.g. EXP003) must provide (`model_probability`, `threshold`,
  `model_identifier`, `checkpoint_hash`, `preprocessing_identifier`, `limitations`),
  but nothing is auto-loaded and no auto-wiring occurs. Fusion requires a Phase-6
  explicit integration review before this record can ever reach AVAILABLE.

---

## 6. Fusion — Candidate B (rule + evidence hybrid, design §10.3)

`fuse(records, policy)` is deterministic and pure.

1. **Double-counting control.** Evidence is bucketed by `double_count_group`
   (`selfie`, `id_image`, `ocr_pass`, `none`). At most one AVAILABLE record per group
   is selected (deterministic priority). Any additional AVAILABLE record in the same
   group is surfaced as a `double_count_blocked` reason and is **not** fused. The
   `selfie`/`id_image` groups therefore never count liveness against face or the ML
   forgery record against the heuristic forgery record.

2. **Decisive gates** (independent of the weighted score, severity `critical`):
   - `face_mismatch` — face risk contribution ≥ `gate_face_mismatch` AND face
     confidence tier ≥ `gate_face_confidence_min` (a low-tier face measurement is
     not decisive).
   - `forged_document_high` — heuristic forgery value ≥ `gate_forgery_high`.

3. **Insufficient evidence.** If a critical source (`face` or `image_forgery`) is not
   AVAILABLE and no decisive gate fired, the decision is **INSUFFICIENT_EVIDENCE**
   with `risk_score = None` (never `0.0`). This satisfies the design requirement that
   absent/error/unknown evidence must NOT masquerade as low risk.

4. **Weighted score.** Risk contributions are `risk_value()` in `[0,1]` (higher =
   riskier), combined with policy weights renormalised over whatever is AVAILABLE,
   then mapped through band thresholds: `score < band_low` → LOW; `< band_high` →
   MEDIUM; `≥ band_high` → HIGH.

Results are fully explainable: `reasons` (per-record contributions + missing-evidence
warnings + double-count blocks), `fired_rules`, `warnings`, `limitations`, and the
policy snapshot. A claim-boundary statement ("AI-assisted risk assessment … not
identity verification / document authenticity / KYC") is always included in
`limitations`.

---

## 7. Policy (development defaults, not validated)

`RiskPolicy` in `policies/bands.py` holds all fusion parameters. The shipped values
are **development-policy defaults** and are labelled as such in `policy["note"]`:
"not empirically validated, not production-certified … awaiting calibration on a
labelled hold-out set". Key values (configurable):

- weights: `face 0.40 / image_forgery 0.35 / ocr_quality 0.25` — deliberately NOT
  the legacy `0.45/0.35/0.20` blend (Phase 5.2 rule; verified by test).
- bands: `band_low 0.33`, `band_high 0.66`.
- gates: `forged_document_high 0.60`, `face_mismatch 0.60` (risk), `face_confidence_min 0.70`.
- critical sources: `face`, `image_forgery`.
- ML operating threshold is kept OUT of the policy (`ml_operating_threshold: null`).

---

## 8. API compatibility — OLD FIELD / NEW FIELD / PURPOSE

| Endpoint | Field | OLD / NEW | Purpose |
|---|---|---|---|
| `/verify/run` response | `request_id`, `db_id`, `report_path` | OLD (unchanged) | existence |
| `/verify/run` response | `report` | OLD (unchanged) | full report |
| `report["status"]`, `report["score"]` | legacy decision | OLD (unchanged) | backward compatible |
| `report["face"]["forgery"]["ocr"]["reasons"]["heatmap"]["attention_map"]` | | OLD (unchanged) | backward compatible |
| `report["risk"]` | full risk block | **NEW (additive)** | risk assessment |
| `report["risk"]["risk_score"]` | float or `null` | NEW | weighted risk in `[0,1]`; `null` ⇔ INSUFFICIENT_EVIDENCE |
| `report["risk"]["risk_band"]` | LOW / MEDIUM / HIGH / INSUFFICIENT_EVIDENCE | NEW | band label |
| `report["risk"]["evidence_complete"]` | bool | NEW | whether critical evidence was AVAILABLE |
| `report["risk"]["evidence"]` | list of EvidenceRecord dicts | NEW | per-source normalized signals (no PII, no image paths, no raw OCR text) |
| `report["risk"]["fired_rules"]` | list | NEW | decisive gates that fired |
| `report["risk"]["reasons"]` / `warnings` | lists | NEW | explainability |
| `report["risk"]["limitations"]` | list | NEW | caveats incl. claim boundary |
| `report["risk"]["policy"]` | dict | NEW | policy snapshot (dev defaults marked unvalidated) |
| `/verify/report/{id}` | stored JSON | OLD + `risk` | report file now embeds `risk` |
| `/verify/history` | | OLD (unchanged) | DB has no risk columns; persistence is a documented Phase-6 decision |

The `risk` block is computed in `routes.py` with a non-fatal try/except: if the risk
engine ever throws, `report["risk"] = None` and the legacy verification still
completes unchanged.

---

## 9. Tests

`backend/app/risk_engine/tests/` — **57 tests, all passing** with
`PYTHONPATH=backend python -m pytest backend/app/risk_engine/tests -q`.

Coverage of the 12 required scenarios:

| # | Required scenario | Test(s) |
|---|---|---|
| 1 | all evidence available | `TestAllEvidenceAvailable` |
| 2 | one evidence unavailable | `TestOneEvidenceUnavailable` |
| 3 | multiple evidence unavailable | `TestMultipleEvidenceUnavailable` |
| 4 | unknown evidence | `TestUnknownEvidence` |
| 5 | failed evidence | `TestFailedEvidence` |
| 6 | contradictory evidence | `TestContradictoryEvidence` (forged-document gate, face-mismatch gate) |
| 7 | invalid score | `TestInvalidScore` (+ evidence-level NaN/out-of-range) |
| 8 | score boundary | `TestScoreBoundary` (0.0→LOW, 1.0→HIGH) |
| 9 | insufficient evidence | `TestInsufficientEvidence` (zero + all-critical-missing) |
| 10 | deterministic repeat | `TestDeterministicRepeat` (identical `to_dict()` outputs) |
| 11 | double-counting protection | `TestDoubleCountingProtection` |
| 12 | risk-band boundary | `TestRiskBandBoundary` (LOW→MEDIUM at `band_low`, MEDIUM→HIGH at `band_high`) |

Safety tests (must NOT resolve to "safe" / must not misuse artifacts):

- missing face / missing forgery / failed forgery ⇒ **not LOW**, INSUFFICIENT_EVIDENCE.
- untrained `ml_score` and blended `forgery_score` never raise risk (idempotent vs a
  tainted result), `forgery_ml` always UNAVAILABLE.
- UNKNOWN evidence never yields LOW (risk_score stays `null`).
- stub liveness never validated; score is exactly the three AVAILABLE records.
- OCR pseudo-confidence never presented as calibrated (`confidence=None` + flag).
- claim-boundary text present in `limitations`.
- policy rejects invalid weights/bands; legacy `0.45/0.35/0.20` weights not copied.
- serialized risk-block key contract pinned (`test_api_compat.py`).

---

## 10. Validation runs

| Check | Result |
|---|---|
| `python -m compileall backend/app/risk_engine backend/app/verification/routes.py` | OK |
| `import app.verification.routes, app.risk_engine` (backend on path) | OK |
| `PYTHONPATH=backend python -m pytest backend/app/risk_engine/tests` | **57 passed** |
| `PYTHONPATH=backend python -m pytest backend/app/tests/test_services.py` | 10 passed, 2 failed (PRE-EXISTING, unrelated) |

Pre-existing environment/legacy findings (not introduced by this phase, not fixed
here):
- The venv has `httpx 0.28.1` with `fastapi 0.95.2`/`starlette 0.27.0`; `TestClient`
  API tests fail at **collection** with `TypeError: Client.__init__() got an
  unexpected keyword argument 'app'`. Environmental dependency mismatch.
- `test_services.py::test_extract_fields` and `test_heatmap_no_image` fail against
  current `ocr_extract`/heatmap code (legacy assertion drift). Both predate Phase 5.2.

---

## 11. Known stubs, limitations, and deferred items

- **Forgery ML** is UNAVAILABLE; wired only via explicit Phase-6 integration of a
  trained checkpoint (interface + hashes documented in the `forgery_ml` record).
- **Liveness** is a stub constant; represented UNAVAILABLE, never used.
- **OCR confidence** is uncalibrated tesseract output; field regex "confidences" are
  pseudo-confidences, never surfaced as calibrated.
- **Policy thresholds & weights** are development-default placeholders that MUST be
  calibrated on a labelled hold-out before production use.
- **DB persistence** (`verifications` columns, history risk band) is deferred to
  Phase 6 as a documented decision.
- **Candidate C (confidence-aware / Dempster–Shafer)** remains research-deferred per design.
- PII hygiene: `evidence.detail` stores field/bundle names and numeric scores only —
  never raw OCR text, image paths, or user identifiers.

---

## 12. How to run

```
cd <repo root>
PYTHONPATH=backend python -m pytest backend/app/risk_engine/tests -q
PYTHONPATH=backend python -m pytest backend/app/tests/test_services.py -q   # baseline (2 pre-existing failures expected)
```

---

```
PHASE 5.2:
IMPLEMENTATION READY FOR REVIEW

ML EXPERIMENTATION:
CLOSED

PHASE 5.3:
PENDING HUMAN REVIEW
```

STOP — no further automation. Phase 5.2 code, tests, and this report are complete;
no commits or pushes were made.