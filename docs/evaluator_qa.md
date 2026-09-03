# SmartID-Risk — Evaluator Q&A Sheet

Concise answers for a live Q&A. Expand only if asked. Every claim is documented in the README and
`docs/architecture.md`, `docs/evaluation.md`, and `docs/reproducibility.md`.

---

**1. What problem does this solve?**

Merchant onboarding produces identity/document verification signals that can be missing, failed,
or unreliable. SmartID-Risk turns those outputs into explicit evidence and an explainable
policy-risk assessment, so risk is surfaced before it becomes a downstream payment problem.

**2. Why is this relevant to payment risk?**

Forged or stolen identities can be used to create onboarding accounts that later become sources of
payment abuse. Flagging identity/document risk at the point of entry is the relevant triage moment.

**3. Why not just use a classifier?**

A classifier returns one label. Here the inputs are many heterogeneous signals (face, forgery
heuristics, OCR) that can each be available, missing, or failed. A risk engine fuses them with
explicit uncertainty instead of forcing an image into a single label.

**4. Why explicit evidence states?**

Each evidence source is labeled AVAILABLE / UNAVAILABLE / UNKNOWN / FAILED so it's clear what the
system actually had to work with, instead of silently assuming a signal exists.

**5. Why can missing evidence not mean safe?**

Absent face library, unwired model, or failed OCR says nothing about the document. If critical
evidence is missing and no decisive rule fires, the engine returns INSUFFICIENT_EVIDENCE with a
null score — never a low guess.

**6. What does HIGH mean?**

HIGH is an elevated **policy-risk** assessment produced by the risk engine (decisive rules or high
fused score). It is not a claim that fraud occurred.

**7. What does LOW mean?**

LOW is a low **policy-risk** assessment — a triage signal, not verification of authenticity or a
"safe" certification.

**8. What does INSUFFICIENT_EVIDENCE mean?**

Not enough usable (AVAILABLE) evidence for a reliable assessment. The score is `None` (never a low
value) and warnings explain why.

**9. How do you handle contradictory evidence?**

The engine fuses AVAILABLE evidence under double-counting protection, applies decisive rules
(e.g., a strong high-confidence face mismatch overrides the weighted score), and surfaces reasons
and missing/conflicting evidence warnings rather than hiding the tension.

**10. How do you avoid double counting?**

Evidence is bucketed by double-count group (selfie, id-image, OCR); at most one AVAILABLE record
per group is fused, and extras are surfaced as double-count-blocked reasons.

**11. What model did you train?**

A forgery classifier (EXP003: ResNet-18, 224×224, no augmentation) on the FantasyID dataset, plus
EXP001 (128×128) and EXP002 (224×224) ablation runs.

**12. Why isn't the model deployed?**

Its card-disjoint evaluation failed: unseen-card ROC-AUC 0.4386 (below chance) with 75.3% unseen
bonafide FPR. Integrating it would inject an unreliable signal; `forgery_ml` stays UNAVAILABLE.

**13. What did held-out evaluation reveal?**

Validation ROC-AUC 0.9906 was strong, but unseen-card generalization was poor (0.4386) — the model
did not transfer to card identities it never saw.

**14. Does the result prove shortcut learning?**

No. The results are **consistent with** domain shift and/or shortcut-learning hypotheses, but the
mechanism was not proven. This is an observation, not a proven causal mechanism.

**15. Why is validation much better than unseen-card performance?**

Validation shares distributional properties with training; unseen cards introduce new document
identities the model never saw, exposing its failure to generalize to out-of-distribution material.

**16. How would you improve the model?**

Improve cross-card/domain generalization, collect better representative training data, investigate
the shortcuts, validate liveness, calibrate evidence, and establish a cost model — then re-evaluate
before any promotion. These are future directions, not completed work.

**17. Is the system production-ready?**

No. It is a local demo. Liveness is a stub, EXP003 is not integrated, OCR confidence is not
calibrated, and live browser E2E is not automated.

**18. Is it integrated with Razorpay?**

No. It is an independent project inspired by the Razorpay AI Risk Manager concept. No official
integration, sponsorship, or access to Razorpay internal data.

**19. What is currently deployed?**

A local demo: the FastAPI backend and React/TypeScript frontend running the current evidence/risk
architecture. EXP003 is evaluation-only.

**20. What is the biggest limitation?**

Generalization of the ML model (unseen cards) and the lack of a validated liveness signal. The
current demo's strength is that it surfaces these limitations explicitly rather than hiding them.

**21. What is the strongest engineering contribution?**

Explicit evidence-state handling so missing/failed evidence never silently becomes low risk, plus
a deterministic, explainable, double-count-protected risk engine and an honest evaluation-driven
decision not to deploy a weak model.

**22. What would you build next?**

A validated liveness signal, calibrated evidence, improved ML generalization (with re-evaluation
before promotion), live browser E2E automation, and a portable containerized local demo.
