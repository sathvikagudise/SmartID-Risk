# SmartID-Risk — Portfolio Description

---

## A. Project Description (2 lines)

SmartID-Risk is an explainable AI risk-assessment engine for identity and document verification in
merchant onboarding. It converts verification outputs into explicit evidence and fuses them into an
explainable policy-risk decision, with uncertainty handled explicitly rather than treated as safety.

---

## B. Technical Summary (4–5 bullets)

- FastAPI backend with JWT role-based auth and a MySQL→SQLite fallback; React + TypeScript risk
  dashboard with explainability and error/uncertainty UX.
- A deterministic, additive **risk engine** that fuses face, forgery-heuristic, and OCR evidence
  with double-counting protection and decisive rules.
- Explicit **evidence states** (AVAILABLE / UNAVAILABLE / UNKNOWN / FAILED) so missing or failed
  evidence never silently becomes low risk; INSUFFICIENT_EVIDENCE yields a null score.
- ML experimentation (EXP001–EXP003) under a **frozen, card-disjoint split**, with reproducible,
  SHA-verified artifacts.
- 225-pass risk-engine test suite covering determinism, safety invariants, and evidence ordering.

---

## C. Key Engineering Decisions

- Evidence abstraction with explicit availability states.
- Policy risk bands kept separate from the experimental ML threshold.
- Double-counting protection so correlated signals cannot inflate risk.
- Non-fatal isolation so risk-engine failures never alter the legacy decision.
- Earning the decision NOT to promote a model based on held-out evaluation.

---

## D. Key Evaluation Result

The forgery classifier EXP003 scored validation ROC-AUC 0.9906 but only 0.4386 on unseen
(card-disjoint) data, with a 75.3% bonafide false-positive rate. Because it did not generalize, it
was deliberately kept out of the production risk path.

---

## E. Key Limitation

This is a **local demo** (not production). Liveness is an unvalidated stub, the forgery ML model
is not integrated, and OCR confidence is not calibrated. It is a research/prototype risk
assessment system, not a fraud-prevention or KYC system.

---

## F. Suggested Resume / Project Wording

> Built SmartID-Risk, an explainable identity/document risk-assessment engine for merchant
> onboarding. Designed a deterministic evidence-fusion risk engine with explicit
> AVAILABLE/UNAVAILABLE/FAILED evidence states and double-counting protection, so missing evidence
> never silently becomes low risk. Implemented a FastAPI backend and React/TypeScript dashboard.
> Ran card-disjoint ML experiments that showed strong validation but poor unseen-card
> generalization, and deliberately kept the model out of the risk path on that evidence.

*Use only metrics that appear in the documentation (ROC-AUC 0.9906 validation / 0.4386 unseen;
75.3% bonafide FPR). Do not use validation-only performance as a production metric.*
