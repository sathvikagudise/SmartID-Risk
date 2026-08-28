"""Full pairwise content map for representative shared cards.

For each chosen shared card, compute every cross-image pair's
normalized correlation + SHA equality across all its variants:
  - train/bonafide/<dev>
  - train/attack/digital_1/<dev>
  - train/attack/digital_2/<dev>
  - test/attack/digital_3/<dev>
This reveals the TRUE content relationship (independent of filenames/dHash).
No training.
"""
import json, os, itertools
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "data", "raw", "FantasyID")
CARDS = ["arabic-003_03", "ukraine-NF-1084", "usa-NF-1004", "netherland-flickr_F_26297818201_09eab93588_k"]

DEVICES = ("huawei", "iphone15pro", "iphone15", "scan")


def load(path):
    with Image.open(os.path.join(RAW, path)) as im:
        arr = np.asarray(im.convert("RGB"), dtype=np.int16)
    h, w, _ = arr.shape
    rng = np.random.default_rng(hash(path) % (2 ** 32))
    flat = rng.choice(h * w, size=min(400_000, h * w), replace=False)
    return arr[divmod(flat, w)], h, w


def corr(a, b):
    ac = a.astype(float) - a.mean()
    bc = b.astype(float) - b.mean()
    d = np.linalg.norm(ac) * np.linalg.norm(bc)
    return float(ac.ravel() @ bc.ravel() / d) if d > 0 else 0.0


# collect all files for the chosen cards from the official CSVs
files = []
for split in ("train", "test"):
    with open(os.path.join(RAW, f"{split}.csv")) as f:
        for line in f:
            p = line.split(",")[0].strip()
            for c in CARDS:
                if c in p:
                    files.append((split, p))
                    break

# group by card
from collections import defaultdict
bycard = defaultdict(list)
for split, p in files:
    parts = p.split("/")
    card = parts[-1].rsplit(".", 1)[0]
    bycard[card].append((split, p))

for card, lst in sorted(bycard.items()):
    print("\n" + "=" * 100)
    print("CARD:", card)
    lst = sorted(set(lst))
    mats = []
    for (s1, p1), (s2, p2) in itertools.combinations(lst, 2):
        a, h, w = load(p1)
        b, h2, w2 = load(p2)
        if (h, w) != (h2, w2):
            rel = f"DIMS-differ ({h}x{w} vs {h2}x{w2})"
        else:
            c = corr(a, b)
            rel = f"corr={c:.3f}"
        short = lambda p: "/".join(p.split("/")[2:]) if p.split("/")[1] == "bonafide" or "attack" in p else p
        print(f"   {s1:5s}/{p1.split('/')[-2]:11s}/{p1.split('/')[-1].split('_')[0]:40s}  <->  {rel}")
PY