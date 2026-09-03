# SmartID-Risk — Razorpay Buildathon Story

A concise narrative mapping SmartID-Risk to the Razorpay AI Risk Manager concept. Not an official
Razorpay integration; there are no fraud-prevention guarantees and no production deployment claims.

---

## Problem

Merchant onboarding is a front door to payment risk. Forged or stolen identity and document
material can be used to create accounts that later become sources of downstream payment abuse.

## Merchant Onboarding Risk

Before a merchant goes live, an onboarding flow verifies identity and documents. That verification
produces multiple signals — face match, forgery heuristics, OCR quality — each of which can be
missing, failed, or unreliable.

## Identity / Document Evidence

SmartID-Risk converts those verification outputs into explicit evidence records with explicit
states (AVAILABLE / UNAVAILABLE / UNKNOWN / FAILED). Nothing is assumed by default.

## Explainable Risk Decision

A deterministic risk engine fuses the AVAILABLE evidence (with double-counting protection and
decisive rules) into a policy-risk band, a policy-risk score, and a set of evidence-linked reasons
and limitations. A reviewer sees *why* a decision was made.

## Downstream Payment-Risk Motivation

The business motivation is prevention-minded triage: surface identity and document risk at the
point of entry, before onboarding becomes a downstream payment-risk problem. The system is a risk
assessment layer, not a fraud-prevention guarantee.

## Uncertainty Handling

When critical evidence is unavailable or failed and no decisive rule fires, the engine returns
INSUFFICIENT_EVIDENCE with a null score. Missing evidence never silently becomes low risk.

## Evaluation Discipline

The forgery ML model (EXP003) was evaluated under a frozen, card-disjoint split. Strong validation
performance (ROC-AUC 0.9906) did not generalize to unseen cards (0.4386; 75.3% bonafide FPR). The
model was therefore deliberately NOT promoted into the risk path. This is honest evaluation-driven
engineering.

## Future ML Improvement

Future work focuses on improving unseen-card generalization and adding a validated liveness signal
before any model could be considered for the risk path. ML experimentation is currently CLOSED.

---

*Core message: evidence-based, explainable onboarding risk — with uncertainty handled honestly and
a weak ML result deliberately kept out of production.*
