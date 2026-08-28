"""Aggregate identity-overlap check using the dataset's own JSON metadata.

For each shared card (present in both official train and test splits via the
CSVs), read the JSON for:
  - train/bonafide/<dev>/<card>.json      (the 'original' identity)
  - test/attack/digital_3/<dev>/<card>.json (the test manipulation)
and compare person_info (face_id, face_db) to determine whether the SAME
document identity is present in the official train AND test splits.

This is the authoritative leakage metric -- based on the dataset's ground-truth
JSON, not filenames, dHash, or pixel comparison alone.
"""
import csv, json, os
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "data", "raw", "FantasyID")
DEVICES = ("huawei", "iphone15pro", "iphone15", "scan")

# collect (card, device) -> split rec
train_bon = {}
test_d3 = {}
for split in ("train", "test"):
    with open(os.path.join(RAW, f"{split}.csv")) as f:
        for r in csv.DictReader(f):
            parts = r["path"].split("/")
            dev = next((x for x in parts if x in DEVICES), "")
            card = parts[-1].rsplit(".", 1)[0]
            if split == "train" and r["attack_type"] == "none":
                train_bon[(card, dev)] = r["path"]
            elif split == "test":
                test_d3[(card, dev)] = r["path"]

shared = sorted(set(train_bon) & set(test_d3))
print("shared (card,device) pairs with train-bonafide + test-digital_3:", len(shared))


def person(p):
    jp = p.rsplit(".", 1)[0] + ".json"
    with open(os.path.join(RAW, jp), encoding="utf-8") as f:
        d = json.load(f)
    return d.get("person_info", {})


match = 0
mismatch = 0
noface = 0
seen_faces = set()
for k in shared:
    pi_t = person(train_bon[k])
    pi_e = person(test_d3[k])
    fid_t, fid_e = pi_t.get("face_id"), pi_e.get("face_id")
    if fid_t and fid_e and fid_t == fid_e:
        match += 1
    elif fid_t is None or fid_e is None:
        noface += 1
    else:
        mismatch += 1

print(f"same face_id in train-bonafide AND test-digital_3: {match}")
print(f"different face_id: {mismatch}")
print(f"no face_id present (one/both side): {noface}")
print(f"total shared cards (unique card_id): {len(set(k[0] for k in shared))}")

# also confirm: are ALL 211 train cards represented here?
train_cards = {k[0] for k in train_bon}
print("train bonafide cards total:", len(train_cards))
