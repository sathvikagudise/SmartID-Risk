# SmartID-Risk — 5-Minute Buildathon Demo

**Final polished script.** Natural spoken language — sound like an engineer, not an advertisement.
Target ~5 minutes total. The README and `docs/architecture.md` / `docs/evaluation.md` hold the
deeper technical detail; don't force it all into this spoken pitch.

---

## Opening (20–30 sec)

"Hi. I built SmartID-Risk: an explainable AI risk-assessment engine for identity and document
verification in merchant onboarding. It takes the outputs of a verification pipeline — face
matching, document-forgery heuristics, OCR — and converts them into explicit evidence, then fuses
that into a single, explainable policy-risk decision. The goal: surface identity and document risk
when a merchant signs up, before that account can become a downstream payment-abuse problem."

---

## Problem (20 sec)

"Onboarding fraud is hard because forged or stolen identities can create accounts that later
become sources of payment abuse. The verification step gives us useful signals — but each one can
be missing, fail, or be unreliable, and a naive system would either show a number with no
explanation, or silently treat 'no signal' as 'everything is fine.'"

---

## Architecture (45 sec)

"Here's how it works. On the current risk path, an input image goes through the verification
pipeline, then five evidence adapters — face, liveness, image-forgery-heuristic, a forgery-ML
channel, and OCR. Each source gets an explicit state: AVAILABLE, UNAVAILABLE, UNKNOWN, or FAILED.
The risk engine fuses the AVAILABLE evidence with double-counting protection, applies decisive
rules where a strong signal should override the score, and produces a risk band, a policy risk
score, and evidence-linked reasons.

"On the right is the experimental ML path — EXP003, the forgery classifier — which is deliberately
kept outside the active risk path. I'll explain why shortly."

---

## Live Demo (90 sec)

"I'll show a real assessment. Let me start the stack and log in with the demo account. *(start
backend + frontend, log in.)*"

"Here's a safe fixture — an ID-style image and a selfie-style image. I upload both and run the
verification. *(submit + run.)*"

"Here's the risk dashboard. This case comes back as [LOW / MEDIUM / HIGH] with a policy risk score.
Note: it's a policy-risk assessment, not a fraud probability — this is a triage aid, not a verdict.

"Look at the explainability: every reason is tied to a specific evidence record, with its state and
source, and the limitations are shown explicitly. There are no black boxes — a reviewer can see
exactly what drove the decision and what's missing."

---

## Uncertainty (30 sec)

"Now the design principle I care about most. Watch what happens when critical evidence is
unavailable or fails — say a face library is absent or OCR returns nothing. *(show the case.)*
Instead of guessing 'safe,' the engine returns INSUFFICIENT_EVIDENCE with a null score and
warnings. Missing evidence never silently becomes low risk."

---

## ML Evaluation (45 sec)

"I want to be honest about the ML. I trained a forgery classifier — EXP003 — and evaluated it on a
card-disjoint split, so the test cards never appeared in training. On validation it looked strong:
ROC-AUC 0.9906. But on unseen cards it collapsed — ROC-AUC 0.4386, below chance, with 75% of
legitimate unseen documents misclassified. The results are consistent with domain shift and/or
shortcut learning, but the mechanism isn't proven.

"Because of that, I deliberately did NOT promote the model into the current risk path. The system
you see uses the safe, explainable evidence engine instead — that decision is the point."

---

## Closing (20 sec)

"So the takeaway: SmartID-Risk is built so uncertainty is explicit rather than silently treated as
safety. Evidence is traceable, decisions are explainable, and a genuinely weak ML result was kept
out of the risk path rather than forced in. That's the engineering decision that matters."

---

*End. ~5 minutes.*
