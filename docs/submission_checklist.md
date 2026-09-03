# SmartID-Risk — Final Submission Checklist

Work through this checklist before submission. It mirrors the final audit in
`evaluation/reports/phase8_final_submission_audit_report.md`.

---

## REPOSITORY

- [ ] README reviewed (title, value prop, architecture, risk engine, ML experiments, deployment
      status, quick start, limitations, security, buildathon relevance, future work).
- [ ] Setup verified (backend `uvicorn main:app`, frontend `npm run dev`, port alignment).
- [ ] No secrets (no `.env` committed; secrets via environment with safe defaults documented).
- [ ] No real identity data (no real names, addresses, ID numbers, faces, or credentials).
- [ ] Documentation links checked (relative links point to existing files).
- [ ] Repository structure checked (no confusing duplicate active project; nested repo documented/ignored).

## TECHNICAL

- [ ] Backend starts cleanly and root endpoint returns HTTP 200.
- [ ] Frontend starts and builds (`tsc --noEmit` and `vite build` pass).
- [ ] Demo scenarios validated (Phase 8.2: 12/12; healthy/LOW, HIGH, INSUFFICIENT_EVIDENCE).
- [ ] Risk-engine tests pass (225/225).
- [ ] EXP003 remains evaluation-only; `forgery_ml` stays UNAVAILABLE.

## DEMO

- [ ] Safe fixtures ready (repo-root sample images; no questionable copies).
- [ ] Demo script rehearsed (see `docs/demo_script.md`; ~5 minutes).
- [ ] Fallback plan ready (see `docs/demo_failure_plan.md`).
- [ ] Uncertainty scenario ready (unavailable/insufficient-evidence case).
- [ ] No personal data visible during demo (checklist in `docs/demo_checklist.md`).

## CLAIMS

- [ ] No unsupported accuracy claims (no "99% accurate" or validation-as-production metrics).
- [ ] No production claim (explicitly local demo).
- [ ] No fraud-prevention guarantee.
- [ ] No official Razorpay integration claim.
- [ ] ML limitation disclosed (EXP003 poor unseen-card generalization; not deployed).
- [ ] Deployment limitation disclosed (local demo; liveness stub; OCR uncalibrated).

## BUILDATHON

- [ ] Problem clearly mapped to the AI Risk Manager concept (merchant onboarding identity/document
      risk).
- [ ] Business motivation explained (reduce chance risky onboarding becomes payment abuse).
- [ ] Explainability demonstrated (risk band, score, evidence, reasons, limitations).
- [ ] Uncertainty demonstrated (INSUFFICIENT_EVIDENCE, null score).
- [ ] Technical tradeoff explained (why a weak ML model was deliberately not deployed).
