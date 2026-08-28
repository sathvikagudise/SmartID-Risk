"""
FantasyID dataset loader (Phase 4).

Reads the frozen manifest + split manifest produced in Phase 3 and exposes
per-evaluation-split sample lists. No raw data is modified.

Split semantics:
  evaluation_split in {train, validation, unseen_card_test, seen_card_secondary_test}

Leakage invariant enforced by Phase 3 (re-checked by verify()):
  - no card_id appears in both TRAIN and unseen_card_test
  - no card_id in VALIDATION and unseen_card_test
  - train/validation card-disjoint

This module performs NO training and NO performance feedback; it only loads data.
"""
import csv
import json
import os
from collections import defaultdict

RAW = {
    "base": None,  # set via set_root()
    "raw_subdir": "data/raw/FantasyID",  # relative root where dataset images live
}
DEVICES = ("huawei", "iphone15pro", "iphone15", "scan")


def set_root(root):
    RAW["base"] = root


def set_raw_subdir(subdir):
    RAW["raw_subdir"] = subdir


def _root():
    if RAW["base"] is None:
        raise RuntimeError("call set_root(root) first")
    return RAW["base"]


class SplitSpec:
    def __init__(self, sample_id, card_id, original_split, evaluation_split):
        self.sample_id = sample_id
        self.card_id = card_id
        self.original_split = original_split
        self.evaluation_split = evaluation_split


class Sample:
    def __init__(self, rec, split_spec):
        self.sample_id = rec["sample_id"]
        self.dataset = rec["dataset"]
        self.card_id = rec["card_id"]
        self.label = rec["label"]              # BONAFIDE / FORGED
        self.attack_type = rec["attack_type"]  # none / face / text / face_text
        self.device = rec["device"]
        self.document_type = rec["document_type"]
        self.relative_path = rec["relative_path"]
        self.width = rec.get("width")
        self.height = rec.get("height")
        self.split = split_spec.original_split
        self.evaluation_split = split_spec.evaluation_split

    @property
    def y(self):  # 0 = bonafide, 1 = forged
        return 1 if self.label == "FORGED" else 0

    @property
    def path(self):
        return os.path.join(_root(), RAW["raw_subdir"], self.relative_path)


def load(root, sdir="data/splits/fantasyid_split_v1.csv",
         mdir="data/manifests/fantasyid_manifest.csv"):
    """Load all samples keyed by sample_id, plus split specs."""
    set_root(root)
    # load split manifest
    specs = {}
    with open(os.path.join(root, sdir)) as f:
        for r in csv.DictReader(f):
            specs[r["sample_id"]] = SplitSpec(
                r["sample_id"], r["card_id"], r["original_dataset_split"],
                r["evaluation_split"])
    # load sample manifest
    samples = []
    with open(os.path.join(root, mdir)) as f:
        for r in csv.DictReader(f):
            sp = specs.get(r["sample_id"])
            if sp is not None:
                samples.append(Sample(r, sp))
    by_split = defaultdict(list)
    for s in samples:
        by_split[s.evaluation_split].append(s)
    return samples, by_split


def verify(root, sdir="data/splits/fantasyid_split_v1.csv",
           mdir="data/manifests/fantasyid_manifest.csv", raw="data/raw/FantasyID"):
    """Re-check the leakage invariants and dataset integrity (Part 14 / Part 1)."""
    full_root = root
    samples, by_split = load(full_root, sdir, mdir)
    res = {}
    for k in ("train", "validation", "unseen_card_test", "seen_card_secondary_test"):
        res[k] = len(by_split.get(k, []))
    def cards(k):
        return {s.card_id for s in by_split.get(k, [])}
    tr_c, va_c, un_c, se_c = cards("train"), cards("validation"), cards("unseen_card_test"), cards("seen_card_secondary_test")
    leak1 = bool(tr_c & un_c)
    leak2 = bool(va_c & un_c)
    leak3 = bool(tr_c & va_c)
    missing = [s.relative_path for s in samples
               if not os.path.exists(os.path.join(raw, s.relative_path))]
    return {
        "sample_counts": res,
        "train_unseen_card_overlap": leak1,
        "validation_unseen_card_overlap": leak2,
        "train_validation_overlap": leak3,
        "missing_files": len(missing),
        "total_samples": len(samples),
    }
