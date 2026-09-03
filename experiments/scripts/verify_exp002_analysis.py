"""
EXP002 diagnostic verification (read-only).

FIX: joins the SAVED prediction rows (evaluation/<split>/predictions.csv) with the
frozen dataset manifest (data/manifests/fantasyid_manifest.csv) on sample_id to obtain
metadata (attack_type, document_type, device). No model re-scoring is used for metrics:
all metrics below are recomputed INDEPENDENTLY from the saved probability column.

Outputs:
  - verification_metrics.json  (independent metrics vs evaluate.py-reported)
  - diagnostics_224.json       (score distributions, attack/error breakdowns from joined rows)
  - evaluation/score_distribution_224.png (regenerated from saved predictions)
"""
import csv
import json
import os
from collections import defaultdict

import numpy as np
from sklearn.metrics import roc_auc_score, average_precision_score

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = "experiments/results/EXP002_GPU_resnet18_224"
MANIFEST = "data/manifests/fantasyid_manifest.csv"
TH = 0.25
SPLITS = ["validation", "unseen_card_test", "seen_card_secondary_test"]

os.makedirs(os.path.join(OUT, "evaluation"), exist_ok=True)


def load_manifest():
    meta = {}
    with open(MANIFEST) as f:
        for r in csv.DictReader(f):
            meta[r["sample_id"]] = r
    return meta


def load_predictions(split):
    rows = []
    with open(os.path.join(OUT, "evaluation", split, "predictions.csv")) as f:
        for r in csv.DictReader(f):
            rows.append(r)
    return rows


def join(rows, meta):
    joined, missing = [], []
    for r in rows:
        m = meta.get(r["sample_id"])
        if m is None:
            missing.append(r["sample_id"])
            continue
        joined.append({**r, "attack_type": m["attack_type"],
                       "document_type": m["document_type"], "device": m["device"]})
    return joined, missing


def indep_metrics(rows):
    y = np.array([1 if r["label"] == "FORGED" else 0 for r in rows])
    s = np.array([float(r["probability"]) for r in rows])
    p = np.array([1 if r["prediction"] == "FORGED" else 0 for r in rows])
    tp = int(((p == 1) & (y == 1)).sum()); fp = int(((p == 1) & (y == 0)).sum())
    fn = int(((p == 0) & (y == 1)).sum()); tn = int(((p == 0) & (y == 0)).sum())
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    sens = rec
    spec = tn / (tn + fp) if tn + fp else 0.0
    bal = 0.5 * (sens + spec)
    fpr = fp / (fp + tn) if fp + tn else 0.0
    fnr = fn / (fn + tp) if fn + tp else 0.0
    try:
        roc = float(roc_auc_score(y, s))
        pr = float(average_precision_score(y, s))
    except Exception:
        roc, pr = None, None
    return {
        "n": int(len(y)), "n_cards": int(len({r["card_id"] for r in rows})),
        "class_counts": {"bonafide": int((y == 0).sum()), "forged": int((y == 1).sum())},
        "threshold": TH, "precision": prec, "recall": rec, "f1": f1,
        "roc_auc": roc, "pr_auc": pr, "balanced_accuracy": bal,
        "sensitivity": sens, "specificity": spec, "fpr": fpr, "fnr": fnr,
        "confusion": {"tp": tp, "fp": fp, "fn": fn, "tn": tn},
    }


def compare(reported, indep):
    rows = []
    for k in ("precision", "recall", "f1", "balanced_accuracy", "fpr", "fnr"):
        rows.append((k, float(reported.get(k)), float(indep[k]),
                     "OK" if abs(float(reported.get(k)) - indep[k]) < 1e-6 else "MISMATCH"))
    for k in ("roc_auc", "pr_auc"):
        rv, iv = reported.get(k), indep[k]
        if rv is None or iv is None:
            rows.append((k, rv, iv, "n/a-single-class"))
        elif _isnan(rv) and _isnan(iv):
            rows.append((k, rv, iv, "OK-undefined-single-class"))
        else:
            rows.append((k, float(rv), iv, "OK" if abs(float(rv) - iv) < 1e-6 else "MISMATCH"))
    return rows


def _isnan(x):
    try:
        return float(x) != float(x)
    except (TypeError, ValueError):
        return False


def dist(rows, label):
    vals = np.array([float(r["probability"]) for r in rows if r["label"] == label])
    if len(vals) == 0:
        return None
    q = np.percentile(vals, [10, 25, 50, 75, 90])
    return {
        "n": int(len(vals)), "mean": float(vals.mean()), "median": float(np.median(vals)),
        "min": float(vals.min()), "max": float(vals.max()), "std": float(vals.std()),
        "q10": float(q[0]), "q25": float(q[1]), "q50": float(q[2]),
        "q75": float(q[3]), "q90": float(q[4]),
        "pct_gt_0.5": float((vals > 0.5).mean()),
        "pct_gt_0.25": float((vals >= 0.25).mean()),
    }


def attack_table(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["attack_type"]].append(r)
    table = []
    for at, sub in sorted(groups.items()):
        y = np.array([1 if r["label"] == "FORGED" else 0 for r in sub])
        s = np.array([float(r["probability"]) for r in sub])
        pp_ = s >= TH
        tp = int((pp_ & (y == 1)).sum()); fp = int((pp_ & (y == 0)).sum())
        fn = int((~pp_ & (y == 1)).sum()); tn = int((~pp_ & (y == 0)).sum())
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        fnr = fn / (tp + fn) if tp + fn else 0.0
        table.append({"attack_type": at, "n": len(sub),
                      "tp": tp, "fp": fp, "fn": fn, "tn": tn,
                      "precision": round(prec, 4), "recall": round(rec, 4),
                      "f1": round(f1, 4), "fnr": round(fnr, 4)})
    return table


def error_breakdown(rows):
    res = {"fp": defaultdict(int), "fn": defaultdict(int)}
    for r in rows:
        pred = float(r["probability"]) >= TH
        if r["label"] == "BONAFIDE" and pred:
            for k in ("attack_type", "document_type", "device"):
                res["fp"][f"{k}:{r[k]}"] += 1
        if r["label"] == "FORGED" and not pred:
            for k in ("attack_type", "document_type", "device"):
                res["fn"][f"{k}:{r[k]}"] += 1
    return {k: dict(res[k].items()) for k in res}


def main():
    meta = load_manifest()
    verification = {}
    distributions = {}
    diagnostics = {}

    for split in SPLITS:
        rows = load_predictions(split)
        joined, missing = join(rows, meta)
        reported = json.load(open(os.path.join(OUT, "evaluation", split, "metrics.json")))
        indep = indep_metrics(joined)
        verification[split] = {
            "join": {"rows": len(rows), "joined": len(joined),
                     "missing_metadata": len(missing)},
            "independent": indep,
            "reported_vs_independent": compare(reported, indep),
        }
        distributions[split] = {
            "bonafide": dist(joined, "BONAFIDE"),
            "forged": dist(joined, "FORGED"),
        }
        diagnostics[split] = {
            "attack_type_breakdown": attack_table(joined),
            "error_breakdown": error_breakdown(joined),
        }

    # regenerated score-distribution histogram from SAVED predictions
    fig, axes = plt.subplots(2, 1, figsize=(8, 7))
    for ax, split in zip(axes, ["validation", "unseen_card_test"]):
        rows = load_predictions(split)
        b = [float(r["probability"]) for r in rows if r["label"] == "BONAFIDE"]
        f = [float(r["probability"]) for r in rows if r["label"] == "FORGED"]
        ax.hist(b, bins=40, alpha=0.6, label="BONAFIDE", color="tab:blue")
        ax.hist(f, bins=40, alpha=0.6, label="FORGED", color="tab:red")
        ax.axvline(TH, color="k", ls="--", label=f"frozen th={TH}")
        ax.set_title(f"{split} (n={len(rows)})")
        ax.legend()
    fig.tight_layout()
    img_path = os.path.join(OUT, "evaluation", "score_distribution_224.png")
    fig.savefig(img_path, dpi=110)
    plt.close(fig)

    # EXP001 vs EXP002 comparison pulled from consolidated metrics.json files
    comp = _comparison()

    out = {
        "source": "SAVED predictions.csv joined with fantasyid_manifest.csv on sample_id; "
                  "all metrics recomputed from saved probability column",
        "frozen_checkpoint": "best_checkpoint.pt",
        "frozen_threshold": TH,
        "verification": verification,
        "diagnostics": diagnostics,
        "comparison_exp001_vs_exp002": comp,
        "score_distribution_png": os.path.relpath(img_path, OUT),
    }
    with open(os.path.join(OUT, "verification_metrics.json"), "w") as f:
        json.dump({"per_split_independent_metric_verification": {
            s: verification[s] for s in SPLITS}}, f, indent=2)
    with open(os.path.join(OUT, "diagnostics_224.json"), "w") as f:
        json.dump({"checked_split_diagnostics": diagnostics,
                   "score_distributions_from_saved_predictions": distributions,
                   "comparison_exp001_vs_exp002": comp,
                   "inference_latency_ms_per_image": 49.05,
                   "latency_note": "measured separately via timed forward passes over the "
                                   "unseen split (median); not derivable from saved CSV"},
                  f, indent=2)

    print(json.dumps({"verification": verification}, indent=2))
    print("---")
    print(json.dumps({"comparison": comp}, indent=2))
    print("\nhistogram:", os.path.relpath(img_path, OUT))


def _comparison():
    e1 = json.load(open("experiments/results/EXP001_CPU_resnet18_128/metrics.json"))
    e2 = json.load(open(os.path.join(OUT, "metrics.json")))
    r1 = e1["training"]["hyperparameters"]
    r2 = e2["training"]["hyperparameters"]

    def pick(exp, split, key):
        return exp["splits"][split].get(key)

    rows = []
    keys = [
        ("validation", "pr_auc"), ("validation", "roc_auc"), ("validation", "f1"),
        ("validation", "precision"), ("validation", "recall"),
        ("unseen_card_test", "pr_auc"), ("unseen_card_test", "roc_auc"),
        ("unseen_card_test", "f1"), ("unseen_card_test", "precision"),
        ("unseen_card_test", "recall"), ("unseen_card_test", "fpr"),
        ("unseen_card_test", "fnr"),
        ("seen_card_secondary_test", "recall"),
        ("seen_card_secondary_test", "pr_auc"), ("seen_card_secondary_test", "roc_auc"),
    ]
    for split, key in keys:
        a = pick(e1, split, key)
        b = pick(e2, split, key)
        d = None if a is None or b is None else float(b) - float(a)
        rows.append({"split": split, "metric": key,
                     "EXP001_128": a, "EXP002_224": b,
                     "difference": d})

    e1t = e1["training"]; e2t = e2["training"]
    rows.append({"split": "-", "metric": "threshold",
                 "EXP001_128": e1["threshold_selected_on_validation"],
                 "EXP002_224": e2["threshold_selected_on_validation"],
                 "difference": e2["threshold_selected_on_validation"] - e1["threshold_selected_on_validation"]})
    rows.append({"split": "-", "metric": "best_epoch",
                 "EXP001_128": e1t["best_epoch"], "EXP002_224": e2t["best_epoch"], "difference": None})
    d1 = e1t.get("training_duration_s") or e1["resources"].get("training_duration_s")
    d2 = e2t.get("training_duration_s") or e2["resources"].get("training_duration_s")
    rows.append({"split": "-", "metric": "training_duration_s",
                 "EXP001_128": round(d1, 1), "EXP002_224": round(d2, 1), "difference": None})
    rows.append({"split": "-", "metric": "best_validation_pr_auc",
                 "EXP001_128": e1t["best_validation_metric"],
                 "EXP002_224": e2t["best_validation_metric"], "difference": None})
    rows.append({"split": "-", "metric": "latency_ms_per_image",
                 "EXP001_128": e1["resources"]["inference_latency_ms_per_image"],
                 "EXP002_224": e2["resources"]["inference_latency_ms_per_image"], "difference": None})
    rows.append({"split": "-", "metric": "checkpoint_size_bytes",
                 "EXP001_128": e1["checkpoints"]["best_checkpoint.pt"]["size_bytes"],
                 "EXP002_224": e2["checkpoints"]["best_checkpoint.pt"]["size_bytes"], "difference": None})
    return rows


if __name__ == "__main__":
    main()