# EXP001 — GPU Execution Handoff Kit

This kit is for running EXP001 (ResNet-50 forgery baseline) on the **approved GPU runtime**
(Google Colab or Kaggle). It cannot be executed from the local CLI session (CPU-only; audited
protocol forbids local CPU training). Run the commands below on your Colab/Kaggle notebook.

---

## 0. Environment recording — record THESE before training (done inside run)

The pipeline auto-writes to `experiments/results/EXP001_resnet50_baseline/provenance.json`:
platform, GPU model, VRAM, CUDA version, Python, PyTorch, torchvision, num_threads, seed,
dataset/split/preprocessing versions, timestamps. Also capture `!nvidia-smi` for VRAM evidence.

## 1. Install dependencies (explicit — do not assume Colab/Kaggle defaults)

```bash
python -m pip install --upgrade "torch>=2.1" "torchvision>=0.16" numpy Pillow scikit-learn matplotlib
python -c "import torch, torchvision; print(torch.__version__, torchvision.__version__, torch.cuda.is_available())"
# MUST print True for torch.cuda.is_available(), else STOP.
```

## 2. Upload data + scripts to the runtime (ROOT)

Set `ROOT` to the runtime workspace containing (these are gitignored locally, so transfer them):

- `data/splits/fantasyid_split_v1.csv`       (FROZEN split — read-only, never regenerated)
- `data/manifests/fantasyid_manifest.csv`
- `data/raw/FantasyID/`                      (extracted images, CC-BY-4.0)
- `experiments/scripts/`  and  `experiments/configs/`

## 3. Train EXP001

```bash
cd experiments/scripts
python run_experiment.py \
    --config ../configs/EXP001_resnet50_baseline.json \
    --root "$ROOT" \
    --device cuda
```

Output: `experiments/results/EXP001_resnet50_baseline/` (config.json, provenance.json,
best_checkpoint.pt, final_checkpoint.pt, training_history.csv, training_log.txt,
README.md, artifacts.sha256, and evaluation/validation/*).

## 4. Freeze threshold from VALIDATION

Read `.../evaluation/validation/threshold_validation.json` → `threshold` = T. This T is frozen;
it is selected on VALIDATION only. Note the validation metrics.json (PR-AUC etc.) — this is the
"VALIDATION RESULT" evidence for human review BEFORE any held-out test.

## 5. Evaluate PRIMARY unseen-card held-out (only after freeze/review)

```bash
CI=$ROOT/experiments/results/EXP001_resnet50_baseline
python evaluate.py \
    --checkpoint "$CI/best_checkpoint.pt" \
    --config "$CI/config.json" \
    --split unseen_card_test \
    --out "$CI/evaluation/unseen_card_test" \
    --device cuda \
    --threshold T
```
Label in any reporting: **"FantasyID unseen-card held-out evaluation subset"** (NOT the official
test set).

## 6. Evaluate SECONDARY seen-card test (after primary)

```bash
python evaluate.py \
    --checkpoint "$CI/best_checkpoint.pt" \
    --config "$CI/config.json" \
    --split seen_card_secondary_test \
    --out "$CI/evaluation/seen_card_secondary_test" \
    --device cuda \
    --threshold T
```
Label in any reporting: **"Seen-card secondary evaluation"** — do not combine with unseen-card.

## 7. Reproducibility (no retrain)

Re-run step 5/6 predictions with the same checkpoint+preprocessing+threshold+config and confirm
metrics.json/predictions.csv match. Record hardware in provenance.json.

## 8. Post-run reporting

Fill `evaluation/reports/EXP001_resnet50_baseline_report.md` (template in project) with the
actual numbers. End with **EXP001 STATUS: COMPLETED — READY FOR REVIEW** (or BLOCKED + error).
No fabricated values.

---

EXP001 EXECUTION:
BLOCKED on this machine (no GPU) — run the above on Colab/Kaggle
