"""
EXP002 diagnostic/analysis: score distributions, attack-type breakdown, error analysis,
inference latency, and score-distribution histogram. Read-only + writes PNG/metrics JSON.
"""
import json
import os
import sys
import time
from collections import defaultdict

import numpy as np
import torch

sys.path.insert(0, "experiments/scripts")
import dataset as ds
import preprocess as pp
from train import ImageFolderFromList, build_model

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = "experiments/results/EXP002_GPU_resnet18_224"
CKPT = os.path.join(OUT, "best_checkpoint.pt")
CFG = json.load(open(os.path.join(OUT, "config.json")))
IMG = 224
TH = 0.25

samples, by = ds.load(ROOT)

model = build_model("resnet18", 2, pretrained=False)
sd = torch.load(CKPT, map_location="cpu")
if isinstance(sd, dict) and "state_dict" in sd:
    sd = sd["state_dict"]
model.load_state_dict(sd)
model.eval()

tr = pp.get_deterministic_transform(IMG)


META = {s.sample_id: s for s in samples}


def get_scores(split):
    dset = ImageFolderFromList(by[split], tr)
    dl = torch.utils.data.DataLoader(dset, batch_size=32, shuffle=False)
    rows = []
    with torch.no_grad():
        for x, y, sid, cid in dl:
            out = model(x)
            p = torch.softmax(out, dim=1)[:, 1].numpy()
            for s, lb, sd_, cd in zip(p, y.tolist(), sid, cid):
                m = META[sd_]
                rows.append({"sample_id": sd_, "card_id": cd, "label": lb, "prob": float(s),
                             "attack_type": m.attack_type, "document_type": m.document_type,
                             "device": m.device})
    return rows


def dist(rows, key):
    vals = np.array([r["prob"] for r in rows if r["label"] == key])
    if len(vals) == 0:
        return None
    q = np.percentile(vals, [10, 25, 50, 75, 90])
    return {
        "n": int(len(vals)),
        "mean": float(vals.mean()), "median": float(np.median(vals)),
        "min": float(vals.min()), "max": float(vals.max()),
        "std": float(vals.std()), "q10": float(q[0]), "q25": float(q[1]),
        "q50": float(q[2]), "q75": float(q[3]), "q90": float(q[4]),
        "pct_gt_0.5": float((vals > 0.5).mean()),
    }


def attack_table(rows, thresh):
    groups = defaultdict(list)
    for r in rows:
        groups[r["attack_type"]].append(r)
    table = []
    for at, sub in sorted(groups.items()):
        n = len(sub)
        tp = sum(1 for r in sub if r["label"] == 1 and r["prob"] >= thresh)
        fn = sum(1 for r in sub if r["label"] == 1 and r["prob"] < thresh)
        fp = sum(1 for r in sub if r["label"] == 0 and r["prob"] >= thresh)
        tn = sum(1 for r in sub if r["label"] == 0 and r["prob"] < thresh)
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        fnr = fn / (tp + fn) if tp + fn else 0.0
        table.append({"attack_type": at, "n": n, "precision": round(prec, 4),
                      "recall": round(rec, 4), "f1": round(f1, 4), "fnr": round(fnr, 4),
                      "tp": tp, "fp": fp, "fn": fn, "tn": tn})
    return table


def error_breakdown(rows, thresh):
    res = {"fp": defaultdict(int), "fn": defaultdict(int)}
    for r in rows:
        pred = r["prob"] >= thresh
        if r["label"] == 0 and pred:  # false FORGED on bonafide
            for k in ("attack_type", "document_type", "device"):
                res["fp"][f"{k}:{r[k]}"] += 1
        if r["label"] == 1 and not pred:  # missed forged
            for k in ("attack_type", "document_type", "device"):
                res["fn"][f"{k}:{r[k]}"] += 1
    return res


# inference latency (per-image, unseen, warm)
lat_rows = get_scores("unseen_card_test") if False else None
dset = ImageFolderFromList(by["unseen_card_test"], tr)
dl = torch.utils.data.DataLoader(dset, batch_size=1, shuffle=False)
model.eval()
# warmup
x0 = next(iter(dl))[0]
with torch.no_grad():
    model(x0)
times = []
with torch.no_grad():
    for x, *_ in dl:
        t0 = time.time()
        model(x)
        times.append(time.time() - t0)
lat_ms = np.median(times) * 1000

val_rows = get_scores("validation")
unseen_rows = get_scores("unseen_card_test")

score_dists = {
    "validation": {"bonafide": dist(val_rows, 0), "forged": dist(val_rows, 1)},
    "unseen_card_test": {"bonafide": dist(unseen_rows, 0), "forged": dist(unseen_rows, 1)},
}

# attack-type analysis on unseen + validation
att_unseen = attack_table(unseen_rows, TH)
att_val = attack_table(val_rows, TH)

# error analysis on unseen
err_unseen = error_breakdown(unseen_rows, TH)

# histogram PNG
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
fig, axes = plt.subplots(2, 1, figsize=(8, 7))
for ax, (split, rows_) in zip(axes, [("validation", val_rows), ("unseen_card_test", unseen_rows)]):
    b = [r["prob"] for r in rows_ if r["label"] == 0]
    f = [r["prob"] for r in rows_ if r["label"] == 1]
    ax.hist(b, bins=40, alpha=0.6, label="BONAFIDE", color="tab:blue")
    ax.hist(f, bins=40, alpha=0.6, label="FORGED", color="tab:red")
    ax.axvline(TH, color="k", ls="--", label=f"th={TH}")
    ax.set_title(split)
    ax.legend()
fig.tight_layout()
hist_path = os.path.join(OUT, "evaluation", "score_distribution_224.png")
os.makedirs(os.path.dirname(hist_path), exist_ok=True)
fig.savefig(hist_path, dpi=110)
print("histogram saved", hist_path)

report = {
    "inference_latency_ms_per_image": round(float(lat_ms), 2),
    "n_latency_samples": len(times),
    "threshold": TH,
    "score_distributions": score_dists,
    "attack_type_unseen_card_test": att_unseen,
    "attack_type_validation": att_val,
    "error_analysis_unseen": err_unseen,
}
with open(os.path.join(OUT, "analysis_224.json"), "w") as f:
    json.dump(report, f, indent=2)
print(json.dumps(report, indent=2))