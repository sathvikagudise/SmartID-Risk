# GPU Run Instructions (Deferred - Colab / Kaggle)

Phase 4 training on the full ResNet-50 baseline is **deferred to a GPU runtime** because the
local machine is CPU-only (6 threads, no CUDA). The local CPU smoke test proves the pipeline
works; the numbers below reproduce the exact same code on a GPU with full-size training.

> Read the audit first: `evaluation/reports/phase4_code_audit.md`.
> Do NOT regenerate the split. The frozen manifest + split are READ-only.

## Environment (install explicitly — do not assume Colab/Kaggle defaults)

```bash
python -m pip install --upgrade "torch>=2.1" "torchvision>=0.16" numpy Pillow scikit-learn matplotlib
python -c "import torch, torchvision; print(torch.__version__, torchvision.__version__, torch.cuda.is_available())"
```
- Confirm `torch.cuda.is_available()` is True before training.
- `requirements.txt` / `environment.yml` in this dir are the source of truth.

## Data & scripts to upload to the runtime

Everything below is relative to `ROOT`, the runtime workspace directory. `ROOT` is NOT the
Windows path in the configs — pass it explicitly with `--root` (see below).

- `data/splits/fantasyid_split_v1.csv`  (FROZEN split — uploaded, never regenerated)
- `data/manifests/fantasyid_manifest.csv` (provenance manifest)
- `data/raw/FantasyID/train|test/...`   (the extracted images; CC-BY-4.0, Zenodo 17063366)
- `experiments/scripts/`, `experiments/configs/`

> `data/` and `experiments/results/` are gitignored — they must be uploaded/downloaded
> out-of-band, which is intentional (large binaries / data are not committed).

## 1. Train the baseline (ResNet-50, Weighted CE, early-stop on validation PR-AUC)

```bash
cd experiments/scripts
python run_experiment.py \
    --config ../configs/EXP001_resnet50_baseline.json \
    --root "$PWD/../.." \        # absolute ROOT on the runtime (e.g. /content/smartidverification)
    --device cuda
```
If `--root` is omitted the script uses the config's `root`, which is the local Windows path
and WILL NOT exist on Colab/Kaggle -> always pass `--root`.
Expected runtime on one T4/A100: roughly 15-45 min for 30 epochs at 224px (~1.5k train images).
Watch `experiments/results/EXP001_resnet50_baseline/training_log.txt` for early stopping.

## 2. Select metric + threshold (already done by the runner)

The runner writes validation metrics, threshold, and per-epoch history to
`experiments/results/EXP001_resnet50_baseline/`.
- Threshold is selected on VALIDATION only:
  `.../evaluation/validation/threshold_validation.json` -> field `threshold`.
- Record this value as `T`. Use the **best** checkpoint (`best_checkpoint.pt`):
  the model, threshold, and held-out evaluation all use the same weights.

## 3. Evaluate the PRIMARY unseen-card held-out test (frozen threshold)

```bash
CI=$PWD/../results/EXP001_resnet50_baseline
python evaluate.py \
    --checkpoint "$CI/best_checkpoint.pt" \
    --config "$CI/config.json" \
    --split unseen_card_test \
    --out "$CI/evaluation/unseen_card_test" \
    --device cuda \
    --threshold <T>
```
- `--threshold` is REQUIRED for any test split; evaluate.py refuses to run a test split
  without it. This enforces the no-test-feedback rule.

## 4. Evaluate the SECONDARY seen-card test (clearly labeled; shares identity)

```bash
python evaluate.py \
    --checkpoint "$CI/best_checkpoint.pt" \
    --config "$CI/config.json" \
    --split seen_card_secondary_test \
    --out "$CI/evaluation/seen_card_secondary_test" \
    --device cuda \
    --threshold <T>
```

## 5. Record reproducibility environment (recorded automatically)

`provenance.json` + `checkpoint_metadata.json` record torch/Python versions, device, GPU name,
CUDA version, seed, dataset/split/preprocessing versions, and a `artifacts.sha256` checksum of
every artifact. Confirm the hardware line before reporting numbers.

## Candidate / ablation runs (optional, same protocol)

- `EXP003_efficientnet_b0.json`, `EXP004_efficientnet_b2.json` — architecture comparison.
- `EXP005_resnet50_noaug.json` vs `EXP006_resnet50_safeaug.json` — augmentation ablation.
- Add `--root "$PWD/../.." --device cuda` to each.

## Metric-claim policy

- Real numbers come ONLY from the GPU run. Report UNKNOWN until then.
- Freeze the threshold from validation ONCE; evaluate tests ONCE. No retuning on held-out data.

## Verify before GPU

- `python run_smoke_test.py` -> all checks PASS (including the test-split guard).
