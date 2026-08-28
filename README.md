# SmartID Risk

**Explainable AI for Identity and Document Fraud Risk Assessment**

AI-powered identity and document fraud risk assessment system for merchant onboarding, combining face verification, OCR consistency, document forensics, and explainable risk scoring.

> **Important:** This project provides AI-assisted identity and document fraud risk assessment.
> It does not **establish legal identity**, **government-issued document authenticity**, or
> **authoritative KYC approval**.

---

## Overview

**SmartID Risk** extends the original **Smart ID Verification & Forgery Detection System**.
The original Smart-ID project built an end-to-end identity document verification stack — a
FastAPI backend (ArcFace face matching, CRAFT + CRNN OCR, and multi-factor forgery heuristics)
with a React SaaS frontend. SmartID Risk builds on that foundation and adds a rigorous,
leakage-safe **ML research and experimentation pipeline** for **document-forgery risk
scoring**, together with clearly scoped, explainable risk reporting intended for merchant
onboarding workflows.

In short:

- **Original Smart ID** = the application/verification system (backend + frontend + heuristics).
- **SmartID Risk** = the research/experimentation layer that trains and evaluates a
  *learned* forgery-risk model on a properly split, held-out, leakage-controlled dataset, and
  will later feed explainable risk scores back into the onboarding flow.

---

## Development Status

| Phase | Status |
|-------|--------|
| Phase 1 — Requirements & design | Completed |
| Phase 2 — Foundation & heuristics integration | Completed |
| Phase 3 — Dataset acquisition & leakage-safe splitting | Completed |
| Phase 4 — ML pipeline & code audit | Completed |
| EXP001 — GPU training | **Pending** |
| Final forgery-model metrics | **Pending** |
| Risk-engine integration | Future phase |

> **Current status (accurate):** Document-forgery model training and final held-out
> evaluation are currently **pending GPU execution**. No final model accuracy, no final risk
> scores, and no production readiness are claimed in this repository.

---

## Repository Contents

```
smartidverification/
├── backend/                 # Original Smart ID FastAPI backend (source)
├── frontend/                # Original Smart ID React frontend (source)
├── evaluation/
│   └── reports/             # Phase 3/4 reports, code audit, GPU handoff
├── experiments/
│   ├── configs/             # EXP001–EXP006 experiment configs
│   ├── scripts/             # Dataset, preprocess, train, evaluate, run helpers
│   ├── GPU_RUN.md           # How to run training on GPU
│   ├── environment.yml      # Conda environment (GPU-ready)
│   └── requirements.txt     # Python requirements
├── models/                  # Pretrained weights (download separately — not in repo)
├── data/                    # Dataset (download separately — not in repo)
├── README.md
└── .gitignore
```

**Excluded from this repository** (download/acquisition instructions below): raw dataset
files, dataset split/manifest CSVs, model weights and checkpoints, runtime uploads, logs,
databases, secrets, and sample/personal identity images. The `data/` and `models/`
directories exist locally but are intentionally **not** committed.

---

## ML Research Pipeline (SmartID Risk)

The experimentation layer is in `experiments/scripts/`:

- `dataset.py` — dataset definitions and leakage-safe sample routing.
- `preprocess.py` — deterministic evaluation preprocessing + safe train-time augmentation.
- `train.py` — weighted-cross-entropy training with early stopping on validation
  precision-recall AUC; records provenance.
- `evaluate.py` — full metric suite, confusion-matrix output, and threshold selection
  restricted to the **validation** split only (test splits require an explicit threshold).
- `run_experiment.py` — end-to-end experiment driver with artifact writer and SHA-256 hashing.
- `run_smoke_test.py` — pipeline smoke test (8 checks).
- `build_manifest_and_split.py`, `build_provenance_manifest.py`, `verify_*.py`,
  `map_shared_card_content.py` — Phase 3 data-provenance and split-integrity tooling.

Experiment configurations live in `experiments/configs/` (`EXP001`–`EXP006`).
Detailed run instructions are in `experiments/GPU_RUN.md`.

**Leakage-safe evaluation strategy:** the dataset is split once, frozen, and seed-stable
(seed 42, version v1). Unique-card and unseen-card splits are separated so that
held-out evaluation reports honest generalization, and thresholds are chosen only on the
validation split so test metrics are not tuned on.

---

## Dataset

This work uses the **FantasyID** benchmark dataset (public, distribution permitted for
research — [cc-by-4.0](https://creativecommons.org/licenses/by/4.0/) attribution). The raw
dataset is **not** committed to this repository.

To reproduce:

1. Download the FantasyID dataset archive (tarball md5
   `5a6e608762f640db026ac122b4400a72`).
2. Follow `experiments/scripts/acquire_fantasyid.py` to stage it under `data/raw/FantasyID`.
3. Run `build_manifest_and_split.py` to regenerate the frozen split/manifest (we do not commit
   the generated CSVs here; they are regenerated to avoid committing large binaries).

**Note:** the generated split/manifest CSVs and any raw images are intentionally excluded
from Git. Only the reproducible scripts and documentation are committed.

---

## Model Weights

Pretrained model weights are **not** committed (see `models/` on disk): `craft_mlt_25k.pth`
(CRAFT text detection), `crnn.pth` (CRNN text recognition). These are third-party weights and
are downloaded separately per their original sources/licensing; do not assume redistribution
rights. License review is required before any weights in `models/` (including any trained
forgery checkpoints) are distributed.

---

## Setup

### Backend (original Smart ID)

```bash
cd backend
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # configure env vars (never commit .env)
python main.py                   # FastAPI server
```

### Frontend (original Smart ID)

```bash
cd frontend
npm install
npm run dev
```

### Experiment environment (SmartID Risk)

```bash
# GPU recommended for training (see experiments/GPU_RUN.md)
conda env create -f experiments/environment.yml
conda activate smartid-risk
python experiments/scripts/run_smoke_test.py
```

---

## Original Smart ID Foundation (Feature Overview)

The underlying Smart ID system provides:

- **Face verification** — ArcFace (insightface) with RetinaFace detection for matching an ID
  photo against a selfie.
- **OCR text recognition** — CRAFT text detection + CRNN (CTC loss) for text extraction.
- **Forgery heuristics** — ELA (Error Level Analysis), SIFT copy-move, and edge/noise
  inconsistency analysis.
- **Explainable results** — spatial heatmaps and attention maps.
- **Full-stack SaaS** — React frontend, JWT authentication, role-based access (admin/user).
- **HTML report** — downloadable verification report.

---

## Limitations

- This project provides **AI-assisted** identity and document fraud risk assessment. It does
  **not** establish legal identity, government-issued document authenticity, or authoritative
  KYC approval.
- Document-forgery model training and final held-out evaluation are **pending GPU execution**.
- No final accuracy, risk-score, or production-readiness claims are made at this time.
- Model weights are subject to third-party licensing and are not bundled here.

---

## Future Work

- Execute `EXP001` (and follow-on experiments) on GPU.
- Report final held-out metrics and risk-score calibration.
- Integrate the learned risk score into the onboarding/risk-engine flow.
- Docker/Kubernetes deployment.

---

## Conduct & Scope

This project is intended for responsible identity/anti-fraud research and merchant-onboarding
support within applicable legal and regulatory boundaries.

---

Author: Gudise Sathvika
GitHub: [github.com/sathvikagudise](https://github.com/sathvikagudise)
LinkedIn: [linkedin.com/in/sathvikayadav](https://linkedin.com/in/sathvikayadav)
