# Phase 5.1 — Risk Engine / Evidence Fusion Design & Codebase Audit

**Project:** SmartID Risk (Explainable AI for Identity and Document Fraud Risk Assessment)
**Phase:** 5.1 — Risk Engine Design (DESIGN ONLY — no implementation, no training, no API/frontend changes)
**Date:** 2026-09-01
**Author:** Audit + design conducted against the active repository (root `smartidverification/`), committed code only.

> **READ ME FIRST — what this document is and is not.**
>
> - This is a **design and codebase-audit** artifact. Everything marked **OBSERVED FROM CODEBASE**
>   describes behavior that exists today (verified by reading the committed source). Everything
>   marked **PROPOSED DESIGN** is a proposal for Phase 5.2/6.
> - **Nothing in this document is implemented.** There is no risk engine, no new endpoint, no new
>   frontend field, and no retrained model. The ML experimentation phase is **CLOSED** and the
>   Phase 4 experiment artifacts are frozen and unmodified.
> - Proposed components are never presented as if they already exist.
> - No arbitrary fusion weights or risk-band thresholds are chosen here; those are **policy
>   decisions** flagged for human review (Section 13).

---

## 1. Objective

Produce a validated, evidence-grounded design for the **Risk Engine / Evidence Fusion layer** of
SmartID Risk: given OCR, face, forgery, and (future) liveness/anti-spoofing evidence produced by
the existing backend pipeline, compute and explain a **risk score, risk band, and evidence-based
rationale** — while (a) never inventing signals the system does not actually produce, (b) never
equating *unknown* with *safe*, (c) avoiding double-counting of correlated evidence, and
(d) keeping the existing API and frontend backward-compatible (the design is additive; it is not
built in this phase).

## 2. Scope, constraints & deviations

### 2.1 In scope (Phase 5.1)
- Full codebase audit of the current architecture and its existing signals (OBSERVED).
- Inventory of every signal the pipeline can currently produce, with reliability and limitations.
- Determination of the best frozen Phase 4 model to cite as an evidence source.
- Design of: evidence layer, 2–3 fusion candidates, threshold policy separation, explainability,
  risk score/band semantics, API contract extension, frontend display requirements, test strategy,
  and a Phase 6 implementation plan.

### 2.2 Out of scope / hard constraints (observed in the working protocol)
- **No implementation of any kind** in this phase (no new modules, endpoints, DB columns, UI).
- **No model training, retraining, tuning, or threshold re-selection.** ML experimentation is
  CLOSED; EXP001/EXP002/EXP003 artifacts and their thresholds are frozen and MUST NOT be modified.
- **No new data downloads.**
- **No changes to the production API** (`backend/app/verification/routes.py`,
  `backend/app/auth/routes.py`) or to the frontend.
- No representation that a proposed component exists (all proposals clearly labeled).
- The requirement is to **stop** at the end of Phase 5.1 (see final status block).

### 2.3 Honest deviations or notes for this phase
- Audits were conducted by reading committed source under the **root** repository. A **nested legacy
  duplicate** `smartidverification/smartidverification/` exists (own `.git`, identical backend source
  tree, empty configs/results/docs) in the working tree as a migration artifact. The root is
  authoritative; both were noted, only the root audited as the active codebase (see
  `evaluation/reports/repository_migration_report.md`).
- No database rows were written, no server was started, no tests were executed; findings are from
  static reading plus one Python inspection of the frozen model artifacts listed in Section 5.

---

## 3. Current architecture inventory — FILE / ROLE / RELEVANCE / ACTION

The inventory below covers the **active root repository** paths. "Action" indicates Phase 6
intent for that file relative to the risk engine. **DO NOT TOUCH** rows are frozen experiment
artifacts and the production API surface during Phase 5.1.

### 3.1 Backend — application core

| File | Purpose | Current role | Phase 5 relevance | Action |
|------|---------|-------------|-------------------|--------|
| `backend/main.py` | FastAPI app, CORS, router mounts, `init_db()`/`seed_test_user()` | App entrypoint | Risk engine would be invoked from verification pipeline; no change needed in design | REUSE (no change now) |
| `backend/app/config.py` | Env-driven Settings (`APP_HOST/PORT`, `SECRET_KEY`, `DB_*`, `UPLOAD_DIR`, `REPORTS_DIR`, `AUTO_DELETE_SECONDS`, `ENCRYPT_UPLOADS`) | Runtime config | Risk-band thresholds & fusion weights would be added here as policy config (PROPOSED) | MODIFY (Phase 6, additive) |
| `backend/app/init.py` | Package marker | — | — | REUSE |
| `backend/app/verification/routes.py` | Endpoints: `POST /verify/upload`, `POST /verify/run`, `GET /verify/report/{id}`, `GET /verify/heatmap/{id}`, `GET /verify/history`; the **decision logic lives here** (`run_verification`) | Pipeline orchestrator + scoring/decision | Contains the exact logic the risk engine replaces/extends (hard-coded weights + threshold + binary status, OBSERVED, Section 4) | DO NOT TOUCH during 5.1; Phase 6 adapts carefully, additive-only |
| `backend/app/verification/ocr_extract.py` | `preprocess_image` → `detect_text_regions` → `recognize_text` → `extract_fields` | OCR evidence producer | Supplies TEXT evidence (avg confidence, per-field values/confidence, doc-type subset) | REUSE as evidence source |
| `backend/app/verification/forgery_detection.py` | `analyze_image_forgery(...)` — heuristics (JPEG quality, Laplacian blur, noise std, EXIF, SIFT copy-move) + ResNet-50 ML path + weighted ensemble + verdict | IMAGE FORGERY evidence producer | Supplies IMAGE evidence; NOTE: production ML path currently runs an **untrained-head** ResNet-50 (OBSERVED, Section 5.2) | REUSE heuristics; FLAG ML misuse (Section 5) |
| `backend/app/verification/face_match.py` | `run_face_match(...)` — insightface(RetinaFace+ArcFace) → MTCNN+ArcFace → face_recognition → safe 0.0 fallback; liveness stub | FACE evidence producer | Supplies FACE evidence; liveness is a STUB (constant 0.8) — NOT a real signal | REUSE for face; mark liveness NOT AVAILABLE |
| `backend/app/verification/explainability.py` | `create_explainability(...)` (rule-based rationale), `generate_heatmap`/`generate_attention_map` (ELA/SIFT/edge ensembles; Grad-CAM helper is not wired into the served heatmap — OBSERVED) | Explainability producer | Becomes input to (and partially superseded by) the risk engine's evidence-rationale layer | REUSE as baseline wording; extend (Phase 6) |
| `backend/app/verification/text_detector.py` | EAST stub → CRAFT (`models/craft_mlt_25k.pth`) → Tesseract fallback | OCR detect | Text detection detail, contributes to OCR confidence | REUSE |
| `backend/app/verification/text_recognizer.py` | CRNN (`models/crnn.pth`) → Tesseract fallback | OCR recognizer | Same as above | REUSE |
| `backend/app/verification/craft_detector.py` | CRAFT/pytorch architecture implementation | OCR detect (second implementation path) | Same as above | REUSE |
| `backend/app/verification/train.py` | Placeholder trainer | Unused stub; references `models/forgery_model.pkl` | Not relevant to risk engine (ML closed) | DO NOT TOUCH |

### 3.2 Backend — models, db, auth, utils

| File | Purpose | Current role | Phase 5 relevance | Action |
|------|---------|-------------|-------------------|--------|
| `backend/app/models/verification.py` | `VerificationRecord` dataclass | Persistence model for verification rows | Risk engine would extend persisted fields (risk_score/band) — DB migration needed in Phase 6 | MODIFY (Phase 6) |
| `backend/app/db/migrations.sql` | `users`, `verifications`, `audit_logs` tables | Schema | `verifications` has `status, score, face_score, forgery_score, ocr_text, reasons_json, report_path`; **no risk_score/risk_band columns** (OBSERVED) | MODIFY (Phase 6, additive migration) |
| `backend/app/db/connection.py` | Engine; MySQL preferred, SQLite fallback | DB access | Unchanged | REUSE |
| `backend/app/auth/routes.py` | register/login/me/admin users | Auth API | Unchanged | REUSE |
| `backend/app/auth/utils.py` | password hash, JWT, RBAC deputies | Auth | Unchanged | REUSE |
| `backend/app/utils/file_ops.py` | sanitize/encrypt/auto-delete uploads | Upload handling | Unchanged | REUSE |
| `backend/app/utils/{encryption,logger,privacy,config}.py` | helpers | utils | Unchanged; privacy helper relevant to rationale text (never echo full PII) | REUSE |
| `backend/app/tests/{test_services,test_verification,test_auth}.py` | unit/API tests | Test suite | Baseline for regression; new risk-engine tests go here in Phase 6 | REUSE + extend (Phase 6) |

### 3.3 Model artifacts & experiment results

| Path | Purpose | Current role | Phase 5 relevance | Action |
|------|---------|-------------|-------------------|--------|
| `models/forgery_model.pkl` | ResNet-50 pickle used by backend | Loaded by `forgery_detection._load_classifier()` and explainability Grad-CAM helpers | **OBSERVED: contains ImageNet-V2-pretrained weights with an UNTRAINED 2-class head** (`note = "Train with forgery data for real detection."`, `num_classes=2`, `class_names=[real,fake]`). Its `ml_score` is not a real forgery assessment; currently weighted 0.5 into `forgery_score` whenever it loads (Section 5.2) | DO NOT TOUCH in 5.1; flag for replacement/wiring to the frozen Phase 4 checkpoint in Phase 6 |
| `models/craft_mlt_25k.pth` / `models/crnn.pth` | CRAFT + CRNN weights | Text detect/recognize path (fallbacks to Tesseract) | OCR confidence evidence depends on these loading | REUSE (verify load at runtime) |
| `experiments/results/EXP00*/` (EXP001/EXP002/EXP003 dirs) | Frozen training artifacts (checkpoints, configs, metrics, provenance, predictions) | Phase 4 evidence | **Best frozen model determination (Section 5.3)**; DO NOT TOUCH | DO NOT TOUCH |
| `experiments/configs/*.json` | Frozen experiment configs | Phase 4 config | Reference only | DO NOT TOUCH |
| `data/manifests/fantasyid_manifest.csv`, `data/splits/fantasyid_split_v1.csv` | Frozen data provenance + split | Phase 3 freeze | Reference only | DO NOT TOUCH (read-only) |
| `evaluation/reports/EXP00*_report.md`, `phase4_*report.md`, `phase3_data_report.md` | Prior-phase reports | Human-review artifacts | Context for Section 5.3 | REUSE / extend |

### 3.4 Frontend

| File | Purpose | Current role | Phase 5 relevance | Action |
|------|---------|-------------|-------------------|--------|
| `frontend/src/features/verification/api.ts` | `uploadFiles`, `runVerification`, `uploadAndRun`, `getHistory` | API client | Would extend to read risk fields (Phase 6) | REUSE (Phase 6, additive) |
| `frontend/src/features/verification/types.ts` | `VerificationReport`, `HistoryItem`, etc. | Type contracts | Would add `risk` block to types (Phase 6) | REUSE (Phase 6, additive) |
| `frontend/src/features/verification/hooks.ts` | `useVerification`, `useHistory` | React Query hooks | Unchanged | REUSE |
| `frontend/src/pages/VerifyPage.tsx` | Upload + report view (status banner, score cards, heatmap/attention, rationale, extracted fields, HTML download) | UX for verification | Report view is where risk band/score/evidence/warnings render (PROPOSED, Section 11) | REUSE (Phase 6, additive) |
| `frontend/src/pages/HistoryPage.tsx` | Paginated history w/ filters | History UX | Unchanged | REUSE |
| `frontend/src/pages/AdminPage.tsx` | Users table + stats | Admin UX | Unchanged | REUSE |
| `frontend/src/lib/api-client.ts` | axios + JWT interceptor | HTTP core | Unchanged | REUSE |
| `frontend/src/lib/constants.ts` | `APP_NAME`, `VERIFICATION_THRESHOLD = 0.6`, nav | shared constants | **OBSERVED: threshold constant `0.6` duplicates backend hard-coded threshold** (Section 4.2) | REUSE (Phase 6: threshold becomes policy-driven, not duplicated) |
| `frontend/src/app/routes.tsx` / `providers.tsx` | routing + query/theme providers | app shell | Unchanged | REUSE |

---

## 4. Existing decision logic — OBSERVED FROM CODEBASE

### 4.1 `run_verification` (routes.py), the current "fusion"

```
ocr_result    = extract_ocr(id_path)
forgery_result = analyze_image_forgery(id_path)
face_result   = run_face_match(id_path, selfie_path)

face_score    = face_result["face_score"]          # 0..1, higher = same person
forgery_score = forgery_result["forgery_score"]    # 0..1, higher = more suspicious
forgery_trust = max(0, 1 - forgery_score)
ocr_conf      = ocr_result["avg_confidence"]       # 0..1

final_score   = 0.45*face_score + 0.35*forgery_trust + 0.20*ocr_conf
status        = "verified" if (final_score >= 0.6 and forgery_score < 0.6) else "rejected"
```

**OBSERVED properties:**
- Weights `0.45 / 0.35 / 0.20` and the pass-bar `0.6` and gate `forgery_score < 0.6` are
  **hard-coded**, duplicated in the frontend (`VERIFICATION_THRESHOLD = 0.6`).
- Output is **binary** (`verified | rejected`) — there is no `review`, no risk band, and no
  `insufficient evidence` state.
- A missing face (no library / no face detected returns `face_score = 0.0`) is silently treated as
  "low face similarity", and — because the fusion is a weighted average — can be compensated by
  high OCR/forgery-trust. There is **no distinction between "face evidence absent" and "face
  evidence low"**.
- **No double-counting guard exists**: OCR `avg_confidence` and per-field regex "confidences"
  (constant `0.8`, OBSERVED in `ocr_extract.extract_fields`) both derive from the same OCR
  pass; forgery heuristics and the ML score both run on the **same** ID image; liveness (if it were
  meaningful) is a separate selfie-image check.
- No explicit handling of ML model unavailability: `analyze_image_forgery` sets `ml_weight = 0`
  when the classifier is absent OR is a dict placeholder, silently switching to heuristic-only
  (`ml_note` carries info but nothing consumes it).

### 4.2 Other observed thresholds/constants

| Constant | Location | Value | Role |
|----------|----------|-------|------|
| Pass bar | routes.py | `0.6` | `verified` gate on `final_score` |
| Forgery gate | routes.py | `0.6` | veto if `forgery_score >= 0.6` |
| Fusion weights | routes.py | `0.45/0.35/0.20` | fixed weighted average |
| Frontend pass bar | `frontend/src/lib/constants.ts` | `0.6` | display threshold (dupe of backend) |
| Face "match" bar | routes.py rationale + `VERIFICATION_THRESHOLD` context | `0.6` (score >= 0.6 colored green) | display-level threshold |
| ArcFace threshold | `face_match.py` | `0.45` | `is_match` (scaled to 0..1 space for ArcFace path) |
| Forgery verdict bands | `forgery_detection.py` | `<0.3` authentic, `<0.6` suspicious, `>=0.6` forged | display / rationale severity |
| OCX rationale bands | `explainability.py` | face `<0.4`/`<0.6`; ocr `<0.3`/`<0.6` | severity buckets only |
| OCR field confidence | `ocr_extract.py` | `0.8` if regex matched else `0.0` | pseudo-confidence (essentially binary) |
| Liveness | `face_match.py` | `0.8` constant | **stub — constant, not measured** |

---

## 5. Existing evidence signals — OBSERVED FROM CODEBASE

### 5.1 Signal inventory

| Signal | Source module / function | Data type | Range | Meaning | Reliability (OBSERVED) | Limitations / Availability now? |
|--------|--------------------------|-----------|-------|---------|------------------------|--------------------------------|
| `face_score` | `face_match.run_face_match` | float | 0..1 | cosine similarity mapped; higher = same person | Moderate if insightface path loads; else MTCNN; else face_recognition. **If no face lib OR no face detected → fixed `0.0`** (indistinguishable from genuine mismatch) | Available now. Depends on runtime libs. Does not distinguish *absent* from *mismatched*. |
| `is_match` | face_match | bool | T/F | `face_score >= threshold(0.45)` | as above | Available now (threshold-dependent) |
| `adjusted_face_score` | face_match | float | 0..1 | `face_score * liveness(0.8)` | **Liveness term is a constant stub** → `adjusted` currently = `0.8 * face_score`, no added info | Available now but **liveness factor is NOT a real signal** |
| `liveness_score` | `_liveness_check` | float | 0.8 (constant) | anti-spoofing claim | **Stub, not implemented** | **NOT CURRENTLY AVAILABLE as a genuine signal** — mark as absent, never trust 0.8 |
| `ocr avg_confidence` | `ocr_extract.extract_ocr` | float | 0..1 | text-reader confidence (Tesseract/CRNN) | Low-moderate; Tesseract fallback typical; per-image variance high on non-Latin documents | Available now |
| `ocr fields` per-field `confidence` | `extract_fields` | map | 0..1 but only `0.8`/`0.0` | regex found / not found | **Pseudo-confidence, essentially binary**; a match does not mean the text is correct (no cross-checks, no checksums) | Available now (weak) |
| `ocr raw_text` | extract_ocr | str | — | raw transcript (truncated to 300 chars in rationale) | as above | Available now |
| `forgery heuristic_score` | `analyze_image_forgery` | float | 0..1 | weighted sum of lap/noise/copy-move/quality/exif suspicion (weights `0.20/0.15/0.30/0.20/0.15`) | Moderate as a *hint*; heuristics are generic image-noise signals, not document-specific | Available now |
| `copy_move_score` | `_sift_copy_move` | float | 0..1 | SIFT self-match ratio (x2, capped) | Moderate; unreliable on low-texture docs; returns `0.0` when <10 keypoints (treats absence as clean) | Available now (weak, absent≠clean caveat) |
| `lap_var` | `_blur_score_cv` | float | ≥0 | Laplacian variance (sharpness) | Qualitative; threshold <50 heuristic | Available now (weak) |
| `noise_std` | `_noise_estimate` | float | ≥0 | pixel std | Qualitative; >40 heuristic | Available now (weak) |
| `quality_est` | `_jpeg_quality_hint` | float/None | — | JPEG quality hint/quantization | Missing value gets fixed `0.2` suspicion (OBSERVED) | Available now (weak; absent treated as slightly suspicious) |
| `exif` | `_exif_info` | dict/None | — | EXIF presence | Absence adds `0.2` suspicion; modern scans often have no EXIF → noise | Available now (weak) |
| `forgery ml_score` | `_ml_classify` | float | 0..1 | P(FORGED) from ResNet-50 | **LOW / NOT TRUSTWORTHY — current weight is an untrained-head ResNet-50** (see 5.2); absent model → `0.0` with `ml_note` | Available now but **must not be used as-is** |
| `forgery_score` | weighted ensemble | float | 0..1 | 0.5*ml + 0.5*heuristic (when ML module loads) or pure heuristic | Compound of above | Available now (inherits ML caveat) |
| `forgery verdict` | bands on forgery_score | str | authentic/suspicious/forged | threshold buckets | inherits above | Available now |
| `heatmap.signals` | explainability.generate_heatmap | list | ela/sift_copymove/edge_noise | which spatial signals were used | Ensemble of ELA + SIFT + edge; **Grad-CAM helper never called in served path** (OBSERVED) | Available now (visual, not scored) |
| `Identity-issuance checking` (e.g., verify vs a government registry) | — | — | — | — | **NOT present** | **NOT CURRENTLY AVAILABLE** (do not claim identity "verified") |
| Cross-field consistency (DOB vs expiry, name consistency, doc-type format checks) | — | — | — | — | **NOT present** | **NOT CURRENTLY AVAILABLE** |
| Anti-spoofing beyond liveness | — | — | — | — | **NOT present** | **NOT CURRENTLY AVAILABLE** |

> **Rule applied throughout this design:** signals marked **NOT CURRENTLY AVAILABLE** must never be
> injected into fusion as either clean or suspicious evidence. Absence of a signal is explicitly
> surfaced (`evidence_status=absent`), and **absence is never treated as safety**.

### 5.2 OBSERVED — the production forgery ML path uses an untrained model

- `models/forgery_model.pkl` contains `{architecture: "resnet50", num_classes: 2,
  class_names: ["real","fake"], state_dict (full conv1..fc), note: "ResNet-50 with ImageNet V2
  pretrained weights + untrained 2-class head. Train with forgery data for real detection."}`
  (verified by loading the artifact this phase; not modified).
- `_load_classifier()` loads it as an `nn.Module`; `_ml_classify` then produces `softmax(class 1)`
  from a model whose 2-class head was **never trained**. When it loads, `ml_weight = 0.5`, so
  `forgery_score = 0.5*heuristic + 0.5*(effectively untrained output)`.
- **Consequence:** the current production `forgery_score` is contaminated by a meaningless ML term
  whenever the artifact loads, and silently heuristic-only when it does not. The design (Section 8
  and 9) must: (a) treat "image forgery evidence" as a single BUNDLE to avoid double counting of
  correlated sub-signals, and (b) route the ML term to the **frozen Phase 4 checkpoint** (EXP003)
  rather than the untrained placeholder — this is a Phase 6 wiring task, not a re-training.

### 5.3 Best frozen Phase 4 model (reference for the forgery evidence source)

**Determination (single observation, frozen artifacts):** the strongest candidate on
threshold-independent unseen-card ranking is **EXP003**
(`experiments/results/EXP003_GPU_resnet18_224_safeaug/best_checkpoint.pt`, frozen threshold
**0.435**; canonical documentation ID `EXP003_CPU_resnet18_224_noaug`, report
`evaluation/reports/EXP003_CPU_resnet18_224_noaug_report.md`; the artifact path retains the
historical `_safeaug` identifier for provenance — the executed config was `aug_level="none"`).

| Property | Value (OBSERVED from frozen artifacts) |
|----------|----------------------------------------|
| Architecture / training | ResNet-18 (ImageNet-initialized), `aug_level="none"`, 224x224, seed 42, best epoch 19, CPU-run (documented deviation, `device="cpu"`) |
| Checkpoint path / SHA-256 | `experiments/results/EXP003_GPU_resnet18_224_safeaug/best_checkpoint.pt` / `e7b3a5c52bfa3a16794b1e3c7582d166f773cd5f2a8ba6b48161cafc288df3f8` |
| Preprocessing (inference) | deterministic `Resize(246) → CenterCrop(224) → ToTensor → ImageNet Normalize(0.485/0.456/0.406, 0.229/0.224/0.225)`; RGB float32 |
| Output meaning | `P(FORGED)`; **forgery evidence only** — it does NOT verify the document is authentic or identity is real |
| Frozen ML threshold | **0.435** (max-F1 on validation) — this is a *model operating point*, NOT a risk-band boundary |
| Unseen-card performance | ROC-AUC **0.4386** (below chance), PR-AUC 0.6042, F1 0.5801, FPR 0.7533 (unseen bonafide scored FORGED in 75.3%) |
| Seen-card secondary | forged recall only **0.2354** (single-class set; ROC undefined; PR-AUC 1.0 trivial) |
| Known weakness | face attacks recalled well (0.95), **text attacks poorly (0.44)**; fails on validation-absent doc types/devices (consistent with domain shift/shortcut — interpretation, not proven) |
| Reproducibility | 752/752 identical predictions on re-eval of frozen checkpoint |
| Inference latency (CPU) | ~45.1 ms/image |

**PROPOSED role in the risk engine:** the EXP003 checkpoint is the *forgery-image evidence*
source, gated behind the frozen 0.435 operating threshold to produce a discrete,
calibrated-by-limitation event (`forgery_ml_flagged`), with its documented failure modes always
surfaced in the rationale (Section 8). Per the EXP003 report's own recommendation, **this model
must not be deployed as a standalone decision-maker**; it is one (unreliable-but-frozen) input.
No retraining is performed.

---

## 6. Findings & gaps (OBSERVED FROM CODEBASE, summarized)

1. **Decision logic is hard-coded in the route handler** and duplicated in the frontend
   (`0.6`). There is no configuration layer, no risk band, no `review` state.
2. **Unknown is conflated with safe/low:** missing face → `face_score` 0.0 treated as low-match;
   missing EXIF → fixed small suspicion; low SIFT keypoints → `copy_move_score` 0.0 treated as
   clean; liveness is a constant stub. The system has no `evidence_absent` concept.
3. **Double counting risk:** OCR avg confidence + per-field pseudo-confidence (same OCR pass),
   forgery heuristics + ML score (same image), and (conceptually) face + liveness (same selfie).
4. **Production ML forgery path is untrained** (Section 5.2) and silently degrades to
   heuristic-only; nothing consumes `ml_note`.
5. **No cross-field/document-format consistency, no issuance check, no anti-spoofing** — the
   system cannot claim "identity verified" today (and must not).
6. **Pseudo-confidences:** OCR per-field confidence is binary `0.8/0.0`; explainability severity
   buckets use hard-coded segments but never indicate signal absence.
7. **`reasons_json` in DB holds the rationale snapshot but has no structured risk/evidence
   block**; `verifications` has no risk columns.
8. Heatmap is a spatial-visual ensemble (ELA/SIFT/edge); Grad-CAM code exists but is not wired
   into the served heatmap path, and heatmaps are weakly connected to the numeric decision.

These gaps are the *motivation* for the design below; none are being fixed in Phase 5.1.

---

## 7. Risk engine design principles (PROPOSED DESIGN)

1. **Evidence-in / evidence-out.** Every numeric output the risk engine produces must trace to at
   least one discrete, observed evidence item (`evidence_id`). No signal is invented.
2. **Three-state evidence.** Each evidence item carries `status ∈ {available, absent, error}`.
   `absent` and `error` are never folded into a "clean" value; they trigger
   `INSUFFICIENT_EVIDENCE` handling at the band level (Section 9.3).
3. **Unknown ≠ safe.** If key evidence cannot be produced, the system must say so explicitly and
   the band must default to `INSUFFICIENT_EVIDENCE` (manual review), never "low risk".
4. **No double counting of correlated evidence.** One ID image → one **image-forgery bundle**
   (heuristic + ML collapsed); one OCR pass → one **OCR text quality** signal with its per-field
   summary attached; one selfie → one **face-match** signal. Liveness is absent until a real
   liveness module exists.
5. **Policy vs model separation.** The ML operating threshold (0.435, frozen) is a *model*
   property; **risk-band boundaries are *policy* thresholds** (configurable, validated before
   enablement). The phase must not collapse them.
6. **Explainable by construction.** Rationale items are generated from the same evidence records
   that produced the score — no separate "explanation" is fabricated post-hoc.
7. **Claim boundaries (safety).** Outputs must never assert "identity verified", "document
   authentic", "Aadhaar/KYC cleared", or "legally valid". Standard phrasing:
   *"AI-assisted risk assessment"*, *"evidence indicates elevated risk: <reasons>"*, *"evidence
   insufficient to assess — manual review required"*.
8. **Backward compatibility.** The report JSON shape stays compatible; risk fields are additive.
   Existing consumers keep working.

---

## 8. Evidence layer design (PROPOSED DESIGN)

### 8.1 Evidence record schema (proposal)

```
EvidenceRecord {
  id: string                 # "face", "image_forgery", "ocr_quality", "cross_field" (future)
  source: string             # e.g. "face_match.run_face_match / level: insightface_arcface"
  metric: string             # "face_match_cosine", "forgery_ensemble_score", "ocr_avg_conf"
  value: number | null       # normalized 0..1 or null when absent/error
  status: "available" | "absent" | "error"
  confidence: number          # 0..1 estimate of reliability of THIS evidence item
  verdict_low_level?: string  # optional discrete label (e.g. forgery_flagged)
  detail: object             # source-specific extras (num_faces, method, ml_note, ...)
  double_count_group: string  # "id_image", "selfie", "ocr_pass", "none"
}
```

### 8.2 Normalization (proposal)

- `face` evidence: `value = face_score`; `status` = `absent` when no face lib or no face
  detected in either image (distinct from *low*); `confidence` depends on detection level
  (insightface > MTCNN+ArcFace > face_recognition).
- `image_forgery` bundle: collapse `heuristic_score` and `ml_score` into **one** value:
  `image_forgery = 0.5*heuristic + 0.5*ml_flagged` where `ml_flagged ∈ {0, 1}` is the frozen-EXP003
  output at 0.435 (this keeps the bundle single-counted). Absent/error status when forgery module
  errors (heatmap unavailable etc.).
- `ocr_quality`: `value = avg_confidence`; `status` = `absent` when raw_text empty; per-field
  summary attached as detail (pseudo-confidence caveat recorded).
- **Reserved (NOT CURRENTLY AVAILABLE → never asserted):** `liveness`, `anti_spoofing`,
  `cross_field_consistency`, `issuance_check`.

### 8.3 Availability matrix handling (proposal)

| Scenario | Proposed band result |
|----------|----------------------|
| face absent, image_forgery available, ocr available | Evidence-incomplete → candidates 1/2/3 still score but MUST surface `INSUFFICIENT_EVIDENCE` unless face-independent gates clear it (never silently pass on OCR-only) |
| image_forgery absent/error | Evidence-incomplete → band cannot be LOW on the document; manual review |
| all three available | Normal scoring path |
| zero evidence | `INSUFFICIENT_EVIDENCE` (manual review) |

---

## 9. Fusion design — candidates (PROPOSED DESIGN, no weights chosen)

Presented as candidates only. **No weights, thresholds, or bands are finalized in this phase**
(Section 11/13). Each candidate lists pros/cons/explainability/complexity/double-counting
controls.

### Candidate A — Weighted evidence score (extended current approach)
- Compute `risk_score` as a weighted sum over *normalized*, *three-state* evidence records; if any
  record is `absent`/`error`, mark `evidence_complete=false` and enforce band fallback rules.
- Pros: matches existing mental model, minimal code change, decomposable per-evidence contribution
  for rationale.
- Cons: linear weighted average hides veto semantics; hard to make truly "insufficient-evidence"
  safe without explicit fallback; weight tuning is policy, easy to over-fit.
- Explainability: contributions `w_i * value_i / Σ` directly feed rationale.
- Double-counting control: enforced by single-count groups (8.2).
- Complexity: low.

### Candidate B — Rule + evidence hybrid (recommended for primary)
- A small set of **gate rules** (fired from discretized evidence) plus a weighted score that
  places the result into a band. Examples of gate *shapes* (NOT chosen thresholds):
  - high-confidence forgery flag → band HIGH regardless of score;
  - face `absent` AND no corroborating OCR fields → `INSUFFICIENT_EVIDENCE`;
  - face mismatch (strong, high-confidence evidence of different person) → HIGH;
  - else → weighted score maps to LOW / MEDIUM / HIGH.
- Pros: explicit hard-fail and review semantics; natural mapping to `verified / review /
  rejected` in UI; rules list is directly explainable ("rule R2 fired").
- Cons: more moving parts; gate thresholds also policy; rule ordering matters.
- Explainability: rationale = ordered list of fired gates + score decomposition.
- Double-counting control: gates operate on bundles, same single-count groups.
- Complexity: medium.

### Candidate C — Confidence-aware evidence fusion (research option)
- Model evidence with reliability/confidence, combine via Bayesian/Dempster–Shafer-style
  weighting that downgrades uncertain or missing evidence and reports a belief-interval rather
  than a point score.
- Pros: principled handling of missing/uncertain evidence; naturally yields
  `INSUFFICIENT_EVIDENCE` when belief mass unresolved; best long-term honesty.
- Cons: substantially more complex; harder to explain to non-technical reviewers; needs
  calibration data we do not currently have.
- Explainability: intervals + belief assignment need careful UX; rationale is indirect.
- Double-counting control: handled by frame-of-discernment definition (single-count groups still
  needed).
- Complexity: high; recommended as future research, not the Phase 6 default.

**Recommendation (proposal, awaiting human decision):** adopt **Candidate B** as primary
(rule + evidence hybrid) with **Candidate A** as the simpler evaluable fallback; defer Candidate C
to a research phase. All three keep the fusion weights/bands as **uninitialized policy
parameters** to be set and validated by humans during Phase 6 enablement.

---

## 10. Threshold policy design (PROPOSED DESIGN)

**Two independent layers — never merged:**

1. **ML operating threshold** (model property): frozen **0.435** for the EXP003 forgery model.
   Used only to discretize the `image_forgery` bundle into `forgery_ml_flagged` (see 8.2). It says
   nothing about end-user risk band.
2. **Risk-band boundaries** (policy property, configurable, currently UNDEFINED pending human
   input): e.g., `LOW | MEDIUM | HIGH` plus `INSUFFICIENT_EVIDENCE` for incomplete evidence.
   Boundaries must be (a) configured in `app/config.py` (or a policy module), (b) *validated on a
   labelled hold-out before enablement* (never guesstimated in code), and (c) documented in the
   report with the exact thresholds used for the decision.

**Proposed band semantics (shape only; numeric boundaries = human decision, Section 13):**

| Band | Meaning | User action shown |
|------|---------|-------------------|
| LOW | evidence broadly consistent with a genuine document; no material anomalies | proceed with normal caution (still not "verified identity") |
| MEDIUM | some anomalies or unconfirmed fields; recommend review | review |
| HIGH | gate fired or strong evidence of manipulation / mismatch / forgery | do not accept / escalated review |
| INSUFFICIENT_EVIDENCE | key evidence absent or errored; unknown ≠ safe | manual review required; do not treat as low risk |

**Cross-field / format consistency is proposed as a future extension signal** (NOT CURRENTLY
AVAILABLE; do not wire in until actually implemented).

---

## 11. Risk score & rationale/explainability design (PROPOSED DESIGN)

### 11.1 Risk score semantics
- `risk_score` (0..1): direction DISAGREES with the current `score` (which is a "confidence"
  toward verification). Convention proposal: **higher risk_score = higher risk**, presented
  alongside the (unchanged) legacy `score` for compatibility.
- Where the legacy binary `status` remains at the top level, the proposed report adds
  `risk: { risk_score, risk_band, evidence_complete, evidence: EvidenceRecord[], fired_rules,
  policy: { band_thresholds used, ml_threshold_used } }`.

### 11.2 Rationale generation (replacement for the free-form buckets in `create_explainability`)
- Built **from the evidence records and fired rules**; every rationale row references an
  `evidence_id` and states: value, status, direction (raises/lowers/no-effect), and threshold used.
- Absence statements are explicit, e.g. "Face comparison evidence is ABSENT — result is
  incomplete; do not treat as a successful face check." (never "face similar").
- Warnings assembly: any `absent/error` critical evidence → warning surfaced first; ML caveats
  from EXP003 (text-attack weakness; below-chance unseen ranking) are echoed when `image_forgery`
  is the deciding factor.
- Claim-boundary footer (every report): "AI-assisted risk assessment. This is a risk indicator,
  not a legal or identity-verification statement. Decisions must follow your compliance policy."
- Heatmap/attention remain as *supporting visual evidence* linked to the `image_forgery` bundle;
  they do not produce numeric risk on their own.

---

## 12. API contract design (PROPOSED DESIGN — additive, backward-compatible)

No endpoint changes; the existing contract keeps working. Proposed additions to the **report
object** returned by `POST /verify/run` and `GET /verify/report/{id}`:

```
report.risk = {
  risk_score: number,            # 0..1, higher = higher risk
  risk_band: "LOW"|"MEDIUM"|"HIGH"|"INSUFFICIENT_EVIDENCE",
  evidence_complete: boolean,
  evidence: [
    { id, source, metric, value|null, status, confidence, verdict_low_level?, detail }
  ],
  fired_rules: [string],          # ids of fired gates (Candidate B)
  policy: { band_thresholds: {...} , ml_threshold: 0.435 },
  warnings: [string]
}
```

- `POST /verify/run` accepts the same inputs (multipart `request_id` OR files) — unchanged.
- `GET /verify/history` items may add optional `risk_band` string (additive; existing fields
  unchanged).
- DB: Phase 6 adds `risk_score FLOAT`, `risk_band VARCHAR`, and optionally `evidence_json JSON`
  to `verifications` via a new additive migration (columns nullable; `reasons_json` untouched).
- Errors/404 behavior unchanged; a new explicit 4xx "insufficient evidence" is NOT introduced at
  the transport layer (state lives in the payload, not the HTTP code).

---

## 13. Frontend requirements (PROPOSED DESIGN — additive)

- **VerifyPage report view:** add a risk section showing:
  - risk band badge (LOW/medium/high + INSUFFICIENT_EVIDENCE), color-coded;
  - risk score alongside legacy "confidence score" (label conventions changed to
    "Risk score" / "Evidence completeness");
  - per-evidence summary rows (id, value/absent, confidence, one-line meaning);
  - fired-rule chips and the warnings list (absent-evidence warnings first, ML caveats);
  - claim-boundary footer text.
- **Explicit states:** when `risk_band == INSUFFICIENT_EVIDENCE`, the UI must show "Evidence
  insufficient — manual review required" and must NOT show a green "verified/approved" treatment;
  `status` display text should read `review` visually rather than implying verification.
- **HistoryPage/Admin:** optional risk-band chip on history items; Admin stats may add risk-band
  distribution (Phase 6).
- **Constants:** remove client-side duplicate of the pass threshold
  (`VERIFICATION_THRESHOLD`); thresholds flow from the policy block in the report.
- No frontend changes in Phase 5.1.

---

## 14. Test strategy (PROPOSED DESIGN — list to implement in Phase 6)

1. **Response-shape/backward-compat:** every existing report field still present; new `risk`
   block present; types updated.
2. **Evidence availability matrix:** parametrized tests for all combinations of
   face / image_forgery / ocr = {available, absent, error}; expected band + warnings for each.
3. **Unknown ≠ safe:** cases where evidence is absent → never `LOW`; assert
   `INSUFFICIENT_EVIDENCE` where defined; assert no "verified" wording.
4. **Threshold-policy separation:** changing band boundaries in policy config does not move the
   ML 0.435 operator; changing ML threshold does not touch band boundaries; both flows tested.
5. **Double-count guard:** unit test that one image produces exactly ONE `image_forgery` bundle
   record and one OCR pass produces ONE `ocr_quality` record even when sub-signals present.
6. **Fusion candidates:** per-candidate unit tests (A/B and, where feasible, C) on synthetic
   evidence vectors; document expected outputs.
7. **Explainability:** every rationale row references a valid `evidence_id`; absent/error rows
   produce explicit absence wording; machine-check that decisive rationale matches fired rules.
8. **Claim-boundary lint:** static test asserting forbidden phrases ("identity verified",
   "document authentic", "Aadhaar", "KYC") never appear in generated report text templates.
9. **DB migration test:** additive columns land clean on both MySQL and SQLite paths; existing
   rows readable after migration.
10. **Frontend:** render for each band (incl. INSUFFICIENT_EVIDENCE); no green "approved"
   styling for absent-evidence band; download-HTML includes new risk section.

Reuse the existing pytest suite (`backend/app/tests`) for 1–9 and Vitest/RTL (existing) for 10.

---

## 15. Implementation plan (Phase 6 — NOT STARTED, proposal)

Suggested order (each gated on human approval of Sections 9–11 policies):
1. Introduce `EvidenceRecord` types + normalizers wrapping existing producers (no scoring yet).
2. Implement bundle collapse (image_forgery, ocr_quality) + availability/status logic.
3. Implement fusion Candidate B rules + Candidate A score path behind policy config.
4. Wire EXP003 frozen checkpoint into the image-forgery bundle's ML sub-signal (replacing the
   untrained placeholder; no re-training).
5. Add `risk` block to report output (additive) + DB migration (nullable columns).
6. Frontend risk display + constants cleanup.
7. Backfill tests (Section 14) and validate band thresholds on a labelled hold-out before
   enabling in production.
8. Documentation: config matrix, policy-owner sign-off.

**Deliberately deferred:** Candidate C research; liveness/anti-spoof; cross-field consistency;
issuance checks — all require new data/models and are outside Phase 6 scope decisions here.

---

## 16. Open questions / human decisions needed

1. **Primary fusion candidate:** B (rule+hybrid, recommended) or A (weighted) or C (research)?
2. **Band boundary values** for LOW/MEDIUM/HIGH and the `INSUFFICIENT_EVIDENCE` trigger
   conditions (policy input).
3. Whether to wire the frozen EXP003 checkpoint into production forgery evidence in Phase 6
   given its documented below-chance unseen-card ranking (flagged as *weak evidence*, not a
   decision-maker), or to keep forgery ML out of the score until a new model exists.
4. Whether liveness (currently a stub) should be removed from the UI/claims now (recommended) or
   kept visibly "experimental".
5. Risk-band policy owner & compliance phrasing sign-off before any UI copy uses "approve/reject".
6. Whether to add cross-field consistency as a future Phase 6+ signal (proposal keeps it reserved).

---

## 17. Safety & claim boundaries (summary of the proposal)

- Outputs are **risk indicators**, never legal/accreditation statements.
- Use: "AI-assisted risk assessment", "evidence indicates elevated risk", "evidence insufficient —
  manual review required".
- Never: "identity verified", "document authentic", "Aadhaar/KYC cleared", "fraud-free".
- Unknown evidence is surfaced as absent and handled as `INSUFFICIENT_EVIDENCE`, not safety.
- ML forgery evidence remains one, honestly-labeled weak signal per the frozen EXP003 report.

---

```
PHASE 5.1:
DESIGN READY FOR HUMAN REVIEW

RISK ENGINE IMPLEMENTATION:
NOT STARTED

ML EXPERIMENTATION:
CLOSED
```

STOP — no implementation, no training, no API/frontend/DB changes in this phase.