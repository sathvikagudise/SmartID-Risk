# SmartID Risk — Reproducibility Documentation

**Date:** 2026-09-02
**Status:** Complete
**Full audit:** `evaluation/reports/phase7_reproducibility_audit_report.md`

---

## 1. Summary

All major results in this repository are reproducible from frozen artifacts.
A technically competent person can independently verify every reported number
using the repository, its frozen artifacts, and the documented commands.

---

## 2. Frozen Artifacts

### 2.1 EXP003 Checkpoint

| Property | Value |
|----------|-------|
| File | `experiments/results/EXP003_GPU_resnet18_224_safeaug/best_checkpoint.pt` |
| SHA-256 | `e7b3a5c52bfa3a16794b1e3c7582d166f773cd5f2a8ba6b48161cafc288df3f8` |
| Verified | 2026-09-02, independently across Phases 7.3, 7.4, 7.5 |

### 2.2 Split

| Property | Value |
|----------|-------|
| File | `data/splits/fantasyid_split_v1.csv` |
| SHA-256 | `bcd1ad7a7ce0d19599d85d6e4aad8f8b92eb4e0dd65ba91318e7af11c623031a` |
| Seed | 42 |
| Version | v1 |

### 2.3 Manifest

| Property | Value |
|----------|-------|
| File | `data/manifests/fantasyid_manifest.csv` |
| SHA-256 | `de11ad37130d4ee81ac16a54d7b6c3d245cb83af1dbe3e4c2225321d59b5c302` |

### 2.4 Freeze Metadata

| File | SHA-256 |
|------|---------|
| `fantasyid_split_v1_freeze.json` | Contains both split and manifest SHA-256 hashes |

---

## 3. Dataset Provenance

| Property | Value |
|----------|-------|
| Dataset | FantasyID |
| Zenodo record | 17063366 |
| DOI | 10.34777/c966-nn94 |
| License | CC-BY-4.0 for train/test images used here (restricted val record not used); not a legal determination |
| Raw archive MD5 | `5a6e608762f640db026ac122b4400a72` |
| Total images | 3,284 |
| Source | Publicly available |

---

## 4. Reproduction Commands

### 4.1 Evaluate on Any Split

```bash
python experiments/scripts/evaluate.py \
  --checkpoint experiments/results/EXP003_GPU_resnet18_224_safeaug/best_checkpoint.pt \
  --split data/splits/fantasyid_split_v1.csv \
  --split-name unseen_card_test \
  --threshold 0.435 \
  --output-dir evaluation/repro
```

### 4.2 Verify EXP003 Metrics

```bash
python experiments/scripts/verify_exp003_analysis.py
```

### 4.3 Run Held-Out Analysis

```bash
python experiments/scripts/phase7_3_heldout_analysis.py
```
Produces: `evaluation/repro_phase7_3/analysis.json` + `analysis_phase7_3.txt`

### 4.4 Run Risk Engine Tests

```bash
cd backend && python -m pytest app/risk_engine/tests/ -v
```
Expected: 225 passed.

---

## 5. Environment

| Component | Version | Status |
|-----------|---------|--------|
| Python | 3.11.9 | Available |
| torch | 2.2.2+cpu | Available |
| torchvision | 0.17.2+cpu | Available |
| scikit-learn | 1.9.0 | Available |
| numpy | 1.26.4 | Available |
| Node.js | 24.16.0 | Available |

Known issues:
- httpx 0.28.1 vs starlette 0.27.0 (pre-existing; does not affect ML evaluation)
- vitest not in frontend devDeps (cannot run frontend unit tests)

---

## 6. What Is Reproducible

| Result | Level |
|--------|-------|
| Dataset provenance (Zenodo, DOI, MD5) | EXACTLY REPRODUCIBLE |
| Split integrity (SHA-256) | EXACTLY REPRODUCIBLE |
| Threshold selection (0.435, max-F1 on validation) | EXACTLY REPRODUCIBLE |
| Validation metrics | EXACTLY REPRODUCIBLE (4-way verified) |
| Unseen-card metrics | EXACTLY REPRODUCIBLE (4-way verified) |
| Risk engine behavior | EXACTLY REPRODUCIBLE (225/225 tests) |
| FP cost analysis | REPRODUCIBLE FROM FROZEN ARTIFACTS |

## 7. What Is Not Fully Reproducible

| Result | Gap | Impact |
|--------|-----|--------|
| Split regeneration from raw data | No regeneration script | Minor; frozen CSV is SHA-verified |
| Training regeneration | No wrapper script | Minor; checkpoint is SHA-verified |
| Frontend tests | vitest absent | Minor; does not affect ML/risk results |

---

## 8. Integrity Verification

All SHA-256 hashes verified on 2026-09-02:
- EXP003 checkpoint: MATCH
- Split CSV: MATCH
- Manifest CSV: MATCH
- No EXP004 results exist
- No new checkpoints
- No dataset modifications
- No dependency changes
- No commits since Phase 7.3

---

## References

- Full audit: `evaluation/reports/phase7_reproducibility_audit_report.md`
- Phase 7.3 (ML evaluation): `evaluation/reports/phase7_heldout_ml_evaluation_report.md`
- Phase 7.2 (risk engine): `evaluation/reports/phase7_risk_engine_evaluation_report.md`
- Phase 3 (dataset): `evaluation/reports/phase3_data_report.md`
