# SmartID Risk — Architecture Documentation

**Date:** 2026-09-02
**Status:** Complete

---

## 1. System Overview

SmartID Risk is a merchant onboarding risk engine that detects identity/document anomalies
and produces explainable risk evidence. It extends an existing identity verification
pipeline (face matching, forgery heuristics, OCR) with a deterministic, explainable
risk-assessment layer.

The system is defense-oriented, uncertainty-aware, and evidence-driven. It never silently
treats missing evidence as safe.

---

## 2. Architecture Layers

```
Layer 1: INPUT
    ID document image + selfie photo
         │
         ▼
Layer 2: VERIFICATION PIPELINE (existing Smart ID)
    ├── Face Matching (ArcFace / MTCNN / face_recognition)
    │   Returns: face_score, cosine similarity, detection method
    ├── Forgery Detection (heuristics only for risk engine)
    │   ELA, SIFT copy-move, Laplacian blur, noise, edge analysis
    │   Returns: heuristic_score, verdict (authentic/suspicious/forged)
    └── OCR Extraction (CRAFT + CRNN / Tesseract fallback)
        Returns: raw_text, avg_confidence, per-field values
         │
         │  Three result dicts — reused, never recomputed
         ▼
Layer 3: EVIDENCE ADAPTERS
    Five EvidenceRecord objects, each with a state:
    ├── face            → AVAILABLE (when face detected)
    ├── liveness        → UNAVAILABLE (stub; never measured)
    ├── image_forgery   → AVAILABLE (heuristic only)
    ├── forgery_ml      → UNAVAILABLE (model not wired)
    └── ocr_quality     → AVAILABLE (when OCR produces text)
         │
         │  State rules:
         │  - AVAILABLE: legitimate signal produced
         │  - UNAVAILABLE: not produced (no library, stub, unwired model)
         │  - UNKNOWN: pipeline did not run / malformed result
         │  - FAILED: ran but raised / returned error
         │
         ▼
Layer 4: RISK ENGINE / FUSION
    ├── Double-counting control
    │   Groups: selfie, id_image, ocr_pass
    │   At most one AVAILABLE record per group is fused
    ├── Decisive gates (override weighted score)
    │   - forged_document_high: heuristic forgery ≥ 0.60 → HIGH
    │   - face_mismatch: (1 − face_score) ≥ 0.60 AND confidence ≥ 0.70 → HIGH
    ├── Weighted score (over AVAILABLE records, renormalized)
    │   face: 0.40, image_forgery: 0.35, ocr_quality: 0.25
    ├── Band thresholds
    │   LOW: score < 0.33
    │   MEDIUM: 0.33 ≤ score < 0.66
    │   HIGH: score ≥ 0.66
    └── INSUFFICIENT_EVIDENCE rule
        Critical source not AVAILABLE and no gate fired → score None, never LOW
         │
         ▼
Layer 5: RISK DECISION OUTPUT
    RiskDecision:
    ├── risk_score: float [0,1] | None
    ├── risk_band: LOW | MEDIUM | HIGH | INSUFFICIENT_EVIDENCE
    ├── status: mirrors risk_band
    ├── evidence: 5 EvidenceRecords (states + values + limitations)
    ├── reasons: evidence-based explanations
    ├── warnings: missing-evidence callouts
    ├── limitations: claim boundaries
    ├── fired_rules: which gates triggered
    └── policy: snapshot of the active policy
         │
         ▼
Layer 6: PRESENTATION
    ├── Backend API: additive report["risk"] block
    ├── Frontend RiskDashboard: band, score, explainability
    └── Legacy decision preserved (final_score, status verified/rejected)
```

---

## 3. Evidence Flow

### 3.1 Face Evidence

| Pipeline output | Adapter behavior | Risk-engine state |
|----------------|-----------------|-------------------|
| face_score in [0,1], both faces detected | AVAILABLE; value = face_score | Fused (weight 0.40) |
| No face library installed | UNAVAILABLE (ignores pipeline's face_score=0.0) | Missing; INSUFFICIENT if no gate |
| Face not detected (num_faces=0) | UNAVAILABLE (ignores pipeline's face_score=0.0) | Missing; INSUFFICIENT if no gate |
| error key present | FAILED | Missing; INSUFFICIENT if no gate |
| Missing/not a dict | UNKNOWN | Missing; INSUFFICIENT if no gate |
| Non-finite or out-of-[0,1] | FAILED (invalid_score) | Missing; INSUFFICIENT if no gate |

Face confidence tiers (gate routing only, not calibrated probabilities):
- insightface_arcface: 0.95
- mtcnn_arcface: 0.80
- face_recognition: 0.60

### 3.2 Forgery Evidence (Heuristic Only)

| Pipeline output | Adapter behavior | Risk-engine state |
|----------------|-----------------|-------------------|
| heuristic_score present and valid | AVAILABLE; value = heuristic_score | Fused (weight 0.35) |
| heuristic_score absent | UNAVAILABLE (critical) | Missing; INSUFFICIENT if no gate |
| error key present | FAILED | Missing; INSUFFICIENT if no gate |

The blended `forgery_score` (0.5 × heuristic + 0.5 × ml) from the legacy pipeline is
ignored. The untrained `ml_score` is ignored. Only `heuristic_score` is used.

### 3.3 Forgery ML Evidence (Currently Excluded)

`forgery_ml` is always UNAVAILABLE (`not_wired`). The `ForgeryModelEvidence` interface
documents what a future trained checkpoint must provide:
- `model_probability` (softmax output)
- `threshold` (0.435 for EXP003)
- `model_identifier` (EXP003)
- `checkpoint_hash` (SHA-256)
- `preprocessing_identifier` (pp_v1|size224|augnone)

EXP003 is NOT auto-loaded. Integration requires an explicit Phase 6+ review.

### 3.4 OCR Evidence

| Pipeline output | Adapter behavior | Risk-engine state |
|----------------|-----------------|-------------------|
| raw_text non-empty | AVAILABLE; value = avg_confidence | Fused (weight 0.25); confidence=None (uncalibrated) |
| raw_text empty | UNAVAILABLE | Non-critical; does not block band |
| error key present | FAILED | Non-critical; does not block band |

OCR per-field pseudo-confidences (regex-presence 0.8/0.0) are kept in `detail` only;
the record's `confidence` is None. Never presented as calibrated.

### 3.5 Liveness Evidence

Always UNAVAILABLE (`stub_not_validated`). The pipeline returns a constant
`{"liveness_score": 0.8, "liveness_note": "stub"}`. The adapter ignores this and
marks the record UNAVAILABLE. Never fused.

---

## 4. Fusion Rules

### 4.1 Double-Counting Control

Evidence is bucketed by `double_count_group`:
- `selfie`: face (priority), liveness
- `id_image`: image_forgery (priority), forgery_ml
- `ocr_pass`: ocr_quality

At most one AVAILABLE record per group is selected for scoring. Any additional
AVAILABLE record in the same group is surfaced as a `double_count_blocked` reason
and is NOT fused.

This prevents:
- Liveness (a stub) from counting against face
- forgery_ml (if wired) from stacking with heuristic forgery

### 4.2 Decisive Gates

Gates fire independently of the weighted score and can override both the score
and the completeness rule:

| Gate | Condition | Effect |
|------|-----------|--------|
| `forged_document_high` | heuristic forgery ≥ 0.60 | Band → HIGH |
| `face_mismatch` | (1 − face_score) ≥ 0.60 AND confidence tier ≥ 0.70 | Band → HIGH |

A gate fires even when critical evidence is missing (e.g., face-only strong mismatch
→ HIGH despite no forgery evidence).

### 4.3 INSUFFICIENT_EVIDENCE

If a critical source (`face` or `image_forgery`) is not AVAILABLE and no decisive
gate fired, the decision is INSUFFICIENT_EVIDENCE with `risk_score = None` (never 0.0).

This satisfies the requirement that absent/error/unknown evidence must not masquerade
as low risk.

### 4.4 Weighted Score

Risk contributions are `risk_value()` in [0,1] (higher = riskier), combined with
policy weights renormalized over AVAILABLE records only, then mapped through band
thresholds.

Unavailable/unknown/failed groups carry a 0 contribution while still gating
completeness (they don't count toward the score but they do trigger INSUFFICIENT
when critical).

---

## 5. Safety Invariants

1. Engine never raises on malformed input.
2. Invalid scores are never AVAILABLE; booleans are not scores.
3. No critical evidence → INSUFFICIENT_EVIDENCE unless a gate fired.
4. INSUFFICIENT_EVIDENCE ⇒ risk_score is None, never 0.0.
5. Missing critical evidence is reported as evidence_missing, severity critical, never "safe."
6. Gates fire independently of the weighted score.
7. face_mismatch requires confidence tier ≥ 0.70 (hog @0.55 cannot gate).
8. Single scored record per double-count group.
9. Liveness is always UNAVAILABLE / stub_not_validated.
10. forgery_ml is always UNAVAILABLE / not_wired.
11. OCR pseudo-confidences never presented as calibrated.
12. Full decision output is reproducible (bit-identical across runs).

---

## 6. What the Risk Engine Does NOT Do

- It does NOT execute any ML model (EXP003 is not loaded).
- It does NOT read image files.
- It does NOT run OCR itself.
- It does NOT produce calibrated probabilities (risk_score is a policy score).
- It does NOT replace the legacy verification decision.
- The legacy "Verified"/"Confidence %" banner on the results page is preserved from the
  original heuristic pipeline (by design, additive). It is NOT the AI risk assessment;
  reviewers should read the separate Risk Dashboard for the authoritative risk view.
- It does NOT make or recommend accept/reject decisions (triage aid only).
- It does NOT claim identity verification, document authenticity, or KYC compliance.

---

## 7. Experimental ML Path (Not Production-Safe)

The EXP003 forgery classifier (ResNet-18, 224x224, aug=none, threshold 0.435)
was evaluated on the FantasyID held-out splits. The model showed strong validation
performance (ROC-AUC 0.9906) but failed on card-disjoint generalization
(ROC-AUC 0.4386, below chance). The `forgery_ml` evidence record is therefore
permanently UNAVAILABLE in the current architecture. This is a deliberate design
decision: integrating an unsupported model into the production risk path would
not be justified.

---

## References

- Phase 5.1 design: `evaluation/reports/phase5_risk_engine_design.md`
- Phase 5.2 implementation: `evaluation/reports/phase5_risk_engine_implementation_report.md`
- Phase 5.3 review: `evaluation/reports/phase5_risk_engine_review.md`
- Phase 5.4 integration: `evaluation/reports/phase5_risk_engine_integration_report.md`
- Phase 5.5 scenario validation: `evaluation/reports/phase5_risk_engine_scenario_validation_report.md`
- Phase 7.2 evaluation: `evaluation/reports/phase7_risk_engine_evaluation_report.md`
- Phase 7.5 reproducibility: `evaluation/reports/phase7_reproducibility_audit_report.md`
