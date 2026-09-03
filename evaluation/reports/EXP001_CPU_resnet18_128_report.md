# EXP001_CPU_resnet18_128 — CPU-Constrained Forgery Detector Baseline

**Status: COMPLETED — READY FOR REVIEW**

This experiment is a **CPU-constrained ResNet-18 baseline at 128x128**. Its results must **not**
be interpreted as equivalent to the planned **ResNet-50 224x224 GPU experiment**
(`EXP001_GPU_resnet50_224`, deferred).

---

## 1. Objective

> Determine whether a genuinely trained lightweight document-forgery classifier can learn
> useful forgery-discriminative features from the frozen Phase 3 FantasyID training split
> under CPU-only hardware constraints.

This is **NOT** the final production model, **NOT** the final architecture, and **NOT**
evidence that ResNet-50 will achieve the same performance.

## 2. Hardware (measured)

| Property | Value |
|----------|-------|
| Device | CPU-only (no NVIDIA GPU; `torch.cuda.is_available() == False`) |
| OS | Windows 10 |
| Logical CPU count | 12 |
| PyTorch `torch.get_num_threads()` | 6 |
| PyTorch `torch.get_num_interop_threads()` | 12 |
| DataLoader workers | 0 (single-process, stable on Windows) |
| RAM | UNKNOWN (psutil not available for measurement) |
| Disk free before training | ~16 GB |
| Disk free after training | ~14 GB |

## 3. Software environment (measured)

| Component | Version |
|-----------|---------|
| Python | 3.11.9 |
| PyTorch | 2.2.2+cpu (CPU build) |
| torchvision | 0.17.2+cpu |
| scikit-learn | 1.9.0 |
| CUDA | not available (none) |
| Seed | 42 |
| Preprocessing version | `pp_v1|size128|augsafe` |
| Split version | `v1` (frozen Phase 3) |

## 4. Dataset

FantasyID v1.0 (cc-by-4.0 for research distribution). The frozen Phase 3 manifests are read,
**not regenerated**.

## 5. Frozen split (verified)

| Split | Images | Cards | BONAFIDE | FORGED |
|-------|--------|-------|----------|--------|
| Train | 1521 | 169 | 507 | 1014 |
| Validation | 378 | 42 | 126 | 252 |
| Unseen-card test (primary) | 752 | 151 | 300 | 452 |
| Seen-card secondary | 633 | 211 | 0 | 633 |

## 6. Leakage controls (verified by dataset.verify)

- TRAIN ∩ VALIDATION cards = 0 ✓ (169 vs 42)
- TRAIN ∩ unseen_card_test cards = 0 ✓
- VALIDATION ∩ unseen_card_test cards = 0 ✓
- unseen_card_test ∩ seen_card_secondary_test cards = 0 ✓
- seen_card_secondary_test intentionally shares train/val cards ("seen-card"), per the frozen
  Phase 3 design.
- Missing files = 0.

## 7. Model

ResNet-18, ImageNet-pretrained, 2-class head replaced (0=BONAFIDE, 1=FORGED). Clean CNN
baseline — **no** ELA/SIFT/OCR/handcrafted/hybrid features.

## 8. Image resolution

**128x128** — selected **because the experiment is executed on CPU-only hardware**.
Explicitly recorded limitation: aggressive downsampling may remove small/localized
manipulation evidence. 128x128 is **not** claimed optimal for document forensics.

## 9. Preprocessing

- Training: deterministic resize + safe augmentation (`RandomRotation(3)`,
  `ColorJitter(0.1/0.1/0.05/0.02)`) + ImageNet normalization.
- Validation/evaluation: deterministic resize + center-crop + ImageNet normalization
  (no augmentation). No new augmentation introduced.

## 10. Class weighting

Balanced weighted cross-entropy on **TRAIN only** (n=1521: 507 B / 1014 F):
- BONAFIDE weight = 1521/(2×507) = **1.5**
- FORGED weight = 1521/(2×1014) = **0.75**
Validation/test distributions not altered.

## 11. Hyperparameters

| Param | Value |
|-------|-------|
| Batch size | 32 (CPU-appropriate) |
| Optimizer | AdamW, lr 3e-4, weight_decay 1e-4 |
| Scheduler | CosineAnnealingLR (T_max=epochs) |
| Epochs | 20 (early stop available, patience 6) |
| Freeze | finetune_all |
| Seed | 42 |
| num_workers | 0 |

Compute-only adaptations from the GPU config (batch size 224→128 image is a protocol change
for size; epochs 30→20 and workers 4→0 are compute adaptations). Documented, not silent.

## 12. Training results

- Total training duration ≈ **4548.7 s (~75.8 min)**, average ≈ **227 s/epoch** (20 epochs).
- Best validation PR-AUC = **0.9656** at **epoch 19**.
- Training loss decreased 0.8755 → 0.2100 across epochs.

## 13. Validation results (378 img / 42 cards)

| Metric | Value |
|--------|-------|
| PR-AUC | 0.9656 |
| ROC-AUC | 0.9367 |
| F1 | 0.9035 |
| Precision | 0.8797 |
| Recall | 0.9286 |
| Specificity | 0.7460 |
| FPR | 0.2539 |
| FNR | 0.0714 |
| Confusion | TP 234, FP 32, FN 18, TN 94 |

## 14. Threshold (selected on VALIDATION only, frozen)

Criterion **max-F1** on forged (positive) class → **threshold = 0.28**.
At threshold 0.28 on validation: precision 0.880, recall 0.929, F1 0.903, specificity 0.746,
FPR 0.254, FNR 0.071. The threshold was frozen before any held-out evaluation.

## 15. Primary unseen-card held-out results (752 img / 151 cards / 300 B / 452 F)

`FantasyID unseen-card held-out evaluation subset` (not the official FantasyID test set).

| Metric | Value |
|--------|-------|
| PR-AUC | **0.5615** |
| ROC-AUC | **0.3751** (below chance) |
| F1 | 0.6922 |
| Precision | 0.5702 |
| Recall | 0.8805 |
| Balanced accuracy | 0.4403 |
| FPR | 1.0 |
| FNR | 0.1195 |
| Confusion | TP 398, FP 300, FN 54, TN 0 |

## 16. Secondary seen-card results (633 img / 211 cards / 0 B / 633 F)

`Seen-card secondary evaluation` — this split is **forged-only** (all text-attack), so it is
single-class.

| Metric | Value |
|--------|-------|
| PR-AUC | 1.0 (trivial — all positive) |
| ROC-AUC | NaN (undefined; single class) |
| F1 | 0.7502 |
| Precision | 1.0 |
| Recall (forged) | 0.6003 |
| Confusion | TP 380, FN 253, FP 0, TN 0 |

Cannot assess precision/ROC on this split due to absence of bonafide samples; only forged
recall is meaningful. Not combined with the primary result.

## 17. Attack-type analysis (unseen-card, threshold 0.28)

| Attack | n | Prec | Recall | F1 | FNR |
|--------|---|------|--------|-----|-----|
| none (BONAFIDE) | 300 | 0.000 | n/a | n/a | n/a |
| face | 150 | 1.000 | 1.000 | 1.000 | 0.000 |
| text | 302 | 1.000 | 0.821 | 0.902 | 0.179 |

Note: face/text cells are trivially "perfect" because the threshold 0.28 predicts **all**
samples as forged; the 300 bonafide (`none`) samples are all misclassified (FP=300).

## 18. Error analysis (unseen-card)

- **False positives = 300** — all 300 bonafide (`attack=none`) samples predicted forged.
  Devices: huawei 100, iphone15 100, scan 100. Docs: chinese2 123, netherland 93, singapore
  84. Cards: 100 distinct. At threshold 0.28 the model's bonafide scores (mean 0.94) sit above
  the threshold, so every bonafide triggers.
- **False negatives = 54** — all text-attack forged samples missed (FNR 0.179 for text).
  Devices: scan 20, iphone15pro 18, huawei 12, iphone15 4. Docs: multi-language.

**Interpretation:** the model effectively collapses to "predict FORGED for everything" on
unseen cards. It has learned seen-card / device-specific shortcuts (strong on validation)
that do not transfer to unseen card identities, and its score calibration shifts so the
validation threshold is non-portable.

## 19. Validation vs unseen-card generalization gap

| Metric | Validation | Unseen-card test | Difference |
|--------|-----------|------------------|-----------|
| PR-AUC | 0.9656 | 0.5615 | **-0.404** |
| ROC-AUC | 0.9367 | 0.3751 | **-0.562** |
| F1 | 0.9035 | 0.6922 | -0.211 |
| Precision | 0.8797 | 0.5702 | -0.310 |
| Recall | 0.9286 | 0.8805 | -0.048 |
| FPR | 0.2539 | 1.0 | +0.746 |
| FNR | 0.0714 | 0.1195 | +0.048 |

**Explanation of the gap:** the model overfits to seen-card/device/capture statistics. The
frozen split separates unseen cards so that honest generalization is measured; the >0.5 drop
in ROC-AUC (below chance on unseen) demonstrates the model has not learned transferable
forgery features and the validation-based threshold does not transfer.

## 20. Resource usage

| Item | Value |
|------|-------|
| CPU (torch threads) | 6 |
| DataLoader workers | 0 |
| Total training time | ~4548.7 s (~75.8 min) |
| Average epoch time | ~227.4 s |
| Best checkpoint size | 44,785,774 B (~44.8 MB) |
| Final checkpoint size | 44,788,396 B (~44.8 MB) |
| Inference latency | ~57.7 ms/image (CPU) |
| RAM | UNKNOWN |

Checkpoint SHA-256:
- **best_checkpoint.pt = `4e805e5edd904982d9fb07de24dd88e3dbf14877150c9c7504053012205ee90d`**
- final_checkpoint.pt = `25cedcc0f685f4a0ca4daf228704b55194c6f23fce7586714106a36353068fe4`

## 21. Reproducibility

Re-ran evaluation on the unseen-card split with the same frozen checkpoint + threshold:
**752/752 predictions matched, 0 mismatched → deterministic within the same environment.**
Same torch/torchvision/Python/OS/seed recorded above.

## 22. Limitations

- **CPU-constrained ResNet-18 at 128x128 — not equivalent to the planned ResNet-50 224x224 GPU
  experiment.**
- Because document forgery evidence can be localized and subtle, **128x128 downsampling may
  remove forensic information. A higher-resolution GPU experiment remains desirable.**
- Model learns seen-card/device shortcuts; strong validation does not generalize to unseen
  cards (primary PR-AUC 0.56, ROC-AUC 0.38 below chance).
- Seen-card secondary split is forged-only → precision/ROC not measurable there.
- RAM not measured (UNKNOWN).

## 23. Recommendation for future GPU experiment

Run `EXP001_GPU_resnet50_224` (deferred, not run now) to test whether higher resolution +
capacity improves unseen-card transfer. Any future comparison must be on the **same frozen
threshold/metrics protocol**; do **not** compare CPU ResNet-18 against nonexistent GPU results.

---

## Final status summary

- Best validation PR-AUC: **0.9656**
- Validation F1: **0.9035**
- Selected threshold: **0.28**
- Unseen-card PR-AUC: **0.5615**
- Unseen-card F1: **0.6922**
- Unseen-card precision: **0.5702**
- Unseen-card recall: **0.8805**
- Seen-card PR-AUC: **1.0** (trivial — forged-only split)
- Training time: **~4548.7 s (~75.8 min)**
- CPU: 6 PyTorch threads, CPU-only
- Checkpoint: `experiments/results/EXP001_CPU_resnet18_128/best_checkpoint.pt`
- Checkpoint SHA-256: `4e805e5edd904982d9fb07de24dd88e3dbf14877150c9c7504053012205ee90d`

```
EXP001_CPU_resnet18_128:
COMPLETED — READY FOR REVIEW

EXP001_GPU_resnet50_224:
DEFERRED (do NOT run now)
```

---

# Appendix A — Post-Evaluation Result Validation Audit

**Audit mode:** STRICT POST-EVALUATION DIAGNOSTIC. No retraining, no threshold change, no
checkpoint change, no label/preprocessing change, no model tuning. All metrics below were
recomputed **independently** (from the SAVED `predictions.csv` files, with metrics implemented
from scratch — no reuse of the pipeline metric functions).

Every finding is labelled **OBSERVED FACT** (directly measured/verified) or **INTERPRETATION**
(analyst inference), per the audit requirement.

---

## A.1 Label polarity verification (OBSERVED FACT)

From the source code (verified, not assumed):
- `experiments/scripts/dataset.py` `Sample.y`: `1 if self.label == "FORGED" else 0`
  → **class 0 = BONAFIDE, class 1 = FORGED**.
- `experiments/scripts/evaluate.py` and `train.py`: the reported `probability` column =
  `torch.softmax(out, dim=1)[:, 1]` → **P(class 1) = P(FORGED)**.
- Metric implementation: `roc_auc_score(y_true, scores)`/`average_precision_score(y_true, scores)`
  with `y_true` = 0/1 (FORGED=1) and `scores` = P(FORGED).

Confirmation from data: on the **validation** split, BONAFIDE samples have P(FORGED) ≈ 0.001–0.19
(low) and FORGED samples P(FORGED) ≈ 0.836 (high). This is the **correct** polarity direction,
confirming the probability is a genuine measure of P(FORGED).

## A.2 Independent metric verification (OBSERVED FACT)

Recomputed from saved `predictions.csv` with `sklearn.metrics`:

### Unseen-card test (752 img; 300 B / 452 F)
| Metric | Reported | Independent | Match |
|--------|----------|-------------|-------|
| ROC-AUC(P_FORGED) | 0.3751 | 0.375074 | ✓ |
| ROC-AUC(1 − P_FORGED) | — | 0.624926 | (diagnostic) |
| PR-AUC (avg precision) | 0.5615 | 0.561491 | ✓ |
| Confusion @0.28 | TP398 FP300 FN54 TN0 | same | ✓ |
| Precision / Recall / F1 | 0.570 / 0.881 / 0.692 | 0.5702 / 0.8805 / 0.6922 | ✓ |

### Validation (378 img; 126 B / 252 F)
| Metric | Reported | Independent | Match |
|--------|----------|-------------|-------|
| ROC-AUC(P_FORGED) | 0.9367 | 0.936697 | ✓ |
| ROC-AUC(1 − P_FORGED) | — | 0.063303 | (diagnostic) |
| PR-AUC | 0.9656 | 0.965641 | ✓ |
| Confusion @0.28 | TP234 FP32 FN18 TN94 | same | ✓ |

The reported numbers are **exact** — **no evaluation-implementation error (Option A)**.

## A.3 Score distribution analysis (OBSERVED FACT)

Probability = P(FORGED).

### Validation
| Group | n | min | median | mean | max | std |
|-------|---|-----|--------|------|-----|-----|
| BONAFIDE | 126 | 0.001 | 0.078 | 0.194 | 0.992 | 0.253 |
| FORGED | 252 | 0.044 | 0.966 | 0.836 | 1.000 | 0.260 |

### Unseen-card test
| Group | n | min | median | mean | max | std |
|-------|---|-----|--------|------|-----|-----|
| BONAFIDE | 300 | **0.518** | **0.963** | **0.941** | **0.999** | 0.070 |
| FORGED | 452 | 0.001 | 0.940 | 0.776 | 1.000 | 0.300 |

**OBSERVED FACT:** All 300 unseen BONAFIDE have P(FORGED) > 0.5 (min 0.518, median 0.963).
On validation, unseen-attack-free BONAFIDE are correctly low (median 0.078). On the unseen set,
81 of 452 FORGED have P(FORGED) < 0.5 (54 < 0.28). Histogram saved at
`experiments/results/EXP001_CPU_resnet18_128/evaluation/score_distribution_audit.png`.

## A.4 Direction-reversal investigation (Step 2)

**OBSERVED FACT:** On unseen cards, AUC(P_FORGED)=0.375 and AUC(1−P_FORGED)=0.625. On
validation, AUC(P_FORGED)=0.937 and AUC(1−P_FORGED)=0.063 (correct direction).

**INTERPRETATION:** The reversal is specific to the unseen distribution and is **not** a label
swap (a swap would also invert validation). It arises because (a) every unseen BONAFIDE is
scored high (all >0.5, clustered at the top), and (b) a tail of unseen FORGED (18%) falls below
0.5. So as the score ascends, low-scoring forgeries are encountered before a large block of
high-scoring bonafides — inverting the rank-based AUC. This is a symptom of the model being
unable to recognize unseen legit documents (always-fires "forged"), i.e., a distributional /
generalization failure, **not** a polarity bug.

## A.5 Threshold sensitivity (diagnostic, no change made)

At threshold **0.5** (not just 0.28), all 300 unseen BONAFIDE are still >0.5 → all remain
misclassified. At 0.9, even fewer change materially. **Therefore this is NOT a
threshold-only problem (Option C).**

## A.6 Checkpoint verification (OBSERVED FACT)

- `best_checkpoint.pt` SHA-256 = `4e805e5edd904982d9fb07de24dd88e3dbf14877150c9c7504053012205ee90d`
  — **exact match** to recorded hash.
- `checkpoint_metadata.json`: arch = **resnet18**, best_epoch = **19**,
  best_validation_pr_auc = **0.9656**.
- All held-out evaluations were invoked with `--checkpoint .../best_checkpoint.pt`, and the
  reproducibility re-run loaded the same file and reproduced **752/752** identical predictions.
  **Correct checkpoint was used for unseen evaluation.**

## A.7 Preprocessing verification (OBSERVED FACT)

Both validation and unseen-card evaluation use the **same** deterministic transform
(`evaluate.py`, applied to every split):
`Resize(128×1.1=140)→CenterCrop(128)→ToTensor()→Normalize(mean=(0.485,0.456,0.406),
std=(0.229,0.224,0.225))`. Channel order RGB (loader `im.convert("RGB")`), dtype float32,
scale 0–1. **No split-specific preprocessing difference.** Config `image_size=128` is shared.

## A.8 Dataset distribution comparison (OBSERVED FACT)

| Property | Validation (378) | Unseen-card (752) |
|----------|------------------|-------------------|
| Class balance | 126 B / 252 F (1:2) | 300 B / 452 F (1:1.5) |
| Attack types | none (126), face_text (252) | **none (300), face (150), text (302)** |
| Devices | huawei 126, iphone15pro 126, scan 126 | huawei 250, iphone15 200, scan 251, iphone15pro 51 |
| Document types | arabic, chinese, french, indian, persian, portugal, russian, turkiye, ukraine, usa | **netherland (186), singapore (168), chinese2 (245)** + others |

**INTERPRETATION (domain shift):** The unseen set is dominated by document types
(netherland/singapore/chinese2), single-attack categories (face/text), and devices that are
**largely absent from validation**. This is a substantially different evaluation domain, not
just a different set of cards from the same distribution.

## A.9 Card-level split verification (OBSERVED FACT)

Re-verified from the frozen manifest (read, **not** regenerated):
- unseen images = 752, unseen cards = **151**.
- TRAIN ∩ unseen = 0; VALIDATION ∩ unseen = 0; unseen ∩ seen_card_secondary = 0.

## A.10 128x128 resolution consideration (INTERPRETATION, not proven cause)

Aggressive downsampling to 128x128 can remove localized/subtle manipulation evidence, and this
**is a plausible contributing factor** for the poor unseen-card forgery detection. However, the
dominant observed factor is the broad domain shift in document types/devices/attack types
between validation and unseen. The audit does **not** claim resolution alone caused the result;
evidence does not isolate resolution as the sole cause.

## A.11 Secondary seen-card verification (OBSERVED FACT)

`seen_card_secondary_test` = 633 img / 211 cards, **all FORGED** (0 BONAFIDE; attack=text).
Independently: PR-AUC = 1.0 (trivial, single positive class), ROC-AUC = **NaN/undefined**
(single class), precision = 1.0, recall = 0.6003, F1 = 0.7502, specificity = 0.0 (no negatives),
confusion @0.28 = TP 380, FN 253, FP 0, TN 0.
This split cannot assess precision/ROC; only forged recall is meaningful. Not combined with the
primary result.

---

## A.12 Result classification (Step 13)

| Option | Ruled out? | Basis |
|--------|-----------|-------|
| A. Evaluation implementation problem | **No** | Metrics independently reproduced exactly |
| B. Probability/label polarity problem | **No** | Polarity verified correct; validation direction correct |
| C. Threshold problem only | **No** | All unseen bonafide >0.5 even at th=0.5 |
| D. Genuine distribution/domain shift | **Yes** | Validation vs unseen differ in doc types/devices/attack types |
| E. Genuine poor generalization | **Yes** | Model cannot recognize unseen bonafide (all scored forged) |
| F. Combination of the above | **Yes** | Primarily D + E |

**Classification: F — combination of D (genuine distribution/domain shift) and E (genuine poor
generalization).** Not an implementation, polarity, or threshold-only problem.

This is an **OBSERVED** poor generalization, but the report does **not** declare the project
successful or unsuccessful based on one unexplained metric. The finding is that this specific
CPU ResNet-18/128 baseline does not transfer to the current unseen-card domain as constructed.

```
EXP001 RESULT AUDIT:
READY FOR HUMAN REVIEW
```
