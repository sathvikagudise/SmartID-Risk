# SmartID Risk — Repository Migration Plan & Full Inventory

**Project:** SmartID Risk — AI-Powered Identity and Document Fraud Risk Assessment for Merchant Onboarding
**Task:** Prepare the current local tree and push to the new GitHub repo `sathvikagudise/SmartID-Risk`
**Date:** 2026-08-28
**Status of this document:** MIGRATION COMPLETED — approved files pushed to `SmartID-Risk`.

---

## 1. Repositories

| | Value |
|--|-------|
| Old repository (do NOT touch) | `https://github.com/sathvikagudise/Smart-ID-Verification-Forgery-Detection-System.git` |
| New repository (target) | `https://github.com/sathvikagudise/SmartID-Risk.git` |
| Current remote | Smart-ID-Verification-Forgery-Detection-System (fetch+push) |
| Current branch | `main` |
| Current history | 1 commit: `c360e4f` "Initial commit: Smart ID Verification & Forgery Detection System" |

## 2. Repo structure notes (IMPORTANT)

- The **outer** working tree (`C:\...\smartidverification\`) is the canonical tree that
  contains BOTH the original Smart-ID application (`backend/`, `frontend/`, `README.md`,
  `requirements.txt`) AND the Phases 1–4 SmartID Risk work (`data/`, `evaluation/`,
  `experiments/`, `models/`).
- There is a **nested duplicate git repo** at `smartidverification/smartidverification/`
  (same remote + same initial commit). It is a redundant stale copy. **Decision: EXCLUDE from
  the push** (per owner). It stays on local disk, never staged.

## 3. Security scan (Step 12) — result: CLEAN

- No real `.env` file in the tree to be pushed (only `frontend/.env.example`, a template, and
  `experiments/environment.yml`).
- Backend configuration loads all secrets from environment variables with safe defaults
  (`SECRET_KEY` default `"CHANGE-ME-IN-PRODUCTION"`, `DB_PASSWORD` default `""`). No hardcoded
  real credentials, API keys, tokens, or private keys.
- Grep for `api_key|secret|password|token|BEGIN ... KEY` only matched code references (schema
  fields, function params, JWT utilities, test fixtures). Nothing sensitive committed.

---

## 4. CATEGORY A — REQUIRED FOR SMARTID RISK (will include)

**Reports**
- `evaluation/reports/phase3_data_report.md`
- `evaluation/reports/phase4_pipeline_report.md`
- `evaluation/reports/phase4_code_audit.md`
- `evaluation/reports/EXP001_prerun_check.md`
- `evaluation/reports/EXP001_GPU_handoff.md`

**Experiment configs**
- `experiments/configs/EXP001_resnet50_baseline.json`
- `experiments/configs/EXP003_efficientnet_b0.json`
- `experiments/configs/EXP004_efficientnet_b2.json`
- `experiments/configs/EXP005_resnet50_noaug.json`
- `experiments/configs/EXP006_resnet50_safeaug.json`

**Experiment scripts (Phase 3/4)**
- `experiments/scripts/dataset.py`
- `experiments/scripts/preprocess.py`
- `experiments/scripts/train.py`
- `experiments/scripts/evaluate.py`
- `experiments/scripts/run_experiment.py`
- `experiments/scripts/run_smoke_test.py`
- `experiments/scripts/acquire_fantasyid.py` (downloads approved data; script only)
- `experiments/scripts/build_provenance_manifest.py`
- `experiments/scripts/build_manifest_and_split.py`
- `experiments/scripts/run_sanity_check.py`
- `experiments/scripts/verify_shared_overlap.py`
- `experiments/scripts/verify_shared_bonafide_vs_digital3.py`
- `experiments/scripts/verify_identity_overlap_json.py`
- `experiments/scripts/map_shared_card_content.py`

**Environment / reproducibility**
- `experiments/GPU_RUN.md`
- `experiments/requirements.txt`
- `experiments/environment.yml`

## 5. CATEGORY B — USEFUL DOCUMENTATION (will include / rewrite)

- `README.md` → rewrite as SmartID Risk (see Step 8 content below)
- `requirements.txt` (top-level, original app deps)

## 6. CATEGORY C — ORIGINAL SMART ID SOURCE REQUIRED BY THE CURRENT APP (will include)

All currently tracked backend + frontend source (81 tracked files), i.e.:
- `backend/main.py`, `backend/app/...` (auth, db, models, tests, utils, verification, config)
- `frontend/` all tracked source/UI (src, shared/ui, features, lib, pages, config files),
  excluding `node_modules/`, `dist/`, `.env` (handled by `frontend/.gitignore`)
- `.gitignore` (top-level) — will keep/enhance

## 7. CATEGORY D — EXPERIMENT/ML ARTIFACTS

- **Include:** code + configs + reports (Categories A/B) and `experiments/GPU_RUN.md`.
- **Exclude:** `experiments/results/` (checkpoints/smoke outputs), `experiments/checkpoints/`,
  `experiments/logs/`, `experiments/scripts/__pycache__/` — all gitignored.

## 8. CATEGORY E — MUST NOT BE PUSHED

| Item | Reason | Status |
|------|--------|--------|
| `data/` (4.8 GB: raw FantasyID, manifests, splits) | raw/licensed dataset | gitignored (line 29 `data/`) |
| `models/` (craft_mlt_25k.pth, crnn.pth, forgery_model.pkl) | trained weights — **MODEL WEIGHT LICENSE REVIEW REQUIRED** | gitignored |
| `experiments/results`, `checkpoints`, `logs` | large/temporary artifacts | gitignored |
| `backend/data/`, `backend/logs/`, `backend/test_final2.log` | runtime data/logs | gitignored |
| 8 sample/identity images at repo root (`IW image.webp`, `IW2id.jpg`, `Iw2image.jpg`, `mgirl pic.jpg`, `sample id M.jpg`, `sample id2@lady.png`, `sample image of boy.webp`, `sample image.webp`) | personal/sample identity documents | untracked — never stage |
| nested `smartidverification/` | redundant duplicate repo (owner decision: exclude) | untracked — never stage |
| `frontend/node_modules/`, `dist/`, `.env`, `*.local` | deps/secrets | gitignored by frontend/.gitignore |
| `__pycache__/`, `*.pyc`, `.pytest_cache/`, caches, DBs, vens, IDE/OS files | standard exclusions | gitignored |

## 9. CATEGORY F — UNCERTAIN / HUMAN REVIEW

1. **Nested duplicate repo** — resolved: EXCLUDE (owner decision).
2. **Phase-3 scripts** (`acquire_fantasyid.py`, `build_*.py`, `verify_*.py`) — recommended
   INCLUDE (harmless reproducibility scripts, no data). Awaiting confirmation if desired.
3. **Model weights** (`models/*`) — EXCLUDE. Flag: **MODEL WEIGHT LICENSE REVIEW REQUIRED**
   before any future distribution. CRAFT/CRNN weights (`craft_mlt_25k.pth`, `crnn.pth`) are
   third-party; do not assume redistribution rights.
4. **Dataset manifests / splits** (`data/manifests`, `data/splits`) — EXCLUDE from push
   (license/uncertainty). Instead: keep the manifest/split **generation scripts** (Category A)
   + dataset-acquisition documentation.
5. **Sample-ID images** — EXCLUDE from push; remain on local disk only.

---

## 10. Proposed staging plan (once approved)

- Stage **explicit paths only** — NEVER `git add .` / `git add -A`.
- Include: README.md, requirements.txt, .gitignore, backend/** (source), frontend/** (source;
  node_modules/.env excluded), evaluation/reports/** (5), experiments/configs/** (5),
  experiments/scripts/** (14 .py — exclude __pycache__), experiments/GPU_RUN.md,
  experiments/environment.yml, experiments/requirements.txt, plus `data/.gitkeep` +
  `data/README.md` (how to obtain the approved dataset) if desired.
- Exclude everything in Category E / F(1,3,4,5).
- After staging: `git status`, `git diff --cached --stat`, `git diff --cached --name-only`,
  and a final sensitive-content re-check.
- Then: set remote to `SmartID-Risk.git`, `git commit -m "Initialize SmartID Risk project"`,
  push `main` (no force push). Pause if GitHub auth is required.

## 11. README content plan (Step 8) — no fabricated ML claims

Title **SmartID Risk**; subtitle **Explainable AI for Identity and Document Fraud Risk
Assessment**. Sections: Problem, Motivation, Existing Smart-ID foundation, SmartID Risk
extension, System architecture, Current capabilities, ML pipeline, Dataset methodology,
Leakage-safe evaluation strategy, Current development status, Limitations, Future work,
Setup instructions, Dataset acquisition instructions, Training instructions,
License/third-party attribution. Must state:
> "Document-forgery model training and final held-out evaluation are currently pending GPU execution."

Project description (GitHub): *"AI-powered identity and document fraud risk assessment system
for merchant onboarding, combining face verification, OCR consistency, document forensics, and
explainable risk scoring."* No claims of Razorpay/Aadhaar/KYC-authority/production unless
implemented.

## 12. Current SmartID Risk status (to be stated accurately)

- Phase 1 — completed
- Phase 2 — completed
- Phase 3 — completed
- Phase 4 pipeline — completed
- Phase 4 GPU training — **pending**
- EXP001 — **pending GPU execution**
- No trained forgery model, no final accuracy, no unseen-card result, no production readiness.

---

## 13. Decision gate

Per owner approval, the approved inventory was staged, committed, and pushed.

---

## 14. Migration result (post-push)

| Item | Value |
|------|-------|
| New repository | `https://github.com/sathvikagudise/SmartID-Risk.git` |
| Branch (remote) | `main` |
| Final commit (local + remote) | `d4d2ce8ddffedce4a817e108c4ac2c85a0443675` — "Initialize SmartID Risk project" |
| History | Single clean root commit (no old history) |
| Files pushed | 109 |
| Raw dataset files pushed | 0 |
| Identity/sample documents pushed | 0 |
| Secrets pushed | 0 |
| Database files pushed | 0 |
| Model checkpoints/weights pushed | 0 |
| Nested repository files pushed | 0 |
| Image/sample files pushed | 0 |

**Excluded categories (confirmed absent on remote):**
- `data/` (raw FantasyID, manifests, splits)
- `models/` (craft_mlt_25k.pth, crnn.pth, forgery_model.pkl — license review pending)
- `experiments/results|checkpoints|logs`
- backend runtime data/logs, `*.db`
- sample/identity images, nested `smartidverification/` repo
- node_modules, caches, `__pycache__`, `*.pyc`, secret files

**Security scan result:** CLEAN — no hardcoded real secrets, API keys, private keys, or tokens
in pushed content. Backend config loads secrets from environment variables with safe defaults.
`frontend/.env.example` is a harmless template (`VITE_API_URL` only).

**Dataset status:** Raw dataset, splits, and manifests NOT pushed (regenerated locally via
committed scripts; FantasyID cc-by-4.0). Upload instructions in README.

**Model-weight status:** Pushed = 0. `models/*` weights remain local only;
**MODEL WEIGHT LICENSE REVIEW REQUIRED** before any future distribution.

**SmartID Risk status (accurate):** Phase 1–3 completed; Phase 4 pipeline/code audit
completed; EXP001 GPU training PENDING; final forgery-model metrics PENDING; risk-engine
integration future.

REPOSITORY MIGRATION STATUS:
COMPLETED

New repository:
https://github.com/sathvikagudise/SmartID-Risk

Commit:
d4d2ce8ddffedce4a817e108c4ac2c85a0443675

Branch:
main

Sensitive/raw data pushed:
ZERO

Model weights pushed:
ZERO

EXP001:
PENDING GPU EXECUTION
