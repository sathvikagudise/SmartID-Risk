"""
Phase 4 - evaluation script.

Given a trained checkpoint + config, evaluates on a requested evaluation_split:
  - validation              (model selection / threshold selection)
  - unseen_card_test        (PRIMARY held-out; only after freeze)
  - seen_card_secondary_test (secondary, clearly-labeled seen-card)

Emits:
  - metrics.json            (full metric set incl. PR-AUC, ROC-AUC, F1, precision,
                             recall, balanced accuracy, FPR, FNR, class-wise)
  - confusion_matrix.png
  - classification_report.txt
  - predictions.csv          (sample_id, card_id, label, probability, prediction, split)
  - threshold selection (when split == validation) => threshold_validation.json

Threshold policy (Part 8): chosen ONLY from validation using a documented criterion
(default: maximize F1 on the forged=positive class). Never from a test split.
No raw images are written. No training.
"""
import argparse
import csv
import json
import os
import sys

import numpy as np
import torch
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dataset as ds
import preprocess as pp
from train import ImageFolderFromList, build_model, _metrics_from_scores

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def load_scores(model, split_samples, transform, device, batch=32):
    dl = torch.utils.data.DataLoader(
        ImageFolderFromList(split_samples, transform), batch_size=batch, shuffle=False)
    model.eval()
    scores, labels, ids, cards = [], [], [], []
    with torch.no_grad():
        for x, y, sid, cid in dl:
            out = model(x.to(device))
            prob = torch.softmax(out, dim=1)[:, 1].detach().cpu().numpy()
            scores.extend(prob.tolist())
            labels.extend(y.tolist())
            ids.extend(sid)
            cards.extend(cid)
    return scores, labels, ids, cards


def select_threshold(scores, labels, criterion="max_f1"):
    """Choose threshold on VALIDATION only."""
    scores = np.asarray(scores); labels = np.asarray(labels)
    best = {"t": 0.5, "score": -1.0}
    rows = []
    for t in np.linspace(0.0, 1.0, 201):
        p = (scores >= t).astype(int)
        tp = ((p == 1) & (labels == 1)).sum(); fp = ((p == 1) & (labels == 0)).sum()
        fn = ((p == 0) & (labels == 1)).sum(); tn = ((p == 0) & (labels == 0)).sum()
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        spec = tn / (tn + fp) if (tn + fp) else 0.0
        fpr = fp / (fp + tn) if (fp + tn) else 0.0
        fnr = fn / (fn + tp) if (fn + tp) else 0.0
        if criterion == "max_f1":
            metric = f1
        elif criterion == "fpr01":
            # choose highest recall at FPR <= 0.10
            if fpr <= 0.10:
                metric = rec
            else:
                metric = -1.0
        elif criterion == "fpr05":
            if fpr <= 0.05:
                metric = rec
            else:
                metric = -1.0
        else:
            raise ValueError(criterion)
        rows.append({"threshold": float(t), "f1": float(f1), "precision": float(prec),
                     "recall": float(rec), "specificity": float(spec), "fpr": float(fpr),
                     "fnr": float(fnr)})
        if metric > best["score"]:
            best = {"t": float(t), "prec": float(prec), "rec": float(rec), "f1": float(f1),
                    "spec": float(spec), "fpr": float(fpr), "fnr": float(fnr),
                    "score": float(metric)}
    best["criterion"] = criterion
    return best, rows


def confusion_image(tp, fp, fn, tn, out_path):
    m = np.array([[tn, fp], [fn, tp]])  # rows=actual(0,1), cols=pred(0,1)
    fig, ax = plt.subplots(figsize=(4, 4))
    im = ax.imshow(m, cmap="Blues")
    ax.set_xticks([0, 1]); ax.set_yticks([0, 1])
    ax.set_xticklabels(["Pred BONAFIDE", "Pred FORGED"])
    ax.set_yticklabels(["True BONAFIDE", "True FORGED"], rotation=90, va="center")
    for i in range(2):
        for j in range(2):
            ax.text(j, i, int(m[i, j]), ha="center", va="center", fontsize=14)
    ax.set_title("Confusion matrix")
    fig.tight_layout()
    fig.savefig(out_path, dpi=110)
    plt.close(fig)
    return m


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--checkpoint", required=True)
    ap.add_argument("--config", required=True)
    ap.add_argument("--split", required=True,
                    choices=["validation", "unseen_card_test", "seen_card_secondary_test"])
    ap.add_argument("--out", required=True)
    ap.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    ap.add_argument("--threshold", default=None, type=float,
                    help="frozen threshold; if None, select from validation")
    ap.add_argument("--limit", default=None, type=int)
    args = ap.parse_args(argv)

    cfg = json.load(open(args.config))
    root = cfg["root"]
    os.makedirs(args.out, exist_ok=True)

    samples, by_split = ds.load(root)
    split_samp = by_split[args.split]
    if args.limit:
        split_samp = split_samp[:args.limit]

    model = build_model(cfg["arch"], num_classes=2, pretrained=False)
    sd = torch.load(args.checkpoint, map_location="cpu")
    if isinstance(sd, dict) and "state_dict" in sd:
        sd = sd["state_dict"]
    model.load_state_dict(sd)
    model.to(args.device)

    transform = pp.get_deterministic_transform(cfg["image_size"])
    scores, labels, ids, cards = load_scores(model, split_samp, transform, args.device,
                                             batch=cfg.get("batch_size", 32))

    # threshold: from args (frozen) or select on validation
    if args.threshold is None:
        if args.split != "validation":
            raise SystemExit("Must supply --threshold for non-validation splits (freeze first).")
        th, rows = select_threshold(scores, labels, cfg.get("threshold_criterion", "max_f1"))
        threshold = th["t"]
        with open(os.path.join(args.out, "threshold_validation.json"), "w") as f:
            json.dump({"threshold": threshold, "criterion": th["criterion"],
                       "candidates": rows, "n_validation": len(split_samp)}, f, indent=2)
    else:
        threshold = args.threshold

    preds = (np.asarray(scores) >= threshold).astype(int)
    labels = np.asarray(labels)
    tp = ((preds == 1) & (labels == 1)).sum(); fp = ((preds == 1) & (labels == 0)).sum()
    fn = ((preds == 0) & (labels == 1)).sum(); tn = ((preds == 0) & (labels == 0)).sum()

    # compute PR-AUC/ROC-AUC (threshold-independent)
    try:
        from sklearn.metrics import roc_auc_score, average_precision_score
        roc_auc = float(roc_auc_score(labels, scores))
        pr_auc = float(average_precision_score(labels, scores))
    except Exception:
        roc_auc = pr_auc = float("nan")

    def cls_metrics(y_true, y_pred, pos_label=1):
        tp = ((y_pred == pos_label) & (y_true == pos_label)).sum()
        fp = ((y_pred == pos_label) & (y_true != pos_label)).sum()
        fn = ((y_pred != pos_label) & (y_true == pos_label)).sum()
        tn = ((y_pred != pos_label) & (y_true != pos_label)).sum()
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        return {"precision": float(prec), "recall": float(rec), "f1": float(f1)}

    forged = cls_metrics(labels, preds, 1)
    bonafide = cls_metrics(labels, preds, 0)
    sens = tp / (tp + fn) if (tp + fn) else 0.0
    spec = tn / (tn + fp) if (tn + fp) else 0.0
    bal_acc = 0.5 * (sens + spec)
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0

    metrics = {
        "split": args.split,
        "n_samples": int(len(split_samp)),
        "n_cards": int(len(set(cards))),
        "class_counts": {"bonafide": int((labels == 0).sum()), "forged": int((labels == 1).sum())},
        "threshold": float(threshold),
        "precision": float(prec), "recall": float(rec), "f1": float(f1),
        "roc_auc": roc_auc, "pr_auc": pr_auc,
        "balanced_accuracy": float(bal_acc),
        "sensitivity": float(sens), "specificity": float(spec),
        "fpr": float(fp / (fp + tn)) if (fp + tn) else 0.0,
        "fnr": float(fn / (fn + tp)) if (fn + tp) else 0.0,
        "confusion": {"tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn)},
        "class_wise": {"bonafide": bonafide, "forged": forged},
    }
    with open(os.path.join(args.out, "metrics.json"), "w") as f:
        json.dump(metrics, f, indent=2)

    m = confusion_image(tp, fp, fn, tn, os.path.join(args.out, "confusion_matrix.png"))

    # classification report
    lines = []
    lines.append("Classification report")
    lines.append("split: %s  threshold: %.3f" % (args.split, threshold))
    lines.append("")
    lines.append("          precision  recall  f1")
    lines.append("BONAFIDE  %9.3f %8.3f %6.3f" % (bonafide["precision"], bonafide["recall"], bonafide["f1"]))
    lines.append("FORGED    %9.3f %8.3f %6.3f" % (forged["precision"], forged["recall"], forged["f1"]))
    lines.append("")
    lines.append(json.dumps(metrics, indent=2))
    with open(os.path.join(args.out, "classification_report.txt"), "w") as f:
        f.write("\n".join(lines))

    # predictions.csv
    rows = []
    for i in range(len(ids)):
        rows.append({"sample_id": ids[i], "card_id": cards[i],
                     "label": "FORGED" if labels[i] == 1 else "BONAFIDE",
                     "probability": float(scores[i]),
                     "prediction": "FORGED" if preds[i] == 1 else "BONAFIDE",
                     "split": args.split})
    with open(os.path.join(args.out, "predictions.csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["sample_id", "card_id", "label", "probability",
                                          "prediction", "split"])
        w.writeheader(); w.writerows(rows)

    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
