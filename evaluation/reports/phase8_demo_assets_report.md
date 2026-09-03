# Phase 8.4 — Final Demo Assets & Presentation Preparation Report

**Date:** 2026-09-02
**Phase:** 8.4 — Final demo assets & presentation preparation
**Predecessor:** Phase 8.3 (documentation/portfolio polish) — COMPLETE
**Next:** Phase 8.5 — Final 5-minute pitch & submission audit

---

## 1. Demo Objective

Prepare a polished, evaluator-friendly demo presentation for the local SmartID-Risk buildathon
demo. This phase produced presentation/documentation/demo assets only. No application behavior,
source code, ML artifacts, datasets, or policies were changed.

---

## 2. Five-Minute Demo Narrative

A concise 7-part live demo story was defined:

1. **Problem** — identity/document risk becomes downstream merchant/payment risk.
2. **Solution** — verification outputs become explicit evidence and an explainable policy-risk
   assessment.
3. **Live demo** — one normal assessment.
4. **Explainability** — risk band, policy risk score, evidence, reasons, limitations.
5. **Uncertainty** — an unavailable/insufficient-evidence case.
6. **ML lesson** — EXP003 was card-disjoint evaluated, did not generalize, and was deliberately
   NOT integrated.
7. **Engineering takeaway** — uncertainty is explicit, never silently treated as safety.

---

## 3. Demo Scenarios Selected

The three scenarios chosen for the live demo (not all 12 test scenarios — the full 12/12 suite
belongs in the technical evidence):

- **Scenario 1 — Low / healthy policy-risk assessment:** demonstrates the normal decision.
- **Scenario 2 — Elevated (HIGH) policy-risk assessment:** demonstrates explainable evidence and
  reasons.
- **Scenario 3 — INSUFFICIENT_EVIDENCE / unavailable evidence:** demonstrates the uncertainty
  handling.

This shows **decision + evidence + explainability + uncertainty** in a compact sequence.

---

## 4. Safe Fixture Inventory

Classified the existing repo-root sample images used by prior demo runs. These are the
repository's own user-provided sample files referenced (not copied) for the live demo:

| Fixture (repo root) | Type | Classification |
|---------------------|------|----------------|
| `sample id M.jpg` | ID-style image | User-provided repo sample; used in Phase 8.2 live smoke |
| `sample id2@lady.png` | ID-style image | User-provided repo sample |
| `sample image.webp` | Selfie-style image | User-provided repo sample |
| `sample image of boy.webp` | Selfie-style image | User-provided repo sample |
| `IW image.webp` | image | User-provided repo sample |
| `IW2id.jpg` | ID-style image | User-provided repo sample |
| `Iw2image.jpg` | image | User-provided repo sample |
| `mgirl pic.jpg` | image | User-provided repo sample |

**Classification caveat (honest):** these are the project's own user-provided sample fixtures,
safe to reference for a **local** demo (they contain no personal data, credentials, or real ID
numbers that the project uses). However, the privacy provenance of any depicted faces is **not
formally verified** in the documentation, and a reviewer viewing them on their own screen cannot
be fully assured they are synthetic vs. real individuals. **Action:** do NOT copy any questionable
image into a new demo-assets directory; do NOT distribute these as unattended public presentation
assets. Reference them only during the live local demo, behind the checklist's "no personal data
visible" confirmation (see `docs/demo_checklist.md`).

No new demo-assets directory was created; no additional identity documents were downloaded.

---

## 5. Screenshot Inventory

No UI presentation screenshots currently exist in the repository (only evaluation graphs under
`experiments/results/` and `evaluation/`, and the sample fixtures at the repo root). Per the phase
instruction, safe screenshots were **not** manufactured. 

**Status:** NOT AVAILABLE — document that presentation screenshots should be captured later from
the local demo using safe fixtures (out of scope for this phase).

---

## 6. Architecture Visual Status

`docs/architecture.md` uses an ASCII-art architecture diagram that clearly separates:

- **CURRENT RISK PATH** (layers 1–6): input → verification → evidence adapters → evidence states
  → risk engine/fusion → risk decision → presentation. It explicitly marks
  `forgery_ml → UNAVAILABLE (model not wired)` and `liveness → UNAVAILABLE (stub)`.
- **EXPERIMENTAL ML PATH** (Section 7, titled "Not Production-Safe"): EXP003 described in
  isolation, not embedded in the active path.

A Mermaid diagram does not exist; the existing ASCII diagram satisfies the requirement to
distinguish current vs experimental paths without overbuilding. No new diagram was created.

**Status:** PASS.

---

## 7. Demo Script Status

`docs/demo_script.md` — created. A ~5-minute natural spoken-language script (approx. per section:
30s opening, 30s problem, 45s architecture, 90s live demo, 30s explainability, 30s uncertainty,
25s ML story, 20s closing). It avoids corporate buzzwords and is honest about EXP003 and the
non-production deployment.

**Status:** PASS.

---

## 8. Talking-Points Status

`docs/demo_talking_points.md` — created. Concise, technically accurate answers to all 15 required
questions (risk-engine-vs-classifier, evidence states, missing-evidence-not-LOW, policy-vs-ML
threshold, correlated evidence, explainability, why EXPOORT003 isn't deployed, held-out findings,
next improvements, HIGH/LOW/INSUFFICIENT_EVIDENCE meanings, production readiness, Razorpay
integration, deployment target).

**Status:** PASS.

---

## 9. Buildathon Story Status

`docs/buildathon_story.md` — created. Concise problem → merchant-onboarding-risk →
identity/document evidence → explainable decision → downstream payment-risk motivation →
uncertainty handling → evaluation discipline → future ML improvement. It does not claim Razorpay
integration, fraud-prevention guarantees, or production deployment.

**Status:** PASS.

---

## 10. Portfolio Description Status

`docs/portfolio_description.md` — created. Includes a 2-line description, 4–5 bullet technical
summary, key engineering decisions, the key evaluation result, the key limitation, and suggested
resume/project wording. It uses only documented metrics (ROC-AUC 0.9906 validation / 0.4386
unseen; 75.3% bonafide FPR) and does not use validation-only performance as a production metric.

**Status:** PASS.

---

## 11. Failure Fallback Plan

`docs/demo_failure_plan.md` — created. Covers backend-fail, frontend-fail, fixture-fail, live-E2E
unavailable (fall back to a deterministic risk-engine scenario), and external-dependency-fail
(use the documented local MySQL→SQLite fallback; OCR/face absence becomes UNAVAILABLE →
INSUFFICIENT_EVIDENCE, which is shown as a strength). Princludes: never improvise unsafe
workarounds, never fabricate a "live" result.

**Status:** PASS.

---

## 12. Unsafe Assets Excluded

No fake or unsafe assets were generated:

- No fake benchmark screenshots, fake evaluation graphs, fake deployment dashboards, fake API
  responses, fake identity cards, or fake monitoring screens.
- No real identity documents or real biometric data added.
- No secrets added.
- No new images were copied or created for the presentation.

---

## 13. Files Created / Modified

Created (docs only):

- `docs/demo_script.md`
- `docs/demo_checklist.md`
- `docs/demo_talking_points.md`
- `docs/buildathon_story.md`
- `docs/portfolio_description.md`
- `docs/demo_failure_plan.md`
- `evaluation/reports/phase8_demo_assets_report.md` (this report)

No source, ML, dataset, manifest, split, or checkpoint files were modified.

---

## 14. Warnings

- **W1:** No UI screenshots exist; capture later from a live local demo using safe fixtures.
- **W2:** Sample fixtures are user-provided and safe for a local demo, but their facial privacy
  provenance is not formally verified; do not distribute them as unattended public presentation
  assets.
- **W3:** Default secrets/settings (SECRET_KEY `CHANGE-ME-IN-PRODUCTION`) and CORS localhost-only
  origins remain (carried from Phase 8.1); fine for local demo, must change for any non-local use.
- **W4:** Backend port (8000) vs frontend default (8080) differ; port alignment is documented in
  README and the checklist.
- **W5:** Live browser E2E is not automated; demo script and talking points do not claim it.
- **W6:** The residual safe-sample copies under
  `./smartidverification/backend/uploads/4/` (nested duplicate repo) remain untouched per policy.

---

## 15. Blockers

**0 blockers.** No source changes were required or made. All demo assets are documentation-only
and present the actual system accurately.

---

## 16. Final Presentation Readiness

The project has a coherent, honest, and reproducible demo package:

- A timed 5-minute narrative script,
- a pre/during/post demo checklist,
- concise technical talking points for Q&A,
- a buildathon story aligned to the Razorpay AI Risk Manager concept (without integration claims),
- a portfolio description with only documented metrics,
- a clear current-vs-experimental architecture visual,
- and a failure fallback plan.

**Overall:** READY. The only deferred item is captured-later UI screenshots (out of this phase's
scope and expressly deferred by the phase instructions).