# EXP003 Report — ResNet-18 @ 224x224 (No-Augmentation Control, CPU Execution)

Canonical documentation ID: `EXP003_CPU_resnet18_224_noaug`
Historical artifact path / experiment ID (retained for provenance integrity): `EXP003_GPU_resnet18_224_safeaug`
Status: **COMPLETED — FINALIZED (documentation cleanup)**

> **IMPORTANT HONEST DEVIATIONS (2), both user-approved, plus a naming clarification (0):**
>
> 0. **Naming clarification (this report supersedes any "safeaug" label).** Despite the historical
>    experiment identifier containing 'safeaug', the executed configuration for EXP003 was
>    **`aug_level="none"`**. Any description of EXP003 as a "safe augmentation" run is misleading
>    and should be read as the **no-augmentation control**. The artifact directory
>    `experiments/results/EXP003_GPU_resnet18_224_safeaug/` and its config
>    `experiments/configs/EXP003_GPU_resnet18_224_safeaug.json` are **retained under their
>    historical names on purpose**: every file in the results directory is covered by
>    `artifacts.sha256`, and `config.json`/`provenance.json` record
>    `experiment_id="EXP003_GPU_resnet18_224_safeaug"`. Renaming or re-writing those record files
>    would falsify the executed provenance, so the paths are not renamed. The executed
>    configuration (`aug_level="none"`, CPU) is documented in this report and in the retained
>    config/provenance files.
>
> 1. **Augmentation control direction is REVERSED vs the protocol's literal labeling.**
>    The protocol frames this as "EXP002 = baseline training transform, EXP003 = forensic-safe
>    augmentation". However, EXP002 had **already** been trained with `aug_level="safe"` (the
>    audited forensic-safe augmentation, verified in
>    `experiments/results/EXP002_GPU_resnet18_224/config.json`). Running EXP003 with `safe`
>    would have been an **exact duplicate** of EXP002 (identical config + seed 42 → identical
>    results). Per explicit user decision, EXP003 was therefore executed as the **NO-AUGMENTATION
>    CONTROL (`aug_level="none"`, resize+crop only, NO rotation/color jitter) at 224x224**. The
>    experiment ID `_safeaug` is retained per the protocol, but the ACTUAL configuration is the
>    no-aug control. The parameter being isolated is therefore: **safe augmentation vs no
>    augmentation** — answered by comparing EXP002 (safe) vs EXP003 (none). No retraining of
>    EXP002 was performed.
> 2. **Executed on CPU, not GPU.** The execution machine had **no GPU**
>    (torch.cuda.is_available()==False, CPU-only torch 2.2.2+cpu build, no nvidia-smi, CUDA not
>    present) — the same honest deviation previously accepted by the user for EXP002. Recorded
>    throughout as a CPU-run (provenance `device="cpu"`, `gpu="none"`, `cuda_version="none"`).
>    This is **not** GPU training; no GPU characteristics should be inferred.

---

## 1. Objective
Determine whether the audited forensic-safe training augmentation (`aug_level="safe"`:
Resize(1.25x)+RandomCrop + RandomRotation(±3°, fill=0) + mild ColorJitter) improves generalization
to the frozen FantasyID unseen-card held-out evaluation subset, compared with a no-augmentation
control at the same 224x224 resolution, holding architecture, dataset, split, seed, and evaluation
protocol constant.

## 2. Hypothesis
EXP001 and EXP002 both failed to generalize to unseen cards (unseen ROC-AUC 0.375 and 0.395,
both below chance; unseen bonafide mass heavily over-threshold). If the safe augmentation is
insufficient or encourages reliance on training-domain cues, then removing it (EXP003, `none`)
would produce no worse unseen-card generalization, or would uncover whether the augmentation is
contributing to the transfer failure. This experiment isolates that question.

## 3. Comparison with EXP001 / EXP002
Controlled variable: **training augmentation** — EXP001 (`safe`, 128x224-input pipeline) and
EXP002 (`safe`, 224) vs EXP003 (`none`, 224). EXP003 holds resolution at 224 (matching EXP002),
so the clean pair for the augmentation question is **EXP002(safe) vs EXP003(none)**. All else
identical across experiments: ResNet-18 ImageNet-pretrained, 2-class (0=BONAFIDE,1=FORGED),
balanced weighted CE (1.5/0.75), AdamW lr 3e-4 wd 1e-4, CosineAnnealingLR, seed 42, batch 32,
max epochs 20, patience 6, early-stop on validation PR-AUC, threshold = max-F1 on validation
(frozen). Device: CPU in EXP001/EXP002/EXP003 (EXPs °GPU designation not achievable in this
environment; documented in each report).

## 4. Hardware (measured)
- Platform: Windows 10, AMD64 (x86_64)
- CPU: 12 logical processors (torch get_num_threads = 6, num_interop_threads = 12)
- GPU: NONE — `torch.cuda.is_available() == False`, device count 0, `nvidia-smi` absent
- CUDA: none; NVIDIA driver: none present
- Python 3.11.9
- RAM: sufficient (peak python RSS ~12–13 GB during training at 224x224, same as EXP002)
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
Two-class label: 0 = BONAFIDE, 1 = FORGED (`1 if label == "FORGED" else 0`, verified).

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
- Training: TRAIN only. Model selection/threshold: VALIDATION only. unseen_card_test was not
  touched until checkpoint + threshold were frozen.

## 9. Model
ResNet-18, ImageNet-pretrained (`ResNet18_Weights.IMAGENET1K_V1`), `fc` → 2-output linear head.
Identical to EXP001/EXP002. `finetune_all` (all parameters trained).

## 10. Representation
`image_size = 224` (square), matching EXP002. The ONLY primary intended experimental change vs
EXP002 is the training augmentation (none vs safe).

## 11. Preprocessing
- Train transform (`aug_level="none"`): **Resize(280) → RandomCrop(224) → ToTensor →
  Normalize(ImageNet).** NO RandomRotation, NO ColorJitter. This is the difference under test
  vs EXP002 (`safe`: adds RandomRotation(±3°, fill=0) and ColorJitter(brightness 0.1, contrast
  0.1, saturation 0.05, hue 0.02)).
- Validation/test (deterministic, no augmentation): **Resize(246) → CenterCrop(224) → ToTensor
  → Normalize(ImageNet)** — identical to EXP002.
- RGB input, float32, ImageNet normalization (mean 0.485,0.456,0.406; std 0.229,0.224,0.225).
- Preprocessing recorded: `pp_v1|size224|augnone`; augmentation `aug_v1|none`.

## 12. Class weighting
Balanced weights computed ONLY from TRAIN class counts (1521: 507 B / 1014 F):
`bonafide = 1.5`, `forged = 0.75`. Identical to EXP001/EXP002. No validation/test data used.

## 13. Hyperparameters
arch=resnet18, image_size=224, batch_size=32, lr=3e-4, weight_decay=1e-4, epochs=20, seed=42,
freeze=finetune_all, class_weight_mode=balanced, **aug_level=none**, threshold_criterion=max_f1,
patience=6, num_workers=0, selection_metric=pr_auc. Optimizer AdamW; CosineAnnealingLR(T_max=20);
all seeds set (python random, numpy, torch; CUDA seed N/A — no GPU). CPU deterministic path
verified via reproduction (section 24).

## 14. Training results
- One complete run, no tuning, no sweep, no unseen-card feedback.
- Best validation PR-AUC: **0.9953** at **epoch 19** (of 20; no early stop — improved through
  the final epoch, marginally higher at 19 than 20).
- Best validation ROC-AUC (epoch 19): 0.9906; best validation F1: 0.9661.
- Training duration: **5282.3 s (~88.0 min)**; ~264 s/epoch average.
- Final train loss: 0.0732 (epoch 20).
- Per-epoch history: `training_history.csv`.

## 15. Validation results (378 img / 42 cards; 126 B / 252 F)
At frozen threshold **0.435** (chosen on validation):
- Precision **0.9719**, Recall **0.9603**, F1 **0.9661**
- ROC-AUC **0.9906**, PR-AUC **0.9953**
- Balanced accuracy **0.9524**
- FPR 0.0556, FNR 0.0397
- Confusion: TP 242, FP 7, FN 10, TN 119
- Class-wise FORGED F1 0.9661; BONAFIDE F1 0.9333.

Validation fit is the strongest of the three experiments (PR-AUC 0.9656 → 0.9904 → 0.9953).
This is an OBSERVED FACT and is NOT the generalization result.

## 16. Threshold (selected on VALIDATION only, frozen)
- Criterion: maximize F1 (forged positive) over threshold sweep (0.00–1.00, step 0.005).
- **Threshold = 0.435** (higher than EXP002's 0.25 and EXP001's 0.28; no-aug model produced a
  different score alignment, so max-F1 lands higher).
- Validation at threshold: precision 0.9719 / recall 0.9603 / F1 0.9661 / specificity 0.9444 /
  FPR 0.0556 / FNR 0.0397.
- Frozen together with `best_checkpoint.pt` + deterministic preprocessing before any held-out
  evaluation.

## 17. Primary unseen-card held-out results
**FantasyID unseen-card held-out evaluation subset** (752 img / 151 cards; 300 B / 452 F).
Frozen threshold 0.435. This is NOT the official FantasyID test set.
- Precision **0.5507**, Recall **0.6128**, F1 **0.5801**
- ROC-AUC **0.4386** (below chance 0.5), PR-AUC **0.6042**
- Balanced accuracy **0.4297**
- FPR **0.7533** (226 of 300 unseen bonafide flagged FORGED), FNR 0.3872
- Confusion: TP 277, FP 226, FN 175, TN 74
- Class-wise FORGED F1 0.5801; BONAFIDE F1 0.2696.

**Generalization outcome:** STILL POOR. ROC-AUC below chance; 75.3% of unseen bonafide
misclassified despite a very strong validation fit. Removing the safe augmentation produced
marginally better unseen-card discrimination than EXP002 (PR-AUC 0.604 vs 0.581; ROC-AUC 0.439
vs 0.395) but the model still fails to rank unseen cards better than chance.

## 18. Secondary seen-card results
**Seen-card secondary evaluation** (633 img / 211 cards; **ALL FORGED** attack=text). Frozen
threshold 0.435.
- **ROC-AUC: UNDEFINED** — only one class present in y_true (explicit).
- PR-AUC **1.0** is TRIVIAL (single positive class) — do not interpret as ordinary binary
  generalization.
- Precision 1.0, forged recall **0.2354**, F1 0.3811, balanced accuracy 0.1177.
- Confusion: TP 149, FN 484, FP 0, TN 0.
- Not treated as the primary generalization result. Marked clearly as secondary.

## 19. Attack-type analysis (unseen-card, threshold 0.435)
| Attack type | n | precision | recall | F1 | FNR |
|-------------|---|-----------|--------|----|-----|
| none (BONAFIDE) | 300 | 0.0 | 0.0 | 0.0 | — |
| face | 150 | 1.0 | 0.9533 | 0.9761 | 0.0467 |
| text | 302 | 1.0 | 0.4437 | 0.6147 | 0.5563 |

- Face modifications detected well (recall 0.95, F1 0.98), essentially the same as EXP002 (0.96).
- Text attacks remain the weak class (recall 0.44; 168 of 302 missed) — same structure as EXP002
  (0.48).
- All 300 unseen bonafide (`none`) drive the 226 false positives; only 74 scored below 0.435.
- Validation attack breakdown (threshold 0.435): face_text 252 → precision 1.0, recall 0.9603,
  F1 0.9798, FNR 0.0397; none 126 → 119 correct TN / 7 FP.

## 20. Score distributions (P(FORGED))
| Group | n | mean | median | min | max | std | q10 | q25 | q75 | q90 | %>0.5 |
|-------|---|------|--------|-----|-----|-----|-----|-----|-----|-----|-------|
| VAL BONAFIDE | 126 | 0.089 | 0.011 | 0.0000 | 0.871 | 0.188 | 0.0000 | 0.0004 | 0.060 | 0.335 | 5.6% |
| VAL FORGED | 252 | 0.923 | 0.997 | 0.129 | 1.000 | 0.172 | 0.718 | 0.965 | 1.000 | 1.000 | 96.0% |
| UNSEEN BONAFIDE | 300 | 0.689 | 0.847 | 0.010 | 1.000 | 0.336 | 0.061 | 0.454 | 0.962 | 0.988 | **75.3%** |
| UNSEEN FORGED | 452 | 0.573 | 0.751 | 0.000 | 1.000 | 0.406 | 0.007 | 0.077 | 0.968 | 0.992 | 59.1% |

Plot: `experiments/results/EXP003_GPU_resnet18_224_safeaug/evaluation/score_distribution_224.png`.

OBSERVED: on validation the no-aug model separates even more cleanly than EXP002 (bonafide median
0.011 vs forged 0.997). On unseen cards the domain-shift signature persists: unseen BONAFIDE
median P(FORGED) 0.847 (≈ EXP002's 0.917, slightly lower) and **75.3% score ≥ 0.435** (≈ EXP002's
82% ≥ 0.25 — note thresholds differ). Unseen FORGED scores are no more confident (median 0.751).
The overlap pattern on unseen is essentially unchanged from EXP002.

## 21. Error analysis (unseen-card)
False positives (BONAFIDE → FORGED, 226) dominate by document type:
- netherland 83, singapore 84, chinese2 59 — the same three doc types absent from validation
  (FP set still concentrated on validation-absent types)
- devices: huawei 80, iphone15 73, scan 73
False negatives (missed FORGED, 175):
- attack text 168 (face 7)
- document types: chinese2 41, indian 26, chinese 25, turkiye 17, netherland 12, ukraine 9,
  french 9, persian 9, arabic 8, russian 7, usa 5, singapore 5, portugal 2
- devices: scan 58, huawei 49, iphone15pro 42, iphone15 26

Findings (OBSERVED): FP errors remain concentrated on the unseen document types/devices absent
from validation; FN errors remain concentrated on text attacks (esp. on scan / iphone15pro
devices). Same dominant error structure as EXP001/EXP002. These patterns are **consistent with
domain shift and/or shortcut learning**; the data do not by themselves prove the model learned a
specific card/device shortcut.

## 22. EXP001 vs EXP002 vs EXP003 comparison
| Metric | EXP001 (128) | EXP002 (224, safe) | EXP003 (224, none) |
|--------|-------------:|-------------------:|-------------------:|
| Validation PR-AUC | 0.9656 | 0.9904 | 0.9953 |
| Validation ROC-AUC | 0.9367 | 0.9794 | 0.9906 |
| Validation F1 | 0.9035 | 0.9541 | 0.9661 |
| Threshold | 0.28 | 0.25 | 0.435 |
| Unseen PR-AUC | 0.5615 | 0.5813 | 0.6042 |
| Unseen ROC-AUC | 0.3751 | 0.3954 | 0.4386 |
| Unseen F1 | 0.6922 | 0.5842 | 0.5801 |
| Unseen precision | 0.5702 | 0.5393 | 0.5507 |
| Unseen recall | 0.8805 | 0.6372 | 0.6128 |
| Unseen FPR | 1.0 | 0.82 | 0.7533 |
| Unseen FNR | 0.1195 | 0.3628 | 0.3872 |
| Seen-card forged recall | 0.6003 | 0.2006 | 0.2354 |
| Best epoch | 19 | 20 | 19 |
| Training time (s) | 4548.7 | 5244.7 | 5282.3 |
| Training time (min) | 75.8 | 87.4 | 88.0 |
| Inference latency (ms/img) | 57.7 | 49.05 | 45.1 |
| Checkpoint SHA-256 | 4e805e5e... | a3e460c8... | e7b3a5c5... |

OBSERVED for the augmentation pair (EXP002 safe vs EXP003 none, both 224): no-aug has marginally
better unseen-card PR-AUC (+0.023) and ROC-AUC (+0.043; still below chance), slightly lower FPR
(0.82→0.75) and slightly worse unseen F1/recall (threshold-dependent). Validation fit improved
slightly without augmentation. Neither configuration achieves adequate unseen-card
generalization.

## 23. Resource usage
- CPU-bound training (6 PyTorch threads), 0 DataLoader workers, single-process.
- Peak python memory: ~12–13 GB resident during training (same as EXP002).
- Training duration 5282.3 s; ~264 s/epoch × 20 epochs (slightly slower than EXP002 because no
  early stop benefit and full 20 epochs).
- Disk: ~16 GB free before, ~13 GB after (approx.).
- GPU VRAM: **UNKNOWN / N/A** (no GPU).

## 24. Reproducibility
- Same `best_checkpoint.pt` + threshold 0.435 + deterministic transform re-run on
  unseen_card_test → output `evaluation/repro_unseen/`.
- **752/752 predictions identical, 0 mismatches**; probabilities identical to 1e-9 across all
  752 rows.
- Deterministic on CPU (seed 42 fixed start; model & eval paths deterministic).
- GPU nondeterminism: N/A (no GPU).
- provenance.json, checkpoint_metadata.json, config.json, training_history.csv, metrics.json,
  verification_metrics.json, diagnostics_224.json all written.

## 25. Limitations
- **Two honest deviations** (see header): executed on CPU (no GPU) and configured as the
  NO-AUGMENTATION control (not a fresh `safe` run, which would have duplicated EXP002). The
  `_safeaug` experiment ID therefore does NOT describe the actual augmentation policy; the
  config (`aug_level=none`) and provenance are the authoritative record.
- The primary unseen-card evaluation domain differs substantially from validation (doc types
  netherland/singapore/chinese2, single-attack face/text, different device mix) — the unseen
  split is far from validation distribution, so the gap partly reflects domain shift.
- Because EXP002 was not re-run, this is a two-point (safe vs none) observational comparison, not
  a nested statistical design; differences are single-run observations and should not be
  over-read at the ±0.02–0.04 AUC level.
- Thresholds differ across experiments (0.25 vs 0.435) as a consequence of score alignment; any
  threshold-dependent metric (recall, F1, FPR at threshold) must be compared with this caveat.
  AUCs are threshold-independent and comparable.
- Removing augmentation does not remove the below-chance ROC-AUC; the single largest limitation
  remains that all three configurations underperform chance on unseen cards.
- GPU characteristics (VRAM, CUDA, driver) are UNKNOWN/N/A.

## 26. Recommendation
- **Decision criterion: (B) little/no meaningful improvement on unseen-card generalization.** The
  forensic-safe augmentation did NOT clearly help unseen-card generalization: the no-aug control
  (EXP003) was marginally better than the safe-augmented EXP002 on threshold-independent unseen
  ranking (PR-AUC 0.604 vs 0.581; ROC-AUC 0.439 vs 0.395) while remaining below chance. Across
  EXP001/EXP002/EXP003, validation fit rises but unseen-card ROC-AUC stays below chance
  (0.375 → 0.395 → 0.439); unseen bonafide mass remains over-threshold.
- **Do NOT deploy any of these models as-is.** The unseen-card held-out behavior (ROC-AUC below
  chance and ≥72% false-FORGED on unseen bonafide in all three) is not acceptable for the
  intended use case.
- **Recommendation for next phase (NOT run now):** the resolution and augmentation axes have
  both been tested and neither rescues unseen-card generalization. The emerging evidence points
  to the **train/validation → unseen domain distribution gap** (validation-absent document types
  and devices dominate unseen FP errors) as the primary transfer problem. Next-phase options to
  propose for human decision: (a) diagnose and align the distribution gap explicitly
  (document-type/device/attack alignment analysis between splits); (b) domain-randomization /
  style-transfer training designed for the unseen capture conditions; (c) a genuine GPU run if
  forensic-detail preservation at higher/multiple resolutions is still hypothesized, with proper
  latency/device record; (d) evaluate against the official FantasyID test set to bound how much
  of the gap is split-specific. Any future comparison must reuse the SAME frozen split, seed,
  threshold protocol, and metric definitions.

---

## Final status summary

> Per the Phase 4E protocol: **stop after EXP003 — do NOT start Phase 5 or any other experiment.**

```
ML EXPERIMENTATION: CLOSED

EXP001_CPU_resnet18_128:      COMPLETED — READY FOR HUMAN REVIEW.       Unseen ROC-AUC 0.375 (below chance), PR-AUC 0.5615, FPR 1.0  (safe aug, 128px)
EXP002_GPU_resnet18_224:      COMPLETED — READY FOR HUMAN REVIEW.       Unseen ROC-AUC 0.395 (below chance), PR-AUC 0.5813, FPR 0.82  (safe aug, 224px)
EXP003_CPU_resnet18_224_noaug (no-aug control): COMPLETED — FINALIZED. Unseen ROC-AUC 0.439 (below chance), PR-AUC 0.6042, FPR 0.7533 (no aug, 224px)
(executed with aug_level="none"; historical artifact id EXP003_GPU_resnet18_224_safeaug)

PROCESSOR: ML experimentation is CLOSED (human decision). Retained findings: All three
ResNet-18 configurations FAIL to generalize to the frozen unseen-card evaluation set
(ROC-AUC below chance). Neither resolution (128->224, EXP001->EXP002) nor augmentation
(none vs safe at 224, EXP003 vs EXP002) rescued transfer. Evidence is consistent with a
train/validation -> unseen domain distribution gap (validation-absent document types/devices
dominate unseen false positives) and/or shortcut learning. RECOMMENDATION FOR NEXT PHASE (not
run): do not train more ResNet-18 variants; investigate the domain-shift hypothesis and, per
human decision, either (a) diagnose/align the distribution gap, (b) domain randomization for
unseen capture conditions, or (c) evaluate against the official FantasyID test set to bound the
split-specific gap.
```

---

# Appendix C — Post-training Diagnostic Verification (OBSERVED FACTS vs INTERPRETATION)

This appendix documents the completed EXP003 diagnostic analysis. **No model was retrained, no
threshold changed, no checkpoint modified, no split regenerated.** All analyses below are derived
from the SAVED artifacts of the frozen run (`best_checkpoint.pt`, frozen threshold **0.435**,
deterministic 224x224 preprocessing).

## C.0 Metadata-join (correctness note)
Prediction rows are read from the SAVED `evaluation/<split>/predictions.csv` and joined with the
frozen manifest (`data/manifests/fantasyid_manifest.csv`) **on `sample_id`**. Join completeness
(checked): 378/378 validation, 752/752 unseen, 633/633 seen-secondary — **0 missing metadata**.

Script: `experiments/scripts/verify_exp003_analysis.py`
Outputs: `experiments/results/EXP003_GPU_resnet18_224_safeaug/verification_metrics.json`,
`diagnostics_224.json`, `evaluation/score_distribution_224.png`.

## C.1 Independent metric verification from saved predictions (OBSERVED FACT)
All metrics recomputed **independently** from the saved `probability` column (joined rows) and
compared 1:1 against `evaluate.py`-reported metrics:

| Split | Precision | Recall | F1 | ROC-AUC | PR-AUC | BalAcc | match |
|-------|-----------|--------|----|---------|--------|--------|-------|
| validation | 0.97189 | 0.96032 | 0.96607 | 0.99065 | 0.99529 | 0.95238 | OK (all) |
| unseen_card_test | 0.55070 | 0.61283 | 0.58010 | 0.43864 | 0.60415 | 0.42975 | OK (all) |
| seen_card_secondary_test | 1.0 | 0.23539 | 0.38107 | UNDEFINED | 1.0 (trivial) | 0.11769 | OK (ROC undefined) |

Every reported metric matches the independent recomputation exactly. Seen-card ROC-AUC is
**undefined** (single class); reported and independent values are both NaN — explicitly marked as
OK-undefined, **not** a mismatch.

**Seen-card caution (explicit):** `seen_card_secondary_test` contains **only FORGED samples
(633/633, attack=text)**. PR-AUC 1.0 is trivial, precision 1.0 is vacuous; the only meaningful
figure is **forged recall = 0.2354**.

## C.2 Inference latency (OBSERVED FACT)
- Median per-image forward-pass latency over the unseen split: **45.1 ms/image** (timed
  batch-of-1 forwards, warm model, CPU).
- EXP002 reference: 49.05 ms/image; EXP001 (128): 57.7 ms/image. All CPU measurements with
  run-to-run variance; differences should not be over-read.

## C.3 Validation score distributions P(FORGED) (OBSERVED FACT)
| Group | n | mean | median | min | max | std | %>0.5 |
|-------|---|------|--------|-----|-----|-----|-------|
| Validation BONAFIDE | 126 | 0.0888 | 0.0107 | 0.0000 | 0.8712 | 0.1878 | 5.6% |
| Validation FORGED | 252 | 0.9231 | 0.9969 | 0.1293 | 1.0000 | 0.1720 | 96.0% |

On validation the no-aug model separates cleanly — comparable to (slightly stronger than) EXP002.

## C.4 Unseen-card score distributions P(FORGED) (OBSERVED FACT)
| Group | n | mean | median | min | max | std | %>0.5 | %>=0.435 |
|-------|---|------|--------|-----|-----|-----|-------|---------|
| Unseen BONAFIDE | 300 | 0.6893 | 0.8473 | 0.0097 | 0.9997 | 0.3360 | 75.3% | 75.3% |
| Unseen FORGED | 452 | 0.5735 | 0.7508 | 0.0000 | 0.99998 | 0.4058 | 59.1% | 61.3% |

OBSERVED: unseen BONAFIDE median P(FORGED) 0.8473 vs EXP002 0.9173 (slight shift down); %>0.5
75.3% vs EXP002 74.3% (≈ same). The unseen FORGED distribution is also dragged down (median 0.75).
Unseen overlap is materially unchanged from EXP002.

## C.5 Attack-type breakdown on unseen-card test (OBSERVED FACT, threshold 0.435)
| Attack | n | precision | recall | F1 | FNR | TP/FP/FN/TN |
|--------|---|-----------|--------|----|-----|-------------|
| face | 150 | 1.0 | 0.9533 | 0.9761 | 0.0467 | 143/0/7/0 |
| text | 302 | 1.0 | 0.4437 | 0.6147 | 0.5563 | 134/0/168/0 |
| none (BONAFIDE) | 300 | 0.0 | 0.0 | 0.0 | — | 0/226/0/74 |

OBSERVED: face manipulation detected well (recall 0.95); **text manipulation remains the weak
unseen class (recall 0.44, 168/302 missed)**; all 300 unseen bonafide drive the 226 false
positives. Same structure as EXP001/EXP002.

## C.6 Error analysis by attack / document type / device (OBSERVED FACT)
FP (unseen BONAFIDE → FORGED, n=226), by metadata:
- document_type: **netherland 83, singapore 84, chinese2 59** (the doc types absent from
  validation), others 0 in FP
- device: huawei 80, iphone15 73, scan 73
- attack_type: none 226

FN (unseen FORGED missed, n=175), by metadata:
- attack_type: **text 168**, face 7
- document_type: chinese2 41, indian 26, chinese 25, turkiye 17, netherland 12, ukraine 9,
  french 9, persian 9, arabic 8, russian 7, usa 5, singapore 5, portugal 2
- device: scan 58, huawei 49, iphone15pro 42, iphone15 26

Seen-card secondary FN (484): text 484 (all); document types chinese 66, arabic 62, turkiye 54,
ukraine 47, french 44, portugal 74, russian 40, indian 32, persian 28, usa 59; devices scan ~175,
iphone15pro ~183, huawei ~148.

## C.7 EXP001 vs EXP002 vs EXP003 comparison (OBSERVED FACT)
| Metric | EXP001 (128) | EXP002 (224, safe) | EXP003 (224, none) |
|--------|-------------:|-------------------:|-------------------:|
| Validation PR-AUC | 0.9656 | 0.9904 | 0.9953 |
| Validation ROC-AUC | 0.9367 | 0.9794 | 0.9906 |
| Validation F1 | 0.9035 | 0.9541 | 0.9661 |
| Threshold | 0.28 | 0.25 | 0.435 |
| Unseen PR-AUC | 0.5615 | 0.5813 | 0.6042 |
| Unseen ROC-AUC | 0.3751 | 0.3954 | 0.4386 |
| Unseen F1 | 0.6922 | 0.5842 | 0.5801 |
| Unseen precision | 0.5702 | 0.5393 | 0.5507 |
| Unseen recall | 0.8805 | 0.6372 | 0.6128 |
| Unseen FPR | 1.0 | 0.82 | 0.7533 |
| Unseen FNR | 0.1195 | 0.3628 | 0.3872 |
| Seen-card forged recall | 0.6003 | 0.2006 | 0.2354 |

OBSERVED: across all three, validation fit improves monotonically (PR-AUC 0.9656 → 0.9904 →
0.9953) while unseen-card ROC-AUC stays below chance (0.375 → 0.395 → 0.439). The no-aug control
is marginally better than safe-aug on threshold-independent unseen ranking but neither reaches
adequate generalization.

## C.8 Score-distribution visualization (OBSERVED FACT)
Regenerated from the saved predictions:
`experiments/results/EXP003_GPU_resnet18_224_safeaug/evaluation/score_distribution_224.png`
(BONAFIDE/FORGED histograms for validation and unseen-card, frozen threshold 0.435 marked).
Confirms: clean validation separation; heavy overlap + unseen bonafide high-score tail.

## C.9 Reproducibility (OBSERVED FACT)
- Same frozen `best_checkpoint.pt` + threshold 0.435 + deterministic transform re-ran the unseen
  evaluation into `evaluation/repro_unseen/` → **752/752 identical predictions, 0 mismatches**;
  probabilities identical to 1e-9 across all rows.
- No retraining, no threshold change, no preprocessing change.

## C.10 Summary of findings — OBSERVED FACTS vs INTERPRETATION/HYPOTHESIS

### OBSERVED FACTS
1. All reported validation/unseen/seen metrics reproduce exactly from saved predictions (C.1).
   Seen-card ROC-AUC is undefined (single class); PR-AUC 1.0 is trivial there.
2. Validation separation is strong — the strongest of the three (C.3): bonafide median P(FORGED)
   0.0107 vs forged 0.9969; validation PR-AUC 0.9953.
3. Unseen-card performance is poor: ROC-AUC 0.4386 (below chance), PR-AUC 0.6042, F1 0.5801;
   75.3% of unseen bonafide score ≥ 0.435 (C.4, C.7). Unseen BONAFIDE median P(FORGED) 0.847.
4. Controlled augmentation comparison (EXP003 none vs EXP002 safe, both 224): no-aug is
   marginally better on threshold-independent unseen ranking (+0.023 PR-AUC, +0.043 ROC-AUC,
   still below chance); FPR 0.82 → 0.753; unseen F1/recall slightly lower (threshold-dependent).
5. Face attacks on unseen cards well recalled (0.95); text attacks poorly recalled (0.44) (C.5).
6. FP errors concentrate on document types/devices absent from validation; FN errors concentrate
   on text attacks and certain devices (C.6) — same structure as EXP001/EXP002.
7. Reproducibility: 752/752 identical predictions on re-evaluation of the frozen model (C.9).
8. Metadata join complete: 0 missing across all three splits (C.0).
9. Inference latency 45.1 ms/image on CPU (C.2).

### INTERPRETATION / HYPOTHESIS (not proven causation)
- **Neither resolution (128→224) nor augmentation (none vs safe) rescues unseen-card transfer.**
  All three ResNet-18 configurations score below chance on the frozen unseen-card set. The strong
  validation fit paired with below-chance unseen ranking, unseen bonafide scored like forged, and
  errors concentrated on validation-absent doc types/devices is **consistent with domain shift
  and/or shortcut learning** — i.e., the models may have fitted training/validation-easy cues
  rather than generalizable forensic manipulation evidence. This remains a hypothesis; the data
  do not prove a specific card/device shortcut.
- **The safe augmentation did not materially help (or hurt)** unseen-card generalization; the
  no-aug control was marginally better on AUC but within single-run noise. Augmentation is not
  the lever that fixes the observed transfer failure.
- The seen-card secondary result (very low forged recall 0.235 on text attacks) further supports
  the domain-gap/shortcut hypothesis; it is **not** a normal binary performance claim (single
  class only).
- These findings do **not** authoritatively prove the root cause; explicit cross-split alignment
  analysis (document type / device / attack) or domain-randomization experiments would be needed
  (future work, per human decision, not run now).

---

## Final status

```
EXP003:
FINALIZED

ML EXPERIMENTATION:
CLOSED
```

STOP after the report — no retraining, no tuning, no threshold change, no Phase 5.