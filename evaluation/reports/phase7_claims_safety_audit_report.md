# SmartID Risk — Phase 7.7 Final Claims & Safety Audit

**Date:** 2026-09-02
**Gateway:** FINAL PHASE 7 GATE
**Method:** Adversarial audit as if reviewed by a skeptical technical evaluator, security
reviewer, or Razorpay Risk Manager interviewer.
**ML experimentation:** CLOSED (no training, no EXP004, no new artifacts).

---

## 1. Objective

Perform an adversarial audit of every public claim, piece of user-facing wording, API
semantics, and documentation statement to determine whether SmartID-Risk can be defended
before a skeptical evaluator, and whether any safety/uncertainty/legal claim is unsafe.

## 2. Audit Scope

Reviewed:

- Source code: `backend/app/risk_engine/` (bands, forgery evidence, decision model),
  `backend/app/schemas/verification.py`, frontend `RiskDashboard.tsx`, `VerifyPage.tsx`,
  `DashboardPage.tsx`, `HistoryPage.tsx`, `AdminPage.tsx`, `types.ts`.
- `README.md` (full), `docs/architecture.md`, `docs/evaluation.md`, `docs/reproducibility.md`.
- 19 evaluation reports across Phases 3, 4, 5, 6, 7.1–7.6 (incl. EXP001/EXP002/EXP003).

Governance applied: documentation/UI wording defects may be fixed narrowly; any source-code
behavior change was to be reported as a BLOCKER. No source changes were required.

## 3. High-Risk Claim Search

Searched all docs, README, and user-facing frontend strings for strong terms
(fraud prevention, safe, verified, authentic, guaranteed, production-ready, accurate,
probability, compliance, KYC, trusted, prevents, licensed, etc.).

Every match resolved to SUPPORTED, UNSUPPORTED (negated), or CONTEXT-DEPENDENT as follows:

| Claim / Term | Verdict | Where resolved |
|--------------|---------|----------------|
| "not a fraud prevention system" | SUPPORTED (negation is accurate) | README:9, docs/evaluation:240 |
| "detects identity/document anomalies" | SUPPORTED (anomaly/risk evidence) | README:5 |
| "does not establish legal identity / KYC" | SUPPORTED (accurate negation) | README:8, architecture:232 |
| "prevents payment abuse" | SUPPORTED as **NO** (negated claim) | README claims matrix |
| "production-ready" | SUPPORTED as **NO** for EXP003 | README:349, evaluation:157/251 |
| "guarantees identity authenticity" | SUPPORTED as **NO** (negated) | evaluation:256 |
| "Commercially licensed/usable" | CONTEXT-DEPENDENT → made precise | README dataset, reproducibility (fix #3/#5) |
| "domain-shift / shortcut-learning" | CONTEXT-DEPENDENT → hedged as hypothesis | README, evaluation (fix #2/#4) |

No un-hedged, un-negated strong claim survived. All remaining strong phrases either
correctly negate a claim or are scoped to evidence (e.g. FP-cost attributions, JPEG 100%).

## 4. Risk-Band Semantics

Audited LOW / MEDIUM / HIGH / INSUFFICIENT_EVIDENCE across `<models/decision.py`,
`RiskDashboard.tsx`, README, docs.

- LOW = "Low policy risk assessment" + "does not verify identity or certify the document
  as authentic." Correctly never means verified/safe/authentic/fraud-free.
- HIGH = "Elevated risk assessment" + "This is a risk signal; it is not a definitive
  finding of fraud." Never means fraud detected / fraudulent person / forged proven.
- MEDIUM = "Moderate policy risk assessment." Never implies probable fraud.
- INSUFFICIENT_EVIDENCE = "did not have enough usable evidence"; score None, never 0.0.

**Verification:** `decision.py` docs (LOW = "all critical evidence available and
consistently low") and frontend `BAND_STYLES` confirm all four are policy-signal labels,
not person-level verdicts. PASS.

## 5. Risk-Score Semantics

Audited every `risk_score` reference (schema, docs, frontend).

- Schema `RiskBlockAPI.risk_score` explicitly: "NOT a calibrated probability."
- Frontend labels it "Policy risk score" / "A policy risk score, not a fraud probability."
- README limitations: "No calibrated fraud probability — risk scores are policy-based."

Never described as fraud probability / percentage chance of fraud / calibrated probability.
The legacy `score` (separate field) is documented as "Legacy combined score." PASS.

## 6. ML Model Claim Audit

EXP001/EXP002/EXP003 references verified:

- EXP003 clearly experimental/evaluation-only; `forgery_ml` always UNAVAILABLE
  (`evidence/forgery.py` `not_wired`, `ml_operating_threshold: None`).
- Unseen-card generalization failure visible everywhere (ROC-AUC 0.4386, 75.3% FPR).
- Validation performance (0.9906) is consistently labeled as on the 378-image validation
  set, never as production performance.
- Threshold 0.435 identified as a frozen evaluation threshold throughout.
- No "production-ready," no "detects all forgeries," no "guarantees authenticity."

**Fix #1** corrected a README transposition ("all are frozen and unevaluated" →
"…NOT production-integrated"). PASS after fix.

## 7. Held-Out Evaluation Claim Audit

Phase 7.3 scope verified: 752 unseen-card images / 151 unseen cards, card-disjoint,
ROC-AUC 0.4386, 75.3% bonafide FPR at frozen threshold 0.435, confusion matrix
(TN 74, FP 226, FN 175, TP 277).

No wording transforms these into production accuracy / production fraud rate / expected
real-world FPR / guaranteed behavior. "What it does NOT prove" sections bound each claim.
PASS.

## 8. Generalization Claim Audit

- Validation strong, unseen-card poor — both clearly stated and separated.
- Domain-shift / shortcut-learning wording previously asserted as a *fact* ("issue,"
  "the domain-shift signature persists").

**Fixes #2 and #4** reworded these to "most plausibly explained as … an interpretation of
the results, not a proven causal mechanism" and "consistent with a domain-shift/shortcut-
learning interpretation … (a hypothesis, not a proven mechanism)."

No claim states the model generalizes reliably to production. PASS.

## 9. Risk Engine Claim Audit

Supported claims verified against implementation and Phase 7.2 report:

- Deterministic (100-repetition bit-identical — re-verified this session, 225 tests).
- Evidence-driven, uncertainty-aware, explicit evidence states.
- Missing evidence never silently becomes LOW (12 safety invariants; 20 adversarial
  malformed inputs never LOW).
- Explainable — reasons reference real backend rules/evidence.

These are not inflated into "fraud detector accuracy," "real-world fraud prevention,"
"guaranteed fraud detection," or "production fraud prevention." PASS.

## 10. False-Positive Cost Claim Audit

Phase 7.4 report and all docs verified:

- Current operational ML FP cost = **$0** (`forgery_ml` UNAVAILABLE, never fused).
- $180K–$512K figures explicitly hypothetical sensitivity analysis under stated
  assumptions, labeled throughout ("ALL values are hypothetical", "not actual business
  costs", "does NOT prove Razorpay faces $X").
- 75.3% stated precisely as "false-positive rate among bona-fide samples in the frozen
  unseen-card test," never as "75.3% of users would be rejected."

No statement presents the figures as Razorpay's actual cost. PASS.

## 11. Dataset / License Claim Audit

Phase 3 report verified against Zenodo record 17063366, DOI, bundled README, project page.

- FantasyID provenance, size (3,284 images / 533 cards), and card-disjoint split accurate.
- License sourced from official record + bundled README (not inferred).
- Original README/reproducibility wording ("CC-BY-4.0 including commercial use") was
  overbroad because the separate restricted `FantasyID-val` record is non-commercial.

**Fixes #3 and #5** scoped the license to "train/ and test/ images used by this project"
and added "This is not a legal determination." No unsupported "commercially safe" legal
guarantee remains. No legal conclusions offered. PASS after fix.

## 12. Biometric / Identity Claim Audit

- Face evidence described as match/similarity evidence, not identity authentication.
- ArcFace cosine similarity does not equal legal identity verification — docs state the
  system "does NOT claim identity verification, document authenticity, or KYC compliance."
- No claim of proof that a person is who they say they are. PASS.

## 13. Liveness Claim Audit

- Liveness is a constant stub (0.8) and the adapter forces it to UNAVAILABLE /
  `stub_not_validated` (invariant #9). Validated liveness is NOT claimed.
- No claim of "live person verified," "spoof-proof," "liveness guaranteed,"
  "anti-spoofing guaranteed." README limitation explicitly notes the stub. PASS.

## 14. Security / Privacy Claim Audit

- Claims limited to what is implemented: no raw OCR text/image bytes/PII in risk block;
  JWT + role-based access; no secrets committed; data/models excluded from version control.
- README explicitly: "research/prototype system, not a production security-certified system."
- No compliance certifications, no inferable security properties beyond JWT. PASS.

## 15. Error / Uncertainty Safety Audit

Verified for null risk, INSUFFICIENT_EVIDENCE, UNAVAILABLE/UNKNOWN/FAILED, request errors,
malformed input, and risk-engine errors:

- No fallback LOW, no fallback SAFE, no fabricated score.
- Risk `null` → frontend "Risk assessment unavailable … This is not evidence of low risk."
- `RiskDashboard` `risk === null` path renders an unavailable-state card (never green success).
- Malformed input tolerance (20 adversarial cases) never produces LOW (Phase 7.2, re-run 225).

PASS. One legacy surface (see section 19) is documented rather than hidden.

## 16. API Contract Audit

`backend/app/schemas/verification.py` and `frontend/.../types.ts` cross-checked:

- Status/risk_band/risk_score/evidence-state semantics consistent across backend ↔ frontend.
- `risk_score: Optional[float]` + `risk: Optional[RiskBlockAPI]` represent null appropriately
  (null only when engine raised; internally INSUFFICIENT ⇒ score None).
- No field name or doc implies unsupported certainty; `ml_operating_threshold: None` is explicit.
- Legacy `status: "verified"|"rejected"` preserved and labeled "legacy decision."

No API redesign performed. PASS.

## 17. Explainability Audit

"Explainable" verified to mean: reasons map to actual backend rules/evidence records
(`reasons[].evidence_id`), evidence references traceable, limitations surfaced, and no
fabricated causal explanation added by the frontend. Does NOT claim causal mechanism proof,
model interpretability proof, or human-level explanation. PASS.

## 18. Model-vs-Policy Distinction

The MODEL (EXP003 experimental classifier, poor unseen-card generalization, NOT integrated)
and the RISK ENGINE (deterministic evidence-fusion policy layer, tested, uncertainty-aware)
are kept distinct across README, docs, and the API contract. No documentation collapses them
into a single "AI fraud accuracy" claim. PASS.

## 19. Buildathon Claim-Safety Matrix

| Potential Claim | Safe to Say? | Exact Evidence | Safer Wording if Needed |
|----------------|--------------|----------------|-------------------------|
| "AI risk engine" | Yes (scoped) | Risk engine fuses face/heuristic/OCR evidence | "AI-assisted risk assessment engine" |
| "fraud detection" | No as absolute | No real-world ground truth | "fraud risk assessment / anomaly detection (triage aid)" |
| "forgery detection" | Partial | Heuristic forgery evidence only | "heuristic document-forgery risk signals" |
| "explainable" | Yes | reasons↔evidence_id traceable | — |
| "production-ready" | **No** | Not deployed/validated live | "research/prototype, not production-certified" |
| "99% accurate" | **No** | No such figure; validation 0.9906 ROC-AUC ≠ accuracy | cite metrics with scope (validation only) |
| "0.4386 ROC-AUC" | Yes | Phase 7.3 unseen-card, 4-way verified | always bind to unseen-card scope |
| "75.3% FPR" | Yes | bona-fide FPR in frozen unseen-card test | never "75.3% of users rejected" |
| "deterministic" | Yes | 100-repetition bit-identical | — |
| "uncertainty-aware" | Yes | explicit evidence states, no silent LOW | — |
| "prevents fraud" | **No** | Not a prevention system | "supports risk review before go-live" |
| "current ML score used by risk engine" | **No** | `forgery_ml` always UNAVAILABLE | "ML score is NOT wired in" |
| "hypothetical cost" | Yes | Phase 7.4 sensitivity only | must carry "hypothetical assumptions" label |
| "commercially licensed dataset" | Scoped | train/test CC-BY-4.0; val restricted, unused | "train/test images used here are CC-BY-4.0" |

## 20. User-Facing Text Audit

Reviewed every frontend string (headings, badges, alerts, buttons, status labels,
explanations, loading/error states).

- `RiskDashboard` state strings all safe (see sections 4, 5, 15).
- The additive risk section is labeled "AI-Assisted Risk Assessment" and separated from
  legacy output.

**Legacy surface (documented, not behavior-changed):** `VerifyPage` shows a legacy
`status: "verified"` green banner + "Confidence: %" from the original heuristic pipeline.
This is preserved by design (Phase 6 "Legacy UI preservation"; LIMITATION #13), and is NOT
the AI risk assessment. It could be misread, so **fix #6/#7** document this explicitly in
the README limitations and architecture docs rather than altering behavior (which Phase 7.7
forbids). The authoritative risk view is the separate Risk Dashboard.

## 21. README Audit

Line-by-line review of project title, description, architecture, features, ML section,
evaluation, setup, dataset, limitations, claims matrix, security, and reproducibility.

Key outcomes:
- 3 wording defects fixed (sections 6, 8, 11): "unevaluated"→"NOT production-integrated";
  "domain-shift/shortcut-learning issue"→hedged as interpretation; license scoping.
- New limitations row added for the legacy banner (fix #6).
- No stale claim from the original project contradicts SmartID-Risk; legacy behavior is
  explicitly labeled as legacy throughout.

## 22. Fixes Made

All fixes are **documentation/UI wording only** — no source, behavior, threshold, model,
policy, dataset, or dependency changes.

| # | File | Fix | Reason |
|---|------|-----|--------|
| 1 | `README.md` | "All are frozen and unevaluated." → "…NOT production-integrated." | Removed contradiction (experiments WERE evaluated) |
| 2 | `README.md` | "domain-shift / shortcut-learning issue" → "most plausibly explained as … interpretation, not a proven causal mechanism" | Section 8: hypothesis, not proven mechanism |
| 3 | `README.md` | Scoped CC-BY-4.0 to train/test images used; noted restricted val unused; "not a legal determination" | Section 11: avoid overbroad license claim |
| 4 | `docs/evaluation.md` | "domain-shift signature persists" → "consistent with … interpretation (a hypothesis, not a proven mechanism)" | Section 8 hedging |
| 5 | `docs/reproducibility.md` | "CC-BY-4.0 (including commercial use)" → "CC-BY-4.0 for train/test images used here (restricted val not used); not a legal determination" | Section 11 scope |
| 6 | `README.md` | Added limitations row: legacy "Verified"/"Confidence%" banner reflects original heuristic pipeline, not the AI risk assessment | Section 19/20: document legacy surface, don't hide it |
| 7 | `docs/architecture.md` | Added bullet clarifying legacy banner is NOT the AI risk assessment; readers should use the Risk Dashboard | Section 20 consistency |

## 23. Test Results

| Suite | Result | Classification |
|-------|--------|----------------|
| Risk engine (`app/risk_engine/tests/`) | 225 passed | PASS |
| Legacy services (`app/tests/test_services.py`) | 10 pass, 2 fail | KNOWN PRE-EXISTING |
| API route/auth | — | ENVIRONMENT-BLOCKED (pre-existing httpx 0.28.1 vs starlette 0.27.0) |
| Frontend typecheck (`tsc --noEmit`) | exit 0 | PASS |
| Frontend build | PASS (earlier phase; no frontend change this session) | PASS |

No frontend files were changed this session (all fixes were in `README.md` / `docs/`), so
frontend tests were not re-run beyond typecheck. No NEW FAILURES introduced.

## 24. Remaining Warnings

1. W1 — Legacy "Verified"/"Confidence%" banner persists (documented; could be misread as AI verification; authoritative view is the Risk Dashboard).
2. W2 — Live-image end-to-end frontend↔backend path not validated with real images.
3. W3 — API route/auth tests environment-blocked (httpx/starlette), pre-existing.
4. W4 — `vitest` absent from frontend devDeps; frontend unit tests cannot be run.
5. W5 — Legacy `test_services.py` has 2 pre-existing failures (unrelated to risk engine).
6. W6 — No real merchant-onboarding traffic; all results are on the FantasyID dataset.
7. W7 — Risk scores are policy-based, not calibrated probabilities (by design).
8. W8 — Liveness is a stub (no real anti-spoofing signal measured).
9. W9 — License is context-scoped (train/test CC-BY-4.0; val restricted, unused); not a legal determination.

## 25. Blockers

No source-code behavior change was required by this audit. **NEW BLOCKERS: 0.**

## 26. Integrity Audit

| Check | Result |
|-------|--------|
| EXP003 checkpoint SHA | MATCH (`e7b3a5…df3f8`) |
| Split CSV SHA | MATCH (`bcd1ad…031a`) |
| Manifest CSV SHA | MATCH (`de11ad…c302`) |
| No EXP004 | PASS |
| No new checkpoint / no training | PASS (only pre-existing EXP001/EXP002/EXP003 artifacts) |
| No dataset change | PASS |
| No dependency change | PASS |
| No risk-policy change | PASS |
| No evaluation-metric change | PASS |
| Nested duplicate repo untouched | PASS (git log unchanged: `c360e4f`) |
| No commits / no pushes | PASS (HEAD unchanged: `3194c28`) |

## 27. Final Conclusion

### A. What SmartID-Risk can safely claim
- A deterministic, evidence-driven, explainable risk-engine fusion layer (face + heuristic
  forgery + OCR) that is uncertainty-aware and never treats missing evidence as safe.
- Controlled policy tests pass (225), 12 safety invariants, determinism verified.
- EXP003 and all ML experiments do NOT generalize to unseen card identities
  (ROC-AUC 0.4386, 75.3% bonafide FPR) and are NOT production-integrated (`forgery_ml`
  UNAVAILABLE). This failure is honestly reported and reproducible.
- Current operational ML false-positive cost is $0; the $180K–$512K figures are
  explicitly hypothetical under stated assumptions.
- These are research/prototype results on the public FantasyID dataset (train/test
  CC-BY-4.0), fully reproducible from frozen SHA-verified artifacts.

### B. What SmartID-Risk can NOT claim
- Fraud prevention, production-ready status, real-world fraud accuracy, calibrated fraud
  probability, guaranteed/liveness-protected identity verification, KYC/compliance
  certification, guaranteed authenticity, or Razorpay-specific costs.

### C. Strongest defensible Razorpay Risk Manager framing
> "An AI-assisted merchant onboarding risk engine that fuses face similarity, heuristic
> document-forgery, and OCR-quality evidence into an explainable, uncertainty-aware policy
> risk assessment — surfacing why a document was flagged before a merchant goes live.
> It is a triage aid, not a prevention or KYC system. The experimental forgery ML is
> reported but deliberately NOT wired in because it failed card-disjoint generalization;
> the engine degrades safely to 'insufficient evidence' rather than silently treating
> missing information as low risk."

### D. Remaining limitations
Poor ML generalization, no live/traffic validation, uncalibrated policy scores, liveness
stub, environment-blocked route tests, absent vitest, legacy banner readability, scoped
licensing. All are disclosed with severity and impact.

### E. Ready for Phase 8?
**Yes.** The repository is claim-consistent, technically honest, reproducibility-verified,
and carries no blockers. It is NOT "production-ready," and no document claims it is. It is
ready for deployment/buildathon polish under the disclosed limitations.

## 28. Next Phase

`PHASE 8 — DEPLOYMENT & BUILDATHON POLISH`

---
