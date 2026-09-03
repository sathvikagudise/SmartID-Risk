# SmartID Risk

**Explainable Identity & Document Risk Engine**

SmartID Risk is an explainable identity and document risk assessment system designed to turn
imperfect verification signals into a structured risk assessment with explicit evidence states,
reasons, limitations, and uncertainty handling.

> **Scope note:** This project provides AI-assisted identity and document **risk assessment** only.
> It does not establish legal identity, government-issued document authenticity, or authoritative
> KYC approval, and it is not a fraud-prevention system. It is a triage-aid risk layer for digital
> onboarding workflows.

---

## 📌 Overview

Identity and document fraud risk is a real problem during digital onboarding. A forged, altered,
or mismatched document can pass a naive check, while noisy or missing signals can be silently
treated as "fine." SmartID Risk addresses this by combining available verification evidence into an
**explainable policy risk assessment**.

**Input:** an identity document image plus a selfie.

**Verification signals** collected during a single pass:

- **Face similarity** — compares a detected face on the document with the selfie.
- **Document forgery indicators** — heuristic forensics (e.g., error-level analysis, keypoint
  matching, edge/noise cues) over the document.
- **OCR quality** — extracted text and per-field confidence.
- **Liveness representation** — present, but currently **UNAVAILABLE** (a stub; not a real
  anti-spoofing signal).
- **Experimental ML forgery signal** — an independently evaluated forgery classifier that is
  **intentionally not used operationally** (see [ML Evaluation & Limitations](#ml-evaluation--limitations)).

These signals are covered by an **evidence abstraction** with explicit states, then fused through a
**policy-based risk engine** into a risk band, a **policy risk score**, **supporting evidence**, and
explicit **limitations**. A key design principle: **unavailable or failed evidence is never
silently interpreted as low risk.**

---

## ✨ Features

- Identity document + selfie verification workflow.
- Face similarity assessment.
- Document forgery heuristic analysis.
- OCR quality assessment.
- Explicit evidence states: `AVAILABLE` / `UNAVAILABLE` / `UNKNOWN` / `FAILED`.
- Policy-based risk scoring with `LOW` / `MEDIUM` / `HIGH` / `INSUFFICIENT_EVIDENCE` outcomes.
- Explainable reasons and evidence-level limitations.
- Uncertainty-aware decision handling (`INSUFFICIENT_EVIDENCE` when critical evidence is missing).
- Correlated-evidence double-counting protection.
- Deterministic risk evaluation (identical inputs → identical outputs).
- Decisive gates that can override the weighted score (e.g., high-confidence face mismatch).
- Regression, scenario, boundary, malformed-input, evidence-state, and determinism tests (225 pass).
- Frontend risk dashboard with reasons, evidence, and missing-evidence warnings.

The experimental ML forgery model is kept **separate from the operational risk path** and is never
used as risk evidence.

---

## 🛠️ Tech Stack

### Frontend
- React
- TypeScript
- Vite (dev server on port `3000`)

### Backend
- Python
- FastAPI
- Uvicorn (ASGI server, port `8080`)

### Computer Vision / ML
- OpenCV (`opencv-python`)
- Pillow
- NumPy
- `face_recognition` and `facenet-pytorch` (MTCNN + ArcFace) for face handling/embedding
- `pytesseract` (plus the CRAFT + CRNN OCR path used by the original pipeline) for text extraction
- PyTorch / torchvision (for the experimental ResNet forgery classifier)
- `python-jose`, `passlib[bcrypt]`, `cryptography` for auth/security

### Testing
- pytest (backend tests)

---

## 📂 Folder Structure

```
smartidverification/
├── backend/
│   └── app/
│       ├── risk_engine/       # deterministic explainable risk engine + tests
│       ├── verification/      # original Smart ID verification pipeline
│       ├── auth/              # JWT authentication
│       ├── schemas/           # Pydantic API schemas
│       └── main.py            # ASGI app (`app` object)
├── frontend/
│   └── src/
│       ├── features/verification/  # RiskDashboard, risk types
│       └── pages/                  # VerifyPage, etc.
├── experiments/
│   ├── configs/              # frozen experiment configs
│   ├── scripts/              # train/evaluate/verify scripts
│   └── results/              # frozen checkpoints + metrics (not committed)
├── evaluation/
│   ├── reports/              # phase-by-phase technical reports
│   └── repro_phase7_3/       # held-out reproducibility artifacts
├── docs/                     # architecture, evaluation, reproducibility, demo notes
├── manual_testing/           # safe synthetic fixtures + manual test kit
├── requirements.txt          # Python dependencies (root level)
├── .gitignore
└── README.md
```

`data/` (raw datasets, manifests/splits), `models/` (large binaries), caches, virtual
environments, `node_modules/`, `.env`, and runtime uploads/logs are excluded from version control.

---

## ⚙️ Installation Guide

### 1. Clone the repository

```bash
git clone https://github.com/sathvikagudise/SmartID-Risk
cd SmartID-Risk
```

### 2. Backend setup

```bash
cd backend
python -m venv venv
venv\Scripts\activate          # Windows:  venv\Scripts\activate
                              # macOS/Linux: source venv/bin/activate
pip install -r ../requirements.txt
```

> The Python dependency manifest lives at the **repository root** (`requirements.txt`), so it is
> referenced as `../requirements.txt` from the `backend/` directory.

### 3. Environment configuration

```bash
cp .env.example .env          # then edit values as needed; never commit .env
```

### 4. Start the backend

```bash
uvicorn main:app --host 127.0.0.1 --port 8080
```

The backend serves the ASGI `app` object defined in `backend/main.py`. Use port `8080` so it
matches the frontend defaults.

### 5. Frontend setup

```bash
cd frontend
npm install
npm run dev
```

The Vite dev server runs on **port 3000** and proxies `/auth` and `/verify` to the backend at
`http://127.0.0.1:8080`. Open `http://localhost:3000` in your browser.

---

## 🌐 Environment Variables

The project does not require environment variables to run the local demo. If you want to
customize settings, copy `backend/.env.example` to `backend/.env` and adjust values such as the
`SECRET_KEY` and token expiry. Sensitive values must never be committed to the repository; the real
`.env` file is excluded via `.gitignore`.

---

## 🚀 Deployment

**LOCAL DEMO / PORTFOLIO / BUILDATHON DEMONSTRATION.**

The project is verified to run end-to-end locally (auth, upload, full verification path, risk
block, determinism, failure recovery). It is **not** a production deployment.

The experimental ML forgery checkpoint (EXP003) was independently evaluated and intentionally
**not** promoted into the operational risk path because of poor unseen-card generalization. See
[ML Evaluation & Limitations](#ml-evaluation--limitations).

No cloud deployment instructions are provided here because a live deployment has not been
validated. The repository is intended as a local demo and portfolio/buildathon artifact.

---

## 🧪 Testing

Backend risk-engine tests (225 passing):

```bash
cd backend
python -m pytest app/risk_engine/tests/ -v
```

Legacy service tests (`app/tests/`, with some pre-existing environment-related failures):

```bash
cd backend
python -m pytest app/tests/test_services.py -v
```

Frontend checks:

```bash
cd frontend
npm run typecheck     # tsc --noEmit
npm run lint          # biome check src/
npm run build         # tsc -b && vite build
```

The test suite covers risk-engine unit tests, scenario tests, regression tests, malformed-input
tests, boundary tests, determinism tests, evidence-state tests, and route-level integration checks.
Some environment-related test limitations exist (e.g., an `httpx`/`starlette` version
incompatibility that prevents certain route-level TestClient tests, and frontend unit-test runner
availability). These are known and documented in `evaluation/reports/`.

---

## 📖 API / System Workflow

```
Identity Document + Selfie
        ↓
Verification Layer
        ↓
Evidence Abstraction
        ↓
Policy-Based Risk Engine
        ↓
Risk Assessment
        ↓
Reasons + Evidence + Limitations
```

1. **Verification Layer** — runs face matching, document forgery heuristics, and OCR once, and
   reuses the results.
2. **Evidence Abstraction** — wraps each signal in an `EvidenceRecord` with an explicit state
   (`AVAILABLE` / `UNAVAILABLE` / `UNKNOWN` / `FAILED`).
3. **Policy-Based Risk Engine** — fuses evidence with double-count protection, applies decisive
   gates, and computes a **policy risk score**.
4. **Risk Assessment** — outputs a risk band (`LOW` / `MEDIUM` / `HIGH` / `INSUFFICIENT_EVIDENCE`).
5. **Reasons + Evidence + Limitations** — every decision carries explainable reasons, supporting
   evidence, and claim boundaries.

**Core principle:** unavailable or failed evidence is never silently interpreted as low risk; it
surfaces explicit warnings and can yield `INSUFFICIENT_EVIDENCE` rather than a misleading low score.

---

## Risk Engine Explanation

The risk engine (`backend/app/risk_engine/`) is a deterministic, explainable policy layer:

- **Evidence states** — each source is explicitly `AVAILABLE` / `UNAVAILABLE` / `UNKNOWN` /
  `FAILED`; there is no implicit "assume it's fine" path.
- **Policy-based scoring** — a weighted fusion of face, forgery-heuristic, and OCR evidence.
- **Separate ML vs. policy thresholds** — the experimental ML operating threshold is kept entirely
  out of the policy layer.
- **Correlated-evidence protection** — evidence is fused at most once per group, so correlated
  signals cannot inflate the score.
- **`INSUFFICIENT_EVIDENCE`** — when critical evidence is missing/failed/unknown, the score is
  `None` rather than a low-risk guess.
- **Explainability** — each reason maps to specific supporting evidence and includes limitations.
- **Deterministic behavior** — identical inputs produce bit-identical outputs.

---

## ML Evaluation & Limitations

**Experimental only — not production-integrated.** A forgery classifier (EXP003, ResNet-18 at
224x224) was trained and evaluated under a frozen, card-disjoint FantasyID split.

| Metric | Validation | Unseen-card test |
|--------|-----------|------------------|
| ROC-AUC | 0.9906 | **0.4386** |
| False-positive rate (at frozen operating threshold) | 5.6% | **≈ 75.3%** |

The validation ROC-AUC looks strong (0.9906), but the unseen-card ROC-AUC (0.4386, below chance)
indicates a large generalization gap. The observed performance gap is consistent with a substantial
domain/generalization problem and may also be consistent with shortcut-learning effects; the
experiment does not by itself prove the cause.

Because of this result, the **EXP003 ML forgery signal is evaluation-only and intentionally not used
by the production-safe operational risk path.** The risk engine runs entirely on face +
forgery-heuristic + OCR evidence.

---

## 🤝 Contributing

This is a portfolio/buildathon project. Suggestions and improvements are welcome, but any change
must preserve the project's honest evaluation and safety posture: do not promote the experimental
ML model into the operational risk path, do not add unsupported accuracy claims, and keep the
repository free of private data and secrets.

---

## 🔒 Security

- No secrets, tokens, or credentials are committed.
- No real identity documents or real selfies are included; the repository uses **synthetic/demo
  fixtures** only (see `manual_testing/`).
- PII is not logged or exposed by the risk evidence block (it stores field names, numeric scores,
  method names, and short notes only).
- Uploaded documents should be handled with care and are excluded from version control.
- The experimental ML model must not be represented as a validated production fraud detector.

This is a research/prototype system, not a production security-certified system; no stronger
security guarantees are claimed.

---

## 📄 License & Data Licensing

**Source code:** no license file is included in this repository, so no source-code license is
claimed. Please contact the author for permission questions.

**Dataset (FantasyID, Zenodo record 17063366):** this project uses the dataset under its published
terms, which are not owned or re-licensed by this project.

- **Train/test portions** of FantasyID are documented as **CC-BY-4.0 / commercial use permitted**
  according to the Zenodo record and bundled README.
- The dataset's **separate restricted validation portion** is under a **non-commercial academic
  restricted** license and must **not** be represented as commercially usable.

This is not a legal determination; refer to the official Zenodo record and its bundled licensing
README for authoritative terms.

---

## 👨‍💻 Author

### Gudise Sathvika

GitHub: [https://github.com/sathvikagudise](https://github.com/sathvikagudise)

---

## ⭐ Support

If you find the project useful or interesting, give it a **star** on GitHub and feel free to
contribute or open an issue. Thank you for reading.
