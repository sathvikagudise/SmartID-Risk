# SmartID-Risk — Demo Checklist

Use this checklist before, during, and after a live demo. It assumes the local demo deployment
(see `evaluation/reports/phase8_deployment_readiness_report.md` and
`evaluation/reports/phase8_demo_reliability_report.md`).

---

## BEFORE DEMO

- [ ] Backend starts cleanly (`cd backend && uvicorn main:app --port 8080`), root endpoint
      returns HTTP 200.
- [ ] Frontend starts cleanly (`cd frontend && npm run dev`) and loads in the browser; the
      dev proxy / `VITE_API_URL` points to the backend port (8080) so a first run works with
      no env changes.
- [ ] Authentication works: log in with the seeded demo account (credentials from
      `seed_test_user`; override secrets via environment, never commit them).
- [ ] Safe demo fixtures are available at the repo root (reference them in the demo, do not
      create a copied demo-assets directory — keep the fixtures where they already are).
- [ ] Browser is open on the Verify page; clean state, no stale results.
- [ ] No secrets visible: `SECRET_KEY`, `TEST_USER_PASSWORD`, and any API URLs are provided via
      environment, not shown on screen or in `.env`.
- [ ] No personal data visible on screen: no real names, addresses, ID numbers, real faces,
      credentials, or keys in any open tab.
- [ ] Correct API URL is configured; backend reachable (confirm with a health check).
- [ ] No unrelated tabs or windows open (close/hide anything that could expose personal data
      or look like a distraction).

---

## DURING DEMO

- [ ] Show the normal flow: upload a safe fixture pair (ID-style + selfie-style), run
      verification.
- [ ] Show the risk assessment: policy risk band + policy risk score (framed as a risk
      assessment, not a fraud probability).
- [ ] Show the reasons for the decision, each tied to a specific evidence record.
- [ ] Show the evidence records with their explicit states (AVAILABLE / UNAVAILABLE / UNKNOWN /
      FAILED).
- [ ] Show the limitations of the assessment (claim boundaries).
- [ ] Show an uncertainty state: an INSUFFICIENT_EVIDENCE or unavailable-evidence case with a
      null score — emphasize that missing evidence does not become low risk.
- [ ] Explain the ML evaluation honestly: EXP003 did not generalize to unseen cards and was
      deliberately NOT integrated.

---

## AFTER DEMO

- [ ] Stop the services (backend uvicorn and frontend dev server).
- [ ] Remove any test-upload artifacts produced during the demo from the demo/temp directories
      (these are copies of the safe fixtures, not personal data, but leave the workspace clean).
- [ ] Confirm no sensitive artifacts remain in temp/demo directories.
- [ ] No secrets, real identity documents, or personal data were recorded, copied, or left
      behind.
