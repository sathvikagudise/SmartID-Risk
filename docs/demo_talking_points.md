# SmartID-Risk — Technical Talking Points

Concise, technically accurate answers for an evaluator Q&A. Keep them short; expand only if asked.

---

**Why is this a risk engine rather than a simple classifier?**

A classifier returns one predicted label. Here the pipeline produces many heterogeneous signals
(face match, forgery heuristics, OCR confidence) that can be available, missing, or failed. A
risk engine fuses those heterogeneous evidence records into a policy-risk decision with explicit
uncertainty, rather than forcing an image into a single label.

**Why explicit evidence states?**

Each evidence source is labeled AVAILABLE / UNAVAILABLE / UNKNOWN / FAILED. This makes it
explicit what the system actually had to work with, instead of silently assuming a signal exists.

**Why can't missing evidence become LOW?**

An absent face library, an unwired model, or a failed OCR call says nothing about the document. If
critical evidence is missing and no decisive rule fires, the engine returns INSUFFICIENT_EVIDENCE
with a null score. Treating missing evidence as "safe" would be a dangerous false negative.

**Why separate ML threshold from policy thresholds?**

The experimental EXP003 threshold (0.435) is an ML decision boundary from a not-integrated model.
Policy bands (LOW/MEDIUM/HIGH) are separate risk-policy boundaries. Keeping them apart means a
model's threshold is never silently imposed on a real policy decision.

**How is correlated evidence handled?**

Evidence is bucketed by double-count groups (selfie, id-image, OCR). At most one AVAILABLE record
per group is fused, and any extra AVAILABLE record in the same group is surfaced as a
double-count-blocked reason. This stops correlated signals from inflating the score.

**Why is explainability part of the architecture?**

A reviewer must know *why* a merchant's document was flagged. Every decision carries reasons tied
to specific evidence records, evidence states, warnings, and limitations — not a bare number.

**Why isn't EXP003 deployed?**

Its card-disjoint evaluation failed: unseen-card ROC-AUC 0.4386 (below chance) with 75.3% of
unseen legitimate documents misclassified. Integrating it would put an unreliable signal into the
risk path. It is deliberately excluded; `forgery_ml` stays UNAVAILABLE.

**What did the held-out evaluation reveal?**

Validation ROC-AUC was 0.9906 (strong), but unseen-card generalization was poor (ROC-AUC 0.4386,
below chance). This is consistent with domain shift and/or shortcut learning — a hypothesis, not a
proven mechanism. It shows why validation-only metrics are not trustworthy for this task.

**What would you improve next?**

Improve unseen-card generalization before any ML promotion, add a validated (non-stub) liveness
signal, move scores toward calibrated probabilities, automate live browser E2E, and containerize
the local demo.

**What does HIGH actually mean?**

HIGH is an elevated *policy-risk* assessment produced by the risk engine — driven by decisive
rules (e.g., high forgery-heuristic or high-confidence face mismatch) or a high fused score. It is
not a claim that fraud has occurred.

**What does LOW actually mean?**

LOW is a low *policy-risk* assessment — a triage signal, not a verification that the document is
authentic or "safe." It is not a safety certification.

**What does INSUFFICIENT_EVIDENCE mean?**

There was not enough usable (AVAILABLE, validated) evidence to make a reliable assessment. The
risk score is `None` (never a low value), and the evidence-missing warnings explain why.

**Is this production-ready?**

No. It is a local demo deployment. Liveness is a stub, EXP003 is not integrated, OCR confidence is
not calibrated, and live browser E2E is not yet automated. It is a research/prototype system.

**Is this integrated with Razorpay?**

No. This is an independent project inspired by the Razorpay AI Risk Manager concept. There is no
official Razorpay integration.

**What is the current deployment target?**

Local demo only. Backend and frontend are verified running locally; the deployment reports
document the local setup and its limitations.
