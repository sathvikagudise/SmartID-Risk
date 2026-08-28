"""
Phase 4 - experiment runner.

Orchestrates a single experiment end-to-end in a reproducible way:

  1. read config (JSON)
  2. train (Weighted CE, early-stop on validation PR-AUC)
  3. write per-experiment artifacts under experiments/results/<experiment_id>/:
       config.json            (copy of the exact config used)
       README.md              (experiment summary + provenance)
       training_history.csv   (per-epoch validation metrics)
       best_checkpoint.pt     (best validation PR-AUC state)
       final_checkpoint.pt    (last epoch state)
       *.sha256               (checksums of all artifacts)
       metrics_validation.json
       threshold_validation.json
       predictions_validation.csv
       confusion_matrix_validation.png
       classification_report_validation.txt
  4. Never trains on / evaluates-then-feedback-loops on the unseen-card test here.
     Test-split evaluation happens later via evaluate.py with a frozen threshold.

Supports --smoke to run a tiny CPU-only end-to-end check.

Usage:
  python run_experiment.py --config experiments/configs/EXP001_resnet50_baseline.json \
      [--device cpu|cuda] [--limit N] [--smoke]
"""
import argparse
import csv
import hashlib
import json
import os
import sys
import time

import torch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import preprocess as pp
import train as tr
import evaluate as ev


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def write_history(path, history):
    with open(path, "w", newline="") as f:
        keys = list(history[0].keys())
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        for row in history:
            w.writerow(row)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--root", default=None,
                    help="override the 'root' path from the config (e.g. the Colab/Kaggle "
                         "workspace path). Configs are authored with a local Windows path, "
                         "so a GPU runtime MUST pass --root explicitly.")
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--smoke", action="store_true")
    args = ap.parse_args()

    cfg = json.load(open(args.config))
    if args.root:
        cfg = dict(cfg)
        cfg["root"] = args.root
    if args.smoke:
        cfg = dict(cfg)
        cfg["epochs"] = 1
        cfg["batch_size"] = 4
        cfg["image_size"] = 32
        cfg["num_workers"] = 0
        cfg["arch"] = "resnet18"   # tiny, for smoke
        print("[smoke] overriding config: arch=resnet18, epochs=1, bs=4, img=32")

    exp_id = cfg["experiment_id"] if not args.smoke else (cfg["experiment_id"] + "_smoke")
    out_dir = os.path.join(cfg["root"], "experiments", "results", exp_id)
    os.makedirs(out_dir, exist_ok=True)

    device = args.device if torch.cuda.is_available() or args.device == "cpu" else "cpu"

    print(f"[run] experiment_id={exp_id} device={device}")
    if args.smoke:
        limit = 24
    elif args.limit:
        limit = args.limit
    else:
        limit = None

    def log(msg):
        print(msg, flush=True)
        with open(os.path.join(out_dir, "training_log.txt"), "a") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + str(msg) + "\n")

    # ---- train ----
    t0 = time.time()
    result = tr.train(cfg, device=device, limit=limit, log=log)
    result["wall_seconds"] = time.time() - t0

    # persist config + provenance + history
    with open(os.path.join(out_dir, "config.json"), "w") as f:
        json.dump(cfg, f, indent=2)
    with open(os.path.join(out_dir, "provenance.json"), "w") as f:
        json.dump(result["provenance"], f, indent=2)
    write_history(os.path.join(out_dir, "training_history.csv"), result["history"])

    # ---- save checkpoints ----
    best_path = os.path.join(out_dir, "best_checkpoint.pt")
    final_path = os.path.join(out_dir, "final_checkpoint.pt")
    if result["best_state"] is not None:
        torch.save(result["best_state"], best_path)
    torch.save(result["model"].state_dict(), final_path)
    cp_meta = {
        "experiment_id": exp_id,
        "arch": cfg["arch"],
        "best_epoch": result["best_epoch"],
        "best_validation_pr_auc": result["best_pr"],
        "created_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "provenance": result["provenance"],
    }
    with open(os.path.join(out_dir, "checkpoint_metadata.json"), "w") as f:
        json.dump(cp_meta, f, indent=2)

    # ---- validation evaluation + threshold selection ----
    # Use the BEST checkpoint (best validation PR-AUC) so that model selection,
    # threshold selection, and the future held-out evaluation all use the SAME
    # weights. (Consistent: evaluate.py will also be pointed at best_checkpoint.pt
    # when evaluating unseen_card_test / seen_card_secondary_test.)
    ev_out = os.path.join(out_dir, "evaluation", "validation")
    os.makedirs(ev_out, exist_ok=True)
    ev_cfg = dict(cfg)
    ev_cfg["image_size"] = cfg["image_size"]
    ev.main([
        "--checkpoint", best_path,
        "--config", os.path.join(out_dir, "config.json"),
        "--split", "validation",
        "--out", ev_out,
        "--device", device,
    ])

    # ---- README = experiment card + metric-claim policy ----
    readme = f"""# Experiment {exp_id}

Status: {('SMOKE TEST (tiny CPU end-to-end check)' if args.smoke else 'trained')}

## Summary
- arch: {cfg['arch']}
- dataset: FantasyID (CC-BY-4.0), frozen split v1, seed {cfg['seed']}
- task: document forgery classification (0=BONAFIDE, 1=FORGED)
- preprocessing: {pp.PREPROCESSING_VERSION}, image_size {cfg['image_size']}, aug={cfg['aug_level']}
- loss: weighted cross-entropy ({cfg['class_weight_mode']})
- selection metric: {cfg.get('selection_metric','pr_auc')} on VALIDATION

## Provenance
See provenance.json and checkpoint_metadata.json (seeds, env, hyperparams, sha256 below).

## Metric-claim policy
- Only validation metrics are used for model/threshold selection.
- Any real claims on the PRIMARY held-out unseen_card_test require a frozen threshold
  selected from validation, applied via evaluate.py.
- No metrics are fabricated. Unmeasured reporting is marked UNKNOWN.
"""

    # artifact listing + checksums
    lines = [readme]
    lines.append("\n## Artifacts (SHA-256)\n")
    for fn in sorted(os.listdir(out_dir)):
        p = os.path.join(out_dir, fn)
        if os.path.isfile(p):
            lines.append(f"{sha256_file(p)}  {fn}")
    for dp, _, fns in os.walk(os.path.join(out_dir, "evaluation")):
        for fn in sorted(fns):
            p = os.path.join(dp, fn)
            lines.append(f"{sha256_file(p)}  {os.path.relpath(p, out_dir)}")
    with open(os.path.join(out_dir, "README.md"), "w") as f:
        f.write("\n".join(lines))

    # standalone checksum file
    with open(os.path.join(out_dir, "artifacts.sha256"), "w") as f:
        for dp, _, fns in os.walk(out_dir):
            for fn in sorted(fns):
                p = os.path.join(dp, fn)
                if os.path.basename(p) == "artifacts.sha256":
                    continue
                rel = os.path.relpath(p, out_dir)
                f.write(f"{sha256_file(p)}  {rel}\n")

    log(f"[run] done. results in {out_dir}")
    print(f"[run] best validation PR-AUC = {result['best_pr']:.4f} (epoch {result['best_epoch']})")
    print(f"[run] output: {out_dir}")


if __name__ == "__main__":
    main()
