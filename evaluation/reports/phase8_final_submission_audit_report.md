# Phase 8.5 — Final Submission Audit Report

**Date:** 2026-09-02
**Phase:** 8.5 — Final 5-minute pitch & submission audit
**Predecessor:** Phase 8.4 (demo assets) — COMPLETE
**Next:** Final presentation rehearsal / submission

---

## 1. Objective

Perform the final audit before considering SmartID-Risk presentation/submission ready: can the
project be explained in 5 minutes, demonstrated live, and are all quantitative and qualitative
claims defensible, limitations disclosed, the Razorpay AI Risk Manager positioning accurate, the
project reproducible, and the decision not to deploy EXP003 defensible — with nothing misleading,
contradictory, or unsafe remaining. This is an audit phase: no application behavior was changed.

---

## 2. Five-Minute Pitch Audit

`docs/demo_script.md` was updated to the final polished form ("SmartID-Risk — 5-Minute Buildathon
Demo") with the exact Section 16 timing:

| Segment | Timing |
|---------|--------|
| Opening | 20–30 sec |
| Problem | 20 sec |
| Architecture | 45 sec |
| Live demo | 90 sec |
| Uncertainty | 30 sec |
| ML evaluation | 45 sec |
| Closing | 20 sec |
| **Total** | **~4:55–5:00** |

The script is natural spoken language, sounds like an engineer (not an advertisement), and does
not force every technical detail into the spoken pitch (deeper detail lives in the README and
`docs/`). It correctly does NOT claim live E2E validation or EXP003 deployment.

**Result:** PASS (final script produced; within ~5-minute limit).

---

## 3. One-Sentence Pitch

> "SmartID-Risk is an explainable AI risk-assessment engine that turns identity/document
> verification outputs into explicit evidence and an explainable policy-risk decision for merchant
> onboarding, surfacing identity and document risk before it becomes a downstream payment-abuse
> problem."

This is inaccurate in no way; it emphasizes identity/document risk, evidence-based assessment,
explainability, and the merchant onboarding / payment-risk motivation without calling it a generic
"fraud detection model."

---

## 4. Thirty-Second Pitch

> "Merchant onboarding can turn forged or stolen identity and document material into a downstream
> payment-abuse problem. SmartID-Risk takes the signals a verification pipeline already produces —
> face match, forgery heuristics, OCR — and turns them into explicit evidence with explicit states:
> available, unavailable, unknown, or failed. A deterministic risk engine fuses that evidence into
> an explainable policy-risk decision, so missing evidence never silently becomes safe. And because
> I evaluate models honestly, I kept a forgery model that failed on unseen cards out of the risk
> path rather than force it in."

Problem → solution → engineering differentiator → evaluation discipline. No unsupported claims.

---

## 5. Two-Minute Technical Explanation

- **Verification inputs:** an ID-style image and a selfie-style image enter the existing
  verification pipeline (face matching, document-forgery heuristics, OCR).
- **Evidence abstraction:** five adapters (face, liveness, image-forgery-heuristic, forgery-ML,
  OCR) each produce an `EvidenceRecord` with an explicit state.
- **States:** AVAILABLE (real signal) / UNAVAILABLE (absent by design) / UNKNOWN (didn't run or
  malformed) / FAILED (ran but errored).
- **Evidence fusion:** the risk engine fuses only AVAILABLE records using policy weights,
  renormalized over what's available.
- **Double-count protection:** records are bucketed into selfie / id-image / OCR groups; at most
  one per group is fused, so correlated signals can't inflate the score.
- **Risk policy:** weighted score maps to LOW / MEDIUM / HIGH bands; decisive gates (high
  forgery heuristic, high-confidence face mismatch) can override the score.
- **Explainability:** reasons link to specific evidence records, states, sources, warnings, and
  limitations.
- **Uncertainty:** if a critical source is missing/failed and no gate fires, the result is
  INSUFFICIENT_EVIDENCE with a null score — never a false low.
- **Frontend presentation:** the risk dashboard shows band, score, evidence, reasons, warnings,
  and limitations alongside the preserved legacy verification banner (explicitly a legacy
  heuristic, not the AI assessment).

---

## 6. ML Question Audit

Q1. **Why does validation ROC-AUC look so high (0.9906)?** The model fits the distribution it was
validated against; validation only measures in-distribution fit.

Q2. **Why is unseen-card ROC-AUC only 0.4386?** Unseen cards introduce document identities never
seen in training; the model does not transfer out-of-distribution (below chance).

Q3. **Why is unseen bonafide FPR 75.3%?** Most legitimate unseen documents are misclassified as
forged — the dominant error mode on unseen cards.

Q4. **Does this prove shortcut learning?** No. "The results are consistent with domain shift
and/or shortcut-learning hypotheses, but the mechanism was not proven." Observed evidence is
distinguished from hypothesis.

Q5. **Why deploy a model that performs poorly?** "We don't. EXP003 remains evaluation-only and
`forgery_ml` remains UNAVAILABLE in the current risk path."

Q6. **Why is the project still valuable without the deployed ML model?** The value is in the risk
architecture: evidence abstraction, uncertainty handling, explainability, the deterministic
policy engine, reproducibility, and the honest evaluation discipline that kept a weak model out.

Q7. **What would you do next?** Improve cross-card/domain generalization, collect better
representative training data, investigate shortcuts, validate liveness, calibrate evidence,
establish a production cost model, and re-evaluate before any model promotion. These are future
directions, not completed work.

**Result:** PASS — answers distinguish evidence from hypothesis and match the documentation.

---

## 7. Risk Engine Question Audit

All answers prepared in `docs/demo_talking_points.md`, matching implementation and documentation:

- Explicit evidence states -> AVAILABLE/UNAVAILABLE/UNKNOWN/FAILED, nothing assumed.
- Missing evidence not LOW -> critical missing + no gate -> INSUFFICIENT_EVIDENCE, null score.
- INSUFFICIENT_EVIDENCE -> not enough usable evidence; score `None`, never low.
- HIGH -> elevated policy risk from decisive rules or high score, not "fraud detected."
- LOW -> low policy-risk triage signal, not "verified/safe."
- Policy vs ML thresholds -> policy bands separate from experimental 0.435 threshold.
- Double counting -> at most one record per double-count group fused.
- Contradictory signals -> decisive gates + evidence/reason warnings surface the tension.
- Explainability -> evidence-linked reasons, states, warnings, limitations.
- Engine failure -> non-fatal try/except; legacy decision unaffected; never an unsafe LOW.

**Result:** PASS.

---

## 8. Buildathon Fit

Mapped to the Razorpay AI Risk Manager concept:

- **Loss/risk:** identity/document fraud during merchant onboarding.
- **Detection:** verification evidence and risk signals.
- **Decision:** policy-risk assessment.
- **Explanation:** evidence + reasons + limitations.
- **Business motivation:** reduce the chance that risky onboarding becomes a downstream
  payment-abuse problem.

The docs (`buildathon_story.md`) explicitly do NOT claim: direct Razorpay integration, access to
Razorpay internal fraud data, production fraud-loss reduction, or official sponsorship beyond the
public buildathon track.

**Result:** PASS.

---

## 9. Quantitative Claim Audit

Verified every important number against authoritative reports. All consistent across README,
`docs/evaluation.md`, `docs/reproducibility.md`, and `docs/architecture.md`:

| Claim | Value | Classification |
|-------|-------|----------------|
| Total images | 3,284 | VERIFIED |
| Total cards | 533 | VERIFIED |
| Train | 1,521 img / 169 cards | VERIFIED |
| Validation | 378 img / 42 cards | VERIFIED |
| Unseen-card test | 752 img / 151 cards | VERIFIED |
| Seen-card secondary | 633 img / 211 cards | VERIFIED |
| Split seed / version | 42 / v1 | VERIFIED |
| EXP003 validation ROC-AUC | 0.9906 | VERIFIED |
| EXP003 unseen ROC-AUC | 0.4386 | VERIFIED |
| EXP003 unseen bonafide FPR | 75.3% (0.7533) | VERIFIED |
| EXP003 threshold | 0.435 | VERIFIED |
| Risk weights | face 0.40 / forgery 0.35 / OCR 0.25 | VERIFIED |
| Policy bands | LOW<0.33 ≤ MEDIUM <0.66 ≤ HIGH | VERIFIED |
| Decisive-gate thresholds | forgery ≥0.60; face mismatch ≥0.60 & conf ≥0.70 | VERIFIED |
| Risk-engine tests | 225/225 | VERIFIED |
| Safety invariants | 12 | VERIFIED |
| EXP003 checkpoint SHA | `e7b3a5c5…` | VERIFIED (best_checkpoint.pt) |
| Split CSV SHA | `bcd1ad7a…` | VERIFIED |
| Manifest SHA | `de11ad37…` | VERIFIED |
| Hypothetical ML FP cost | $180K–$512K / 10K attempts | HYPOTHETICAL (Phase 7.4; clearly labeled assumptions, current cost $0 with UNAVAILABLE) |

No UNSUPPORTED numeric claims found. Historical reports left unchanged.

**Result:** PASS.

---

## 10. Terminology Audit

Scanned README, `docs/*`, and demo/portfolio materials for: verified / safe / fraud detected /
prevents fraud / production-ready / guaranteed / 99% / accurate / secure / compliant / real-time /
Razorpay integration.

All occurrences are contextual and accurate:
- "Verified" appears only as the documented **legacy banner** (explicitly NOT the AI assessment).
- "safe" appears only in negations ("never treated as safe", "missing evidence not safe") or in
  "safe fixtures" (sample images safe to demo, not a correctness claim).
- "production-ready" appears only as a denial ("not production-ready", "NOT production-integrated").
- "Razorpay" appears only as the buildathon concept mapping with an explicit "no official
  integration" disclaimer.
- No "99% accurate", "guaranteed", "compliant", "real-time", or "fraud detected" claims.

**Result:** PASS.

---

## 11. Demo Claim Audit

The live demo frame is accurate: "This is a local demonstration of the current risk
architecture." The demo script never claims "this is production fraud detection," never implies
EXP003 is active, and the uncertainty/ML segments make the non-deployment explicit.

**Result:** PASS.

---

## 12. Reproducibility Audit

An evaluator can find everything needed:
- Setup: README Setup (backend `uvicorn main:app`, frontend `npm run dev`, port alignment).
- Dependencies: `requirements.txt`, Node packages.
- Environment config: `backend/.env.example` (placeholders; no secrets committed).
- Dataset info: README Dataset section + `docs/reproducibility.md`.
- Frozen splits/manifest + SHAs: README Reproducibility + `docs/reproducibility.md`.
- Experiments: README ML section + `docs/evaluation.md`.
- Evaluation reports: `evaluation/reports/` (phase3 through phase8).
- Checkpoint hashes: EXP003 `best_checkpoint.pt`, split, manifest SHAs.
- Test instructions: README Running Tests (risk engine 225, frontend typecheck/build).

No external services are required beyond the documented local setup.

**Result:** PASS.

---

## 13. Repository Cleanliness

Audited for accidental submission artifacts:
- No `.env` committed (only `.env.example` with placeholders); `.env` is gitignored.
- No secrets, API keys, credentials, or private keys found in tracked files or `docs/`.
- `frontend/node_modules` and `backend/__pycache__` exist locally but are gitignored
  (verified via `git check-ignore`; not tracked).
- `.gitignore` is comprehensive (`.env`, `node_modules/`, `dist/`, `uploads/`, `backend/data/`,
  `data/`, models, caches, DB, experiment results).
- Runtime test-upload copies exist under `./smartidverification/backend/uploads/4/` inside the
  **nested duplicate repo**, which is left untouched per policy (reported, not deleted).
- No real identity documents or real biometric data committed (only user-provided sample fixtures).
- No huge unnecessary files tracked.

Note: `experiments/results/` and `models/` are intentionally gitignored (large binaries, with SHAs
documented for reproducibility) — consistent with the docs. No deletion was performed.

**Result:** PASS WITH WARNINGS (nested-repo residual uploads remain untouched; no blockers).

---

## 14. GitHub / Submission Readiness

- README entry point is strong (title, value prop, problem, architecture, honest ML/deployment
  status).
- Repository structure is coherent.
- Setup commands are correct (backend start command corrected in Phase 8.3; port alignment noted).
- Documentation internal links validated against existing files (no broken relative links found;
  `docs/`-prefixed references resolve, code-block file names are not links).
- No fake badges.
- No unsupported claims (covered in Sections 9–10).
- No accidental secrets.
- No confusing active duplicate project (nested repo documented and untouched).
- No untracked submission-critical files left undocumented (new docs are intentional).

**Result:** PASS. (No push/commit performed, per instruction.)

---

## 15. Portfolio Claim Audit

`docs/portfolio_description.md` reviewed. It does NOT contain: "99% accurate", production fraud
detector, guaranteed fraud prevention, deployed ML model, or Razorpay integration. It uses
defensible language ("Built an explainable identity/document risk engine…", "Designed explicit
evidence-state handling…", "Ran card-disjoint ML experiments…", "Found poor unseen-card
generalization and deliberately kept the model out of the risk path…"). Only documented metrics
are used; validation performance is not presented as a production metric.

**Result:** PASS.

---

## 16. Final Demo Script Status

`docs/demo_script.md` is the final polished script ("SmartID-Risk — 5-Minute Buildathon Demo")
matching Section 16's structure and ~5-minute timing. Natural engineering tone; accurate; no live
E2E or EXP003-deployment claim.

**Result:** PASS.

---

## 17. Evaluator Q&A Status

`docs/evaluator_qa.md` created with concise, accurate answers to all 22 required questions,
usable live during Q&A.

**Result:** PASS.

---

## 18. Submission Checklist Status

`docs/submission_checklist.md` created with the full REPOSITORY / TECHNICAL / DEMO / CLAIMS /
BUILDATHON checklist.

**Result:** PASS (complete).

---

## 19. Integrity Audit

Verified at the end of this phase:

- No EXP004 (only an unrun config stub, `experiments/configs/EXP004_efficientnet_b2.json`).
- No new training; no new checkpoint; EXP003 `best_checkpoint.pt` SHA unchanged (`e7b3a5c5…`).
- Frozen split unchanged (`bcd1ad7a…`); manifest unchanged (`de11ad37…`); dataset unchanged.
- Risk policy, thresholds, weights, and evidence semantics unchanged.
- `forgery_ml` remains UNAVAILABLE (`not_wired`, `EvidenceState.UNAVAILABLE`).
- Backend source unchanged (the 3 `M` source files were pre-existing from earlier phases, not
  touched this phase); frontend source unchanged; risk engine unchanged.
- No secrets; no real identity data; nested duplicate repo untouched.
- No commits; no pushes.

**Result:** PASS.

---

## 20. Remaining Warnings

- **W1:** No UI screenshots exist; capture from a local demo using safe fixtures (deferred; not a
  blocker).
- **W2:** Demo sample fixtures are user-provided; safe for a local demo, but facial privacy
  provenance not formally verified — do not distribute as unattended public assets.
- **W3:** Default `SECRET_KEY` (`CHANGE-ME-IN-PRODUCTION`) and localhost-only CORS remain — fine
  for local demo; must change for any non-local use.
- **W4:** Backend port (8000) vs frontend default (8080) differ; port alignment documented.
- **W5:** Live browser E2E is not automated; no claim of it.
- **W6:** Residual sample copies under `./smartidverification/backend/uploads/4/` (nested repo)
  remain untouched per policy.
- **W7:** `experiments/results/` and `models/` are gitignored (large binaries); reproducibility
  relies on documented SHAs and separate artifact handling.

---

## 21. Remaining Blockers

**0 blockers.** The project is coherent, honest, reproducible, and presentation-ready within the
local-demo scope. No CLAIMS, terminology, quantitative, or cleanliness defect requires a source
change.

---

## 22. Final Recommendation

**READY FOR PRESENTATION** within the stated local-demo scope, with the following recommended
pre-submission actions (already prepared as docs; no code changes needed):

1. Rehearse the 5-minute script (`docs/demo_script.md`) and run the demo checklist
   (`docs/demo_checklist.md`) once live.
2. Capture screenshots from the local demo using safe fixtures (optional).
3. Run the submission checklist (`docs/submission_checklist.md`).
4. Keep EXP003 evaluation-only and `forgery_ml` UNAVAILABLE; do not change thresholds/policies.
5. If distributing publicly, consider removing or curating demo fixtures given W2, and overriding
   default secrets/CORS.

All nine audit questions from the objective are answered: the project can be explained in 5
minutes, demonstrated live (local demo), all quantitative claims are defensible, limitations are
disclosed, the Razorpay AI Risk Manager positioning is accurate (no integration claims), the
project is reproducible, the EXP003 non-deployment decision is defensible (card-disjoint
generalization failure), nothing misleading/contradictory/unsafe remains within documented scope,
and the specific remaining steps are captured in the checklist.
