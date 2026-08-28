# Phase 4 — Model Pipeline, Training Procedure & Reproducibility

**Project:** SmartID Risk (AI-Powered Identity Fraud & Merchant Onboarding Risk Detection)
**Phase:** 4 — Model training/evaluation pipeline (build + CPU smoke test; GPU run deferred)
**Date:** 2026-08-28
**Status decision context:** GPU training deferred per user choice ("Build full pipeline +
smoke test, defer GPU run"). Local machine is CPU-only.

---

## 1. Objective of this phase

Build the **complete, reproducible Phase 4 model pipeline** (data loading -> preprocessing ->
training -> validation -> threshold selection -> held-out evaluation -> report) and **prove it
works end-to-end with a tiny CPU smoke test**. Do NOT train the full model locally and do NOT
fabricate any performance metrics. All real performance numbers require the deferred GPU run.

---

## 2. Phase 4 parts and status

| # | Part | Status | Notes |
|---|------|--------|-------|
| 1 | Dataset loader | DONE | `experiments/scripts/dataset.py`; reads frozen split + manifest; no raw data modified |
| 2 | Leaked-data controls | DONE | Re-coupled; `dataset.verify()` re-checks card-disjointness invariants at runtime |
| 3 | Train/val/held-out split confirmation | DONE | Uses frozen `fantasyid_split_v1.csv` (Phase 3) |
| 4 | Preprocessing/augmentation policy | DONE | `preprocess.py`, versioned (pp_v1), forensically-safe-margin aug |
| 5 | Training loop | DONE | `train.py`: Weighted CE, AdamW, cosine schedule, early-stop on val PR-AUC |
| 6 | Class imbalance handling | DONE | Weighted cross-entropy (balanced mode); no oversampling |
| 7 | Validation-based model selection | DONE | Selection on VALIDATION PR-AUC only |
| 8 | Threshold selection protocol | DONE | Chosen on validation only; `threshold_validation.json`; frozen before tests |
| 9 | Evaluation metrics | DONE | CM, precision/recall/F1, ROC-AUC, PR-AUC, balanced acc, FPR/FNR, class-wise |
| 10 | Experiment directory + reproducibility config | DONE | Configs under `experiments/configs/`; artifacts under `experiments/results/` |
| 11 | Model provenance | DONE | `provenance.json` + `checkpoint_metadata.json` + SHA-256 of every artifact |
| 12 | Correctness verification | DONE | `run_smoke_test.py` — 7/7 checks PASS (below) |
| 13 | GPU run (deferred) | DOCUMENTED | `experiments/GPU_RUN.md` — full Colab/Kaggle commands; metrics UNKNOWN |
| 14 | Baseline model decision | DONE | ResNet-50 (ImageNet) primary; EfficientNet-B0/B2 + aug ablations as controlled comparisons |
| 15 | Augmentation ablation setup | DONE | EXP005 (no aug) vs EXP006 (safe aug) configs, ResNet-50 |
| 16 | Report writer | DONE | README.md + training_history.csv + reporting artifacts per experiment |
| 17 | Test-split evaluation | DEFERRED | You run it on GPU with frozen threshold (documented) |
| 18 | Metric-claim policy | DONE | Documented; no fabricated numbers |

---

## 3. Pipeline components

All code lives in `experiments/scripts/`:

- **`dataset.py`** — loader producing `(samples, by_split)` with per-sample attributes
  (`sample_id, card_id, label, attack_type, device, relative_path, path, y`). Holds no model
  code and allows zero performance feedback; only loads data.
- **`preprocess.py`** — versioned transforms:
  - Deterministic (validation/test): resize + center-crop + normalize (no augmentation).
  - Train (safe): resize + random-crop + small rotation (±3°, "capture tilt") + mild
    color jitter. Aggressive augs that could destroy forensic evidence (heavy blur, strong
    compression/JPEG-reencode, large rotation, flips) are deliberately DISABLED and documented
    in the module docstring.
- **`train.py`** — training procedure: build ImageNet-pretrained model (arch-parametrized),
  replace head with 2-class output, freeze strategy (default fine-tune all), weighted CE,
  AdamW, cosine schedule, early stopping (patience) on **validation PR-AUC**, records seeds,
  environment, class weights, best/final checkpoint states. Never touches the unseen-card test.
- **`evaluate.py`** — full metric set + confusion matrix PNG + classification report TXT +
  `predictions.csv` (per-sample probabilities/predictions) + validation-only threshold selection.
- **`run_experiment.py`** — orchestrates an experiment: train -> write config/provenance/history
  -> save best+final checkpoints -> validation evaluation -> threshold selection -> README +
  SHA-256 checksums. Supports `--smoke` for tiny CPU end-to-end runs.
- **`run_smoke_test.py`** — 7 step-by-step CPU correctness checks.

### Experiment configs (`experiments/configs/`)
- `EXP001_resnet50_baseline.json` — **primary baseline** (ResNet-50, 224px, batch 32, lr 3e-4,
  wd 1e-4, 30 epochs, balanced weighted CE, safe aug, PR-AUC selection).
- `EXP003_efficientnet_b0.json`, `EXP004_efficientnet_b2.json` — candidate architectures.
- `EXP005_resnet50_noaug.json` vs `EXP006_resnet50_safeaug.json` — augmentation ablation.

---

## 4. Data splits (final, reused from Phase 3 freeze)

| Split | Images | Cards | Role |
|-------|--------|-------|------|
| train | 1521 | 169 | Optimize weights |
| validation | 378 | 42 | Model/threshold selection (only place we select) |
| unseen_card_test | 752 | 151 | **PRIMARY held-out** (identity-disjoint from train/val) |
| seen_card_secondary_test | 633 | 211 | SECONDARY (intentional same-identity protocol; labeled clearly) |

Frozen via `data/splits/fantasyid_split_v1.csv` + `fantasyid_split_v1_freeze.json` (seed 42).
The unseen-card test is **document, per Official README this digital_3 subset represents the
same class of attack but different construction** and shares identity across the original
official splits. It is excluded from any training/selection.

---

## 5. Leakage controls (Part 2)

- Card-level identity unit; card disjointness across train/validation vs unseen_card_test is
  enforced at split time (Phase 3) **and re-verified at runtime** by `dataset.verify()`:
  `train_unseen_card_overlap=false`, `validation_unseen_card_overlap=false`,
  `train_validation_overlap=false`, `missing_files=0` (values confirmed by the smoke test).
- Threshold selection uses VALIDATION only. Test splits evaluated once with the frozen threshold.
- The seen-card secondary test is kept separate and clearly labeled as sharing identity.

---

## 6. Correctness verification (smoke test)

`python run_smoke_test.py` (CPU, tiny subset) — **7/7 PASS**:

| Check | Result |
|-------|--------|
| Dataset load + split counts (1521/378/752/633, n=3284) | PASS |
| Leakage invariant re-check | PASS |
| Transform shape/finite (train & deterministic) | PASS |
| Model forward/backward | PASS |
| Training loop w/ weighted CE | PASS |
| Checkpoint save/load round-trip | PASS |
| Evaluate + threshold selection | PASS |

These are correctness checks only — the reported PR-AUC values in the smoke run are NOT
performance claims.

---

## 7. GPU run (deferred) — see `experiments/GPU_RUN.md`

- Train baseline (and optionally candidates/ablations) on Colab/Kaggle: documented exactly.
- Then freeze the validation threshold and evaluate unseen_card_test + seen_card_secondary_test.
- **All real performance metrics are UNKNOWN until that run completes.**

---

## 8. Reproducibility & provenance

- Deterministic seeds (42), versioned preprocessing/augmentation, frozen split + manifest.
- Per experiment: `config.json` (exact used config), `provenance.json` (env, seeds,
  hyperparams, timestamps), `checkpoint_metadata.json`, `training_history.csv`, and a
  `artifacts.sha256` checksum of every produced file.
- Environment manifests: `experiments/requirements.txt` and `experiments/environment.yml`.
- Data provenance: Phase 3 manifest (sha256/dhash per sample, CC-BY-4.0, Zenodo 17063366).

---

## 9. Metric-claim policy

- Model & threshold selection happen **only on VALIDATION**.
- Any claim about the PRIMARY unseen-card held-out set requires a frozen validation threshold
  and a single evaluation pass.
- **No fabricated numbers** — anything not yet measured is reported as **UNKNOWN**.

---

## 10. Artifacts produced this phase

- `experiments/scripts/{dataset,preprocess,train,evaluate,run_experiment,run_smoke_test}.py`
- `experiments/configs/EXP001..EXP006.json`
- `experiments/GPU_RUN.md`, `experiments/requirements.txt`, `experiments/environment.yml`
- `experiments/results/smoke_test_report.{json,txt}` (7/7 PASS)
- `experiments/results/EXP001_resnet50_baseline_smoke/` (full sample artifact set: config,
  provenance, history, best/final checkpoints, README, validation metrics + threshold, sha256)

---

PHASE 4 STATUS:
READY FOR REVIEW
