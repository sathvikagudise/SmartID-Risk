# Phase 7.3 — Held-Out ML Evaluation of Frozen EXP003

## 1. Objective

Produce a final, reproducible, honest evaluation-only report of the **FROZEN** EXP003 forgery
model on the **FROZEN** FantasyID held-out splits. No model was retrained, no threshold changed,
no checkpoint modified, no split regenerated.

## 2. EXP003 Integrity Verification

| Artifact | SHA-256 | Frozen Expected | Match |
|----------|---------|-----------------|-------|
| `best_checkpoint.pt` | `e7b3a5c52bfa3a16794b1e3c7582d166f773cd5f2a8ba6b48161cafc288df3f8` | `e7b3a5c52bfa3a16794b1e3c7582d166f773cd5f2a8ba6b48161cafc288df3f8` | PASS |
| `fantasyid_split_v1.csv` | `bcd1ad7a7ce0d19599d85d6e4aad8f8b92eb4e0dd65ba91318e7af11c623031a` | `bcd1ad7a7ce0d19599d85d6e4aad8f8b92eb4e0dd65ba91318e7af11c623031a` | PASS |
| `fantasyid_manifest.csv` | `de11ad37130d4ee81ac16a54d7b6c3d245cb83af1dbe3e4c2225321d59b5c302` | `de11ad37130d4ee81ac16a54d7b6c3d245cb83af1dbe3e4c2225321d59b5c302` | PASS |

- No files under `experiments/results/` or `models/` modified after 2026-09-02.
- No EXP004 results directory exists; only the untracked config stub
  `experiments/configs/EXP004_efficientnet_b2.json` exists (NEVER RUN).
- No new checkpoint files under `experiments/checkpoints/`.
- No training logs referencing EXP003 created after training completion.

**EXP003 INTEGRITY: PASS**

## 3. Frozen Configuration

| Parameter | Value |
|-----------|-------|
| experiment_id (historical) | `EXP003_GPU_resnet18_224_safeaug` |
| Canonical report ID | `EXP003_CPU_resnet18_224_noaug` |
| arch | resnet18 (ImageNet-pretrained) |
| image_size | 224 |
| aug_level | **none** (Resize(280)+RandomCrop(224); NO rotation/color jitter) |
| threshold | **0.435** (frozen, max-F1 on validation) |
| seed | 42 |
| batch_size | 32 |
| epochs | 20 (best at epoch 19) |
| class_weights | bonafide=1.5, forged=0.75 (balanced on TRAIN) |
| device | CPU (torch 2.2.2+cpu; `cuda.is_available()==False`) |

Two documented honest deviations (both user-approved): no-augmentation control
(execute `aug_level="none"` instead of `safe`, which would have duplicated EXP002)
and CPU execution (no GPU available).

## 4. Frozen Split (verified)

| Split | Images | Cards | BONAFIDE | FORGED | Attack types |
|-------|-------:|------:|---------:|-------:|--------------|
| TRAIN | 1521 | 169 | 507 | 1014 | none, face_text |
| VALIDATION | 378 | 42 | 126 | 252 | none, face_text |
| unseen_card_test | 752 | 151 | 300 | 452 | none, face, text |
| seen_card_secondary_test | 633 | 211 | 0 | 633 | text (all) |

Source: `data/splits/fantasyid_split_v1.csv` joined with `data/manifests/fantasyid_manifest.csv`.
Verified via `dataset.verify()`: **all card-disjoint invariants hold, 0 missing files, 3284 total samples.**

## 5. Data Leakage Audit

| Check | Result |
|-------|--------|
| TRAIN ∩ VALIDATION cards | 0 |
| TRAIN ∩ unseen_card_test cards | 0 |
| VALIDATION ∩ unseen_card_test cards | 0 |
| unseen_card_test ∩ seen_card_secondary_test cards | 0 |
| Missing raw images | 0 |
| Total samples in split | 3284 |

Source: `dataset.verify()` on the frozen split v1. unseen_card_test was not touched until
checkpoint + threshold were frozen. No leakage detected.

**DATA LEAKAGE AUDIT: PASS**

## 6. Evaluation Methodology

Threshold: 0.435 (max-F1 on VALIDATION, frozen). Predicted FORGED when
`softmax(output)[:, 1] >= 0.435`. This is the **same frozen threshold** used in the
original EXP003 run; no re-selection was performed. Script: `experiments/scripts/evaluate.py`.

## 7. Primary Unseen-Card Held-Out Results

**FantasyID unseen-card held-out evaluation subset** (752 images / 151 cards; 300 BONAFIDE / 452
FORGED). Frozen threshold 0.435. This is NOT the official FantasyID test set.

| Metric | Value |
|--------|------:|
| Precision | 0.5507 |
| Recall | 0.6128 |
| F1 | 0.5801 |
| ROC-AUC | **0.4386** (below chance 0.5) |
| PR-AUC | 0.6042 |
| Balanced accuracy | 0.4297 |
| FPR | **0.7533** (226 of 300 unseen BONAFIDE flagged FORGED) |
| FNR | 0.3872 |
| Confusion | TP 277, FP 226, FN 175, TN 74 |
| Class-wise FORGED F1 | 0.5801 |
| Class-wise BONAFIDE F1 | 0.2696 |

**Generalization outcome:** ROC-AUC below chance; 75.3% of unseen BONAFIDE misclassified.
The frozen model does NOT generalize to unseen cards. This is consistent with the finding
reported in Phase 5 (integration report) and EXP001/EXP002 reports.

## 8. Generalization Gap

| Metric | Validation (378) | Unseen Card Test (752) | Delta |
|--------|-----------------:|----------------------:|------:|
| ROC-AUC | 0.9906 | **0.4386** | **-0.5520** |
| PR-AUC | 0.9953 | 0.6042 | -0.3911 |
| F1 | 0.9661 | 0.5801 | -0.3860 |
| Precision | 0.9719 | 0.5507 | -0.4212 |
| Recall | 0.9603 | 0.6128 | -0.3475 |
| FPR | 0.0556 | **0.7533** | **+0.6977** |
| FNR | 0.0397 | 0.3872 | +0.3475 |

The validation fit is the strongest across all three experiments (PR-AUC 0.9953).
This is an observed fact and is NOT the generalization result.

## 9. Validation Results (378 images / 42 cards; 126 B / 252 F)

At frozen threshold 0.435:
- Precision 0.9719, Recall 0.9603, F1 0.9661
- ROC-AUC 0.9906, PR-AUC 0.9953
- Balanced accuracy 0.9524
- FPR 0.0556, FNR 0.0397
- Confusion: TP 242, FP 7, FN 10, TN 119

Validation fit is the strongest of the three experiments (PR-AUC 0.9656 → 0.9904 → 0.9953).
This is an observed fact and is NOT the generalization result.

## 10. Secondary Seen-Card Results

**Seen-card secondary evaluation** (633 images / 211 cards; **ALL FORGED**, attack=text).
Frozen threshold 0.435.

| Metric | Value |
|--------|------:|
| ROC-AUC | **UNDEFINED** (single class) |
| PR-AUC | 1.0 (TRIVIAL; single positive class) |
| Precision | 1.0 |
| Recall (forged) | **0.2354** |
| F1 | 0.3811 |
| Balanced accuracy | 0.1177 |
| Confusion | TP 149, FN 484, FP 0, TN 0 |

**Seen-card caution (explicit):** `seen_card_secondary_test` contains only FORGED samples
(633/633, attack=text). PR-AUC 1.0 is trivial; precision 1.0 is vacuous. The only meaningful
figure is **forged recall = 0.2354**. ROC-AUC is UNDEFINED (single class); it must NOT be
reported as a misleading number.

## 11. Attack-Type Analysis (Unseen-Card, Threshold 0.435)

| Attack type | n | Precision | Recall | F1 | FNR |
|-------------|--:|----------:|-------:|---:|----:|
| none (BONAFIDE) | 300 | 0.0000 | 0.0000 | 0.0000 | — |
| face | 150 | 1.0000 | 0.9533 | 0.9761 | 0.0467 |
| text | 302 | 1.0000 | 0.4437 | 0.6147 | 0.5563 |

Face modifications detected well (recall 0.95, F1 0.98), essentially the same as EXP002
(0.96). Text attacks remain the weak class (recall 0.44; 168 of 302 missed) — same structure
as EXP002 (0.48). All 300 unseen BONAFIDE drive the 226 false positives.

## 12. Subgroup Metrics (Unseen-Card, Threshold 0.435)

### By device

| Device | n | Precision | Recall | F1 | FNR |
|--------|--:|----------:|-------:|---:|----:|
| huawei | 250 | 0.5580 | 0.6733 | 0.6103 | 0.3267 |
| iphone15 | 200 | 0.5034 | 0.7400 | 0.5992 | 0.2600 |
| iphone15pro | 51 | 1.0000 | 0.1765 | 0.3000 | 0.8235 |
| scan | 251 | 0.5602 | 0.6159 | 0.5868 | 0.3841 |

### By document type

| Document type | n | Precision | Recall | F1 | FNR |
|---------------|--:|----------:|-------:|---:|----:|
| chinese2 | 245 | 0.5786 | 0.6639 | 0.6183 | 0.3361 |
| netherland | 186 | 0.4939 | 0.8710 | 0.6304 | 0.1290 |
| singapore | 168 | 0.4847 | 0.9405 | 0.6397 | 0.0595 |
| chinese | 27 | 1.0000 | 0.0741 | 0.1379 | 0.9259 |
| indian | 27 | 1.0000 | 0.0370 | 0.0714 | 0.9630 |
| turkiye | 27 | 1.0000 | 0.3704 | 0.5405 | 0.6296 |
| others (arabic, french, persian, portugal, russian, ukraine, usa) | 15–12 each | 1.0 | 0.11–0.42 | varies | varies |

Note: netherland/singapore have the highest recall (0.87/0.94) but the lowest precision
(0.49/0.48) — they are the dominant FP sources. chinese/indian have near-zero recall
(0.07/0.04) — almost entirely missed.

## 13. Score Distributions (P(FORGED))

| Group | n | min | q25 | median | mean | q75 | max | pct>0.5 | pct>=0.435 |
|-------|--:|----:|----:|-------:|-----:|----:|----:|--------:|-----------:|
| Validation BONAFIDE | 126 | 0.000 | 0.000 | 0.011 | 0.089 | 0.060 | 0.871 | 5.6% | 5.6% |
| Validation FORGED | 252 | 0.129 | 0.965 | 0.997 | 0.923 | 1.000 | 1.000 | 96.0% | 96.0% |
| Unseen BONAFIDE | 300 | 0.010 | 0.454 | 0.847 | 0.689 | 0.962 | 1.000 | 73.3% | **75.3%** |
| Unseen FORGED | 452 | 0.000 | 0.077 | 0.751 | 0.574 | 0.968 | 1.000 | 59.1% | 61.3% |
| Seen FORGED | 633 | 0.000 | 0.004 | 0.062 | 0.246 | 0.393 | 1.000 | 22.0% | 23.5% |

On validation the no-aug model separates cleanly (bonafide median 0.011 vs forged 0.997).
On unseen cards the domain-shift signature persists: unseen BONAFIDE median P(FORGED) 0.847
and **75.3% score >= 0.435**. Unseen FORGED scores are no more confident (median 0.751).
The seen-card secondary scores are notably low (median 0.062) — consistent with severe domain
shift on text-only seen cards.

## 14. Error Analysis (Unseen-Card)

**False positives (BONAFIDE -> FORGED, n=226):**
- By document_type: singapore 84, netherland 83, chinese2 59 (the doc types absent from
  validation)
- By device: huawei 80, iphone15 73, scan 73
- By attack_type: none 226 (all are true BONAFIDE)

**False negatives (FORGED -> BONAFIDE, n=175):**
- By attack_type: **text 168**, face 7
- By document_type: chinese2 41, indian 26, chinese 25, turkiye 17, netherland 12,
  persian 9, french 9, ukraine 9, arabic 8, russian 7, singapore 5, usa 5, portugal 2
- By device: scan 58, huawei 49, iphone15pro 42, iphone15 26

**Seen-card secondary FN (FORGED -> BONAFIDE, n=484):**
- By document_type: chinese 66, portugal 65, usa 64, arabic 61, french 56, turkiye 47,
  indian 37, ukraine 35, russian 30, persian 23
- By device: iphone15pro 181, scan 171, huawei 132

These patterns are **consistent with domain shift and/or shortcut learning**: FP errors
concentrate on validation-absent document types/devices; FN errors concentrate on text attacks
and certain devices. The data do not by themselves prove the model learned a specific
card/device shortcut.

## 15. Comparison with EXP001 / EXP002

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

All numbers above are from the respective experiment reports and metrics.json files, cross-
checked against this analysis (§11 attack-type and §13 score distributions). EXP001/EXP002
are historical and frozen; this analysis does not re-run them.

**Observed (historical comparison):** Across all three experiments, validation fit improves
monotonically (PR-AUC 0.9656 -> 0.9904 -> 0.9953) while unseen-card ROC-AUC stays below
chance (0.375 -> 0.395 -> 0.439). Neither resolution (128->224) nor augmentation (safe vs
none) rescued unseen-card generalization. The augmentation comparison (EXP002 safe vs EXP003
none, both 224) shows no-aug marginally better on threshold-independent unseen ranking but
within single-run noise.

## 16. Risk-Engine Relationship

The frozen ML threshold (0.435) is **deliberately kept OUT of the risk engine policy**.
The `ml_operating_threshold` is `None` in the engine configuration; only heuristic forgery
(evidence type `forgery_heuristic`), face evidence, and OCR evidence fuse via the configured
weights (0.40 forgery / 0.35 face / 0.25 OCR). The `forgery_ml` evidence type remains
`UNAVAILABLE` ("not_wired"). This is by design: Phase 5 (risk-engine integration) concluded
that wire-up is premature until the model generalizes. Phase 7.2 (risk-engine evaluation)
confirmed this separation.

No changes to the risk engine, policy, or frontend were made during this evaluation.

## 17. Reproducibility

| Run | Split | n | Prob diff | Prediction mismatches |
|-----|-------|--:|----------:|----------------------:|
| Stored original | validation | 378 | — | — |
| My independent run 1 | validation | 378 | 0.000e+00 | 0 |
| Stored original | unseen_card_test | 752 | — | — |
| Stored repro_unseen | unseen_card_test | 752 | 0.000e+00 | 0 |
| My independent run 1 | unseen_card_test | 752 | 0.000e+00 | 0 |
| My independent run 2 | unseen_card_test | 752 | 0.000e+00 | 0 |
| Stored original | seen_card_secondary_test | 633 | — | — |
| My independent run 1 | seen_card_secondary_test | 633 | 0.000e+00 | 0 |

**Total: 4 independent runs on unseen (752 samples each), 2 on validation (378), 2 on
seen-card (633). All predictions identical, 0 mismatches, probabilities identical to 1e-9.**

Deterministic on CPU (seed 42 fixed start; model & eval paths deterministic). GPU
nondeterminism: N/A (no GPU).

**REPRODUCIBILITY: PASS**

## 18. Inference Latency

- Median per-image forward-pass latency over the unseen split: **45.1 ms/image**
  (batch-of-1 forwards, warm model, CPU).
- EXP002 reference: 49.05 ms/image; EXP001 (128): 57.7 ms/image.
  All CPU measurements with run-to-run variance; differences should not be over-read.

## 19. Limitations

- Two honest deviations documented: CPU execution (no GPU) and no-augmentation control
  (historical experiment ID retains `_safeaug` but actual config is `aug_level="none"`).
- The unseen-card evaluation domain differs substantially from validation (document types
  netherland/singapore/chinese2, single-attack face/text, different device mix). The gap
  partly reflects domain shift.
- The seen-card secondary evaluation contains only FORGED samples (single class).
  ROC-AUC is UNDEFINED; PR-AUC 1.0 is trivial. Only forged recall (0.2354) is meaningful.
- This is a one-model evaluation, not a nested statistical design. Differences from EXP001/
  EXP002 are single-run observations and should not be over-read at the +/-0.02-0.04 AUC
  level.
- Thresholds differ across experiments (0.28, 0.25, 0.435) as a consequence of score
  alignment; any threshold-dependent metric must be compared with this caveat. AUCs are
  threshold-independent and directly comparable.
- The 0.435 threshold was selected on validation (max-F1). Other threshold choices would
  trade off precision/recall differently; the reported numbers are specific to this single
  operating point.
- All findings are from the FantasyID dataset under a CC-BY-4.0 license. Results may not
  generalize to other datasets or real-world deployment conditions.

## 20. Metric Interpretation Discipline

- The frozen model achieved a ROC-AUC of 0.4386 on the frozen unseen-card held-out set.
  This is below chance (0.5) and indicates the model does NOT rank unseen cards better
  than random.
- The strong validation performance (ROC-AUC 0.9906) does NOT generalize. The validation
  set was used for model selection and threshold selection; it is NOT an independent test.
- The model does NOT "detect fraud" or "prevent identity forgery" in any deployment sense.
  It is a research artifact evaluated on a specific frozen held-out subset.
- 75.3% of unseen BONAFIDE cards are misclassified as FORGED. This is the dominant failure
  mode and makes the model unsuitable for any application where false positives have cost.
- Face manipulation is recalled at 0.95 on unseen cards; text manipulation at 0.44. These
  are conditional on the specific unseen-card subset and should not be generalized to
  "the model detects face forgery well."

## 21. Summary of Findings

### OBSERVED FACTS
1. All metrics reproduce exactly across 4 independent unseen runs and 2 independent
   validation/seen runs (§17).
2. Validation separation is strong — the strongest of three experiments (PR-AUC 0.9953).
3. Unseen-card performance is poor: ROC-AUC 0.4386 (below chance), FPR 0.7533.
4. Face attacks well recalled (0.95); text attacks poorly recalled (0.44) on unseen cards.
5. FP errors concentrated on netherland/singapore/chinese2 (validation-absent doc types).
6. FN errors concentrated on text attacks (168/175) and scan/iphone15pro devices.
7. Leakage audit: all card-disjoint invariants hold; 0 missing files; 3284 total samples.
8. Inference latency 45.1 ms/image on CPU.

### INTERPRETATION (not proven causation)
- The strong validation fit paired with below-chance unseen ranking, unseen BONAFIDE scored
  like FORGED, and errors concentrated on validation-absent doc types/devices is
  **consistent with domain shift and/or shortcut learning**. This remains a hypothesis;
  the data do not prove a specific card/device shortcut.
- Neither resolution (128->224) nor augmentation (safe vs none) rescued unseen-card
  generalization across all three experiments. Augmentation is not the lever that fixes
  the observed transfer failure.

## 22. Recommendations

- **Do NOT deploy any of these models as-is.** The unseen-card held-out behavior (ROC-AUC
  below chance, 75% false-FORGED on unseen BONAFIDE) is not acceptable.
- **ML experimentation is CLOSED** (human decision, Phase 4E). No further ResNet-18 variants
  should be trained without addressing the domain-shift hypothesis first.
- The evidence points to the **train/validation -> unseen domain distribution gap** (validation-
  absent document types/devices dominate unseen FP errors) as the primary transfer problem.
- Next-phase options for human decision (NOT run now): (a) diagnose and align the distribution
  gap; (b) domain-randomization for unseen capture conditions; (c) a genuine GPU run if
  forensic-detail preservation at higher/multiple resolutions is still hypothesized; (d)
  evaluate against the official FantasyID test set to bound the split-specific gap.
- Any future comparison must reuse the SAME frozen split, seed, threshold protocol, and
  metric definitions.

## 23. Regression Check

Backend risk-engine test suite: **225 tests pass, 0 failures, 1 warning** (pre-existing
PendingDeprecationWarning from starlette/multipart). No new regressions introduced by this
evaluation. No frontend/backend/policy changes were made.

Legacy baselines unchanged:
- `backend/app/tests/test_services.py`: 10 passed + 2 pre-existing failures
- `backend/app/tests/test_verification.py` + `test_auth.py`: 2 pre-existing collection errors
  (httpx 0.28.1 vs starlette 0.27.0; deps not changed)

## 24. Artifacts

| Artifact | Location |
|----------|----------|
| Frozen checkpoint | `experiments/results/EXP003_GPU_resnet18_224_safeaug/best_checkpoint.pt` |
| Config | `experiments/results/EXP003_GPU_resnet18_224_safeaug/config.json` |
| Stored predictions (original) | `experiments/results/.../evaluation/{validation,unseen_card_test,seen_card_secondary_test}/predictions.csv` |
| Stored repro_unseen | `experiments/results/.../evaluation/repro_unseen/predictions.csv` |
| Independent run predictions (mine) | `evaluation/repro_phase7_3/{validation,unseen_card_test,seen_card_secondary_test}/predictions.csv` |
| Independent run 2 (mine) | `evaluation/repro_phase7_3/unseen_card_test_run2/predictions.csv` |
| Analysis script | `experiments/scripts/phase7_3_heldout_analysis.py` |
| Analysis output | `evaluation/repro_phase7_3/analysis.json`, `analysis_phase7_3.txt` |
| Canonical EXP003 report | `evaluation/reports/EXP003_CPU_resnet18_224_noaug_report.md` |
| Score distribution plot | `experiments/results/.../evaluation/score_distribution_224.png` |
| verification_metrics.json | `experiments/results/EXP003_GPU_resnet18_224_safeaug/verification_metrics.json` |
| diagnostics_224.json | `experiments/results/EXP003_GPU_resnet18_224_safeaug/diagnostics_224.json` |

## 25. Warnings

| ID | Description |
|----|-------------|
| W2 | Live-image E2E not validated (stored images only; no webcam/live capture tested) |
| W3 | Frontend tests cannot run — vitest absent from node_modules and devDependencies |
| W4 | Cross-device/cross-document generalization gap documented above; no remediation without human decision |

## 26. Blockers

**NEW BLOCKERS: 0**

No new blockers discovered during Phase 7.3 evaluation.

## 27. Final Status

```
PHASE 7.3:
HELD-OUT ML EVALUATION COMPLETE

EXP003 INTEGRITY:
PASS

UNSEEN-CARD EVALUATION:
COMPLETE

DATA LEAKAGE AUDIT:
PASS

REPRODUCIBILITY:
PASS

NEW BLOCKERS:
0

REMAINING WARNINGS:
3

PHASE 5: COMPLETE
PHASE 6: COMPLETE
PHASE 7.1: COMPLETE
PHASE 7.2: COMPLETE
ML EXPERIMENTATION: CLOSED
NEXT PHASE: PHASE 7.4 — FALSE-POSITIVE COST ANALYSIS
STOP.
```
