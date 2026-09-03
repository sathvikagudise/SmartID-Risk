# SmartID Risk — Phase 8.1 Deployment Readiness & Safe Deployment

**Date:** 2026-09-02
**Gateway:** Phase 8.1 (Deployment Readiness & Safe Deployment)
**ML experimentation:** CLOSED
**Deployment principle honored:** *Do NOT deploy an imaginary production fraud detector.*
This report packages the ACTUAL CURRENT architecture — the risk engine that fuses face +
heuristic forgery + OCR with `forgery_ml` UNAVAILABLE and liveness a stub — not an imagined
EXP003-driven fraud detector.

---

## 1. Objective

Determine the safest, most reproducible way to deploy the CURRENT SmartID-Risk application
for portfolio demonstration, Razorpay buildathon demonstration, evaluator review, and local
reproducibility. Produce a working deployment plan and, where feasible, a safe deployment
configuration — without optimizing for "production-ready" claims and without altering ML,
policy, thresholds, model integration, or dependencies.

## 2. Current Architecture

| Layer | Technology | Entry Point | Notes |
|-------|-----------|-------------|-------|
| Backend API | FastAPI 0.95.2 + uvicorn 0.23.1 | `backend/main.py` → `app = FastAPI(...)` | ASGI object named `app` in module `main` |
| Backend ASGI import | `uvicorn main:app` (run from `backend/`) | **NOT** `app.main:app` | `main.py` lives at repo `backend/main.py`, not inside the `app/` package |
| Auth | JWT (`python-jose`), role-based (admin/user) | `/auth/*` | Seeded `admin` (admin) and `demo` (user) users at startup |
| Verification | Legacy Smart ID pipeline | `/verify/*` | Face (insightface→MTCNN→face_recognition fallback), OCR (craft+crnn / tesseract), heuristic forgery |
| Risk engine | Deterministic evidence fusion (Phase 5) | additive, non-fatal | Fuses face + image_forgery + ocr_quality; `forgery_ml` UNAVAILABLE; liveness UNAVAILABLE |
| Database | MySQL (preferred) → SQLite fallback | `app/db/connection.py` | Startup calls `init_db()` + `seed_test_user()` |
| Frontend | Vite 8 + React 19 (TS) | `frontend/` | `npm run build` = `tsc -b && vite build`; API base via `VITE_API_URL` |

## 3. Deployment Dependency Map

```
Frontend (Vite build → static dist/)
  └─ VITE_API_URL → Backend (Axios baseURL, default fallback http://127.0.0.1:8080)
Backend (FastAPI/uvicorn)
  ├─ Heavy CPU ML at startup:
  │    CRAFT text detector (torch)
  │    CRNN OCR (torch)
  │    insightface ArcFace buffalo_l (ONNX Runtime; weights auto-downloaded to ~/.insightface on first run)
  │    MTCNN + InceptionResnetV1 (facenet-pytorch / torch)
  ├─ OCR: pytesseract (requires a system `tesseract` binary)
  ├─ Image: opencv-python, Pillow, numpy
  ├─ DB: PyMySQL / SQLAlchemy → SQLite fallback
  ├─ Auth: python-jose, passlib[bcrypt]
  └─ Persistence: local filesystem (UPLOAD_DIR, REPORTS_DIR, SQLite DB)
```

Required process-level facts:
- Backend binds `APP_HOST:APP_PORT` (defaults `127.0.0.1`/`8000`).
- Frontend dev proxy targets `http://127.0.0.1:8080`; prod uses `VITE_API_URL`.
- Ports: backend 8000 (default), frontend 3000 (dev) / static hosting (prod).

## 4. Component Deployability Matrix

| Component | Classification | Rationale |
|-----------|---------------|-----------|
| Backend FastAPI app | B — DEPLOYABLE WITH CONFIGURATION | Starts with `uvicorn main:app` from `backend/`; needs Python 3.11 + deps + writable filesystem |
| CRAFT + CRNN OCR | C — LOCAL-ONLY (CPU, heavy) | torch models loaded at startup; ~seconds; high memory |
| insightface ArcFace | C — LOCAL-ONLY (downloads buffalo_l) | ONNX weights auto-downloaded to `~/.insightface`; needs onnxruntime + network on first run |
| MTCNN + ArcFace | C — LOCAL-ONLY | facenet-pytorch + torch on CPU |
| pytesseract OCR | C — LOCAL-ONLY | Requires a system `tesseract` binary installed on the host |
| MySQL | E — REQUIRES EXTERNAL SERVICE (optional) | Falls back to SQLite automatically if unreachable |
| SQLite | B — DEPLOYABLE WITH CONFIGURATION | Local file `data/smartid.db`; needs persistent filesystem |
| Auth / JWT | A — DEPLOYABLE AS-IS | Works out of the box with seeded users |
| Uploads / reports storage | B — DEPLOYABLE WITH CONFIGURATION | Local paths `UPLOAD_DIR`, `REPORTS_DIR`; needs writable persistent volume |
| Frontend (static build) | A — DEPLOYABLE AS-IS | `vite build` produces static `dist/` |
| Frontend `vitest` | C — LOCAL-ONLY / NOT CONFIGURED | `vitest` not in devDeps (pre-existing); cannot run |

General cloud serverless (Render free tier, Vercel functions) is **not** a natural fit because
the backend loads multiple large CPU ML models and depends on a persistent local filesystem and
a system tesseract binary. Substantial architectural refactor would be required — classified as
future work (Section 19 / 24).

## 5. Environment Variables

| Variable | Default | Class | Notes |
|----------|---------|-------|-------|
| `APP_HOST` | `127.0.0.1` | optional / dev-only | set `0.0.0.0` to expose beyond localhost |
| `APP_PORT` | `8000` | optional / dev-only | |
| `SECRET_KEY` | `CHANGE-ME-IN-PRODUCTION` | **secret / REQUIRED for shared demo** | must be overridden for any non-local deployment |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `1440` | optional | |
| `TEST_USER_PASSWORD` | `admin123` | **secret / dev-only default** | shared default password for seeded admin+demo users; override for shared demo |
| `DB_HOST` / `DB_PORT` / `DB_NAME` / `DB_USER` / `DB_PASSWORD` | localhost/3306/smartid/root/empty | required-for-MySQL / optional | unset → SQLite fallback |
| `UPLOAD_DIR` | `./uploads` | dev-only | local path |
| `REPORTS_DIR` | `./uploads/reports` | dev-only | local path |
| `AUTO_DELETE_SECONDS` | `0` | optional / dev-only | auto-delete uploaded files after N seconds |
| `ENCRYPT_UPLOADS` | `false` | optional | writes encrypted copy next to each file |
| `VITE_API_URL` (frontend) | `http://127.0.0.1:8080` | dev default | set to the real backend origin for prod/demo build |

A `backend/.env.example` was created with placeholder values (no real secrets) because the
README's setup (`cp .env.example .env`) referenced a file that did not exist (Section 16).

## 6. Filesystem / Storage Audit

- Uploads stored at `<UPLOAD_DIR>/<user_id>/<request_id>/{id_image_*,selfie_*}`.
- Reports stored at `<REPORTS_DIR>/<user_id>/{request_id}.json` and written into the DB row
  (`report_path`).
- SQLite DB at `<UPLOAD_DIR parent>/data/smartid.db`.
- `AUTO_DELETE_SECONDS` optionally auto-deletes uploaded files (threaded, daemon) for
  disposable demos.
- Paths are NOT exposed to the frontend as navigable URLs; they are local server paths used
  server-side. `meta.id_path`/`selfie_path` echo the server path (internal; not a public file
  route).
- **Deployment implication:** a persistent, writable local filesystem is required. Read-only
  or ephemeral cloud functions would break uploads, reports, and SQLite persistence.
- No cloud storage is introduced (backend has no such support).

## 7. Backend Startup

Verified by actually launching the server this session:

- **Correct prod command:** `cd backend && uvicorn main:app` (or `python main.py`).
- Confirmed `uvicorn app.main:app` **fails** (`Could not import module "app.main"`) because
  `main.py` is top-level in `backend/`, not in the `app/` package. The correct ASGI import
  string is `main:app`.
- Startup loads CRAFT, CRNN, insightface (buffalo_l), MTCNN — ~10–15 s on CPU.
- MySQL connection is attempted and falls back to SQLite cleanly (writes a warning only).
- Root endpoint `GET /` returned HTTP 200 `{"status":"ok",...}`.
- OpenAPI `GET /openapi.json` returned HTTP 200.

No dependency versions were altered to force startup.

## 8. Frontend Build

- `npm run build` (`tsc -b && vite build`) succeeds → static `dist/` (index + assets).
- TypeScript `tsc --noEmit` passes (exit 0).
- API base URL read from `VITE_API_URL` (in `src/lib/api-client.ts`), with a localhost fallback
  of `http://127.0.0.1:8080`. For a demo/prod build set `VITE_API_URL` to the real backend origin
  at build time. No package-version changes were made.
- Dev proxy in `vite.config.ts` targets `http://127.0.0.1:8080`. Note the backend default port
  is 8000; align `VITE_API_URL`/`APP_PORT`/proxy consistently for the chosen demo.

## 9. Local Smoke Test

Ran a real end-to-end smoke against the launched server using existing safe sample fixtures
(no real personal identity documents, no new datasets):

| Check | Result |
|-------|--------|
| A. Frontend builds (`vite build`) | PASS |
| B. Backend imports/starts (`uvicorn main:app`) | PASS |
| C. Health / root endpoint | PASS (HTTP 200) |
| D. Authentication flow | PASS — `demo`/`admin123` (user) and `admin`/`admin123` (admin) both issued JWTs |
| E. Verification route reachable | PASS — `POST /verify/upload` saved files; `POST /verify/run` completed |
| F. Risk block preserved | PASS — ran full pipeline; `risk` block present (`risk_band=MEDIUM`, `risk_score=0.44507`) |
| | Evidence states: face AVAILABLE, **liveness UNAVAILABLE**, image_forgery AVAILABLE, **forgery_ml UNAVAILABLE**, ocr AVAILABLE |
| G. No frontend crash | PASS (typecheck + build; presentation already covered by Phase 7 tests) |

Full pipeline run time ≈ 12.5 s on CPU for the sample pair. Test uploads and reports were
deleted afterward; no artifacts were left in the repo.

## 10. Live E2E Status

- **Backend full-path E2E validated locally** (auth → upload → verify/run → risk block).
- A browser-driven frontend↔backend click-through was not separately automated because no
  browser/Playwright harness is configured and `vitest` is absent. The frontend builds cleanly
  and its risk-dashboard rendering is covered by Phase 7 frontend tests.
- No real identity documents, real biometrics, or new datasets were introduced.
- **Live E2E: locally validated on the backend path; not browser-automated (documented limitation).**

## 11. Deployment Target Analysis

| Target | Backend fit | Frontend | Verdict |
|--------|------------|----------|---------|
| Local demo (current config) | Excellent (verified) | Yes | **Recommended** |
| Containerized local demo (Docker) | Feasible if a base image with tesseract + CPU torch + insightface is built and network is available to fetch buffalo_l weights; needs volume for uploads/SQLite | Serve dist/ | Recommended as the portable demo route (build the image; do not ship weights) |
| Render (free Python web service) | Requires buildpack with tesseract + torch + insightface weights + persistent disk; heavy; slow cold start | Could serve static | Marginal — future work |
| Vercel Functions | Severless, read-only FS + size/time limits conflict with heavy ML + persistence | Native fit | Backend not suitable as-is |
| Heroku / general PaaS | Persistent filesystem (ephemeral) → data loss on restart unless external DB/volume | Fine | Not preferred |

**Recommended: LOCAL DEMO ONLY / containerized local demo.** No cloud target was selected
because the current architecture requires heavy on-host ML, a system `tesseract` binary, model-
weight downloads, and persistent local storage — all of which are local-first. Deploying to a
remote serverless platform would require architectural changes beyond the scope of "package the
current system."

## 12. CORS Configuration

- `backend/main.py` hard-codes `allow_origins` to `http://localhost`, `http://127.0.0.1`,
  `http://localhost:3000`, `http://127.0.0.1:3000` with `allow_credentials=True`, methods/headers `*`.
- For a remote demo served from a different origin, those origins must be added (or the frontend
  served same-origin behind the backend). **No change made** — this is a configuration step for
  the chosen deployment, and CORS should NOT be broadly opened to `*`.

## 13. Authentication / Security Configuration

Positive:
- JWT auth enforced on verification/history endpoints; role-based admin for `/auth/users`.
- Passwords hashed (bcrypt); secret from `SECRET_KEY` env.

Known default/credential considerations (documented, no behavior change):
- Seeded default users `admin` and `demo` share password `admin123` (override via
  `TEST_USER_PASSWORD` at startup). This is a demo default, not a production secret.
- `SECRET_KEY` defaults to `CHANGE-ME-IN-PRODUCTION`; must be overridden for any shared
  deployment.
- No enforced upload size limit / MIME-type validation in the verification routes (files are
  saved as-received and processed). This is acceptable for a demo but should be gated for any
  public exposure.
- Debug mode is not enabled; uvicorn runs the standard ASGI app.

These are documented warnings, not blockers (Phase 8.1 is a readiness review, not a hardening
task, and no critical secret is currently committed).

## 14. Error Exposure Audit

- The additive risk engine is wrapped in a non-fatal `try/except`; on failure it sets `risk=None`
  and logs (does not crash the legacy response).
- Frontend already renders a `risk === null` "Assessment unavailable … not evidence of low risk"
  state, and a request-error state.
- No stack traces are returned to normal API users by default (FastAPI returns 4xx/5xx detail,
  not server filesystem traces).
- No filesystem paths/secrets are exposed in normal responses (the `meta` fields echo server
  upload paths, which are internal and not a public file route — noted in Section 6).
- Existing frontend request-error behavior preserved; no error-handling redesign performed.

## 15. Demo Safety

Yes — the application can be demonstrated safely:
- Uses existing safe sample/synthetic fixtures (top-level sample images) already present; no
  real identity documents, real biometrics, or real customer data are required.
- The risk dashboard shows the honest, current semantics: `forgery_ml UNAVAILABLE`,
  `liveness UNAVAILABLE`, policy risk band, and "not a fraud probability" labeling.
- Demo inputs supported: a pair of an ID-style image and a selfie-style image uploaded via the UI
  or API. Output is the legacy decision + additive AI risk block.
- Caution for a shared/public demo: override `TEST_USER_PASSWORD` and `SECRET_KEY` first
  (Section 13).

## 16. Deployment Artifacts

Created (only what is genuinely useful for a local/containerized demo and the README already
referenced it):
- `backend/.env.example` — placeholder env template (no real secrets) that the README setup
  (`cp .env.example .env`) already points to but which did not previously exist.

Explicitly **not** created (avoiding deployment sprawl / future work): Dockerfile,
docker-compose.yml, render.yaml, Vercel config, deployment scripts. These are only warranted
once a specific containerized/remote path is chosen (Section 24).

## 17. ML Deployment Decision

**EXP003 is NOT deployed into the risk path.** It remains an **evaluation artifact only**:

- The running application never loads `best_checkpoint.pt`; `forgery_ml` is produced
  `UNAVAILABLE` by `evidence/forgery.py` (`not_wired`, `ml_operating_threshold=None`) and never
  contributes to the risk score (verified live in the smoke test — evidence state
  `forgery_ml_probability: UNAVAILABLE` and warning-free `risk` block).
- The EXP003 checkpoint under `experiments/results/` is an evaluation artifact for
  reproducibility; it is NOT a runtime production dependency and is not shipped as the active
  model.
- `forgery_ml` status remains `UNAVAILABLE` (unchanged). No ML score is integrated.

## 18. Regression Results

| Suite | Result | Classification |
|-------|--------|----------------|
| Risk engine (`app/risk_engine/tests/`) | 225 passed | PASS |
| Legacy services (`app/tests/test_services.py`) | 10 pass / 2 fail | KNOWN PRE-EXISTING |
| API route/auth | — | ENVIRONMENT-BLOCKED (pre-existing httpx 0.28.1 vs starlette 0.27.0; TestClient) |
| Frontend typecheck (`tsc --noEmit`) | exit 0 | PASS |
| Frontend production build (`vite build`) | PASS | PASS |
| Backend import/startup smoke | PASS | PASS |

No NEW FAILURES introduced; no dependency, source, policy, or ML changes.

## 19. Known Limitations

1. Heavy, slow CPU ML startup (~10–15 s; CRAFT+CRNN+insightface+MTCNN).
2. Requires system `tesseract` binary (pytesseract) — not a pure-Python deploy.
3. insightface buffalo_l weights auto-download to `~/.insightface` on first run (network needed).
4. Persistent writable local filesystem required (uploads, reports, SQLite DB).
5. Local-only; unsuitable for generic serverless without architectural refactor (future work).
6. CORS is hard-coded to localhost origins; must be updated for any non-local origin.
7. Default seeded credentials (`admin`/`demo`, `admin123`) and default `SECRET_KEY` must be
   changed for any shared deployment.
8. No upload size / MIME validation enforced.
9. Frontend↔backend browser-driven E2E not separately automated (backend path validated).
10. `vitest` absent → frontend unit tests not runnable (pre-existing).
11. Legacy route/auth tests env-blocked (pre-existing).

## 20. Warnings

1. W1 — Do not ship `SECRET_KEY=CHANGE-ME-IN-PRODUCTION` or `admin123` in any shared demo.
2. W2 — CORS must be tightened/configured (never `*`); current origins are localhost-only.
3. W3 — On-host ML + tesseract + weight downloads limit deployability to local/containerized environments.
4. W4 — No upload size/type enforcement for public exposure (demo acceptable).
5. W5 — SQLite file persistence lost if filesystem is not persistent/backed-up.
6. W6 — `forgery_ml` UNAVAILABLE must remain so; do not wire the ML in during deployment.
7. W7 — Browser E2E not automated (documented).

## 21. Blockers

**NEW BLOCKERS: 0.** No source-code authorization change was required. The only corrected item
(this session) was a missing README-referenced `backend/.env.example` — a documentation/config
placeholder addition, not a behavior change.

## 22. Recommended Deployment Target

**LOCAL DEMO (as-is), with containerized local demo as the portable buildathon option.**

Rationale: the verified, reproducible, low-risk path is a local deployment that mirrors the
current architecture exactly (turn-key, no CORS/secret changes needed for localhost). For a
buildathon, a Docker image that includes the Python deps + system tesseract and mounts a
persistent volume for uploads/SQLite is the recommended portable route — built from the existing
`requirements.txt` (this is a candidate Phase 8.2/8.3 future artifact, not created here to avoid
sprawl).

## 23. Exact Deployment Steps (Local Demo)

```bash
# 1. Backend
cd backend
python -m venv venv
source venv/bin/activate            # Windows: venv\Scripts\activate
pip install -r ../requirements.txt
cp .env.example .env                # then EDIT .env: set SECRET_KEY + TEST_USER_PASSWORD
uvicorn main:app --host 127.0.0.1 --port 8000
# NOTE: use `uvicorn main:app` (NOT app.main:app); main.py is top-level in backend/

# 2. Frontend (in a second terminal)
cd frontend
npm install
# For local frontend dev, the Vite proxy points at 127.0.0.1:8080 — align with backend:
#   set VITE_API_URL=http://127.0.0.1:8000 (or adjust APP_PORT / vite proxy to match)
npm run build                       # production static build
npm run dev                         # dev mode on http://localhost:3000

# 3. Verify
#   http://127.0.0.1:8000/            -> {"status":"ok",...}
#   http://localhost:3000/            -> frontend UI
#   Log in with seeded user(s); upload a safe sample ID + selfie pair and review the
#   AI-assisted Risk Assessment block (forgery_ml & liveness shown UNAVAILABLE).
```

Prerequisites on the host: Python 3.11, Node ≥ 20, and a system `tesseract` binary configured
for `pytesseract`. First backend start downloads insightface `buffalo_l` weights (network).

## 24. What Is NOT Being Deployed

- **EXP003** (not wired into the risk path; evaluation artifact only).
- Any "production fraud detector," fraud-prevention, or guarantee-of-verification claim
  (explicitly out of scope).
- A cloud/serverless deployment (would require architectural refactor — future work).
- Dockerfile / compose / render.yaml / Vercel config (deferred until a containerized path is chosen).
- Any new datasets, models, thresholds, policies, or dependencies.

## 25. Conclusion

SmartID-Risk is **ready for a safe local/containerized demo deployment** that faithfully
packages the current architecture. Backend startup, auth, uploads, the full verification
pipeline, and the additive risk block (with `forgery_ml`/liveness UNAVAILABLE) were all verified
live this session using only safe sample fixtures. The system does NOT deploy EXP003 or claim
production fraud detection; it exposes an explainable, uncertainty-aware risk assessment with a
clearly separated legacy decision. Deployment is **local-demo-ready with warnings** (CORS,
default credentials/SECRET_KEY, on-host ML footprint, filesystem persistence) and is **not**
"production-ready."

## 26. Integrity Audit

| Check | Result |
|-------|--------|
| EXP003 checkpoint SHA | MATCH (`e7b3a5…df3f8`) |
| Split CSV SHA | MATCH (`bcd1ad…031a`) |
| Manifest CSV SHA | MATCH (`de11ad…c302`) |
| No EXP004 (results or config) | PASS |
| No retraining / no new checkpoint | PASS |
| No dataset change | PASS |
| No dependency version change | PASS |
| No risk-policy / no ML integration | PASS (`forgery_ml` UNAVAILABLE verified live) |
| Nested duplicate repo untouched | PASS |
| No real secrets added | PASS (`.env.example` is placeholders only) |
| No real identity documents added | PASS (smoke used existing safe samples, then cleaned up) |
| No commits / no pushes | PASS (HEAD unchanged `3194c28`) |
| New/deployment artifact added | `backend/.env.example` (documented) |

---
