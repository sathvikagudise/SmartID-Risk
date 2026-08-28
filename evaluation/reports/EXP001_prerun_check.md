# EXP001 — Pre-Run Verification Report

**Project:** SmartID Risk
**Experiment:** EXP001_resnet50_baseline (ResNet-50 forgery baseline)
**Date:** 2026-08-28

## Result: ALL PRE-RUN CHECKS PASS — but training is BLOCKED on environment (see §End)

| # | Check | Value / Result |
|---|-------|----------------|
| 1 | Frozen Phase 3 manifest exists | PASS — `data/manifests/fantasyid_manifest.csv` (3284 rows) |
| 2 | Frozen split version unchanged | PASS — `data/splits/fantasyid_split_v1.csv` (3284 rows); freeze json v1, seed 42, dataset 1.0 |
| 3 | Training split correct | PASS — 1521 samples / 169 cards |
| 4 | Validation split correct | PASS — 378 samples / 42 cards |
| 5 | unseen_card_test exists, NOT used yet | PASS — 752 / 151 present; never loaded for training/selection |
| 6 | seen_card_secondary_test NOT used yet | PASS — 633 / 211 present; never loaded for training/selection |
| 7 | No raw dataset modification | PASS — tarball md5 `5a6e608762f640db026ac122b4400a72` == official |
| 8 | Experiment configuration exists | PASS — `experiments/configs/EXP001_resnet50_baseline.json` (resnet50, 224px, bs32, 30ep, seed42, safe aug) |
| 9 | Required dependencies installed | PASS on local venv — torch 2.2.2+cpu, torchvision 0.17.2+cpu, numpy, sklearn, matplotlib, PIL |

Leakage invariants (re-checked at load): train–val ∅, train–unseen ∅, val–unseen ∅, missing_files=0.

Output dir `experiments/results/EXP001_resnet50_baseline/` does **not** yet exist — nothing to overwrite.

## Blocker

- **CUDA available: False** on this machine (CPU-only, 6 threads).
- The audited Phase 4 protocol requires training on **Google Colab or Kaggle GPU** and
  explicitly forbids local CPU training. GPU runtimes are not reachable interactively from
  this CLI session.
- Therefore EXP001 GPU training cannot be executed here and no metrics are produced.
  See `EXP001_GPU_handoff.md` for the exact commands to run on the approved GPU runtime.

---

EXP001 PRE-RUN STATUS:
PASS (all checks) — awaiting GPU execution
