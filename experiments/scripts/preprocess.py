"""
Preprocessing & augmentation policy (Phase 4, Part 4).

Design principles:
  - VALIDATION / TEST: deterministic preprocessing ONLY (resize + normalize), NO random
    augmentation. This keeps evaluation comparable and does not destroy forensic evidence.
  - TRAIN: resize + normalize + a SMALL set of 'forensically safe' augmentations, each
    evaluated for its potential to destroy forensic/tampering evidence before being enabled.
    We deliberately do NOT enable aggressive augmentations (heavy blur, strong compression,
    large rotations) that could smear the pixel-level cues forgery detectors rely on.

Forensic-safety notes per candidate (documented, only 'safe' ones are enabled by default):
  - small rotation (+-3deg): SAFE (keeps local structure; mirrors plausible capture tilt)
  - small horizontal flip: SAFE for document layout but flip can mirror field order;
    DISABLED by default to avoid altering reading/detection conventions of text fields.
  - mild brightness/contrast: SAFE (photometric; does not move edges)
  - mild blur (<= kernel 2 at 128px): MARGINAL - may soften small stamped/text artifacts;
    DISABLED by default.
  - JPEG re-encode (quality 90): MARGINAL - can align/change compression-grid artifacts;
    DISABLED by default (re-encode could mask vs create compression-based forgeries).
  - resize/re-encode at load: inherent (all images resized); documented.

Preserving forensic evidence takes priority over augmentation breadth.
"""
import os

import numpy as np
import torch
from PIL import Image, ImageEnhance
from torchvision import transforms

PREPROCESSING_VERSION = "pp_v1"
AUGMENTATION_VERSION = "aug_v1"

MEAN = (0.485, 0.456, 0.406)
STD = (0.229, 0.224, 0.225)

# Resolution / batch defaults (kept small intentionally so a future GPU run is fast)
DEFAULT_IMAGE_SIZE = 224          # px (square, central crop)
DEFAULT_BATCH_SIZE = 32


def loader(path):
    with Image.open(path) as im:
        img = im.convert("RGB")
    return img


# ---------------- deterministic (eval/test) ----------------
def get_deterministic_transform(image_size=DEFAULT_IMAGE_SIZE):
    """Resize (preserving aspect, then center-crop) + normalize. No augmentation."""
    return transforms.Compose([
        transforms.Resize(int(image_size * 1.1)),  # a bit larger then crop
        transforms.CenterCrop(image_size),
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])


# ---------------- training (with forensically safe aug) ----------------
def get_train_transform(image_size=DEFAULT_IMAGE_SIZE, aug_level="safe"):
    """aug_level: 'safe' (recommended) or 'none' (single small rotation + color)."""
    base = [
        transforms.Resize(int(image_size * 1.25)),
        transforms.RandomCrop(image_size),
    ]
    if aug_level == "none":
        # resize + crop only; no photometric/geometric augmentation
        aug = []
    elif aug_level == "safe":
        aug = [
            transforms.RandomRotation(degrees=3, fill=0),       # safe: small capture tilt
            transforms.ColorJitter(brightness=0.1, contrast=0.1, saturation=0.05, hue=0.02),
        ]
    else:
        raise ValueError(f"unknown aug_level: {aug_level}")
    return transforms.Compose(base + aug + [
        transforms.ToTensor(),
        transforms.Normalize(MEAN, STD),
    ])


# ---------------- simple manual transforms used by smoke test / quick checks --------
def image_size_of(path):
    with Image.open(path) as im:
        return im.size


def preprocess_one(path, transform):
    return transform(loader(path))


def config_transform_fingerprint(image_size, aug_level):
    """Small deterministic string capturing preprocessing + augmentation choices."""
    return f"{PREPROCESSING_VERSION}|size{image_size}|aug{aug_level}"
