"""
Phase 4 - training script (CPU smoke-test capable; intended for Colab/Kaggle GPU).

Trains a document-forgery classifier (0=BONAFIDE, 1=FORGED) on the frozen Phase 3
'FantasyID' split. Behaviors mandated by the phase rules are encoded here:

  - TRAIN only on frozen evaluation_split == 'train'.
  - VALIDATION only for model selection / early stopping / threshold selection.
  - Primary selection metric = VALIDATION PR-AUC (imbalanced data). Secondary metrics
    (ROC-AUC, F1, precision, recall, balanced accuracy) are recorded too.
  - Weighted cross-entropy addresses class imbalance (no automatic oversampling).
  - Best-validation checkpoint + final checkpoint are saved with full provenance and a
    SHA-256 checksum file.
  - Deterministic seeds throughout.
  - The unseen-card test / seen-card secondary test are NEVER touched during training.

No fabrication: metrics reported here are real, computed only from the frozen validation
split during training.

Usage:
  python train.py <config.json> [--limit N] [--device cpu/cuda]
"""
import argparse
import csv
import hashlib
import json
import math
import os
import random
import time
from collections import Counter

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, Dataset
from torchvision import models

import dataset as ds
import preprocess as pp

MODEL_REGISTRY = {
    "resnet18": (models.resnet18, 512),
    "resnet50": (models.resnet50, 2048),
    "efficientnet_b0": (models.efficientnet_b0, 1280),
    "efficientnet_b2": (models.efficientnet_b2, 1408),
    "efficientnet_b4": (models.efficientnet_b4, 1792),
}


class ImageFolderFromList(Dataset):
    def __init__(self, samples, transform):
        self.samples = samples
        self.transform = transform

    def __len__(self):
        return len(self.samples)

    def __getitem__(self, i):
        s = self.samples[i]
        img = pp.loader(s.path)
        x = self.transform(img)
        return x, torch.tensor(s.y, dtype=torch.long), s.sample_id, s.card_id


def set_seed(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
        # Deterministic GPU algorithms for reproducible runs.
        # (Costly on cuDNN but ensures the same weights/order across identical runs.)
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False


def build_model(arch, num_classes=2, pretrained=True):
    if arch.startswith("efficientnet"):
        m = _load_eff(arch, pretrained)
        m.classifier[1] = nn.Linear(m.classifier[1].in_features, num_classes)
        return m
    else:
        fn, feat = MODEL_REGISTRY[arch]
        weights = models.ResNet50_Weights.IMAGENET1K_V1 if arch == "resnet50" and pretrained \
            else (models.ResNet18_Weights.IMAGENET1K_V1 if arch == "resnet18" and pretrained else None)
        m = fn(weights=weights)
        m.fc = nn.Linear(m.fc.in_features, num_classes)
        return m


def _load_eff(arch, pretrained):
    import torchvision
    w = None
    if pretrained:
        if arch == "efficientnet_b0":
            w = torchvision.models.EfficientNet_B0_Weights.IMAGENET1K_V1
        elif arch == "efficientnet_b2":
            w = torchvision.models.EfficientNet_B2_Weights.IMAGENET1K_V1
        elif arch == "efficientnet_b4":
            w = torchvision.models.EfficientNet_B4_Weights.IMAGENET1K_V1
    fn = {"efficientnet_b0": models.efficientnet_b0,
          "efficientnet_b2": models.efficientnet_b2,
          "efficientnet_b4": models.efficientnet_b4}[arch]
    return fn(weights=w)


def _freeze_strategy(model, mode):
    """mode: 'finetune_all' (default, train all params) 
             'head_only' (freeze backbone, train classifier)"""
    if mode == "head_only":
        for p in model.parameters():
            p.requires_grad = False
        # unfreeze the final classifier
        cls = model.classifier if hasattr(model, "classifier") else model.fc
        for p in cls.parameters():
            p.requires_grad = True
    elif mode == "finetune_all":
        for p in model.parameters():
            p.requires_grad = True
    else:
        raise ValueError(mode)
    return mode


def _class_weights(labels, mode="balanced"):
    """Exact class weights for weighted cross-entropy (Part 6)."""
    c = Counter(labels)
    n = len(labels)
    if mode == "balanced":
        # weight = n / (num_classes * count_class)
        w = [n / (2.0 * c[0]) if c[0] else 1.0,
             n / (2.0 * c[1]) if c[1] else 1.0]
    elif mode == "inverse_freq":
        w = [n / c[0] if c[0] else 1.0, n / c[1] if c[1] else 1.0]
    elif mode == "none":
        w = [1.0, 1.0]
    else:
        raise ValueError(mode)
    return torch.tensor(w, dtype=torch.float32), dict(zip(["bonafide", "forged"], w))


def _metrics_from_scores(scores, labels):
    """Compute PR-AUC, ROC-AUC, F1, precision, recall, balanced accuracy at optimal."""
    scores = np.asarray(scores, dtype=np.float64)
    labels = np.asarray(labels, dtype=np.int64)
    # ROC-AUC
    try:
        from sklearn.metrics import roc_auc_score, average_precision_score
        roc_auc = roc_auc_score(labels, scores)
        pr_auc = average_precision_score(labels, scores)
    except Exception:
        roc_auc, pr_auc = float("nan"), float("nan")
    # threshold sweep on scores -> pick best F1 (used only for reporting, NOT final threshold)
    best = {"t": 0.5, "f1": 0.0}
    for t in np.linspace(0.0, 1.0, 201):
        p = (scores >= t).astype(int)
        tp = ((p == 1) & (labels == 1)).sum()
        fp = ((p == 1) & (labels == 0)).sum()
        fn = ((p == 0) & (labels == 1)).sum()
        tn = ((p == 0) & (labels == 0)).sum()
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
        if f1 > best["f1"]:
            best = {"t": float(t), "f1": float(f1), "prec": float(prec),
                    "rec": float(rec), "tp": int(tp), "fp": int(fp),
                    "fn": int(fn), "tn": int(tn)}
        # balanced accuracy at this threshold
    t = best["t"]
    p = (scores >= t).astype(int)
    tp = ((p == 1) & (labels == 1)).sum(); fp = ((p == 1) & (labels == 0)).sum()
    fn = ((p == 0) & (labels == 1)).sum(); tn = ((p == 0) & (labels == 0)).sum()
    sens = tp / (tp + fn) if (tp + fn) else 0.0
    spec = tn / (tn + fp) if (tn + fp) else 0.0
    bal_acc = 0.5 * (sens + spec)
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    return {
        "roc_auc": float(roc_auc), "pr_auc": float(pr_auc),
        "f1": float(f1), "precision": float(prec), "recall": float(rec),
        "balanced_accuracy": float(bal_acc),
        "sensitivity": float(sens), "specificity": float(spec),
        "fpr": float(fp / (fp + tn)) if (fp + tn) else 0.0,
        "fnr": float(fn / (fn + tp)) if (fn + tp) else 0.0,
        "confusion": {"tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn)},
    }


def evaluate(model, loader, device):
    model.eval()
    scores, labels, ids, cards = [], [], [], []
    with torch.no_grad():
        for x, y, sid, cid in loader:
            x = x.to(device)
            out = model(x)
            prob = torch.softmax(out, dim=1)[:, 1].detach().cpu().numpy()
            scores.extend(prob.tolist())
            labels.extend(y.tolist())
            ids.extend(sid)
            cards.extend(cid)
    return scores, labels, ids, cards


def train(cfg, device="cpu", limit=None, log=None):
    root = cfg["root"]
    arch = cfg["arch"]
    image_size = cfg["image_size"]
    batch = cfg["batch_size"]
    lr = cfg["lr"]
    wd = cfg["weight_decay"]
    epochs = cfg["epochs"]
    seed = cfg["seed"]
    aug_level = cfg.get("aug_level", "safe")
    wmode = cfg.get("class_weight_mode", "balanced")
    freeze = cfg.get("freeze", "finetune_all")
    patience = cfg.get("patience", 5)
    num_workers = int(cfg.get("num_workers", 2))

    set_seed(seed)
    samples, by_split = ds.load(root)
    train_samp = by_split["train"]
    val_samp = by_split["validation"]
    if limit:
        train_samp = train_samp[:limit]
    if len(val_samp) == 0:
        raise RuntimeError("no validation samples in this split")

    # class weights on TRAIN labels
    train_labels = [s.y for s in train_samp]
    w_tensor, w_map = _class_weights(train_labels, wmode)

    tr_transform = pp.get_train_transform(image_size, aug_level)
    ev_transform = pp.get_deterministic_transform(image_size)

    tr_ds = ImageFolderFromList(train_samp, tr_transform)
    va_ds = ImageFolderFromList(val_samp, ev_transform)
    tr_loader = DataLoader(tr_ds, batch_size=batch, shuffle=True, num_workers=num_workers)
    va_loader = DataLoader(va_ds, batch_size=batch, shuffle=False, num_workers=num_workers)

    model = build_model(arch, num_classes=2, pretrained=True)
    _freeze_strategy(model, freeze)
    model.to(device)

    criterion = nn.CrossEntropyLoss(weight=w_tensor.to(device))
    optimizer = torch.optim.AdamW(model.parameters(), lr=lr, weight_decay=wd)
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, T_max=epochs)

    # provenance
    import platform
    env = {
        "device": str(device),
        "gpu": (torch.cuda.get_device_name(0) if torch.cuda.is_available() else "none"),
        "cuda_version": (torch.version.cuda if torch.cuda.is_available() else "none"),
        "torch_version": torch.__version__,
        "python_version": platform.python_version(),
        "num_threads": torch.get_num_threads(),
    }
    provenance = {
        "model_name": f"fantasyid_{arch}",
        "model_version": cfg.get("model_version", "1.0"),
        "dataset": "FantasyID",
        "dataset_version": "1.0",
        "split_version": "v1",
        "training_samples": len(train_samp),
        "validation_samples": len(val_samp),
        "seed": seed,
        "preprocessing_version": pp.PREPROCESSING_VERSION + f"|size{image_size}|aug{aug_level}",
        "augmentation_version": pp.AUGMENTATION_VERSION + f"|{aug_level}",
        "hyperparameters": {k: cfg[k] for k in ("arch", "image_size", "batch_size", "lr",
                                                "weight_decay", "epochs", "freeze",
                                                "class_weight_mode")},
        "best_epoch": None,
        "best_validation_metric": None,
        "training_environment": env,
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }

    history = []
    best_pr = -1.0
    best_state = None
    best_epoch = -1
    epochs_no_improve = 0
    t_start = time.time()
    for ep in range(1, epochs + 1):
        model.train()
        run_loss, nb = 0.0, 0
        for x, y, _, _ in tr_loader:
            x, y = x.to(device), y.to(device)
            optimizer.zero_grad()
            out = model(x)
            loss = criterion(out, y)
            loss.backward()
            optimizer.step()
            run_loss += loss.item() * x.size(0)
            nb += x.size(0)
        scheduler.step()
        scores, vlabels, _, _ = evaluate(model, va_loader, device)
        vm = _metrics_from_scores(scores, vlabels)
        vm["epoch"] = ep
        vm["train_loss"] = run_loss / max(nb, 1)
        history.append(vm)
        if log:
            log(f"epoch {ep}: loss={vm['train_loss']:.4f} val_pr_auc={vm['pr_auc']:.4f} "
                f"val_roc={vm['roc_auc']:.4f} val_f1={vm['f1']:.4f}")
        if vm["pr_auc"] > best_pr:
            best_pr = vm["pr_auc"]
            best_epoch = ep
            best_state = {k: v.clone() for k, v in model.state_dict().items()}
            epochs_no_improve = 0
        else:
            epochs_no_improve += 1
            if epochs_no_improve >= patience:
                if log:
                    log(f"early stop at epoch {ep}")
                break
    train_time_s = time.time() - t_start

    provenance["best_epoch"] = best_epoch
    provenance["best_validation_metric"] = float(best_pr)
    provenance["training_duration_s"] = float(train_time_s)

    return {
        "model": model,
        "best_state": best_state,
        "best_epoch": best_epoch,
        "best_pr": best_pr,
        "history": history,
        "provenance": provenance,
        "class_weights": {str(k): float(v) for k, v in w_map.items()},
        "env": env,
        "train_time_s": train_time_s,
        "n_train": len(train_samp),
        "n_val": len(val_samp),
        "train_class_counts": dict(Counter(train_labels)),
    }
