# SmartID-Risk — Demo Failure Plan

Short fallback plan for a live demo. Principle: never improvise unsafe workarounds, and never
claim live E2E validation that wasn't run.

---

## If the backend fails

- Restart the backend: `cd backend && uvicorn main:app --port 8080`.
- Confirm it's up with a health check (`/` returns HTTP 200).
- If startup hangs on heavy ML load, allow the 10–15s load time; do not describe a partially
  loaded backend as ready.

## If the frontend fails

- Restart the frontend: `cd frontend && npm run dev`.
- Confirm `VITE_API_URL` / dev proxy points to the backend port (8080).
- Confirm the risk page mounts; if the dev server is slow, wait for "ready" output.

## If a verification fixture fails

- Switch to another **safe** fixture already in the repository (the repo-root sample images).
- Do not grab an arbitrary or questionable image for a live demo.

## If live E2E is unavailable

- Do not claim a live end-to-end demo ran.
- Fall back to demonstrating a **deterministic risk-engine scenario** via the documented engine
  tests / a static result, and explain what a live run would show.

## If an external dependency fails (e.g., OCR/tesseract missing, no face library)

- Use the documented local fallback (MySQL→SQLite already falls back). OCR/face absence makes
  those evidence channels UNAVAILABLE, which the engine handles as INSUFFICIENT_EVIDENCE — this
  can actually be shown as a strength (uncertainty surfaced, not hidden).

---

**Rules:**
- Never copy a questionable image into the demo.
- Never fabricate a screenshot, metric, or "live" result.
- Never run unapproved installs or environment changes mid-demo.
- If a dependency genuinely blocks the demo and no safe fallback exists, stop and explain the
  limitation rather than improvise.
