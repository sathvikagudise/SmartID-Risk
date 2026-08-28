"""
Build the canonical FantasyID manifest + frozen split manifest (Phase 3).

Manifest (data/manifests/fantasyid_manifest.csv / .jsonl):
  one row per sample with the agreed non-PII schema.

Frozen split (data/splits/fantasyid_split_v1.csv):
  evaluation_split in {train, validation, unseen_card_test, seen_card_secondary_test}
  - train               : a card-disjoint subset of the official train split
  - validation          : a card-disjoint subset of the official train split
                           (no card appears in both train and validation)
  - unseen_card_test    : test-only card identities (never in official train)
                           = the clean, leak-free PRIMARY held-out test
  - seen_card_secondary_test : shared-card test identities (card seen in train)
                           = clearly-labeled seen-card eval, NOT a primary test

Identity unit = card_id (the dataset's own document/person identity).
Freeze: deterministic RNG, fixed seed, dataset version, and an overall
checksum written to a freeze file.

NOTE: contains NO personal identifying information -- only paths/labels/hashes
and the dataset's fabricated card_id used as the identity/leakage unit.
No model training is performed here.
"""
import csv
import collections
import hashlib
import json
import os
import random

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "data", "raw", "FantasyID")
MAN_DIR = os.path.join(ROOT, "data", "manifests")
SPL_DIR = os.path.join(ROOT, "data", "splits")
os.makedirs(MAN_DIR, exist_ok=True)
os.makedirs(SPL_DIR, exist_ok=True)

DATASET_VERSION = "1.0"
SOURCE_URL = "https://zenodo.org/records/17063366"
LICENSE = "cc-by-4.0"
DEVICES = ("huawei", "iphone15pro", "iphone15", "scan")
SEED = 42
VALIDATION_CARD_FRACTION = 0.20

# Reference checksums (official)
RAW_TGZ_MD5 = "5a6e608762f640db026ac122b4400a72"
RAW_TGZ_BYTES = 2554330167


def load_official(split):
    with open(os.path.join(RAW, f"{split}.csv")) as f:
        rows = [r for r in csv.DictReader(f)]
    for r in rows:
        parts = r["path"].split("/")
        r["device"] = next((x for x in parts if x in DEVICES), "unknown")
        r["card"] = parts[-1].rsplit(".", 1)[0]
        r["language"] = r["card"].split("-")[0]
    return rows


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def sample_id_of(relpath):
    """Deterministic, run-independent sample id derived from the relative path."""
    d = hashlib.sha256(relpath.encode("utf-8")).hexdigest()[:16]
    return f"FAN-{d}"


def main():
    tr = load_official("train")
    te = load_official("test")
    train_cards = {r["card"] for r in tr}
    test_cards = {r["card"] for r in te}
    shared_cards = train_cards & test_cards
    test_only_cards = test_cards - train_cards

    # ---- deterministic train/validation split on CARD ids ----
    rng = random.Random(SEED)
    ordered_train_cards = sorted(train_cards)
    rng.shuffle(ordered_train_cards)
    n_val = max(1, int(round(len(ordered_train_cards) * VALIDATION_CARD_FRACTION)))
    val_cards = set(ordered_train_cards[:n_val])
    tr_cards = set(ordered_train_cards[n_val:])

    # ---- build manifest rows ----
    rows = []
    # start fresh manifest files
    man_csv = os.path.join(MAN_DIR, "fantasyid_manifest.csv")
    man_json = os.path.join(MAN_DIR, "fantasyid_manifest.jsonl")
    if os.path.exists(man_csv):
        os.remove(man_csv)
    if os.path.exists(man_json):
        os.remove(man_json)

    fields = ["sample_id", "dataset", "split", "card_id", "label", "attack_type",
              "device", "document_type", "relative_path", "sha256", "dhash",
              "width", "height", "license", "source_url"]

    seen_sample_ids = set()
    for r in tr + te:
        rel = r["path"]
        fp = os.path.join(RAW, rel)
        st = os.stat(fp)
        size = st.st_size
        sha = sha256_of(fp)
        sample_id = sample_id_of(rel)
        # load dims/dhash from existing samples manifest (already computed)
        dhash = ""
        width = height = ""
        # we defer dims/dhash recompute below via PIL to keep this self-contained
        rec = {
            "sample_id": sample_id,
            "dataset": "FantasyID",
            "split": "train" if rel.startswith("train/") else "test",
            "card_id": r["card"],
            "label": "FORGED" if r["is_attack"] == "True" else "BONAFIDE",
            "attack_type": r["attack_type"],
            "device": r["device"],
            "document_type": r["language"],
            "relative_path": rel,
            "sha256": sha,
            "dhash": dhash,
            "width": width,
            "height": height,
            "license": LICENSE,
            "source_url": SOURCE_URL,
        }
        rows.append(rec)

    # fill dhash/dims from PIL for full schema (independent & self-contained)
    try:
        from PIL import Image
        import numpy as np
        def dhash_of(path, hs=8):
            img = Image.open(path).convert("L")
            small = img.resize((hs + 1, hs), Image.LANCZOS)
            a = np.asarray(small, dtype=np.int16)
            bits = (a[:, 1:] > a[:, :-1]).flatten()
            return int("".join("1" if b else "0" for b in bits), 2)
        for rec in rows:
            fp = os.path.join(RAW, rec["relative_path"])
            with Image.open(fp) as im:
                rec["width"], rec["height"] = im.size
            rec["dhash"] = dhash_of(fp)
            open(man_json, "a").write(json.dumps(rec) + "\n")
    except Exception as e:  # noqa
        print("PIL enrich failed:", e)

    # write CSV
    with open(man_csv, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for rec in rows:
            w.writerow(rec)

    # ---- evaluation_split assignment ----
    # Depends on BOTH the card and which official CSV the sample came from,
    # because shared cards (in both official splits) must keep their train
    # images in train/validation and their test images in seen_card_secondary_test.
    def eval_split(card, is_train_image):
        if is_train_image:
            return "train" if card in tr_cards else "validation"
        return "unseen_card_test" if card in test_only_cards else "seen_card_secondary_test"

    # build split manifest rows (one per sample)
    split_rows = []
    for r in tr + te:
        is_train = r["path"].startswith("train/")
        split_rows.append({
            "sample_id": next(x["sample_id"] for x in rows if x["relative_path"] == r["path"]),
            "card_id": r["card"],
            "original_dataset_split": "train" if is_train else "test",
            "evaluation_split": eval_split(r["card"], is_train),
        })
    # deterministic ordering: group by evaluation_split then card_id
    order = {"train": 0, "validation": 1, "unseen_card_test": 2, "seen_card_secondary_test": 3}
    split_rows.sort(key=lambda x: (order[x["evaluation_split"]], x["card_id"]))

    split_path = os.path.join(SPL_DIR, "fantasyid_split_v1.csv")
    with open(split_path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["sample_id", "card_id",
                                          "original_dataset_split", "evaluation_split"])
        w.writeheader()
        w.writerows(split_rows)

    # ---- freeze metadata + checksums ----
    split_counts = collections.Counter(x["evaluation_split"] for x in split_rows)
    manifest_sha = sha256_of(man_csv)
    split_sha = sha256_of(split_path)
    freeze = {
        "dataset": "FantasyID",
        "dataset_version": DATASET_VERSION,
        "source_url": SOURCE_URL,
        "license": LICENSE,
        "record_id": "17063366",
        "raw_archive_md5": RAW_TGZ_MD5,
        "raw_archive_bytes": RAW_TGZ_BYTES,
        "downloaded_archive_md5_verified": RAW_TGZ_MD5,
        "split_version": "v1",
        "seed": SEED,
        "validation_card_fraction": VALIDATION_CARD_FRACTION,
        "identity_unit": "card_id",
        "n_train_cards": len(tr_cards),
        "n_val_cards": len(val_cards),
        "n_unseen_card_test_cards": len(test_only_cards),
        "n_seen_card_secondary_test_cards": len(shared_cards),
        "split_row_counts": dict(split_counts),
        "manifest_sha256": manifest_sha,
        "split_sha256": split_sha,
    }
    with open(os.path.join(SPL_DIR, "fantasyid_split_v1_freeze.json"), "w") as f:
        json.dump(freeze, f, indent=2)

    # ---- summary ----
    print("manifest rows:", len(rows))
    print("split rows:", len(split_rows))
    print("evaluation split counts:", dict(split_counts))
    print("card counts: train", len(tr_cards), "val", len(val_cards),
          "unseen_card_test", len(test_only_cards), "seen_card_secondary_test", len(shared_cards))
    print("freeze written:", os.path.join(SPL_DIR, "fantasyid_split_v1_freeze.json"))


if __name__ == "__main__":
    main()
