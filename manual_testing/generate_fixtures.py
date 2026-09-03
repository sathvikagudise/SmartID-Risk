"""Synthetic manual-testing fixture generator for SmartID-Risk.

Generates clearly synthetic DEMO identity documents and synthetic (cartoon) selfies
into manual_testing/cases/. This is a TEST-FIXTURE GENERATOR ONLY.

- Produces 100% synthetic, fictional material. NOT valid identification.
- Uses only local drawing (Pillow). Never downloads images.
- Deterministic via a fixed seed for reproducibility.
- Never accesses private user data.

Usage:
    python manual_testing/generate_fixtures.py [--seed 7] [--out manual_testing/cases]

Requires: Pillow (and optionally NumPy for the degraded case).
"""

import argparse
import math
import os
import random

from PIL import Image, ImageDraw, ImageFilter, ImageFont

# --------------------------------------------------------------------------- #
# Synthetic identities (completely fictional)
# --------------------------------------------------------------------------- #
IDENTITIES = {
    "alpha": {
        "name": "Adam Demo Alpha",
        "dob": "1995-04-12",
        "id": "DEMO-0001-TEST",
        "address": "123 Synthetic Street",
        "city": "Demo City",
        "nationality": "DEMO",
        "expiry": "2030-12-31",
        "avatar": {
            "skin": (222, 184, 135),
            "hair": (60, 44, 34),
            "eye": (40, 80, 140),
            "shirt": (70, 120, 180),
        },
    },
    "beta": {
        "name": "Bella Demo Beta",
        "dob": "1992-08-03",
        "id": "DEMO-0002-TEST",
        "address": "456 Fabricated Avenue",
        "city": "Fictional Town",
        "nationality": "DEMO",
        "expiry": "2031-05-31",
        "avatar": {
            "skin": (224, 168, 122),
            "hair": (90, 50, 20),
            "eye": (80, 120, 60),
            "shirt": (180, 90, 110),
        },
    },
    "gamma": {
        "name": "Casper Demo Gamma",
        "dob": "1988-11-25",
        "id": "DEMO-0003-TEST",
        "address": "789 Madeup Road",
        "city": "Testville",
        "nationality": "DEMO",
        "expiry": "2032-01-31",
        "avatar": {
            "skin": (210, 178, 130),
            "hair": (30, 30, 40),
            "eye": (100, 60, 60),
            "shirt": (60, 130, 90),
        },
    },
}

# Layout sizes
DOC_W, DOC_H = 1200, 750
SELFIE_SIZE = 640


def _font(size, bold=False):
    """Return a TTF font (Arial on Windows), falling back to default bitmap."""
    path = r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf"
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


# --------------------------------------------------------------------------- #
# Synthetic face avatar (clearly artificial cartoon composite)
# --------------------------------------------------------------------------- #
def _identity_seed(name):
    """Deterministic seed derived from the identity name so the SAME synthetic
    avatar geometry is produced for a given identity (document portrait and selfie)."""
    return sum(ord(c) for c in name) * 7919 % (10**6)


def draw_avatar(size, identity, seed, degraded=False, lighting_offset=0):
    """Draw an original, clearly synthetic cartoon avatar face.

    This is explicitly NOT a real person. It is a stylised composite of primitive
    shapes. Face-recognition algorithms may or may not detect it; that is expected.
    The returned geometry is deterministic for a given identity name.
    """
    pal = identity["avatar"]
    rng = random.Random(_identity_seed(identity["name"]))
    img = Image.new("RGB", (size, size), (pal["shirt"][0] // 1, 245, 245))
    d = ImageDraw.Draw(img)

    cx = size * 0.5
    cy = size * 0.56
    rad = size * 0.30

    # Background
    base = pal["shirt"][0]
    d.rectangle([0, 0, size, size], fill=(base - 30 if base > 30 else 0, 232, 236))

    # Hair (behind head)
    d.ellipse([cx - rad * 1.12, cy - rad * 1.22, cx + rad * 1.12, cy + rad * 0.85],
              fill=pal["hair"])

    # Head (face oval) with slight deterministic tilt via lighting
    face_img = ImageDraw.Draw(img)
    face_img.ellipse([cx - rad, cy - rad * 1.05, cx + rad, cy + rad * 1.05],
                     fill=pal["skin"])
    # Chin
    face_img.ellipse([cx - rad * 0.9, cy - rad * 0.6, cx + rad * 0.9, cy + rad * 1.15],
                     fill=pal["skin"])

    # Eyes
    eye_r = size * 0.028
    for sgn in (-1, 1):
        ex = cx + sgn * rad * 0.42
        ey = cy - rad * 0.12
        face_img.ellipse([ex - eye_r, ey - eye_r, ex + eye_r, ey + eye_r],
                         fill=(255, 255, 255))
        pupil_r = eye_r * 0.55
        face_img.ellipse([ex - pupil_r, ey - pupil_r, ex + pupil_r, ey + pupil_r],
                         fill=pal["eye"])

    # Nose
    face_img.line([cx, cy - rad * 0.02, cx, cy + rad * 0.22], fill=(150, 110, 80),
                  width=max(3, size // 160))
    # Mouth
    face_img.arc([cx - rad * 0.3, cy + rad * 0.28, cx + rad * 0.3, cy + rad * 0.62],
                 0, 180, fill=(140, 80, 80), width=max(3, size // 160))

    # Eyebrows
    for sgn in (-1, 1):
        ex = cx + sgn * rad * 0.42
        face_img.line([ex - rad * 0.25, cy - rad * 0.38,
                       ex + rad * 0.25, cy - rad * 0.30],
                      fill=pal["hair"], width=max(3, size // 150))

    # Shirt / shoulders at bottom
    d.rectangle([0, int(size * 0.78), size, size], fill=(pal["shirt"][0],
                                                         pal["shirt"][1],
                                                         pal["shirt"][2]))
    # Collar
    d.polygon([(cx - size * 0.12, size * 0.78),
               (cx, size * 0.92),
               (cx + size * 0.12, size * 0.78)], fill=(255, 255, 255))

    # Lighting variation for case 02 selfie
    if lighting_offset:
        arr = img.convert("RGB")
        overlay = Image.new("RGB", arr.size, (255 if lighting_offset > 0 else 0,
                                               255 if lighting_offset > 0 else 0,
                                               255 if lighting_offset > 0 else 0))
        img = Image.blend(arr, overlay, abs(lighting_offset))

    if degraded:
        img = img.filter(ImageFilter.GaussianBlur(radius=2))
        arr = img.convert("L")
        img = arr.convert("RGB")

    return img


# --------------------------------------------------------------------------- #
# Synthetic DEMO identity document
# --------------------------------------------------------------------------- #
def draw_document(identity, seed, degraded=False):
    """Draw an original fictional DEMO ID card. Clearly marked, not a real ID."""
    rng = random.Random(seed)
    pal = identity["avatar"]

    # Card background (original design)
    bg = (239, 241, 246)
    img = Image.new("RGB", (DOC_W, DOC_H), bg)
    d = ImageDraw.Draw(img)

    # Decorative left band + geometric security-like shapes (original, generic)
    d.rectangle([0, 0, 300, DOC_H], fill=(36, 70, 120))
    d.ellipse([-120, -80, 200, 240], fill=(44, 86, 145))
    d.ellipse([-60, 520, 240, 820], fill=(30, 58, 100))

    # Fictional authority
    f_name = _font(40, bold=True)
    f_big = _font(90, bold=True)
    f_mid = _font(30, bold=True)
    f_lbl = _font(26)
    f_val = _font(30)

    d.text((360, 40), "SMARTID DEMO AUTHORITY", font=f_name, fill=(36, 70, 120))
    d.text((360, 92), "SYNTHETIC TEST DOCUMENT", font=_font(26),
           fill=(120, 60, 30))

    # Prominent DEMO ID
    d.rounded_rectangle([360, 130, 1000, 220], radius=14, fill=(217, 30, 45))
    d.text((390, 140), "DEMO ID", font=f_big, fill=(255, 255, 255))
    d.text((360, 238), "NOT VALID IDENTIFICATION", font=f_mid, fill=(217, 30, 45))

    # Fields (left column with values)
    fields = [
        ("Name", identity["name"]),
        ("Date of Birth", identity["dob"]),
        ("ID No.", identity["id"]),
        ("Address", identity["address"]),
        ("City", identity["city"]),
        ("Nationality", identity["nationality"]),
        ("Expiry", identity["expiry"]),
    ]
    y = 300
    for label, value in fields:
        d.text((360, y), label, font=f_lbl, fill=(90, 96, 108))
        d.text((360, y + 28), value, font=f_val, fill=(20, 22, 28))
        y += 62

    # Portrait area (right) containing this identity's synthetic avatar
    pw, ph = 340, 400
    px, py = DOC_W - pw - 40, 300
    portrait = draw_avatar(380, identity, _identity_seed(identity["name"])).resize((pw, ph))
    img.paste(portrait, (px, py))
    d.rectangle([px - 6, py - 6, px + pw + 6, py + ph + 6], outline=(150, 156, 170), width=3)
    d.text((px, py + ph + 12), "DEMO PORTRAIT", font=_font(20), fill=(120, 60, 30))

    # Barcode-like strip (original)
    for i in range(0, 520, 7):
        w = rng.randint(2, 6)
        h = 46
        d.rectangle([DOC_W - i - w, DOC_H - 78, DOC_W - i, DOC_H - 78 + h],
                    fill=(35, 38, 44))

    # Bottom cartouche
    d.rounded_rectangle([360, DOC_H - 88, 820, DOC_H - 40], radius=10,
                        fill=(217, 30, 45))
    d.text((376, DOC_H - 78), "SYNTHETIC TEST DOCUMENT — NOT VALID IDENTIFICATION",
           font=_font(22, bold=True), fill=(255, 255, 255))

    if degraded:
        # Mild blur + reduced contrast (original visual condition, not forgery)
        img = img.filter(ImageFilter.GaussianBlur(radius=1.4))
        arr = img.convert("L")
        img = arr.convert("RGB")

    return img


# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "cases"))
    args = ap.parse_args()
    seed = args.seed
    rng = random.Random(seed)

    cases = {
        # case_01: baseline — Alpha document + Alpha selfie (matching, clear)
        "case_01": {
            "identity": "alpha",
            "doc_degraded": False,
            "selfie_degraded": False,
            "selfie_identity": "alpha",
            "selfie_lighting": 0.0,
        },
        # case_02: degraded quality — Beta document (blur/contrast) + Beta selfie
        "case_02": {
            "identity": "beta",
            "doc_degraded": True,
            "selfie_degraded": True,
            "selfie_identity": "beta",
            "selfie_lighting": -0.25,
        },
        # case_03: identity mismatch — Alpha document + Beta selfie
        "case_03": {
            "identity": "alpha",
            "doc_degraded": False,
            "selfie_degraded": False,
            "selfie_identity": "beta",
            "selfie_lighting": 0.0,
        },
    }

    created = []
    for case, cfg in cases.items():
        case_dir = os.path.join(args.out, case)
        os.makedirs(case_dir, exist_ok=True)

        doc_id = IDENTITIES[cfg["identity"]]
        selfie_id = IDENTITIES[cfg["selfie_identity"]]

        doc = draw_document(doc_id, seed=rng.randint(0, 10**6),
                            degraded=cfg["doc_degraded"])
        doc_path = os.path.join(case_dir, "document.png")
        doc.save(doc_path)
        created.append(doc_path)

        selfie = draw_avatar(SELFIE_SIZE, selfie_id,
                             seed=_identity_seed(selfie_id["name"]),
                             degraded=cfg["selfie_degraded"],
                             lighting_offset=cfg["selfie_lighting"])
        selfie_path = os.path.join(case_dir, "selfie.png")
        selfie.save(selfie_path)
        created.append(selfie_path)

        print(f"{case}: document={os.path.basename(doc_path)} "
              f"selfie={os.path.basename(selfie_path)}")

    print(f"\nGenerated {len(created)} files.")


if __name__ == "__main__":
    main()
