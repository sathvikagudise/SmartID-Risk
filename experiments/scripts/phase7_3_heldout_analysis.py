"""
Phase 7.3 held-out ML evaluation - independent analysis (read-only).

Recomputes, from the SAVED frozen checkpoint run through the FROZEN evaluate.py, all
joins/statistics needed for the Phase 7.3 report. No training, no threshold change,
no split regeneration.

Inputs:
  - data/manifests/fantasyid_manifest.csv  (frozen metadata)
  - evaluation/repro_phase7_3/<split>/predictions.csv      (fresh evaluate.py runs, th 0.435)
  - evaluation/repro_phase7_3/unseen_card_test_run2/predictions.csv
  - Stored artifacts for cross-run comparison:
      experiments/results/EXP003_GPU_resnet18_224_safeaug/evaluation/<split>/predictions.csv
      experiments/results/EXP003_GPU_resnet18_224_safeaug/evaluation/repro_unseen/predictions.csv

Outputs:
  - evaluation/repro_phase7_3/analysis.json  (machine-readable)
  - evaluation/repro_phase7_3/analysis_phase7_3.txt (readable summary)
"""
import csv
import json
import os
from collections import defaultdict, OrderedDict

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
MANIFEST = os.path.join(ROOT, "data/manifests/fantasyid_manifest.csv")
MYRUN = os.path.join(ROOT, "evaluation/repro_phase7_3")
STORED = os.path.join(ROOT, "experiments/results/EXP003_GPU_resnet18_224_safeaug/evaluation")
TH = 0.435
SPLITS = ["validation", "unseen_card_test", "seen_card_secondary_test"]

out = {}

# ---- load manifest ----
man = {}
with open(MANIFEST, newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        man[r["sample_id"]] = r


def read_pred(path):
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rows.append(r)
    return rows


def load(split, tag):
    return read_pred(os.path.join(MYRUN, split) if tag == "mine" and split == "unseen_card_test_run2" else
                     os.path.join(MYRUN if tag == "mine" else STORED, split, "predictions.csv"))


def join_rows(split):
    """Fresh independent predictions, joined with manifest metadata."""
    p = read_pred(os.path.join(MYRUN, split, "predictions.csv"))
    n_join, n_missing = 0, 0
    joined = []
    for r in p:
        m = man.get(r["sample_id"])
        if m is None:
            n_missing += 1
            joined.append(dict(r, device="UNKNOWN", document_type="UNKNOWN", attack_type="UNKNOWN"))
        else:
            n_join += 1
            joined.append(dict(r, device=m["device"], document_type=m["document_type"],
                               attack_type=m["attack_type"]))
    return joined, n_join, n_missing


def xrun_compare(split, tags):
    """Compare prediction+probability across runs. Returns (max_prob_diff, mismatched_pred, n_pairs)."""
    base = None
    max_diff, mismatched = 0.0, 0
    n = None
    for tag in tags:
        path = os.path.join(MYRUN, split, "predictions.csv") if tag != "stored" else \
            (os.path.join(STORED, "repro_unseen", "predictions.csv") if tag == "storedrepro_unseen"
             else os.path.join(STORED, split, "predictions.csv"))
        if tag == "mine_run2":
            path = os.path.join(MYRUN, "unseen_card_test_run2", "predictions.csv")
        rows = read_pred(path)
        if base is None:
            base = rows
            n = len(rows)
            continue
        assert len(rows) == n, (split, tag, len(rows), n)
        for a, b in zip(base, rows):
            assert a["sample_id"] == b["sample_id"] and a["card_id"] == b["card_id"]
            md = abs(float(a["probability"]) - float(b["probability"]))
            max_diff = max(max_diff, md)
            if a["prediction"] != b["prediction"]:
                mismatched += 1
    return max_diff, mismatched, n


# ---- reproducibility ----
lines = ["# Phase 7.3 held-out evaluation - independent analysis", ""]
lines.append("Frozen threshold: %s" % TH)
lines.append("")

for split in SPLITS:
    stored_path = os.path.join(STORED, split, "predictions.csv")
    mine_path = os.path.join(MYRUN, split, "predictions.csv")
    if split == "unseen_card_test":
        tags = ["stored", "storedrepro_unseen", "mine", "mine_run2"]
    else:
        tags = ["stored", "mine"]
    max_diff, mismatched, n = xrun_compare(split, tags)
    out.setdefault("reproducibility", {})[split] = {
        "n": n, "runs": tags, "max_abs_prob_diff": float(max_diff),
        "prediction_mismatches": int(mismatched)}
    lines.append("Reproducibility %s (%d samples): runs=%s" % (split, n, tags))
    lines.append("  max |prob diff| = %.3e ; prediction mismatches = %d"
                 % (max_diff, mismatched))

# ---- score distributions per split/class ----
def dist_table(rows, cls):
    s = np.array([float(r["probability"]) for r in rows if r["label"] == cls])
    if len(s) == 0:
        return None
    q = np.percentile(s, [5, 10, 25, 50, 75, 90, 95])
    return {
        "n": int(len(s)),
        "min": float(s.min()), "q05": float(q[0]), "q10": float(q[1]),
        "q25": float(q[2]), "median": float(q[3]), "mean": float(s.mean()),
        "q75": float(q[4]), "q90": float(q[5]), "q95": float(q[6]),
        "max": float(s.max()), "std": float(s.std()),
        "pct_gt_0_5": float((s > 0.5).mean()),
        "pct_ge_0_435": float((s >= TH).mean()),
    }

for split in SPLITS:
    joined, n_join, n_missing = join_rows(split)
    out.setdefault("join", {})[split] = {"joined": n_join, "missing_metadata": n_missing}
    lines.append("")
    lines.append("Metadata join %s: joined=%d missing=%d" % (split, n_join, n_missing))
    lines.append("Score distributions (P(FORGED)), threshold=%s:" % TH)
    lines.append("  %-10s %6s %9s %9s %9s %9s %9s %9s | pct>0.5  pct>=%s" %
                 ("group", "n", "min", "q25", "median", "mean", "q75", "max", TH))
    for cls in ["BONAFIDE", "FORGED"]:
        d = dist_table(joined, cls)
        if d is None:
            lines.append("  %-10s (none)" % cls)
            continue
        out.setdefault("score_dist", {})[split + ":" + cls] = d
        lines.append("  %-10s %6d %9.4f %9.4f %9.4f %9.4f %9.4f %9.4f | %5.1f%%  %6.1f%%" %
                     (cls, d["n"], d["min"], d["q25"], d["median"], d["mean"],
                      d["q75"], d["max"], 100 * d["pct_gt_0_5"], 100 * d["pct_ge_0_435"]))

# ---- unseen attack-type subgroup metrics ----
joined, _, _ = join_rows("unseen_card_test")

def subgroup_metrics(rows, key):
    g = defaultdict(list)
    for r in rows:
        g[r[key]].append(r)
    table = OrderedDict()
    for k, rs in sorted(g.items()):
        y = np.array([1 if r["label"] == "FORGED" else 0 for r in rs])
        p = np.array([float(r["probability"]) for r in rs])
        pred = (p >= TH).astype(int)
        tp = ((pred == 1) & (y == 1)).sum(); fp = ((pred == 1) & (y == 0)).sum()
        fn = ((pred == 0) & (y == 1)).sum(); tn = ((pred == 0) & (y == 0)).sum()
        prec = tp / (tp + fp) if tp + fp else 0.0
        rec = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
        fnr = fn / (fn + tp) if fn + tp else 0.0
        table[k] = {"n": len(rs), "n_cards": len(set(r["card_id"] for r in rs)),
                    "bonafide": int((y == 0).sum()), "forged": int((y == 1).sum()),
                    "precision": float(prec), "recall": float(rec), "f1": float(f1),
                    "fnr": float(fnr), "confusion": {"tp": int(tp), "fp": int(fp),
                                                     "fn": int(fn), "tn": int(tn)}}
    return table

for key in ["attack_type", "device", "document_type"]:
    t = subgroup_metrics(joined, key)
    out.setdefault("subgroups_unseen", {})[key] = t
    lines.append("")
    lines.append("Unseen-card subgroup metrics by %s (threshold %s):" % (key, TH))
    lines.append("  %-24s %5s %7s %9s %9s %7s %7s | %s" %
                 ("group", "n", "n_cards", "precision", "recall", "f1", "fnr", "TP/FP/FN/TN"))
    for k, v in t.items():
        c = v["confusion"]
        lines.append("  %-24s %5d %7d %9.4f %9.4f %7.4f %7.4f | %d/%d/%d/%d" %
                     (k[:24], v["n"], v["n_cards"], v["precision"], v["recall"], v["f1"],
                      v["fnr"], c["tp"], c["fp"], c["fn"], c["tn"]))

# ---- unseen FP/FN error analysis ----
fp = [r for r in joined if r["label"] == "BONAFIDE" and r["prediction"] == "FORGED"]
fn = [r for r in joined if r["label"] == "FORGED" and r["prediction"] == "BONAFIDE"]

def count_by(rows, key):
    c = defaultdict(int)
    for r in rows:
        c[r[key]] += 1
    return dict(sorted(c.items(), key=lambda kv: -kv[1]))

out.setdefault("errors_unseen", {})["fp_n"] = len(fp)
out.setdefault("errors_unseen", {})["fn_n"] = len(fn)
for key in ["document_type", "device", "attack_type"]:
    out["errors_unseen"]["fp_by_" + key] = count_by(fp, key)
    out["errors_unseen"]["fn_by_" + key] = count_by(fn, key)

lines.append("")
lines.append("Unseen error analysis (threshold %s):" % TH)
lines.append("  FP (BONAFIDE->FORGED): %d" % len(fp))
for key in ["attack_type", "document_type", "device"]:
    lines.append("    by %s: %s" % (key, dict(count_by(fp, key))))
lines.append("  FN (FORGED->BONAFIDE): %d" % len(fn))
for key in ["attack_type", "document_type", "device"]:
    lines.append("    by %s: %s" % (key, dict(count_by(fn, key))))

# ---- seen-card secondary error analysis ----
joined_seen, _, _ = join_rows("seen_card_secondary_test")
fn_seen = [r for r in joined_seen if r["label"] == "FORGED" and r["prediction"] == "BONAFIDE"]
out.setdefault("errors_seen", {})["fn_n"] = len(fn_seen)
for key in ["document_type", "device"]:
    out["errors_seen"]["fn_by_" + key] = count_by(fn_seen, key)
lines.append("")
lines.append("Seen-card secondary FN (FORGED->BONAFIDE): %d" % len(fn_seen))
for key in ["document_type", "device"]:
    lines.append("    by %s: %s" % (key, dict(count_by(fn_seen, key))))

with open(os.path.join(MYRUN, "analysis.json"), "w", encoding="utf-8") as f:
    json.dump(out, f, indent=2)
with open(os.path.join(MYRUN, "analysis_phase7_3.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(lines))

print("\n".join(lines))