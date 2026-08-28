"""Precise shared-card comparison: train-BONAFIDE <-> test-digital_3 (same device).

Fixes multi-row handling: train.csv has 3 rows per (card,device) -- one BONAFIDE
(bonafide/) and two FORGED (digital_1/, digital_2/). test.csv has FORGED
(digital_3/) per (card,device). We compare the README-documented "same card"
pair: train/bonafide/<device>/<card>.jpg vs test/attack/digital_3/<device>/<card>.jpg.
"""
import csv, hashlib, json, os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "data", "raw", "FantasyID")
OUT = os.path.join(ROOT, "data", "manifests", "shared_card_bonafide_vs_digital3.jsonl")
DOC = {
    "dataset": "FantasyID",
    "source": "https://zenodo.org/records/17063366",
    "method": "official train.csv/test.csv; compare train/bonafide/<dev>/<card>.jpg "
              "vs test/attack/digital_3/<dev>/<card>.jpg (README: 'same card with text modified')",
}

DEVICES = ("huawei", "iphone15pro", "iphone15", "scan")
bycard = {}  # card_id -> {device -> {"bonafide": rec, "digital3": rec}}

for split in ("train", "test"):
    with open(os.path.join(RAW, f"{split}.csv")) as f:
        for r in csv.DictReader(f):
            parts = r["path"].split("/")
            device = next((x for x in parts if x in DEVICES), "unknown")
            fname = parts[-1]
            card = fname.rsplit(".", 1)[0]
            rec = {"path": r["path"], "is_attack": r["is_attack"],
                   "attack_type": r["attack_type"], "device": device, "split": split}
            bycard.setdefault(card, {}).setdefault(device, {})
            if split == "train":
                # only the bonafide row (attack_type none) is the 'original'
                if r["attack_type"] == "none":
                    bycard[card][device]["bonafide"] = rec
            else:
                # test attack digital_3 (attack_type text)
                bycard[card][device]["digital3"] = rec


def sha256p(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while True:
            b = f.read(1 << 20)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def subsample(r, n=300_000):
    with Image.open(os.path.join(RAW, r["path"])) as im:
        arr = np.asarray(im.convert("RGB"), dtype=np.int16)
    h, w, _ = arr.shape
    rng = np.random.default_rng(hash(r["path"]) % (2 ** 32))
    flat = rng.choice(h * w, size=min(n, h * w), replace=False)
    return arr[divmod(flat, w)], h, w


done = set()
if os.path.exists(OUT):
    with open(OUT) as f:
        for line in f:
            done.add(json.loads(line)["key"])

rows = []
for card, devd in bycard.items():
    for device, recd in devd.items():
        if "bonafide" not in recd or "digital3" not in recd:
            continue
        key = f"{card}::{device}"
        if key in done:
            continue
        bon, d3 = recd["bonafide"], recd["digital3"]
        pa, pb = os.path.join(RAW, bon["path"]), os.path.join(RAW, d3["path"])
        r = {"key": key, "card_id": card, "device": device,
             "bonafide_path": bon["path"], "digital3_path": d3["path"],
             "bonafide_label": "BONAFIDE", "digital3_label": "FORGED",
             "digital3_attack": d3["attack_type"],
             "sha_equal": sha256p(pa) == sha256p(pb)}
        try:
            a, h, w = subsample(bon)
            b, h2, w2 = subsample(d3)
            r["bonafide_dims"] = [h, w]
            r["digital3_dims"] = [h2, w2]
            if (h, w) == (h2, w2) and a.shape == b.shape:
                r["dims_equal"] = True
                r["pixel_eq_subsample"] = bool(np.array_equal(a, b))
                ac = a.astype(float) - a.mean()
                bc = b.astype(float) - b.mean()
                denom = np.linalg.norm(ac) * np.linalg.norm(bc)
                r["corr"] = float(ac.ravel() @ bc.ravel() / denom) if denom > 0 else 0.0
                r["mae"] = float(np.abs(a - b).mean())
            else:
                r["dims_equal"] = False
        except Exception as e:  # noqa: BLE001
            r["error"] = str(e)
        with open(OUT, "a") as f:
            f.write(json.dumps(r) + "\n")
        rows.append(r)

print("computed this run:", len(rows))
print("total:", len(done) + len(rows))
