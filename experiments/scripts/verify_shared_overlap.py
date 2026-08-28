"""Rigorous verification of the FantasyID shared-card train<->test overlap.

For every (card, device, split=train) record, finds the same-device record in
split=test (the README documents test/attack/digital_3/<device>/<card>.jpg as
"the same card with text modified" relative to train/bonafide). We compare:

  A. byte equality        = SHA-256 of file bytes identical
  B. SHA-256 equality     = same as A (exact-file identity)
  C. pixel-array equality = identical pixel arrays where dims match
  D. perceptual similarity= normalized cross-correlation + per-channel MAE
                            (computed on a subsample of pixels for speed)
  E. document/card identity = same card_id (the dataset's identity label)

Runs in small batches and appends results to a JSONL so interruptions do not
lose progress. No model training.
"""
import csv, hashlib, json, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "data", "raw", "FantasyID")
OUT = os.path.join(ROOT, "data", "manifests", "shared_overlap_check.jsonl")

# Build (card,device) -> split rec from the official CSVs (authoritative)
by = {}
for split in ("train", "test"):
    with open(os.path.join(RAW, f"{split}.csv")) as f:
        for r in csv.DictReader(f):
            device = next((x for x in r["path"].split("/")
                           if x in ("huawei", "iphone15pro", "iphone15", "scan")), "unknown")
            key = (r["path"].split("/")[-1].rsplit(".", 1)[0], device)
            by.setdefault(key, {})[split] = {
                "path": r["path"], "is_attack": r["is_attack"],
                "attack_type": r["attack_type"], "device": device,
            }

shared_keys = [k for k, v in by.items() if "train" in v and "test" in v]
print("shared (card,device) keys:", len(shared_keys))

# already-done keys (resume support)
done = set()
if os.path.exists(OUT):
    with open(OUT) as f:
        for line in f:
            done.add(json.loads(line)["key"])


def sha256p(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def load_subsample(r, n=300_000, seed=0):
    with Image.open(os.path.join(RAW, r["path"])) as im:
        arr = np.asarray(im.convert("RGB"), dtype=np.int16)
    h, w, _ = arr.shape
    if h * w <= n:
        idx_y, idx_x = np.indices((h, w)).reshape(2, -1) if False else \
            np.mgrid[0:h, 0:w].reshape(2, -1)
    else:
        rng = np.random.default_rng(seed)
        flat = rng.choice(h * w, size=n, replace=False)
        idx_y, idx_x = divmod(flat, w)
    return arr[idx_y, idx_x], h, w


rows = []
remaining = [k for k in shared_keys if k not in done]
print("remaining to compute:", len(remaining))
for key in remaining:
    card, device = key
    tr, te = by[key]["train"], by[key]["test"]
    pa = os.path.join(RAW, tr["path"])
    pb = os.path.join(RAW, te["path"])
    rec = {"key": f"{card}::{device}", "card_id": card, "device": device,
           "train_path": tr["path"], "test_path": te["path"],
           "train_label": "FORGED" if tr["is_attack"] == "True" else "BONAFIDE",
           "train_attack": tr["attack_type"],
           "test_label": "FORGED" if te["is_attack"] == "True" else "BONAFIDE",
           "test_attack": te["attack_type"]}
    sha_eq = sha256p(pa) == sha256p(pb)
    rec["sha_equal"] = sha_eq
    try:
        a, h, w = load_subsample(tr)
        b, h2, w2 = load_subsample(te)
        rec["train_dims"] = [h, w]
        rec["test_dims"] = [h2, w2]
        if a.shape == b.shape and (h, w) == (h2, w2):
            rec["dims_equal"] = True
            # pixel-array equality over the subsample (exact check on subsample)
            rec["pixel_eq_subsample"] = bool(np.array_equal(a, b))
            ac = a.astype(float) - a.mean()
            bc = b.astype(float) - b.mean()
            denom = np.linalg.norm(ac) * np.linalg.norm(bc)
            rec["corr"] = float((ac.ravel() @ bc.ravel()) / denom) if denom > 0 else 0.0
            rec["mae"] = float(np.abs(a - b).mean())
        else:
            rec["dims_equal"] = False
    except Exception as e:  # noqa: BLE001
        rec["error"] = str(e)
    with open(OUT, "a") as f:
        f.write(json.dumps(rec) + "\n")
    rows.append(rec)

print("computed this run:", len(rows))
print("total rows now:", len(done) + len(rows))
