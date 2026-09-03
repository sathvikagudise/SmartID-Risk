# Phase 7.6 — Final Technical Documentation Report

**Date:** 2026-09-02
**Status:** FINAL TECHNICAL DOCUMENTATION COMPLETE
**ML experimentation:** CLOSED

---

## 1. Objective

Create polished, technically accurate documentation for the completed SmartID-Risk
project. The documentation must clearly communicate: what the system does, how it
works, what the ML model contributes and does NOT contribute, what the evaluations
show, what limitations remain, and what claims are defensible.

---

## 2. Documentation Scope

| Document | Location | Purpose |
|----------|----------|---------|
| README.md | `README.md` | Project overview, architecture, setup, results, limitations |
| Architecture | `docs/architecture.md` | Detailed evidence-flow and fusion documentation |
| Evaluation | `docs/evaluation.md` | Full evaluation results across all phases |
| Reproducibility | `docs/reproducibility.md` | How to reproduce all reported results |
| Phase reports | `evaluation/reports/` | 19 detailed phase reports (Phase 3–7.6) |

---

## 3. README Audit

### 3.1 Gaps Identified in Previous README

| Gap | Fixed? |
|-----|--------|
| Status table said "EXP001 pending GPU" | YES — updated to show all phases complete |
| No architecture diagram | YES — added text diagram |
| No ML results documented | YES — added EXP003 results |
| No risk engine description | YES — added full description |
| "Future Work" said "Execute EXP001 on GPU" | YES — replaced with accurate status |
| No claims matrix | YES — added |
| No limitations table | YES — expanded with severity |
| Setup used conda (not used) | YES — updated to venv |
| No evaluation reproduction commands | YES — added |
| Repository structure outdated | YES — updated |
| ML role not explicit | YES — clearly documented as NOT production-integrated |
| No security/privacy section | YES — added |

### 3.2 Current README Quality

- Problem statement: accurate
- Risk Manager framing: clear
- Architecture: understandable with diagram
- Setup instructions: correct
- ML claims: honest (EXP003 NOT production-integrated)
- Limitations: visible and prominent
- Claims matrix: present and accurate

---

## 4. Architecture Documentation

`docs/architecture.md` documents:

- 6-layer architecture (input → pipeline → adapters → fusion → decision → presentation)
- Evidence state vocabulary (AVAILABLE/UNAVAILABLE/UNKNOWN/FAILED)
- All five evidence records and their behavior
- Double-counting control, decisive gates, INSUFFICIENT_EVIDENCE rule
- 12 safety invariants
- What the engine does NOT do
- Experimental ML path (excluded)

**Key architectural decision clearly documented:** `forgery_ml` is always UNAVAILABLE.
EXP003 is NOT wired in. The risk engine operates on face + heuristic forgery + OCR only.

---

## 5. ML-Role Documentation

The documentation explicitly distinguishes:

**Current production-safe risk path:**
- Face (cosine similarity, weight 0.40)
- Forgery heuristics (ELA/SIFT/edge, weight 0.35)
- OCR quality (avg confidence, weight 0.25)

**Experimental ML (evaluation only):**
- EXP003 ResNet-18 forgery classifier
- Evaluated but NOT integrated
- Reason: poor generalization (ROC-AUC 0.4386 on unseen cards)

No documentation claims EXP003 drives the dashboard, is production-integrated,
or currently contributes to risk scores.

---

## 6. Dataset Documentation

`docs/evaluation.md` and `README.md` document:

| Property | Value |
|----------|-------|
| Dataset | FantasyID (Zenodo 17063366) |
| License | CC-BY-4.0 |
| Total images | 3,284 |
| Split | Card-disjoint, seed 42, frozen v1 |
| Unseen card test | 752 images / 151 cards (PRIMARY held-out) |
| Leakage audit | PASS (0 overlaps, 0 missing files) |

---

## 7. Evaluation Documentation

`docs/evaluation.md` summarizes all five evaluation dimensions:

| Dimension | Phase | Key Result |
|-----------|-------|------------|
| System integration | 7.1 | All tests pass; frontend renders correctly |
| Risk engine | 7.2 | 225/225 tests, 12 invariants PASS, deterministic |
| Held-out ML | 7.3 | Unseen ROC-AUC 0.4386 (below chance) |
| FP cost | 7.4 | Current ML FP cost = $0 (model not wired) |
| Reproducibility | 7.5 | All results reproducible from frozen artifacts |

---

## 8. Risk Engine Documentation

Key facts documented:

- 225 tests passing
- Deterministic (bit-identical across 100 repetitions)
- 12 safety invariants verified
- Malformed-input robustness (20 adversarial cases, never LOW)
- INSUFFICIENT_EVIDENCE correctly produced when critical evidence missing
- Decisive gates override weighted score and completeness
- No fabricated LOW on missing evidence
- Policy results (not real-world fraud accuracy)

---

## 9. False-Positive Cost Documentation

Clear distinction documented:

- **Current:** ML FP cost = $0 (forgery_ml UNAVAILABLE)
- **Hypothetical:** IF model wired in, $180K–$512K/month per 10K attempts
- All hypothetical figures labeled as sensitivity analysis under stated assumptions
- No claim that these are actual business costs

---

## 10. Reproducibility Documentation

`docs/reproducibility.md` documents:

- All frozen artifact SHA-256 hashes
- Exact reproduction commands
- Environment requirements
- What is and is not reproducible
- Known gaps (no split/training regeneration scripts)

---

## 11. Limitations

Documented prominently in README.md:

| Limitation | Severity |
|------------|----------|
| Unseen-card ROC-AUC 0.4386 (below chance) | HIGH |
| 75.3% bonafide FPR on unseen cards | HIGH |
| No production traffic evaluation | MEDIUM |
| No calibrated fraud probability | MEDIUM |
| Liveness is a stub | MEDIUM |
| OCR confidence uncalibrated | MEDIUM |
| Live-image E2E not validated | MEDIUM |
| TestClient env-blocked | LOW |
| vitest absent | LOW |
| Legacy test failures (2) | LOW |
| No split regeneration script | LOW |

---

## 12. Security / Privacy Claims Audit

Documentation does NOT claim:

- Identity authenticity guarantee
- Guaranteed fraud prevention
- Production fraud detection
- Perfect forgery detection
- Biometric verification beyond face-matching service
- Legal/KYC compliance
- Production security certification

Documentation DOES state:

- AI-assisted triage aid only
- Risk scores are policy-based, not probabilities
- No PII in risk block
- JWT authentication, role-based access
- Not a fraud prevention system

---

## 13. Risk Manager Framing

README opens with:

> "An AI-powered merchant onboarding risk engine that detects identity/document
> anomalies and produces explainable risk evidence before a merchant can become
> a source of payment abuse."

Followed by explicit scope limitation:

> "This is not a fraud prevention system — it is a triage-aid risk assessment
> layer for merchant onboarding workflows."

---

## 14. Claims Matrix

Present in README.md:

| Claim | Supported? | Evidence |
|-------|-----------|----------|
| Risk engine deterministic | YES | Phase 7.2 |
| Missing evidence → not LOW | YES | Phase 7.2 |
| EXP003 generalizes well | **NO** | Phase 7.3 |
| EXP003 production-ready | **NO** | Phase 7.3 |
| Current engine uses EXP003 | **NO** | Architecture |
| ML evaluation reproducible | YES | Phase 7.5 |
| Real-world fraud accuracy | **NOT ESTABLISHED** | No production data |
| Hypothetical costs = actual | **NO** | Phase 7.4 |
| LOW = verified | **NO** | Phase 7.2 |
| HIGH = confirmed fraud | **NO** | Phase 7.2 |
| Prevents payment abuse | **NO** | Scope limitation |

---

## 15. Buildathon-Ready Technical Summary

**Problem:** Merchant onboarding fraud requires risk assessment before go-live.

**Evidence:** Face matching, document forensics (heuristics), OCR quality — each with
explicit state (AVAILABLE/UNAVAILABLE/UNKNOWN/FAILED).

**Risk engine:** Deterministic, explainable fusion with double-counting control,
decisive gates, and an INSUFFICIENT_EVIDENCE rule that prevents missing evidence
from becoming "safe."

**Evaluation:** 225 tests pass. All 12 safety invariants verified. Deterministic
across 100 repetitions. Malformed inputs never produce LOW.

**ML model:** EXP003 (ResNet-18) showed strong validation (ROC-AUC 0.9906) but
failed on card-disjoint generalization (ROC-AUC 0.4386). The model is NOT integrated
into the production risk path — this was a deliberate, justified decision.

**Why the architecture remains safe despite the ML limitation:**
The risk engine was designed to degrade safely under uncertainty. When the ML model
is excluded (UNAVAILABLE), the engine falls back to face + heuristic forgery + OCR
evidence. Missing evidence produces INSUFFICIENT_EVIDENCE, never LOW. The system
does not depend on any single evidence source being available.

**Strongest story:** The project discovered that a seemingly strong validation model
failed on card-disjoint generalization, refused to integrate the unsupported model
into the risk path, and built the surrounding risk engine to degrade safely under
uncertainty.

---

## 16. Documentation Integrity

All numeric claims verified against source reports:

| Claim | Source | Verified |
|-------|--------|----------|
| EXP003 unseen ROC-AUC 0.4386 | Phase 7.3 §7 | YES |
| EXP003 validation ROC-AUC 0.9906 | Phase 7.3 §9 | YES |
| 75.3% FPR | Phase 7.3 §7 | YES |
| Threshold 0.435 | Phase 7.3 §3 | YES |
| 225 tests pass | Phase 7.2, verified 2026-09-02 | YES |
| 12 invariants | Phase 7.2 §9 | YES |
| Checkpoint SHA matches | Phase 7.5 §5 | YES |
| Split SHA matches | Phase 7.5 §4 | YES |
| No EXP004 results | Phase 7.5 §16 | YES |
| forgery_ml UNAVAILABLE | Architecture, code verified | YES |
| FP cost = $0 current | Phase 7.4 §4 | YES |
| No claim says EXP003 is production-integrated | README audit | YES |
| No claim says HIGH = fraud | README audit | YES |
| No claim says LOW = verified | README audit | YES |

No outdated thresholds, model claims, or false production claims found.

---

## 17. Regression Results

Documentation-only changes do not alter application behavior.

| Check | Result |
|-------|--------|
| Risk-engine tests | 225/225 passed (verified 2026-09-02) |
| No source-code behavior changes | YES |
| No frontend source changes | YES |
| No risk-policy changes | YES |

---

## 18. Remaining Gaps

| Gap | Severity | Impact |
|-----|----------|--------|
| No live-image E2E validation | MEDIUM | Cannot verify end-to-end with real documents |
| vitest absent from frontend devDeps | LOW | Frontend unit tests not runnable via vitest |
| No split regeneration script | LOW | Convenience only; frozen artifact SHA-verified |
| TestClient env-blocked | LOW | Route-level testing not possible in current env |

---

## 19. Warnings

| ID | Description | Severity |
|----|-------------|----------|
| W1 | `forgery_ml` always UNAVAILABLE (not wired) | CRITICAL (architectural) |
| W2 | Live-image E2E not validated | MEDIUM |
| W3 | vitest absent | LOW |
| W4 | seen-card test is single-class | LOW |
| W5 | Unseen ROC-AUC below chance | HIGH (model limitation) |
| W6 | httpx/starlette version conflict | LOW |
| W7 | No split regeneration script | LOW |

---

## 20. Blockers

**None.**

---

## 21. Conclusion

The SmartID-Risk project now has a complete, technically accurate documentation set:

- **README.md** provides a clear overview with honest claims, visible limitations,
  and an explicit claims matrix.
- **docs/architecture.md** details the evidence-flow, fusion, and safety invariants.
- **docs/evaluation.md** presents all evaluation results with clear provenance.
- **docs/reproducibility.md** enables independent verification of all results.

The documentation clearly communicates:
1. What the system does (merchant onboarding risk triage).
2. What the ML model contributes (nothing in production — by design).
3. What evaluations show (risk engine is correct; ML generalization fails).
4. What limitations exist (all visible, none buried).
5. What claims are defensible (all supported by evidence).

---

## 22. Exact Next Phase

PHASE 7.6: FINAL TECHNICAL DOCUMENTATION COMPLETE

README: COMPLETE

ARCHITECTURE DOCUMENTATION: COMPLETE

EVALUATION DOCUMENTATION: COMPLETE

CLAIMS AUDIT: PASS

REPRODUCIBILITY DOCUMENTATION: COMPLETE

NEW BLOCKERS: 0

REMAINING WARNINGS: 7

PHASE 5: COMPLETE

PHASE 6: COMPLETE

PHASE 7.1: COMPLETE

PHASE 7.2: COMPLETE

PHASE 7.3: COMPLETE

PHASE 7.4: COMPLETE

PHASE 7.5: COMPLETE

ML EXPERIMENTATION: CLOSED

NEXT PHASE: PHASE 7.7 — CLAIMS & SAFETY AUDIT

STOP.
