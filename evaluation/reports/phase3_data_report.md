# Phase 3 — Data, Environment & Reproducibility Preparation

**Project:** AI-Powered Identity Fraud & Merchant Onboarding Risk Detection (SmartID)
**Phase 3 scope:** Dataset acquisition, verification, provenance, leakage analysis, and
leak-safe freeze-split. **No model training was performed. The production SmartID
inference pipeline was untouched. No accuracy claims are made.**

Dataset: **FantasyID** (Zenodo record `17063366`, DOI `10.34777/c966-nn94`, CC-BY-4.0).
Paper: arXiv 2507.20808 (IJCB 2025); Project: https://www.idiap.ch/paper/fantasyid/

---

## 1. Exact FantasyID dataset composition (open CC-BY-4.0 record 17063366)

Authoritative sample set = the images referenced by the official `train.csv` and `test.csv`
(both released open; the bundled README states train/ and test/ images are CC-4.0).

| Aspect | TRAIN (official train.csv) | TEST (official test.csv) |
|---|---|---|
| Images | **1899** | **1385** |
| Card IDs (identity unit) | **211** | **362** |
| Bonafide | 633 | 300 |
| Forged | 1266 | 1085 |
| Attack types | `none` 633, `face_text` 1266 | `none` 300, `face` 150, `text` 935 |
| Devices | huawei 633, iphone15pro 633, scan 633 | huawei 461, scan 462, iphone15pro 262, iphone15 200 |
| Languages (doc types) | 10 | 13 |

- **Total images:** 3284 (all JPEG; all readable; 0 corrupt). Every image has a
  corresponding `.json` with ground-truth `person_info` (face_id, face_db) and
  per-field text content/bboxes (the dataset's own identity + manipulation labels).
- **Formats:** 100% JPEG. **Resolutions:** 777 distinct, all ~1244–3239 px (document captures).
- **Exact duplicates (byte/SHA):** 0. Multi-device captures of the same card are
  near-duplicates grouped by `card_id`.

> Note on dataset documentation: the project page/README describe "train-val = 786 bonafide +
> 1572 manipulated (2358)". The open `train.csv` contains 633 bonafide + 1266 forged (1899);
> the remaining 153 bonafide + 306 forged (459) live in the **restricted `FantasyID-val`
> record (17063494)**, which is under a **non-commercial academic license** and is NOT included
> here. 633+153=786 and 1266+306=1572 reconcile exactly with the documentation.

## 2. Exact card-level overlap between official train and test

| Card set | Count | Meaning |
|---|---|---|
| Train-only | **0** | every official-train card also appears in official test |
| Test-only | **151** | cards in test but never in train (genuinely unseen documents) |
| Shared | **211** | the same card identity appears in BOTH official splits |

**Shared cards are the identity-overlap between the official train and test splits.**

### Rigorous overlap verification (NOT dHash alone)
For all **633 shared (card, device) pairs = 211 cards**, comparing
`train/bonafide/<dev>/<card>` vs `test/attack/digital_3/<dev>/<card>`:

| Check | Result |
|---|---|
| (A/B) byte & SHA-256 equality | 0 / 633 identical files (they are distinct images) |
| (C) pixel-array / dimensions | 633/633 same dimensions; 0 pixel-identical |
| (D) perceptual corr (subsampled) | mean ≈ 0.05 (text-reinpainted image ≠ untouched original) |
| (E) **document identity (JSON `face_id`)** | **633/633 share the SAME `face_id` between train & test** |

The decisive evidence is **(E): the dataset's own ground-truth JSON metadata** records the
same `person_info.face_id` (e.g. `003_03`) and the same field values (same name/DOB) in the
train-bonafide JSON and the test-digital_3 JSON. `train/attack/digital_1`, `digital_2`, and
`test/attack/digital_3` all carry the identical identity for every one of the 211 shared cards.
This proves **document/card-identity reuse across the official train/test split** independent of
filenames, dHash, or pixel comparison.

## 3. Exact unseen-card test size (clean held-out candidate)

Name used here (never "official FantasyID test set"): **"FantasyID unseen-card held-out subset"**.

| Aspect | Value |
|---|---|
| Card IDs | **151** |
| Images | **752** |
| Bonafide | 300 |
| Forged | 452 |
| Forged attack types | `face` 150, `text` 302 |
| Devices | huawei 250, scan 251, iphone15 200, iphone15pro 51 |
| Languages | 13 (netherland 186, singapore 168, chinese2 245, +10 more) |

These 151 card identities **never appear anywhere in the official train split**, so they are
the only leak-free out-of-distribution (unseen-document) test material.

## 4. Design of final data splits (frozen)

Split unit = **card_id** (the dataset's own document/person identity). A card (and all its
bonafide + forged device images) is placed wholly into one partition.

| Evaluation split | Rows | Cards | Source in official data | Role |
|---|---|---|---|---|
| `train` | **1521** | 169 | subset of official train.csv | model training |
| `validation` | **378** | 42 | subset of official train.csv (card-disjoint) | tuning / early stop / threshold |
| `unseen_card_test` | **752** | 151 | test-only card identities | **PRIMARY held-out test (no training identity)** |
| `seen_card_secondary_test` | **633** | 211 | shared-card test images (digital_3) | clearly-labeled seen-card eval; NOT a primary test |

**Construction:** official train.csv cards (211) are split deterministically (seed 42, 20% =
42 cards to validation, 169 to train) — no card in both. Official test.csv cards are split by
identity: 151 test-only → `unseen_card_test`; 211 shared → `seen_card_secondary_test`.
Because the shared cards' train-*images* stay in train/validation and only their test-*images*
go to `seen_card_secondary_test`, **no card/document identity crosses `train`/`validation` and
`unseen_card_test`** — verified by the sanity check.

**Freeze:** `data/splits/fantasyid_split_v1.csv` + `fantasyid_split_v1_freeze.json`
(seed=42, split_version=v1, dataset_version=1.0, manifest_sha256, split_sha256, cardinalities).
Deterministic and fully reproducible.

## 5. Are the 211 shared cards leakage or intentional? — **INTENTIONAL**

Per the official README and project page, `test/attack/digital_3` is documented as **"the same
card (design) as the training set but method to generate texts is different"** — a finetuned
TextDiffuser2 text attack on cards whose design was seen in training. This is the dataset's
**deliberate "unseen-attack / seen-domain" evaluation protocol** (Test condition: seen attack type
changes while document design stays the same). It is **not a bug**.

**Conclusion (careful, evidence-based):** The overlap is an **intentional dataset design for
manipulation-generalization evaluation** (options B/C), proven via (a) the README's explicit
"same card, text modified" example and (b) identical JSON `face_id` across train/test. It is
genuine **document-identity overlap nonetheless**, and **per our requirement we will NOT use any
shared-card sample as an unseen-document generalization test.** Such samples are quarantined to
`seen_card_secondary_test` and excluded from the primary held-out metric.

## 6. License verification (official sources only)

| Item | License / Status | Evidence |
|---|---|---|
| Dataset record (`17063366`) | **cc-by-4.0**, open access | Zenodo API `license.id="cc-by-4.0"`, `access_right="open"` |
| Archive file | open; **md5 `5a6e608762f640db026ac122b4400a72`** | Zenodo `files[].checksum` — **matches our downloaded+verified file exactly** |
| train/ and test/ **images** | CC-BY-4.0 (commercial OK) | Bundled README: "All images in train and test folder are released under CC 4.0"; project page abstract: "publicly available (**including commercial use**)" |
| **val/ images** | **non-commercial academic** (HQ-WMCA-style), restricted | Bundled README; record `17063494` `access_right="restricted"`, no CC license |
| Paper | arXiv (open), IEEE IJCB 2025 | — |
| Website template | CC-BY-SA-4.0 (website code only, not data) | project page footer |

- **Commercial-use permission:** yes (train/test = CC-BY-4.0; explicitly "including commercial use").
- **Derivative models:** permitted under CC-BY-4.0 (attribution required).
- **Redistribution:** permitted with attribution (CC-BY-4.0); do NOT redistribute the restricted val.
- **Do not use:** restricted `FantasyID-val`, and it is absent from `data/`.
- Faces in the dataset come from permissive-license sources (AMFD, Face London, HQ-WMCA, Flickr) as
  stated by the authors; textual data is fictional.
- **No inference from the paper/GitHub license** was used for the dataset license — the dataset
  license comes only from the official Zenodo record + bundled README.

## 7. Storage requirements

| Item | Size |
|---|---|
| C: free disk (now) | **13.5 GB** |
| raw tgz archive | 2.55 GB |
| extracted raw (data/raw/FantasyID) | 2.57 GB |
| raw total | **5.13 GB** |
| manifests (data/manifests + splits) | ~0.004 GB |
| projected processed cache (resized JPEG) | ~0.2–0.5 GB |
| checkpoints (per model) | ~0.1–0.3 GB |
| **Free after storing raw** | **8.4 GB** |

**Verdict:** the current FantasyID dataset **safely fits locally** (8.4 GB headroom for
processing + checkpoints). **Adding further datasets (MIDV-2020 ≈124 GB, LFW/CPLFW, AIForge-Doc,
OULU-NPU) would exceed local storage** → additional-dataset processing/training moves to
**Colab/Kaggle in Phase 4**, per the established plan. No extra datasets were downloaded here.

## 8. Manifest status — **COMPLETE**

- `data/manifests/fantasyid_manifest.csv` (3284 rows + header)
- `data/manifests/fantasyid_manifest.jsonl` (3284 rows)
- Fields per sample: `sample_id, dataset, split, card_id, label, attack_type, device,
  document_type, relative_path, sha256, dhash, width, height, license, source_url`.
- **Schema matches the required 14+ fields; `dhash` stored as an integer bit string for
  reproducibility. No personal identifying information is stored** (only fabricated fantasy
  `card_id`, paths, labels, hashes, and metadata).

## 9. Split manifest status — **COMPLETE (frozen)**

- `data/splits/fantasyid_split_v1.csv` — fields:
  `sample_id, card_id, original_dataset_split, evaluation_split`
  (values: `train, validation, unseen_card_test, seen_card_secondary_test`).
- `data/splits/fantasyid_split_v1_freeze.json` — records dataset version, split version,
  seed (42), identity unit (card_id), validation fraction (0.20), all cardinalities, and
  checksums. Generator: `experiments/scripts/build_manifest_and_split.py`.
- Exact generation procedure documented in the script docstring and §4 above; deterministic.

## 10. Leakage-check / data-sanity status — **ALL CHECKS PASS**

`experiments/scripts/run_sanity_check.py` ⇒
`[ALL CHECKS PASS]`
- every manifest path exists; every image readable; no duplicate sample_id
- **no card in TRAIN and `unseen_card_test`**; no card in VALIDATION and `unseen_card_test`;
  TRAIN/VALIDATION card-disjoint
- no restricted `val` data referenced
- labels valid; label matches directory structure (bonafide/ vs attack/); attack_type==none ⇔ BONAFIDE
- split sample_ids == manifest sample_ids

## 11. No training — confirmed
No model was trained or fine-tuned (no ResNet/EfficientNet classifier, no OCR fine-tune, no face
model). Phase 4 handles training (on Colab/Kaggle GPU).

## 12. Remaining blockers / deferred items
1. **Restricted `FantasyID-val` (validation split)** — the dataset's official protected tuning set
   is non-commercial/restricted and not usable here; we substitute our own card-disjoint
   `validation` carved from the open train split. (Manual access request to Idiap is an option if a
   commercial license is desired.)
2. **`seen_card_secondary_test` is NOT an unseen-document test** by design — excluded from primary metrics.
3. **SIDTD** — license review required (license conflict + official host unreachable) → deferred.
4. **MIDV-2020 / OULU-NPU / AIForge-Doc / LFW/CPLFW** — not downloaded (storage + license terms);
   deferred to Phase 4 on Colab/Kaggle.
5. **GPU / RAM** — no local GPU; RAM unknown (not measured to avoid installing tools). Training is
   CI/cloud-bound.
6. **No tuning/accuracy claims** — none made here.

---

**Key artifacts:**
- `data/manifests/fantasyid_manifest.csv|.jsonl`
- `data/splits/fantasyid_split_v1.csv` + `fantasyid_split_v1_freeze.json`
- `data/manifests/shared_overlap_check.jsonl`, `shared_card_bonafide_vs_digital3.jsonl`
- `experiments/scripts/{acquire_fantasyid, build_provenance_manifest, build_manifest_and_split,
  run_sanity_check, verify_shared_overlap, verify_shared_bonafide_vs_digital3,
  verify_identity_overlap_json}.py`

---

PHASE 3 DATA STATUS:
READY FOR REVIEW
