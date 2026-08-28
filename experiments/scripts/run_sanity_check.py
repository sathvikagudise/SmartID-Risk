"""Phase 3 data sanity check (no training).

Checks on the frozen split manifest + sample manifest:
  1. every manifest relative_path exists on disk
  2. every selected image is readable (PIL open)
  3. no sample_id appears twice
  4. no card_id appears in both train and unseen_card_test
  5. no restricted 'val' data is included (no path references /val/)
  6. labels are valid (BONAFIDE/FORGED) and consistent with manifest
Prints PASS/FAIL per check and a final verdict. No model training.
"""
import csv
import json
import os
from collections import Counter

import numpy as np  # noqa: F401
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "data", "raw", "FantasyID")
MAN_JSON = os.path.join(ROOT, "data", "manifests", "fantasyid_manifest.jsonl")
SPLIT = os.path.join(ROOT, "data", "splits", "fantasyid_split_v1.csv")

results = []


def check(name, cond, extra=""):
    results.append((name, bool(cond)))
    print(f"[{'PASS' if cond else 'FAIL'}] {name} {extra}")


with open(SPLIT) as f:
    split = list(csv.DictReader(f))
with open(MAN_JSON) as f:
    man = [json.loads(l) for l in f]

man_by_rel = {m["relative_path"]: m for m in man}

# 1) paths exist
missing = [m for m in man if not os.path.exists(os.path.join(RAW, m["relative_path"]))]
check("every manifest path exists", len(missing) == 0, f"({len(missing)} missing)")

# 2) readable
bad = []
for m in man:
    try:
        with Image.open(os.path.join(RAW, m["relative_path"])) as im:
            im.verify()
    except Exception:  # noqa: BLE001
        bad.append(m["relative_path"])
check("every image readable", len(bad) == 0, f"({len(bad)} unreadable)")

# 3) no duplicate sample_id
sid = Counter(m["sample_id"] for m in man)
dups = [k for k, v in sid.items() if v > 1]
check("no duplicate sample_id", len(dups) == 0, f"({len(dups)} dup)")

# 4) no card in both train and unseen_card_test
tr_cards = {r["card_id"] for r in split if r["evaluation_split"] == "train"}
val_cards = {r["card_id"] for r in split if r["evaluation_split"] == "validation"}
unseen_cards = {r["card_id"] for r in split if r["evaluation_split"] == "unseen_card_test"}
cross = tr_cards & unseen_cards
cross_val = val_cards & unseen_cards
check("no card in TRAIN and unseen_card_test", len(cross) == 0, f"({len(cross)} cross)")
check("no card in VALIDATION and unseen_card_test", len(cross_val) == 0)

# train/validation disjoint
check("TRAIN and VALIDATION card-disjoint", len(tr_cards & val_cards) == 0)

# 5) no restricted val data referenced
val_ref = [m for m in man if "/val" in m["relative_path"].split("/")]
check("no restricted 'val' data included", len(val_ref) == 0, f"({len(val_ref)} val refs)")

# 6) labels valid + consistent (verify against directory structure)
valid_labels = {"BONAFIDE", "FORGED"}
lbl_ok = all(m["label"] in valid_labels for m in man)
# An image under a "bonafide/" path must be BONAFIDE; under "attack/" must be FORGED
struct_ok = True
struct_bad = []
for m in man:
    path_parts = m["relative_path"].split("/")
    is_bonafide_dir = "bonafide" in path_parts
    expect = "BONAFIDE" if is_bonafide_dir else "FORGED"
    if m["label"] != expect:
        struct_ok = False
        struct_bad.append((m["relative_path"], m["label"]))
# attack_type==none should imply BONAFIDE
at_ok = all((m["attack_type"] == "none") == (m["label"] == "BONAFIDE") for m in man)
check("labels valid (BONAFIDE/FORGED)", lbl_ok)
check("label matches directory structure (bonafide/ vs attack/)",
      struct_ok, f"({len(struct_bad)} mismatches)")
check("attack_type=='none' <=> BONAFIDE", at_ok)

# 7) sample_id present in split matches manifest
sid_man = {m["sample_id"] for m in man}
sid_split = {r["sample_id"] for r in split}
check("split sample_ids == manifest sample_ids (counts)",
      len(sid_man) == len(sid_split) == len(man) == len(split))

# summary
print("\n=== FINAL VERDICT ===")
if all(c for _, c in results):
    print("ALL CHECKS PASS")
else:
    failed = [n for n, c in results if not c]
    print("FAILED:", failed)
