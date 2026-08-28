# Phase 4 — Pre-GPU Implementation Code Audit

**Project:** SmartID Risk (AI-Powered Identity Fraud & Merchant Onboarding Risk Detection)
**Audit type:** Strict source-code review (not just reports). STOP point before GPU training.
**Date:** 2026-08-28
**Scope decisions honored:** No full model trained. No `unseen_card_test` evaluated. Frozen Phase 3 split untouched.

---

## 1. Files audited

| File | Role |
|------|------|
| `experiments/scripts/dataset.py` | Data loader / split + manifest reader |
| `experiments/scripts/preprocess.py` | Preprocessing & augmentation policy |
| `experiments/scripts/train.py` | Training loop, metrics, seeds, provenance |
| `experiments/scripts/evaluate.py` | Held-out evaluation + threshold selection + predictions |
| `experiments/scripts/run_experiment.py` | Experiment orchestration + artifact writer |
| `experiments/scripts/run_smoke_test.py` | CPU correctness smoke test |
| `experiments/configs/*.json` | EXP001..EXP006 configs |
| `experiments/GPU_RUN.md` | Documented GPU procedure |
| `.gitignore` | Data/artifact exclusions |

All files read line-by-line. Findings verified empirically where noted.

---

## 2. Leakage audit

Proven from code paths:

- **Training uses ONLY `train`:** `train.py` loads `by_split = ds.load(root)` then uses
  `train_samp = by_split["train"]` (train.py:219) and `val_samp = by_split["validation"]`
  (train.py:220). Only `tr_loader` and `va_loader` are created (train.py:235-236). No test
  loader exists anywhere in the training path.
- **Validation uses ONLY `validation`:** val metrics come from `va_loader` built from
  `by_split["validation"]` (train.py:234).
- **`unseen_card_test` NOT used in training or selection:** it is never referenced inside
  `train.py`. `run_experiment.py` orchestrates training and then only a `validation` eval
  (run_experiment.py: `--split validation`). No test split is ever loaded or evaluated by the
  runner.
- **`unseen_card_test` NOT used for threshold selection:** `evaluate.py` only selects a
  threshold when `--split == "validation"` and **requires** `--threshold` for any other split
  (evaluate.py:149-151). Verified by a new smoke check (guard) below.
- **`seen_card_secondary_test` NOT used for model selection:** never loaded during training;
  only accessible via explicit `evaluate.py --split seen_card_secondary_test` AFTER a frozen
  threshold exists.
- **No test statistics in preprocessing:** normalization uses FIXED ImageNet constants
  (`MEAN=(0.485,0.456,0.406)`, `STD=(0.229,0.224,0.225)`, preprocess.py:35-36). No dataset
  statistics are computed or fitted; no test images feed normalization.

**Result: NO leakage.** Status: PASS / NONE.

---

## 3. Split audit

Card disjointness re-verified at runtime by `dataset.verify()` (dataset.py:99-122) and enforced
by the smoke test (`leakage_invariant_recheck`, all `false`):

- TRAIN cards ∩ VALIDATION cards = ∅  → `train_validation_overlap = false`
- TRAIN cards ∩ unseen_card_test cards = ∅ → `train_unseen_card_overlap = false`
- VALIDATION cards ∩ unseen_card_test cards = ∅ → `validation_unseen_card_overlap = false`

Frozen manifest is **READ, not regenerated**: `dataset.load()` (dataset.py:75-96) opens
`data/splits/fantasyid_split_v1.csv` and `data/manifests/fantasyid_manifest.csv` with
`csv.DictReader`. No split-writing logic exists in any audited Phase 4 script. The split file is
gitignored and uploaded read-only to the runtime.

**Result: PASS / NONE.**

---

## 4. Threshold audit

- **Threshold computed ONLY from validation predictions:** `evaluate.py` calls
  `select_threshold(scores, labels,...)` only in the branch guarded by
  `if args.split != "validation": raise SystemExit(...)` (evaluate.py:149-151). Otherwise for
  tests it reads `args.threshold` (frozen).
- **Test threshold does NOT influence training/model/threshold selection:** training completes
  before any evaluation; the runner never evaluates a test split.
- **Frozen before unseen eval:** the runner writes `threshold_validation.json` (evaluate.py:154-156)
  and the GPU procedure requires passing `--threshold T` for `unseen_card_test` / `seen_card_secondary_test`.
- **NEW (fix):** threshold is now selected from the **best** checkpoint so that model selection,
  threshold, and held-out eval all use the same weights. The previous final-checkpoint threshold
  with best-checkpoint test eval was inconsistent.

**Result: PASS / NONE** (after fix).

---

## 5. Preprocessing audit

- **TRAIN — intended + forensically safe augmentation:** resize→random-crop, then (safe level)
  small rotation ±3° + mild color jitter (preprocess.py:61-80). Aggressive ops (heavy blur,
  strong/JPEG re-encode, flips, large rotation) are deliberately disabled with documented
  forensic-safety reasoning. No test information is used.
- **VALIDATION — deterministic:** `get_deterministic_transform` = resize + center-crop +
  normalize only (preprocess.py:50-57); used for `va_ds` (train.py:234) and all evaluate paths
  (evaluate.py:144).
- **TEST — deterministic:** same deterministic transform; `evaluate.py` never applies train augs.
- **Resize/normalization:** aspect-preserving resize then center-crop, then ToTensor +
  normalize to ImageNet mean/std.
- **On 224×224 and forensic evidence:** 224px center-crop can remove faint pixel-level cues
  (compression artifacts, micro-stamped text/serial numbers) at the far edges. For the forensic
  forgery* goal this is a real limitation, but it is NOT an implementation bug and the GPU
  procedure targets it as the FIRST baseline for comparability with standard ImageNet-pretrained
  pipelines. It is acceptable for EXP001. (Secondary follow-up could compare 128/256/384px.)

**Result: PASS / NONE** — no implementation bug; 224px flagged as limitation, not changed.

> *Note: Phase 3 established the forgery detection is attack-type-based (face/text/face_text)
> rather than low-level photo-forensics; 224px is adequate for the baseline.

---

## 6. Class-imbalance audit

- **Exact calculation:** `_class_weights` (train.py:122-136) — balanced mode:
  `w_c = n / (2 * count_c)` for classes 0/1, the standard torch "balanced" weighting.
- **Derived ONLY from training data:** `train_labels = [s.y for s in train_samp]`
  (train.py:227); weights are computed from that list before any val/test use. Validation/test
  label distributions are never altered and never used to compute weights.
- **Applied via** `nn.CrossEntropyLoss(weight=w_tensor)` (train.py:242).

**Result: PASS / NONE.**

---

## 7. Checkpoint / provenance audit

Auto-recorded by `run_experiment.py` + `train.py`:

- **best_checkpoint.pt** = best validation PR-AUC state (`best_state`, train.py:306; saved at
  run_experiment best_path) and **final_checkpoint.pt** = last-epoch state.
- **SHA-256:** `artifacts.sha256` over every artifact + per-file sha256 in README
  (run_experiment.py:45-50, 165-186).
- **config:** `config.json` (exact config used, incl. overridden `--root`).
- **seed:** `provenance["seed"]` (train.py:264).
- **dataset version 1.0, split version v1, preprocessing version pp_v1|size|aug** (train.py:257-266).
- **environment:** torch, python, device, GPU, cuda, num_threads (train.py:248-255) in
  provenance.json + checkpoint_metadata.json.

**Result: PASS / NONE.**

---

## 8. Reproducibility audit

- **Seed set for Python / NumPy / PyTorch / CUDA:** `set_seed` (train.py:66-78).
- **NEW (fix): deterministic CUDA flags** — when CUDA is present, now also sets
  `torch.backends.cudnn.deterministic = True` and `torch.backends.cudnn.benchmark = False`
  (train.py:70-77) for reproducible GPU kernels (slower but deterministic).
- **Documented unavoidable nondeterminism:** with `num_workers>0`, DataLoader worker RNGs are
  independently seeded (base seed set); augmentation order can vary slightly run-to-run at the
  margin. Deterministic kernels fix model-weight reproducibility; perfect bit-reproducibility
  across PyTorch versions is not guaranteed. This is documented, not a correctness issue.

**Result: PASS** (after fix). Residual nondeterminism is bounded & documented.

---

## 9. Metric audit

Positive class = **FORGED (1)**, negative = **BONAFIDE (0)**. Confirmed throughout:

- Score = `softmax(out)[:,1]` → P(FORGED) (train.py:194, evaluate.py:49).
- All confusion counts use `labels == 1` as positive (train.py:154-174, evaluate.py:64-71, 160-163).
- **precision** = TP/(TP+FP); **recall** = TP/(TP+FN); **F1** = harmonic mean, over FORGED as positive.
- **ROC-AUC / PR-AUC:** sklearn `roc_auc_score(y_true, scores)` and `average_precision_score`
  (PR-AUC) with `scores = P(FORGED)` (train.py:144-149, evaluate.py:166-171). Correct orientation.
- **balanced accuracy** = 0.5(sensitivity + specificity) (train.py:170-172, evaluate.py:185-187).
- **FPR** = FP/(FP+TN) at prediction threshold; **FNR** = FN/(FN+TP) (train.py:181-182, evaluate.py:202-203).
- **Confusion matrix:** `m = [[tn, fp],[fn, tp]]` (rows=actual 0/1, cols=pred 0/1)
  (evaluate.py:99). Correct warping; axis labels updated (BONAFIDE/FORGED).
- Class-wise metrics per class via `cls_metrics` (evaluate.py:173-181).

**Result: PASS / NONE.** All metrics correct; positive=FORGED.

---

## 10. GPU procedure audit (GPU_RUN.md)

Reviewed + edited:

- **Compatible deps:** explicit `pip install` line for torch/torchvision/numpy/Pillow/sklearn/matplotlib + a CUDA availability assertion. Good.
- **Approved data:** FantasyID (CC-BY-4.0, Zenodo 17063366), fetched out-of-band. Good.
- **Preserves frozen split:** split/manifest uploaded read-only; READ, never regenerated. Good.
- **Does not regenerate a different split:** no split-generation code in the run path. Good.
- **Saves artifacts outside Git:** `.gitignore` now excludes `experiments/results/`,
  `experiments/checkpoints/`, `experiments/logs/`, `models/trained/` (they are large binaries /
  data, transferred separately). Good.
- **Records GPU/PyTorch/CUDA versions:** `provenance.json` / `checkpoint_metadata.json`. Good.
- **Robustness (do not assume Colab/Kaggle paths):** NEW `--root` override
  (run_experiment.py) because configs carry a local Windows `root`. GPU_RUN.md now instructs
  passing `--root "$PWD/../.."` and never assumes a fixed path. Commands made explicit with
  `$CI` variable for the results dir.

**Result: PASS** (after fixes).

---

## 11. Bugs found

| # | Severity | Bug | Status |
|---|----------|-----|--------|
| B1 | MEDIUM | Validation threshold selected from the **final** checkpoint while held-out eval targeted the **best** checkpoint (weights mismatch → threshold not matched to deployed model). | FIXED |
| B2 | MEDIUM | Config files hardcode a Windows absolute `root` (`C:/Users/...`) that does not exist on Colab/Kaggle; naive GPU run of a config would crash unless edited. | FIXED (via `--root`) |
| B3 | MEDIUM | GPU runs not bit-reproducible: no cudnn deterministic flags set when CUDA present. | FIXED |
| B4 | LOW | `evaluate.py`'s critical guard (refuse test split without frozen threshold) was not smoke-tested. | FIXED (new smoke check) |
| B5 | LOW | Large experiment/model artifacts were tracked by Git, contradicting "save artifacts outside Git". | FIXED (.gitignore) |
| C1 | NONE/latent | `_load_eff` supports `efficientnet_b4` with `EfficientNet_B4_Weights.IMAGENET1K_V1` (exists in torchvision 0.17.2, verified). Not used by any config; no action (audit says don't train B4 yet). | NA |

No CRITICAL or HIGH-severity bugs found. No silent correctness corruption at any point.

---

## 12. Fixes made

1. **run_experiment.py (B1):** validation evaluation + threshold selection now run on the
   **best** checkpoint, so model selection, threshold, and held-out eval are weight-consistent.
2. **run_experiment.py (B2 + GPU_RUN.md):** added `--root` CLI override propagated to config +
   evaluate; GPU_RUN.md uses `--root` explicitly and `$CI` paths.
3. **train.py (B3):** `set_seed` sets `cudnn.deterministic=True` / `cudnn.benchmark=False` when CUDA.
4. **run_smoke_test.py (B4):** added `test_split_requires_frozen_threshold` check — confirms
   `evaluate.py` raises `SystemExit` for a test split without `--threshold`.
5. **.gitignore (B5):** ignore `experiments/results/`, `experiments/checkpoints/`,
   `experiments/logs/`, `models/trained/`.

All edited files byte-compile; smoke test re-run green (below).

---

## 13. Remaining risks

- **224×224 resolution** may discard far-edge micro forensic cues. Acceptable for the baseline;
  consider a later resolution sweep (follow-up, not a blocker).
- **Bit-reproducibility** across PyTorch versions is not guaranteed (kernel changes); within an
  environment it is now deterministic. Documented.
- **Data transfer to runtime** is manual (data + split are gitignored) — a step a human must
  perform; document in GPU_RUN (done).
- **FantasyID-v** (official eval) remains restricted/non-commercial; not part of this phase.

---

## 14. Exact EXP001 recommendation

- **Config:** `experiments/configs/EXP001_resnet50_baseline.json`
- **Command (from repo root on the GPU runtime):**
  ```bash
  cd experiments/scripts
  python run_experiment.py \
      --config ../configs/EXP001_resnet50_baseline.json \
      --root "$PWD/../.." \
      --device cuda
  ```
- **Expected output directory:** `experiments/results/EXP001_resnet50_baseline/`
- **Expected artifacts:** `config.json`, `provenance.json`, `checkpoint_metadata.json`,
  `training_history.csv`, `training_log.txt`, `README.md`, `artifacts.sha256`,
  `best_checkpoint.pt`, `final_checkpoint.pt`, and
  `evaluation/validation/{metrics.json, threshold_validation.json, predictions.csv,
  confusion_matrix.png, classification_report.txt}`. Then (separate step, frozen threshold T):
  `evaluation/unseen_card_test/*` and `evaluation/seen_card_secondary_test/*`.
- **Expected validation metrics:** exact values are **UNKNOWN until run** (no fabrication).
  Guideline only: a useful forgery baseline should show validation PR-AUC well above the ~0.5
  chance level toward >0.9; treat as a sanity reference, not a guarantee.
- **GPU requirements:** ~255MB VRAM for the ResNet-50 model + activations at batch 32 / 224px —
  a single T4 (16GB) or A100 is ample; ~15-45 min for 30 epochs on ~1.5k train images.
- **Is 224×224 acceptable for the first baseline?** **YES.** It is deterministic, matches the
  ImageNet-pretrained convention, and is adequate for attack-type forgery detection. A later
  resolution sweep is recommended but not required for EXP001.

---

PHASE 4 CODE AUDIT STATUS:
READY FOR GPU RUN
