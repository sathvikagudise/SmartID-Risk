"""
Build per-sample provenance manifest for FantasyID (open CC-BY-4.0 split).

This is the authoritative, license-scoped view of the dataset consumed by
Phase 3+4. It uses ONLY the images referenced by the official, open
train.csv / test.csv (all CC-BY-4.0). The restricted 'val' split
(Zenodo 17063494, non-commercial HQ-WMCA-style license) is intentionally
EXCLUDED and must never be placed in this repo.

For every sample it records:
  - dataset, split (train/test), is_attack (True/False), label name
  - attack_type (none/face/text/face_text)
  - card_id (image filename without extension) -- the IDENTITY/DUPLICATION unit
  - language/document_type (filename prefix)
  - device (huawei / iphone15 / iphone15pro / scan)
  - license = cc-by-4.0, source record URL
  - file_path (relative), size_bytes, sha256, md5, width, height, mode, format
  - dhash (64-bit perceptual hash) for near-duplicate detection

Outputs:
  - data/manifests/fantasyid_samples.jsonl
  - data/manifests/fantasyid_samples.csv
"""
import csv
import hashlib
import json
import os
from collections import Counter

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "data", "raw", "FantasyID")
OUT_DIR = os.path.join(ROOT, "data", "manifests")
os.makedirs(OUT_DIR, exist_ok=True)

DEVICES = ("huawei", "iphone15", "iphone15pro", "scan")
SOURCE = "https://zenodo.org/records/17063366"
LICENSE = "cc-by-4.0"


def parse_row(path, is_attack, attack_type):
    base_dir, device = "", ""
    parts = path.split("/")
    device = next((x for x in parts if x in DEVICES), "unknown")
    fname = parts[-1]
    card_id = os.path.splitext(fname)[0]
    language = card_id.split("-")[0] if "-" in card_id else card_id
    return {
        "dataset": "FantasyID",
        "split": "train" if path.startswith("train/") else "test",
        "is_attack": is_attack,
        "label": "FORGED" if is_attack == "True" else "BONAFIDE",
        "attack_type": attack_type,
        "card_id": card_id,
        "language": language,
        "device": device,
        "file_path": path,
        "license": LICENSE,
        "source_record": SOURCE,
    }


def dhash_pil(img, hash_size=8):
    """Difference-hash: 64-bit perceptual hash from a scalar, greyscale image."""
    img = img.convert("L")
    small = img.resize((hash_size + 1, hash_size), Image.LANCZOS)
    a = np.asarray(small, dtype=np.int16)
    diff = a[:, 1:] > a[:, :-1]
    bits = diff.flatten()
    h = int("".join("1" if b else "0" for b in bits), 2)
    return h


def main():
    rows = []
    for split in ("train", "test"):
        with open(os.path.join(RAW, f"{split}.csv")) as f:
            for r in csv.DictReader(f):
                rows.append(parse_row(r["path"], r["is_attack"], r["attack_type"]))

    print(f"total samples: {len(rows)}")
    records = []
    dup_counts = Counter()
    errs = []
    for rec in rows:
        fp = os.path.join(RAW, rec["file_path"])
        try:
            st = os.stat(fp)
            size = st.st_size
            sha = hashlib.sha256()
            md = hashlib.md5()
            with open(fp, "rb") as f:
                while True:
                    b = f.read(1 << 20)
                    if not b:
                        break
                    sha.update(b)
                    md.update(b)
            with Image.open(fp) as im:
                width, height = im.size
                mode, fmt = im.mode, (im.format or "").lower()
                im_loaded = im.copy()
            rec["size_bytes"] = size
            rec["sha256"] = sha.hexdigest()
            rec["md5"] = md.hexdigest()
            rec["width"], rec["height"] = width, height
            rec["mode"], rec["format"] = mode, fmt
            rec["num_channels"] = {"L": 1, "RGB": 3, "RGBA": 4, "CMYK": 4}.get(mode, None)
            rec["dhash"] = dhash_pil(im_loaded)
            # exact duplicate grouping: (size, sha256)
            rec["exact_key"] = f"{size}:{sha.hexdigest()}"
            dup_counts[rec["exact_key"]] += 1
        except Exception as e:  # noqa: BLE001
            errs.append((rec["file_path"], str(e)))
            rec["error"] = str(e)
        records.append(rec)

    # annotate exact-dup group sizes
    for rec in records:
        rec["exact_dup_group_size"] = dup_counts.get(rec.get("exact_key"), 1)

    # write JSONL
    with open(os.path.join(OUT_DIR, "fantasyid_samples.jsonl"), "w") as f:
        for rec in records:
            f.write(json.dumps(rec) + "\n")
    # write CSV
    keys_written = None
    with open(os.path.join(OUT_DIR, "fantasyid_samples.csv"), "w", newline="") as f:
        # keep JSON-only fields out of CSV
        csv_fields = [k for k in records[0].keys()
                      if k not in ("dhash", "exact_key")]
        w = csv.DictWriter(f, fieldnames=csv_fields)
        w.writeheader()
        for rec in records:
            w.writerow({k: rec.get(k, "") for k in csv_fields})
        keys_written = csv_fields

    print(f"records written: {len(records)}, errors: {len(errs)}")
    if errs:
        print("errors:", errs[:10])
    # summary
    print("\n=== label distribution ===")
    print(dict(Counter(r["label"] for r in records)))
    print("=== attack_type ===")
    print(dict(Counter(r["attack_type"] for r in records)))
    print("=== split ===")
    print(dict(Counter(r["split"] for r in records)))
    print("=== device ===")
    print(dict(Counter(r["device"] for r in records)))
    print("=== language ===")
    print(dict(Counter(r["language"] for r in records)))
    print("=== formats ===")
    print(dict(Counter(r["format"] for r in records)))
    print("=== resolutions (unique) ===")
    res = Counter((r["width"], r["height"]) for r in records)
    for k, v in list(res.items())[:15]:
        print(f"   {k}: {v}")
    print(f"   ... total distinct resolutions: {len(res)}")
    print("=== exact duplicate groups (size>1) ===")
    dup_groups = [c for c in dup_counts.values() if c > 1]
    print(f"   groups with exact-dup: {len(dup_groups)}; extra duplicate images beyond first copy: {sum(c-1 for c in dup_groups)}")
    print("done")


if __name__ == "__main__":
    main()
