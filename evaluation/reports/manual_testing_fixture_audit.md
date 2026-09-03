# Manual Testing Fixture Audit

**Date:** 2026-09-02
**Phase:** Post-8.5 — manual testing fixtures for SmartID-Risk (completed)

---

## 1. Objective

Populate `manual_testing/cases/` with actual SAFE synthetic `document` + `selfie` image pairs so
the existing SmartID-Risk UI can be manually tested (face matching, OCR, forgery heuristic, risk
engine). The fixtures are manual demo material only — not training, evaluation, FantasyID, benchmark,
or EXP003 data. No application source, dataset, or frozen artifact is changed.

---

## 2. Fixture-Generation Approach

- Inspected the environment: **Pillow 10.2.0, OpenCV 4.11.0, NumPy 1.26.4** are available; Arial
  fonts exist on Windows.
- **No existing safe synthetic portrait/Id generator** existed locally, and no safe existing
  synthetic portrait fixtures were present (repo-root samples were withheld in the prior pass
  because their provenance is unverified — see Privacy section).
- Created `manual_testing/generate_fixtures.py`, a deterministic, Pillow-only generator that draws
  original fictional DEMO documents and original synthetic cartoon avatars. It never downloads
  images and never accesses private data. Uses a fixed seed and per-identity deterministic avatar
  geometry.

---

## 3. Generated Files

Six PNG files (all valid, RGB, correct dimensions, reasonable sizes):

| File | Size | Dimensions |
|------|------|------------|
| `cases/case_01/document.png` | ~83 KB | 1200×750 |
| `cases/case_01/selfie.png` | ~6 KB | 640×640 |
| `cases/case_02/document.png` | ~128 KB | 1200×750 |
| `cases/case_02/selfie.png` | ~20 KB | 640×640 |
| `cases/case_03/document.png` | ~83 KB | 1200×750 |
| `cases/case_03/selfie.png` | ~6 KB | 640×640 |

---

## 4. Synthetic Identity Design

Three entirely fictional identities:

| Identity | Name | DOB | ID No. | Address | Nationality | Expiry |
|----------|------|-----|--------|---------|-------------|--------|
| Alpha | Adam Demo Alpha | 1995-04-12 | DEMO-0001-TEST | 123 Synthetic Street, Demo City | DEMO | 2030-12-31 |
| Beta | Bella Demo Beta | 1992-08-03 | DEMO-0002-TEST | 456 Fabricated Avenue, Fictional Town | DEMO | 2031-05-31 |
| Gamma | Casper Demo Gamma | 1988-11-25 | DEMO-0003-TEST | 789 Madeup Road, Testville | DEMO | 2032-01-31 |

No real person's name is combined with identity data. (Gamma is defined but not used in the three
selected cases.)

---

## 5. Document Design

Original, fictional card layout (1200×750, landscape) drawn with Pillow. Does not reproduce the
layout/logo/security design of Aadhaar, PAN, passport, driver's license, or any real government
document. Contains:

- Prominent red banner: **`DEMO ID`**
- **`SYNTHETIC TEST DOCUMENT`** and **`NOT VALID IDENTIFICATION`** labels
- Fictional issuing authority "SMARTID DEMO AUTHORITY"
- Fictional fields (name, DOB, ID, address, city, nationality, expiry)
- A portrait area containing the identity's synthetic avatar
- Original generic geometric/decorative elements (left band, ellipses, barcode-like strip)

`case_02`'s document is rendered with mild blur and reduced contrast (grayscale) as the intended
"degraded quality" condition.

---

## 6. Selfie Design

- 640×640 square, RGB.
- Original **synthetic cartoon avatar** (stylised head, eyes, nose, mouth, hair, shirt) drawn from
  primitive shapes — clearly artificial, not a photo of any person.
- Deterministic per-identity geometry so a document portrait matches its own selfie when detected.
- `case_02`'s selfie is rendered darker/dimmer (lighting variation) for the degraded condition.

**Face-compatibility:** Because these are cartoon avatars, face-matching may be limited — this is
fully documented and **no successful face-match is claimed**.

---

## 7. Case Descriptions

| Case | Condition | Document identity | Selfie identity |
|------|-----------|-------------------|-----------------|
| case_01 | baseline (clear) | Alpha | Alpha (match) |
| case_02 | degraded quality | Beta (blur/contrast) | Beta (darker) (match intent) |
| case_03 | identity mismatch | Alpha | Beta (mismatch) |

Names `baseline / degraded_quality / identity_mismatch` describe the synthetic test condition,
not fraud ground truth. No "forged"/"genuine" labels are applied.

---

## 8. Provenance

- All fixtures are **locally generated synthetic** files by `generate_fixtures.py`. Provenance is
  fully documented (generator, seed, fictional values).
- No real government IDs, Aadhaar, passports, driver's licenses, customer documents, real
  selfies, private photographs, or real personal information were used or copied.
- No files were downloaded from the internet.

---

## 9. Privacy Assessment

**PASS.** All documents are clearly synthetic ("DEMO ID / SYNTHETIC TEST DOCUMENT / NOT VALID
IDENTIFICATION") and use only fictional values. Selfies are original cartoon avatars, not real
faces. The README carries the required privacy warning and disclaimer. No PII, credentials, or
secrets are present. The repo-root samples (unverified provenance) remain excluded.

---

## 10. Image Integrity Checks

Verified for every generated file:

- File exists; opens successfully with Pillow; `im.load()` succeeds.
- Non-zero file size (no zero-byte files).
- Format PNG; mode RGB.
- Dimensions: documents 1200×750, selfies 640×640.
- No corruption; document text and the red `DEMO ID` marking confirmed rendered (pixel check).
- No accidental real PII present (all values fictional by construction).

---

## 11. Application Source Impact

**0.** No backend, frontend, risk-engine, schema, or verification-route files were modified. The
only additions are under `manual_testing/` (fixtures, generator, docs) plus the audit report.

---

## 12. Dataset Separation

- `data/`, `data/manifests/`, `data/splits/`, `experiments/`, and `evaluation/` are unchanged.
- Fixtures are isolated in `manual_testing/` and are not added to any manifest or experiment.
- Confirmed unchanged SHAs: EXP003 `best_checkpoint.pt` (`e7b3a5c5…`), split (`bcd1ad7a…`),
  manifest (`de11ad37…`).
- EXP003 remains **evaluation-only**; `forgery_ml` remains **UNAVAILABLE**.

---

## 13. Manual Testing Instructions

Workflow (documented in `manual_testing/README.md`):

1. Start backend: `cd backend && uvicorn main:app --port 8080`.
2. Start frontend: `cd frontend && npm run dev` (http://localhost:3000).
3. Open the Verify page, log in with the seeded demo account.
4. Case 01: upload `case_01/document.png` + `case_01/selfie.png`.
5. Case 02: upload `case_02/document.png` + `case_02/selfie.png`.
6. Case 03: upload `case_03/document.png` + `case_03/selfie.png`.
7. After each, record the legacy status/confidence, face match, forgery risk, OCR accuracy, AI risk
   band, policy risk score, evidence states, reasons, and limitations (template in
   `manual_testing/results/README.md`).

Do not fabricate expected risk scores — record actual UI output.

---

## 14. Known Limitations

- Synthetic cartoon selfies may not be detected by face recognition; a face-match result is **not
  guaranteed**. This is documented and expected.
- `case_02` document is intentionally degraded (blur/contrast) and grayscale, so color-based DEMO
  markings are desaturated there (intended degraded condition).
- Manual observations are descriptive only and must not become benchmark metrics.

---

## 15. Warnings

- **W1:** Synthetic selfies may produce limited/absent face-match output — expected, not a defect.
- **W2:** The repo-root sample images remain excluded (provenance unverified); only synthetic
  fixtures are used.
- **W3:** `manual_testing/images` are not gitignored by design — they are safe synthetic fixtures
  and may be tracked, but only proven-safe files may be added in future.

---

## 16. Blockers

**0 blockers.** The fixtures are generated, verified, and ready for manual testing through the
existing UI. No application or dataset change was needed.
