# EXP002 Report — ResNet-18 @ 224x224 (Controlled Resolution Experiment)

Experiment ID: `EXP002_GPU_resnet18_224`
Status: **COMPLETED — READY FOR REVIEW**

> **IMPORTANT HONEST DEVIATION:** The protocol designates this as a GPU experiment. The
> execution machine had **no GPU** (torch.cuda.is_available()==False, CPU-only torch 2.2.2+cpu
> build, no nvidia-smi, CUDA not present). Per explicit user direction, the run was executed
> **ON CPU** and is recorded throughout as a CPU-run (provenance
> `training_environment.device = "cpu"`, `gpu = "none"`, `cuda_version = "none"`). This is
> **not** GPU training; no GPU characteristics should be inferred. The scientific variable
> (input resolution 128 → 224) was still tested, with hardware additionally changing only from
> the EXP001 device (also CPU) — i.e., device is CPU in both experiments.

---

## 1. Objective
Determine whether increasing input resolution from the EXP001 baseline's 128x128 to 224x224
improves generalization to the frozen FantasyID unseen-card held-out evaluation subset, holding
the model architecture, dataset, split, seed, and evaluation protocol constant.

## 2. Hypothesis
Higher resolution preserves finer manipulation evidence and may improve transfer to unseen
document identities, where EXP001 failed (unseen ROC-AUC 0.375 below chance; all unseen
bonafide misclassified at the frozen threshold).

## 3. Comparison with EXP001
Controlled variable: **image_size 128 → 224**. All else identical: ResNet-18 ImageNet-pretrained,
2-class (0=BONAFIDE, 1=FORGED), balanced weighted CE (1.5/0.75), `safe` augmentation, AdamW
lr 3e-4 wd 1e-4, CosineAnnealingLR, seed 42, batch 32, max epochs 20, patience 6, early-stop on
validation PR-AUC, threshold = max-F1 on validation (frozen). Device: CPU in both (EXP002 GPU
designation not achievable in this environment; documented).

## 4. Hardware (measured)
- Platform: Windows 10, AMD64 (x86_64)
- CPU: 12 logical processors (torch get_num_threads = 6, num_interop_threads = 12)
- GPU: NONE — `torch.cuda.is_available() == False`, device count 0, `nvidia-smi` absent
- CUDA: none; NVIDIA driver: none present
- Python 3.11.9
- RAM: sufficient (peak python RSS ~12–13 GB during training at 224x224)
- Disk: ~16 GB free before / ~14 GB after (approx.)
- **GPU VRAM: UNKNOWN / N/A (no GPU)**

## 5. Software environment (measured)
- Python 3.11.9
- PyTorch 2.2.2+cpu (CPU-only build)
- torchvision 0.17.2+cpu
- scikit-learn 1.9.0
- NumPy, matplotlib, Pillow (from p1venv)
- OS: Windows 10, platform win32

## 6. Dataset
FantasyID (CC-BY-4.0), Phase 3 frozen split v1. Raw images under `data/raw/FantasyID/`.
Two-class label: 0 = BONAFIDE, 1 = FORGED. Label mapping implemented as
`1 if label == "FORGED" else 0` (same as EXP001; verified).

## 7. Frozen split (verified, read — NOT regenerated)
| Split | Images | Cards | BONAFIDE | FORGED | Attacks present |
|-------|-------:|------:|---------:|-------:|-----------------|
| TRAIN | 1521 | 169 | 507 | 1014 | none (507), face_text (1014) |
| VALIDATION | 378 | 42 | 126 | 252 | none (126), face_text (252) |
| unseen_card_test | 752 | 151 | 300 | 452 | none (300), face (150), text (302) |
| seen_card_secondary_test | 633 | 211 | 0 | 633 | text (633) |

## 8. Leakage controls (verified by dataset.verify)
- TRAIN ∩ VALIDATION cards: **0**
- TRAIN ∩ unseen_card_test cards: **0**
- VALIDATION ∩ unseen_card_test cards: **0**
- unseen_card_test ∩ seen_card_secondary_test cards: **0**
- missing files: **0**
- During training: TRAIN only. Model selection/threshold: VALIDATION only. unseen_card_test
  was not touched until both checkpoint and threshold were frozen.

## 9. Model
ResNet-18, ImageNet-pretrained weights (`ResNet18_Weights.IMAGENET1K_V1`), `fc` replaced with
2-output linear head. Architecture identical to EXP001. `finetune_all` (all parameters trained).

## 10. Resolution
`image_size = 224` (square). The ONLY intended primary experimental change vs EXP001 (128).

## 11. Preprocessing
- Train transform (`aug_level=safe`): Resize(280) → RandomCrop(224) →
  RandomRotation(±3°, fill=0) → ColorJitter(brightness 0.1, contrast 0.1, saturation 0.05,
  hue 0.02) → ToTensor → Normalize(ImageNet). Identical policy to EXP001 except 224 resolution.
- Validation/test (deterministic, no augmentation): **Resize(int(224*1.1)=246) →
  CenterCrop(224) → ToTensor → Normalize(ImageNet)**. Same as EXP001 except resolution.
- RGB input, float32, 0-1 scaling, ImageNet normalization (mean 0.485,0.456,0.406; std
  0.229,0.224,0.225).
- Preprocessing version recorded: `pp_v1|size224|augsafe`; augmentation `aug_v1|safe`.

## 12. Class weighting
Balanced weights computed ONLY from TRAIN class counts (1521: 507 B / 1014 F):
`bonafide = 1521/(2*507) = 1.5`, `forged = 1521/(2*1014) = 0.75`.
Identical to EXP001 (weights differ only because they are derived from the same frozen train
counts). No validation/test data used to compute weights.

## 13. Hyperparameters
arch=resnet18, image_size=224, batch_size=32, lr=3e-4, weight_decay=1e-4, epochs=20,
seed=42, freeze=finetune_all, class_weight_mode=balanced, aug_level=safe,
threshold_criterion=max_f1, patience=6, num_workers=0, selection_metric=pr_auc.
Optimizer AdamW; scheduler CosineAnnealingLR(T_max=20). All seeds set (python random,
numpy, torch; CUDA seed applied only if GPU present — none here). GPU nondeterminism: N/A
(no GPU). CPU deterministic path verified via reproduction.

## 14. Training results
- One complete run, no tuning, no sweep, no unseen-card feedback.
- Best validation PR-AUC: **0.9904** at **epoch 20** (no early stop triggered; PR-AUC kept
  improving through the final epoch).
- Best validation ROC-AUC (epoch 20): 0.9794; best validation F1: 0.9541.
- Training duration: **5244.7 s (~87.4 min)**; ~262 s/epoch average.
- Final train loss: 0.0917 (epoch 20).
- Per-epoch history: `training_history.csv`.

## 15. Validation results (378 img / 42 cards; 126 B / 252 F)
At frozen threshold **0.25** (chosen on validation):
- Precision **0.9598**, Recall **0.9484**, F1 **0.9541**
- ROC-AUC **0.9794**, PR-AUC **0.9904**
- Balanced accuracy **0.9345**
- FPR 0.0794, FNR 0.0516
- Confusion: TP 239, FP 10, FN 13, TN 116
- Class-wise FORGED F1 0.9541; BONAFIDE F1 0.9098.

## 16. Threshold (selected on VALIDATION only, frozen)
- Criterion: maximize F1 (forged positive) over threshold sweep (0.00–1.00, step 0.005).
- **Threshold = 0.25** (EXP001 was 0.28).
- Validation at threshold: precision 0.9598 / recall 0.9484 / F1 0.9541 /
  specificity 0.9206 / FPR 0.0794 / FNR 0.0516.
- Frozen together with `best_checkpoint.pt` + deterministic preprocessing before any
  held-out evaluation.

## 17. Primary unseen-card held-out results
**FantasyID unseen-card held-out evaluation subset** (752 img / 151 cards; 300 B / 452 F).
Frozen threshold 0.25. This is NOT the official FantasyID test set.
- Precision **0.5393**, Recall **0.6372**, F1 **0.5842**
- ROC-AUC **0.3954** (below chance 0.5), PR-AUC **0.5813**
- Balanced accuracy **0.4086**
- FPR **0.82** (246 of 300 unseen bonafide flagged FORGED), FNR 0.3628
- Confusion: TP 288, FP 246, FN 164, TN 54
- Class-wise FORGED F1 0.5842; BONAFIDE F1 0.2085.

**Generalization outcome:** still poor. ROC-AUC below chance; 82% of unseen bonafide
misclassified despite a very strong validation. Resolution increase alone did not fix the
domain-shift/poor-generalization problem.

## 18. Secondary seen-card results
**Seen-card secondary evaluation** (633 img / 211 cards; **ALL FORGED** attack=text). Frozen
threshold 0.25.
- **ROC-AUC: UNDEFINED** — only one class present in y_true (explicit).
- PR-AUC **1.0** is TRIVIAL (single positive class) — do not interpret as ordinary binary
  generalization.
- Precision 1.0, forged recall **0.2006**, F1 0.3342, balanced accuracy 0.1003.
- Confusion: TP 127, FN 506, FP 0, TN 0.
- Not treated as the primary generalization result. Marked clearly as secondary.

## 19. Attack-type analysis (unseen-card, threshold 0.25)
| Attack type | n | precision | recall | F1 | FNR |
|-------------|---|-----------|--------|----|-----|
| none (BONAFIDE) | 300 | 0.0 | 0.0 | 0.0 | — |
| face | 150 | 1.0 | 0.9600 | 0.9796 | 0.0400 |
| text | 302 | 1.0 | 0.4768 | 0.6457 | 0.5232 |

- Face modifications are detected well (recall 0.96, F1 0.98).
- Text attacks are much harder (recall 0.48; 158 of 302 missed) — consistent with EXP001's
  difficulty on text manipulation.
- All 300 unseen bonafide (`none`) are the source of the 246 false positives; only 54 scored
  below 0.25. This mirrors the domain shift: unseen real documents score like forged.
- Validation attack breakdown (threshold 0.25): face_text 252 → precision 1.0, recall 0.9484,
  F1 0.9735, FNR 0.0516; none 126 → 116 correct TN / 10 FP.

## 20. Score distributions (P(FORGED))
| Group | n | mean | median | min | max | std | q10 | q25 | q75 | q90 | %>0.5 |
|-------|---|------|--------|-----|-----|-----|-----|-----|-----|-----|-------|
| VAL BONAFIDE | 126 | 0.074 | 0.008 | 0.0000 | 0.906 | 0.166 | 0.0000 | 0.0009 | 0.044 | 0.236 | 3.2% |
| VAL FORGED | 252 | 0.878 | 0.993 | 0.002 | 1.000 | 0.243 | 0.512 | 0.899 | 0.999 | 1.000 | 90.1% |
| UNSEEN BONAFIDE | 300 | 0.715 | 0.917 | 0.006 | 1.000 | 0.344 | 0.070 | 0.471 | 0.974 | 0.991 | **74.3%** |
| UNSEEN FORGED | 452 | 0.536 | 0.633 | 0.000 | 1.000 | 0.417 | 0.005 | 0.043 | 0.970 | 0.995 | 54.9% |

Plot: `experiments/results/EXP002_GPU_resnet18_224/evaluation/score_distribution_224.png`.

Key observation vs EXP001: unseen BONAFIDE median P(FORGED) fell from 0.963 (EXP001) to 0.917;
the fraction with P(FORGED)>0.5 fell from **100% to 74.3%**. So 25.7% of unseen bonafide are now
scored below 0.5 (vs 0% in EXP001) — a partial improvement in recognizing unseen legitimate
documents, but the majority are still scored high and there remains a substantial high-score tail
among real unseen cards. Unseen FORGED scores are also less confident (median 0.633 vs 0.940 in
EXP001), which is why recall on forged dropped.

## 21. Error analysis (unseen-card)
False positives (BONAFIDE → FORGED, 246) dominate by document type:
- netherland 86, singapore 84, chinese2 76 (the three types absent from validation)
- devices: huawei 85, iphone15 81, scan 80
False negatives (missed FORGED, 164):
- attack text 158 (face 6)
- document types: chinese2 37, chinese 26, indian 24, turkiye 16, ukraine 13, russian 10,
  french 9, arabic 8, persian 7, netherland 5, usa 5, singapore 2, portugal 2
- devices: scan 55, huawei 44, iphone15pro 44, iphone15 21

Findings (OBSERVED): FP errors are concentrated on the unseen document types/devices that are
absent from validation; FN errors are concentrated on text-attack samples (esp. on scan /
iphone15pro devices). No labels altered. Higher resolution did not materially reduce these error
classes (same dominant error structure as EXP001, but with text-FN worse and face detection good
in both). These patterns are **consistent with domain shift and/or shortcut learning**; the data
do not by themselves prove the model learned a specific card/device shortcut.

## 22. EXP001 vs EXP002 comparison
| Metric | EXP001 (128) | EXP002 (224) | Difference |
|--------|-------------:|-------------:|-----------:|
| Validation PR-AUC | 0.9656 | 0.9904 | +0.0248 |
| Validation ROC-AUC | 0.9367 | 0.9794 | +0.0427 |
| Validation F1 | 0.9035 | 0.9541 | +0.0506 |
| Threshold | 0.28 | 0.25 | −0.03 |
| Unseen PR-AUC | 0.5615 | 0.5813 | +0.0198 |
| Unseen ROC-AUC | 0.3751 | 0.3954 | +0.0203 |
| Unseen F1 | 0.6922 | 0.5842 | −0.1080 |
| Unseen precision | 0.5702 | 0.5393 | −0.0309 |
| Unseen recall | 0.8805 | 0.6372 | −0.2433 |
| Unseen FPR | 1.0 | 0.82 | −0.18 |
| Unseen FNR | 0.1195 | 0.3628 | +0.2433 |
| Seen-card forged recall | 0.6003 | 0.2006 | −0.3997 |
| Best epoch | 19 | 20 | +1 |
| Training time (s) | 4548.7 | 5244.7 | +696.0 |
| Training time (min) | 75.8 | 87.4 | +11.6 |
| Inference latency (ms/img) | 57.7 | 49.05 | −8.65 |
| Checkpoint size (bytes) | 44,785,774 | 44,785,774 | 0 |
| Checkpoint SHA-256 | 4e805e5e... | a3e460c8... | — |

Note on inference latency: median per-image across the unseen set; similar environment. The
224x224 forward appears slightly faster than the 128 record (marginal/measurement variance —
EXP001 latency was also a per-image median; do not over-read this difference).

## 23. Resource usage
- CPU-bound training (6 PyTorch threads), 0 DataLoader workers, single-process.
- Peak python memory: ~12–13 GB resident during training (ResNet-18 @224, batch 32).
- Training duration 5244.7 s; ~262 s/epoch × 20 epochs.
- Disk: ~16 GB free before, ~14 GB after.
- GPU VRAM: **UNKNOWN / N/A** (no GPU). RAM: not precisely instrumented (resident process
  size reported above as measured peak during run).

## 24. Reproducibility
- Same `best_checkpoint.pt` + threshold 0.25 + deterministic transform re-run on
  unseen_card_test a second time → **752/752 identical predictions, 0 mismatches**.
- Deterministic on CPU (seed 42 fixed start; model & eval paths deterministic).
- GPU nondeterminism: N/A (no GPU).
- Provenance.json, checkpoint_metadata.json, config.json, training_history.csv all written.

## 25. Limitations
- **Executed on CPU, not GPU** (the required hardware was unavailable). The experiment ID
  retains `GPU` per the protocol, but no GPU work occurred. Device (CPU) is unchanged between
  EXP001 and EXP002, so this controlled comparison still isolates resolution; however, a true
  GPU run at 224 may differ in optimization details/latency.
- The primary unseen-card evaluation domain differs substantially from validation (doc types
  netherland/singapore/chinese2, single-attack face/text, different device mix) — the
  unseen split is far from validation distribution, so the gap partly reflects domain shift.
- A single below-chance ROC-AUC on unseen is one observation; do not over-conclude either
  success or failure of "resolution" from it.
- Accelerated inference latency is not a meaningful hardware comparison (both CPU).
- 224x224 may still be below the resolution needed to preserve localized manipulation cues;
  this experiment cannot separate resolution-then-model-fit from pure domain shift.
- GPU characteristics (VRAM, CUDA, driver) are UNKNOWN/N/A.

## 26. Recommendation
- Do NOT deploy this model as-is; the unseen-card held-out behavior (ROC-AUC 0.395, 82% false
  FORGED on unseen bonafide) is not acceptable for the intended use case.
- Resolution increase (128→224) gave only marginal unseen improvement and did not solve the
  generalization problem. **Conclusion is option B (little/no improvement on unseen
  generalization), with a partial A signal on in-validation fit only.** Do not claim causality
  beyond this controlled (resolution) comparison.
- Next steps (future, not now): investigate the validation→unseen domain shift explicitly
  (metadata alignment of document types/devices/attack types), consider augmentation/domain
  randomization designed for the unseen conditions, and if forensic-detail preservation is
  hypothesized, a genuine GPU run at higher resolution with a proper latency/device record.
- Any future comparison must reuse the SAME frozen split, seed, threshold protocol, and metric
  definitions; do not compare against non-identical protocols.

---

## Final status summary

- GPU: **NONE (run executed on CPU; see deviation note)** — GPU VRAM UNKNOWN/N/A
- Best epoch: **20**
- Best validation PR-AUC: **0.9904**
- Validation ROC-AUC: **0.9794**
- Validation F1: **0.9541**
- Threshold: **0.25**
- Unseen-card PR-AUC: **0.5813**
- Unseen-card ROC-AUC: **0.3954**
- Unseen-card F1: **0.5842**
- Unseen-card precision: **0.5393**
- Unseen-card recall: **0.6372**
- Seen-card secondary result: ROC-AUC **UNDEFINED** (single class); PR-AUC 1.0 trivial;
  forged recall **0.2006**
- Training time: **5244.7 s (~87.4 min)**
- Checkpoint path: `experiments/results/EXP002_GPU_resnet18_224/best_checkpoint.pt`
- Checkpoint SHA-256: `a3e460c85cdf9bf1d50ccb41021cd6727b29e582b8c17ab4dba2c4fb94795880`

```
EXP002_GPU_resnet18_224:
COMPLETED — READY FOR REVIEW

NOTE: executed on CPU (no GPU available); GPU-device metrics (VRAM/CUDA/driver) are
UNKNOWN/N/A. Do not infer GPU training occurred.
```

---

# Appendix B — Final Diagnostic Analysis (post-training, no retrain)

This appendix documents the completed EXP002 diagnostic analysis. **No model was retrained, no
threshold changed, no checkpoint modified, no split regenerated.** All analyses below are derived
from the SAVED artifacts of the frozen run (`best_checkpoint.pt`, frozen threshold **0.25**,
deterministic 224x224 preprocessing).

## B.0 Metadata-join fix (correctness note)

The earlier draft analysis incorrectly embedded metadata (attack_type/document_type/device)
inside the model-scoring path, which risked inconsistency with the canonical saved predictions.
**Fix implemented and verified:** prediction rows are now read from the SAVED
`evaluation/<split>/predictions.csv` and joined with the frozen manifest
(`data/manifests/fantasyid_manifest.csv`) **on `sample_id`**, so every error-analysis breakdown
uses the exact same rows and metadata as the recorded predictions. Join completeness (checked):
378/378 validation, 752/752 unseen, 633/633 seen-secondary — **0 missing metadata**.

Script: `experiments/scripts/verify_exp002_analysis.py`
Outputs: `experiments/results/EXP002_GPU_resnet18_224/verification_metrics.json`,
`diagnostics_224.json`, `evaluation/score_distribution_224.png`.

## B.1 Independent metric verification from saved predictions (OBSERVED FACT)

All metrics below were recomputed **independently** from the saved `probability` column of the
metadata-joined prediction files (sklearn / numpy from scratch) and compared 1:1 against the
`evaluate.py`-reported metrics:

| Split | Precision | Recall | F1 | ROC-AUC | PR-AUC | BalAcc | match |
|-------|-----------|--------|----|---------|--------|--------|-------|
| validation | 0.95984 | 0.94841 | 0.95409 | 0.97940 | 0.99040 | 0.93452 | OK (all) |
| unseen_card_test | 0.53933 | 0.63717 | 0.58418 | 0.39536 | 0.58131 | 0.40858 | OK (all) |
| seen_card_secondary_test | 1.0 | 0.20063 | 0.33421 | UNDEFINED | 1.0 (trivial) | 0.10032 | OK (ROC undefined) |

Every reported metric matches the independent recomputation exactly. The only exception to a plain
numeric comparison is ROC-AUC on the seen-card split, which is **undefined** (single class
present); both reported and independent values are NaN and this is explicitly marked as such — it
is **not** a mismatch.

**Seen-card caution (explicit):** `seen_card_secondary_test` contains **only FORGED samples (633/633,
attack=text)**. Therefore PR-AUC = 1.0 is a **trivial** artifact of a single positive class and
precision = 1.0 is vacuous; these must **NOT** be interpreted as ordinary binary-classification
performance. The only meaningful figure there is **forged recall = 0.2006**.

## B.2 Inference latency (OBSERVED FACT)

- Median per-image forward-pass latency over the unseen split: **49.05 ms/image** (measured via
  timed batch-of-1 forwards, warm model, CPU).
- EXP001 reference: 57.7 ms/image at 128x128 on the same CPU.
- **Interpretation note:** both are CPU measurements with run-to-run variance; the ~8.6 ms
  difference should not be treated as a definitive resolution/latency effect.

## B.3 Validation score distributions P(FORGED) (OBSERVED FACT)

| Group | n | mean | median | min | max | std | %>0.5 |
|-------|---|------|--------|-----|-----|-----|-------|
| Validation BONAFIDE | 126 | 0.0740 | 0.0078 | 0.0000 | 0.9056 | 0.1655 | 3.2% |
| Validation FORGED | 252 | 0.8781 | 0.9931 | 0.0022 | 1.0000 | 0.2426 | 90.1% |

On validation the model separates cleanly: bonafide scores are near 0 and forged near 1.

## B.4 Unseen-card score distributions P(FORGED) (OBSERVED FACT)

| Group | n | mean | median | min | max | std | %>0.5 | %>=0.25 |
|-------|---|------|--------|-----|-----|-----|-------|---------|
| Unseen BONAFIDE | 300 | 0.7148 | 0.9173 | 0.0058 | 0.9999 | 0.3444 | **74.3%** | 82.0% |
| Unseen FORGED | 452 | 0.5363 | 0.6334 | 0.0000 | 0.9999 | 0.4173 | 54.9% | 63.7% |

Key OBSERVED change vs EXP001: unseen BONAFIDE median P(FORGED) **0.963 → 0.917** and
%>0.5 **100% → 74.3%**. 25.7% of unseen bonafide now fall below 0.5 (0% in EXP001) — a partial
improvement — but the majority of unseen bonafide are still scored high.

## B.5 Attack-type breakdown on unseen-card test (OBSERVED FACT, threshold 0.25)

| Attack | n | precision | recall | F1 | FNR | TP/FP/FN/TN |
|--------|---|-----------|--------|----|-----|-------------|
| face | 150 | 1.0 | 0.9600 | 0.9796 | 0.0400 | 144/0/6/0 |
| text | 302 | 1.0 | 0.4768 | 0.6457 | 0.5232 | 144/0/158/0 |
| none (BONAFIDE) | 300 | 0.0 | 0.0 | 0.0 | — | 0/246/0/54 |

OBSERVED: face manipulation is detected well (recall 0.96, F1 0.98); **text manipulation is the
weak attack class on unseen cards (recall 0.48, 158/302 missed)**; all 300 unseen bonafide drive
the 246 false positives (only 54 score below 0.25). Validation breakdown (same threshold):
face_text 252 → recall 0.9484, F1 0.9735; none 126 → 116 TN / 10 FP.

## B.6 Error analysis by attack / document type / device (OBSERVED FACT)

FP (unseen BONAFIDE → FORGED, n=246), by metadata:
- document_type: **netherland 86, singapore 84, chinese2 76** (the three types absent from
  validation), chinese 0, others 0 in FP
- device: huawei 85, iphone15 81, scan 80
- attack_type: none 246

FN (unseen FORGED missed, n=164), by metadata:
- attack_type: **text 158**, face 6
- document_type: chinese2 37, chinese 26, indian 24, turkiye 16, ukraine 13, russian 10,
  french 9, arabic 8, persian 7, netherland 5, usa 5, singapore 2, portugal 2
- device: scan 55, huawei 44, iphone15pro 44, iphone15 21

Seen-card secondary FN (506): text 506; scan 175, iphone15pro 183, huawei 148; document types
russian 40, arabic 62, ukraine 47, chinese 66, usa 59, french 44, portugal 74, turkiye 54,
indian 32, persian 28.

## B.7 EXP001 vs EXP002 comparison (OBSERVED FACT)

| Metric | EXP001 (128) | EXP002 (224) | Difference |
|--------|-------------:|-------------:|-----------:|
| Validation PR-AUC | 0.9656 | 0.9904 | +0.0248 |
| Validation ROC-AUC | 0.9367 | 0.9794 | +0.0427 |
| Validation F1 | 0.9035 | 0.9541 | +0.0506 |
| Threshold | 0.28 | 0.25 | −0.03 |
| Unseen PR-AUC | 0.5615 | 0.5813 | +0.0198 |
| Unseen ROC-AUC | 0.3751 | 0.3954 | +0.0203 |
| Unseen F1 | 0.6922 | 0.5842 | −0.1080 |
| Unseen precision | 0.5702 | 0.5393 | −0.0309 |
| Unseen recall | 0.8805 | 0.6372 | −0.2433 |
| Unseen FPR | 1.0 | 0.82 | −0.18 |
| Unseen FNR | 0.1195 | 0.3628 | +0.2433 |
| Seen-card forged recall | 0.6003 | 0.2006 | −0.3997 |
| Best epoch | 19 | 20 | +1 |
| Training time (s) | 4548.7 | 5244.7 | +696.0 |
| Inference latency (ms/img) | 57.7 | 49.05 | −8.65 |
| Checkpoint size (bytes) | 44,785,774 | 44,785,774 | 0 |

OBSERVED: 224x224 improves validation fit substantially but only marginally improves unseen-card
ROC-AUC (still **below chance**, 0.375 → 0.395) and PR-AUC (0.561 → 0.581); unseen F1 actually
decreased (0.692 → 0.584) because the frozen 0.25 threshold now recalls fewer unseen forgeries
(different score alignment). Seen-card forged recall dropped sharply (0.600 → 0.201).

## B.8 Score-distribution visualization (OBSERVED FACT)

Regenerated from the saved predictions and metadata-joined rows:
`experiments/results/EXP002_GPU_resnet18_224/evaluation/score_distribution_224.png`
(overlaid BONAFIDE/FORGED histograms for validation and unseen-card, with frozen threshold 0.25
marked). The plot visually confirms the table above: clean separation on validation; heavy
overlap and a bonafide high-score tail on unseen-card.

## B.9 Reproducibility (OBSERVED FACT)

- The SAME frozen `best_checkpoint.pt` + frozen threshold 0.25 + same deterministic transform were
  used to re-run the unseen-card evaluation independently → **752/752 identical predictions,
  0 mismatches** (diff of the two `predictions.csv` files is empty).
- No retraining, no threshold change, no preprocessing change.

---

## B.10 Summary of findings — OBSERVED FACT vs INTERPRETATION/HYPOTHESIS

### OBSERVED FACTS
1. All reported validation/unseen/seen metrics reproduce exactly from the saved predictions
   (B.1). Seen-card ROC-AUC is undefined (single class); PR-AUC 1.0 is trivial there.
2. Validation separation is strong (B.3): bonafide median P(FORGED) 0.008 vs forged 0.993.
3. Unseen-card performance is poor: ROC-AUC 0.395 (below chance), PR-AUC 0.581, F1 0.584, FPR
   0.82 (B.4, B.7). 74.3% of unseen bonafide score > 0.5.
4. Compared with EXP001, resolution increase makes validation stronger but unseen-card metrics
   improve only marginally (+0.02 ROC-AUC/PR-AUC, still below chance); unseen F1 and seen-card
   forged recall drop (B.7).
5. Face attacks on unseen cards are well recalled (0.96); text attacks are poorly recalled
   (0.48) (B.5).
6. FP errors concentrate on document types/devices absent from validation; FN errors concentrate
   on text attacks and certain devices (B.6).
7. Reproducibility: 752/752 identical predictions on re-evaluation of the frozen model (B.9).
8. Metadata join is complete: 0 missing across all three splits (B.0).

### INTERPRETATION / HYPOTHESIS (not proven causation)
- **Domain shift and/or shortcut learning:** the unseen failure pattern (strong validation, near-
  chance unseen ranking, unseen bonafide scored like forged, errors concentrated on unseen doc
  types/devices) is **consistent with domain shift and/or shortcut learning**, i.e., the model may
  have fitted validation/train-easy cues (e.g., face_text-attack combinations, seen-style layouts)
  rather than generalizable forensic manipulation evidence. This is a hypothesis consistent with
  the evidence; the audit does **not** claim the model definitely learned a specific card/device
  shortcut.
- **Resolution alone does not solve the problem:** the 128→224 increase did not rescue unseen
  generalization (marginal AUC gain, still below chance). If resolution preserves forensic detail,
  that benefit is not sufficient to overcome the observed transfer failure here (comparison is
  confounded by device and by the modest resolution step).
- The seen-card secondary result (very low forged recall 0.20 on text attacks) supports the
  hypothesis that the model is overfit to the validation-attack structure; it is **not** a normal
  binary performance claim (single class only).
- These findings do **not** authoritatively prove the root cause; a controlled ablation of
  document-type/device/attack alignment between splits would be needed to attribute the failure
  precisely (future work, not run now).

---

## Final diagnostic status

Per the EXP002 protocol (no other experiments; stop after EXP002):

```
EXP002:
READY FOR HUMAN REVIEW
```

STOP after the report — no retraining, no tuning, no threshold change, no EXP003, no Phase 5.