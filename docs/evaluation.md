# SmartID Risk — Evaluation Documentation

**Date:** 2026-09-02
**Status:** Complete

---

## 1. Evaluation Overview

SmartID Risk has been evaluated across five dimensions:

| Dimension | Phase | What was tested | Result |
|-----------|-------|----------------|--------|
| System integration | 7.1 | End-to-end route, frontend, API contract | Complete |
| Risk engine policy | 7.2 | Fusion, gates, determinism, safety, edge cases | Complete |
| Held-out ML | 7.3 | EXP003 on frozen unseen-card test | Complete (poor generalization) |
| FP cost analysis | 7.4 | Hypothetical operational cost of ML FP | Complete (hypothetical only) |
| Reproducibility | 7.5 | Can results be independently reproduced? | Complete |

---

## 2. System Integration Testing (Phase 7.1)

**What was tested:** The real `POST /verify/run` path through the risk engine,
frontend RiskDashboard rendering, API contract validation, PII exclusion, and
legacy response preservation.

**Results:**

| Suite | Result |
|-------|--------|
| Risk engine (all) | 163 passed |
| Legacy services | 10 passed, 2 pre-existing failures |
| API route/auth | 2 pre-existing collection errors (env-blocked) |
| Frontend RiskDashboard | 17 passed |
| Frontend ErrorUX | 15 passed |
| Frontend typecheck | PASS |
| Frontend build | PASS |

**What it proves:** The risk engine integrates correctly with the real pipeline,
frontend renders all states correctly, legacy behavior is preserved.

**What it does NOT prove:** Real-world accuracy with live images; production
deployment readiness.

---

## 3. Risk Engine Controlled Evaluation (Phase 7.2)

**What was tested:** 21 policy scenarios (A–J), 12 safety invariants, boundary
analysis (±1e-3 around all thresholds), monotonicity sweeps, determinism
(100 repetitions × 4 corpora), adversarial edge cases (20 cases), band
distribution grid (27 cases), and policy consistency.

### 3.1 Policy Scenario Matrix

| Scenario | Evidence | Expected | Actual | Pass |
|----------|----------|----------|--------|------|
| A1 | No evidence | INSUFFICIENT, None | INSUFFICIENT, None | PASS |
| A2 | Empty dicts | INSUFFICIENT, None | INSUFFICIENT, None | PASS |
| B1 | Only face (0.99) | INSUFFICIENT (forgery missing) | INSUFFICIENT, None | PASS |
| B3 | Only weak face (0.05) | HIGH (face gate) | HIGH, 0.95 | PASS |
| D3 | Only strong forgery (0.90) | HIGH (forgery gate) | HIGH, 0.90 | PASS |
| E1 | All strong/clean | LOW | LOW, 0.0135 | PASS |
| F1 | All suspicious | HIGH (both gates) | HIGH, 0.92 | PASS |
| I1 | Critical present, OCR FAILED | LOW | LOW, 0.052 | PASS |

### 3.2 Safety Invariants (All 12 PASS)

1. Never raises on malformed input.
2. Invalid scores never AVAILABLE.
3. No critical evidence → INSUFFICIENT unless gate fired.
4. INSUFFICIENT ⇒ score None, never 0.0.
5. Missing critical reported as evidence_missing, severity critical, never "safe."
6. Gates fire independently of weighted score.
7. face_mismatch requires confidence ≥ 0.70.
8. Single scored record per double-count group.
9. Liveness always UNAVAILABLE.
10. forgery_ml always UNAVAILABLE.
11. OCR pseudo-confidences never calibrated.
12. Full output reproducible.

### 3.3 Determinism

4 corpora × 100 repetitions: bit-identical JSON across all runs.

### 3.4 Edge-Case Robustness

20 adversarial cases (NaN, ±inf, negative, >1, non-numeric, bool, non-dict):
never crashes, never produces LOW.

**What it proves:** The risk engine is policy-correct, deterministic, and safe
under all tested conditions.

**What it does NOT prove:** Real-world fraud detection accuracy (requires
production ground truth, not available).

---

## 4. Held-Out ML Evaluation (Phase 7.3)

**What was tested:** Frozen EXP003 (ResNet-18, 224x224, aug=none, threshold 0.435)
on the frozen FantasyID splits. 4-way unseen-card reproducibility verified.

### 4.1 EXP003 Configuration

| Parameter | Value |
|-----------|-------|
| Architecture | ResNet-18, ImageNet pretrained |
| Image size | 224 × 224 |
| Augmentation | none (resize + crop only) |
| Threshold | 0.435 (max-F1 on validation) |
| Epochs | 20 (best at 19) |
| Device | CPU (torch 2.2.2+cpu) |

### 4.2 Results

| Metric | Validation (378) | Unseen Card (752) | Delta |
|--------|------------------|-------------------|-------|
| ROC-AUC | 0.9906 | **0.4386** | -0.552 |
| PR-AUC | 0.9953 | 0.6042 | -0.391 |
| F1 | 0.9661 | 0.5801 | -0.386 |
| Precision | 0.9719 | 0.5507 | -0.421 |
| Recall | 0.9603 | 0.6128 | -0.348 |
| FPR | 0.0556 | **0.7533** | +0.698 |
| FNR | 0.0397 | 0.3872 | +0.348 |

**Unseen-card confusion matrix:**

|  | Predicted BONAFIDE | Predicted FORGED |
|--|-------------------|-----------------|
| Actual BONAFIDE | 74 (TN) | 226 (FP) |
| Actual FORGED | 175 (FN) | 277 (TP) |

### 4.3 Key Findings

- **Validation performance is strong** (ROC-AUC 0.9906) — the model fits the training
  distribution well.
- **Unseen-card generalization fails** (ROC-AUC 0.4386, below chance 0.5).
- **75.3% of unseen bonafide are misclassified as forged** — the dominant error mode.
- **Face attacks detected well** (recall 0.95); **text attacks weak** (recall 0.44).
- Unseen bonafide median P(FORGED) = 0.847 — consistent with a domain-shift /
  shortcut-learning interpretation of the failure (a hypothesis, not a proven mechanism).
- Changing resolution (128→224) and augmentation (safe→none) did not solve generalization.

### 4.4 Reproducibility

4 independent evaluation runs (stored, stored-repro, mine-run1, mine-run2):
0 prediction mismatches on unseen-card test.

**What it proves:** EXP003 does NOT generalize to unseen card identities.
The model is NOT production-ready.

**What it does NOT prove:** That all ResNet-18 models on this dataset would
fail (architecture + training procedure may differ).

---

## 5. False-Positive Cost Analysis (Phase 7.4)

### 5.1 Current Architecture

| Evidence source | Weight | Status | Contribution |
|----------------|-------:|--------|-------------|
| face | 0.40 | AVAILABLE | Cosine similarity |
| image_forgery | 0.35 | AVAILABLE | Heuristic only |
| ocr_quality | 0.25 | AVAILABLE | Avg confidence |
| **forgery_ml** | **—** | **UNAVAILABLE** | **None** |
| liveness | — | UNAVAILABLE | None |

**Current operational ML FP cost = $0.** The ML model is not wired in.

### 5.2 Hypothetical Cost (If ML Were Wired In)

| Parameter | Value | Type |
|-----------|-------|------|
| Monthly attempts | 10,000 | Hypothetical |
| Legitimate proportion | 80% | Hypothetical |
| FPR | 75.3% | Observed (Phase 7.3) |
| ML false positives | 6,026 | Calculated |
| FP review cost range | $180K–$512K/month | Hypothetical sensitivity |

All cost figures are hypothetical sensitivity analysis under stated assumptions.
They are NOT actual business costs. They are NOT presented as production estimates.

**What it proves:** IF the model were wired in, the operational cost would be
substantial. The architecture correctly keeps it excluded.

**What it does NOT prove:** Any specific business cost (all assumptions are
hypothetical and sensitivity-dependent).

---

## 6. Reproducibility Audit (Phase 7.5)

### 6.1 Classification Summary

| Result | Classification |
|--------|---------------|
| Dataset provenance | EXACTLY REPRODUCIBLE |
| Split generation | REPRODUCIBLE FROM FROZEN ARTIFACTS |
| EXP003 training | REPRODUCIBLE FROM FROZEN ARTIFACTS |
| Threshold selection | EXACTLY REPRODUCIBLE |
| Validation metrics | EXACTLY REPRODUCIBLE |
| Unseen card metrics | EXACTLY REPRODUCIBLE |
| Risk engine (21 scenarios) | EXACTLY REPRODUCIBLE |
| FP cost analysis | REPRODUCIBLE FROM FROZEN ARTIFACTS |

### 6.2 Integrity Verification

| Check | Status |
|-------|--------|
| EXP003 checkpoint SHA | PASS |
| Split CSV SHA | PASS |
| Manifest CSV SHA | PASS |
| No EXP004 results | PASS |
| No new checkpoints | PASS |
| No dataset changes | PASS |
| No dependency changes | PASS |
| No commits since Phase 7.3 | PASS |

### 6.3 Gaps

| Gap | Severity | Impact |
|-----|----------|--------|
| No split regeneration script | LOW | Convenience; frozen artifact is SHA-verified |
| No training regeneration script | LOW | Convenience; checkpoint is SHA-verified |
| vitest absent from frontend | LOW | Cannot run frontend tests via vitest |

---

## 7. Summary of What Is and Is Not Defensible

### Defensible Claims

- The risk engine is deterministic and handles all tested edge cases safely.
- Missing/failed/unknown evidence never becomes LOW risk.
- EXP003 does NOT generalize to unseen card identities (ROC-AUC 0.4386).
- The ML model is NOT integrated into the production risk path.
- All evaluation results are reproducible from frozen artifacts.
- The system is a triage aid, not a fraud prevention system.

### NOT Defensible Claims

- EXP003 is production-ready.
- The current risk engine uses the ML score.
- The system prevents payment abuse.
- Risk scores are calibrated fraud probabilities.
- The system has been evaluated on real merchant onboarding traffic.
- The system guarantees identity authenticity.
