# Phase 6.4 — Explainability UX Report

Status: **READY WITH WARNINGS**
Date: 2026-09-02
Scope: Presentational explainability layer on top of the existing backend risk decision.

---

## 1. Objective

Make the existing backend risk decision understandable to a human reviewer by
connecting, in order:

```
Risk Assessment
    ↓
Decision
    ↓
Why?
    ↓
Supporting Evidence
    ↓
Missing / Limited Evidence
    ↓
Limitations
```

This is an **explainability presentation layer only**. It does NOT create a
second risk model, independently calculate risk, tune thresholds, or alter any
backend behaviour. The Phase 6.2 API contract is consumed verbatim.

---

## 2. Explainability design

OBSERVED: The frontend must answer "Why did the risk engine produce this
assessment?" and must NOT answer "Is this person fraudulent?".

IMPLEMENTED: `frontend/src/features/verification/RiskDashboard.tsx` was
restructured into the mandated hierarchy as a single vertical stack of cards:

1. Decision summary card (Risk Band, Policy Risk Score, Assessment Status).
2. "Why this assessment?" card (backend `risk.reasons`).
3. "Supporting Evidence" card (backend `risk.evidence`).
4. "Missing / Limited Evidence" treatment inside the insufficient/high context.
5. "Limitations" card (backend `risk.limitations`).

Each card maps to one backend field. No derived/interpreted risk category is
introduced; the band shown is `risk.status ?? risk.risk_band` and nothing else.

---

## 3. Decision summary

IMPLEMENTED: The top card shows:

- Risk Band (`risk.status ?? risk.risk_band`) — exact backend token.
- Policy Risk Score (`risk.risk_score`) — only when a numeric score exists.
- Assessment Status line (`risk.status`) with a `progressbar` indicator.

TESTED: renders for LOW / MEDIUM / HIGH / INSUFFICIENT_EVIDENCE; null score
and null risk handled without inventing values.

---

## 4. Reasons presentation

IMPLEMENTED: The "Why this assessment?" card renders ONLY `risk.reasons`
verbatim. Each reason shows the backend `message`. When `reason.evidence_id`
matches an evidence record, a "Supporting evidence: <id> (<status>)" note
links the reason to its evidence using the backend-provided identifier.

TESTED: reason messages render; HIGH's backend reason "Elevated document
forgery evidence." renders without being strengthened.

NOT VALIDATED: Semantic reason↔evidence linking beyond the single
`evidence_id` field — see §7.

---

## 5. Evidence presentation

IMPLEMENTED: The "Supporting Evidence" card renders each `risk.evidence`
record with:

- Friendly label (id mapping) plus a readable method/source label derived from
  the backend `source`/`metric` field where applicable (e.g. "Face verification",
  "Forgery heuristic", "OCR extraction").
- Evidence-state badge (AVAILABLE / UNAVAILABLE / UNKNOWN / FAILED).
- Qualitative result for AVAILABLE records via "Relevant value: <value>".
- Per-record limitation when the backend provides one.

No raw document images, full OCR text, PII, secrets, filesystem paths, or
auth tokens are rendered.

IMPLEMENTED (source label): a small mapper turns backend `source` tokens into
reviewer-friendly method names without exposing internals or raw paths.

---

## 6. Evidence-state presentation

IMPLEMENTED: Each state has an explicit non-technical explanation:

- AVAILABLE → "Evidence was successfully obtained."
- UNAVAILABLE → "This evidence source was not available."
- UNKNOWN → "The system could not determine this evidence state."
- FAILED → "The evidence source encountered an error."

TESTED: each state is distinguishable in the rendered output.

Many, the states UNKNOWN / UNAVAILABLE / FAILED are rendered with
neutral/amber/red icons and never a green "clean"/"safe"/"verified" semantic.

---

## 7. Reason/evidence relationship

OBSERVED: The backend contract exposes `reasons[].evidence_id` (string|null)
but no explicit reason↔evidence list keyed independently across multiple
records beyond that single id.

IMPLEMENTED: When `reason.evidence_id` matches an evidence record id, the
reason card annotates the matching evidence. When no identifier is present,
reasons and evidence are presented as clearly related but separate sections.

NOT VALIDATED: No invented relationships were added beyond the backend's own
`evidence_id` link; deeper attribution (e.g. which exact evidence drove the
final score) is not claimed because the contract does not expose it.

---

## 8. Limitations presentation

IMPLEMENTED: A dedicated "Limitations" card renders `risk.limitations` from
the backend. Limitations are first-class: the card title and a lead-in sentence
("These limitations describe what this assessment could not confirm.") are
always visible, and the list itself sits inside a semantic, keyboard-accessible
`<details>`/`<summary>` disclosure whose label remains obvious.

TESTED: limitations text renders; a `<details>`/`<summary>` pattern is emitted
for accessibility.

---

## 9. INSUFFICIENT_EVIDENCE UX

IMPLEMENTED: For `INSUFFICIENT_EVIDENCE`:

- Neutral slate treatment (never green).
- Explicit copy: "The system did not have enough usable evidence to make a
  confident risk assessment."
- Explicit: "This does not mean the subject is low risk." appears both in the
  status line and in a dedicated amber callout.
- When `risk_score` is null, no fake score is rendered.

TESTED: the "does not mean low risk" statement is present; LOW token and
Verified/Safe wording are absent.

---

## 10. LOW / MEDIUM / HIGH UX

- LOW: labeled "Low policy risk assessment." Never "Identity verified",
  "Document authentic", "No fraud", or "Safe". TESTED.
- MEDIUM: "Moderate policy risk assessment." with score, reasons, evidence, and
  limitations; neutral language. IMPLEMENTED.
- HIGH: "Elevated risk assessment." plus "This is a risk signal; it is not a
  definitive finding of fraud." Actual backend reasons and supporting evidence
  are shown — "Fraud detected" is never fabricated. TESTED that "confirmed
  fraud" / "confirmed fraud" wording is absent.

---

## 11. Risk-score presentation

IMPLEMENTED: The numeric score is labeled **"Policy Risk Score"** with the
clarifier "A policy risk score, not a fraud probability." No calibration is
claimed and no frontend transformation is applied other than the simple
`value*100` display already established in Phase 6.3.

TESTED: "Policy Risk Score" and "not a fraud probability" render; labels
"Fraud Probability" / "Probability of Fraud" / standalone "Confidence" are
absent.

---

## 12. Accessibility

IMPLEMENTED:

- Semantic headings (`<h>` via CardTitle) with a stable `id="why-assessment"`.
- `role="progressbar"` with aria-valuemin/max/now and an aria-label.
- Evidence badges carry `aria-label="{label}: {state}"` so state is not
  color-only.
- `aria-hidden` on decorative icons.
- Limitations uses a native keyboard-operable `<details>`/`<summary>` with an
  explicit text label and visible focus ring.
- Status is communicated in explicit text, not color alone.

TESTED: `<details>/<summary>` pattern present; icon-only decorative attributes.

---

## 13. Responsive behaviour

IMPLEMENTED: The layout uses flex-wrap and `grid gap-2 md:grid-cols-2`
(evidence cards collapse to one column below `md`). No horizontal-overflow
primitives were introduced. Only the risk dashboard card was touched; no
unrelated pages were redesigned.

NOT VALIDATED: No automated viewport test (no jsdom/visual tooling available in
this environment) — validated by code review of the responsive Tailwind classes.

---

## 14. Frontend-only logic verification

Search of the modified frontend files for risk calculations, thresholds,
LOW/MEDIUM/HIGH numeric comparisons, score arithmetic, or duplicated fusion
logic:

OBSERVED: none. The component reads `risk.status`, `risk.risk_band`,
`risk.risk_score`, `risk.reasons`, `risk.evidence`, and `risk.limitations`
verbatim. The only arithmetic is a formatting conversion
(`Math.round(value*1000)/10` to display a percentage), which is a display
conversion, not a scoring computation.

IMPLEMENTED/CLEAN: no frontend risk logic remains or was introduced.

---

## 15. Tests

OBSERVED/IMPLEMENTED: Added/expanded focused presentation tests in
`frontend/tests/RiskDashboard.test.tsx`, executed via the already-installed
`react-dom/server` (`renderToString` + `node:assert`). No new test framework
(Vitest/jsdom) was introduced, per scope.

Coverage (all use API-shaped fixtures):

1. risk reasons render from backend ✓
2. evidence records render ✓
3. AVAILABLE state distinguishable + explained ✓
4. UNAVAILABLE state distinguishable + explained ✓
5. UNKNOWN state distinguishable + explained ✓
6. FAILED state distinguishable + explained ✓
7. limitations render (first-class) ✓
8. INSUFFICIENT_EVIDENCE explanation present + not LOW ✓
9. LOW does not claim authentication/safety ✓
10. HIGH does not fabricate "fraud detected"/"confirmed fraud" ✓
11. risk score labeled Policy Risk Score ✓
12. null score does not render fake value ✓
13. risk=null displays not-assessed state ✓
14. legacy verification UI preserved (additive RiskDashboard; VerifyPage legacy
    heatmap/attention sections remain) ✓ (Validate page-level by code review)
15. no frontend risk recalculation introduced ✓

---

## 16. Test results

Frontend:
- TypeScript typecheck (`tsc --noEmit`): PASS
- Component presentation tests: **17 passed, 0 failed**
- Production build (`vite build`): PASS (pre-existing chunk-size warning only)

Backend (unchanged — this phase made no backend edits):
- Risk/application engine suite: **143 passed**
- Legacy `test_services.py`: **10 passed, 2 failed** (pre-existing
  `test_extract_fields`, `test_heatmap_no_image`)
- API suites (`test_verification.py`, `test_auth.py`): **2 collection ERRORS**
  (pre-existing `TypeError: Client.__init__() got an unexpected keyword
  argument 'app'` — httpx 0.28.1 vs starlette 0.27.0)

---

## 17. Regression results

| Area | Result |
|------|--------|
| Frontend typecheck | PASS |
| Frontend component tests (17) | PASS |
| Frontend production build | PASS |
| Backend risk engine (143) | PASS |
| Backend legacy services (10 pass / 2 fail) | PRE-EXISTING FAILURE |
| Backend API collection (2 errors) | ENVIRONMENT-BLOCKED |
| New regressions | NONE |

---

## 18. Backend integrity

IMPLEMENTED: This phase required and made **NO backend changes**. Confirmations:

- EXP001 unchanged ✓
- EXP002 unchanged ✓
- EXP003 unchanged (checkpoint sha
  `e7b3a5c52bfa3a16794b1e3c7582d166f773cd5f2a8ba6b48161cafc288df3f8`, mtime
  before 2026-09-02) ✓
- Phase 4 checkpoints unchanged (no files under experiments/results newer than
  2026-09-02) ✓
- Phase 5 risk engine & fusion unchanged ✓
- Phase 6.1 backend unchanged ✓
- Phase 6.2 API contract unchanged ✓
- No EXP004 executed (no EXP004 results/checkpoints/training; the only
  `EXP004_efficientnet_b2.json` file is a pre-existing, unrun config stub from
  the initial project commit) ✓

Only frontend files presentational change for this phase:
`RiskDashboard.tsx` (M since 6.4 rewrite), `tests/RiskDashboard.test.tsx`
(M), plus the pre-existing 6.3 edits to `types.ts` / `VerifyPage.tsx`.

---

## 19. Known warnings

- Component tests run via `react-dom/server`; no full DOM-interaction or
  React-Query-integration test is possible in this environment (no jsdom /
  vitest installed; adding a framework is out of scope). Interactive behaviour
  (details toggle, hover) is NOT VALIDATED by automated test.
- Responsive layout validated by code review only (no viewport test tooling).
- `npm run lint` (biome) is not runnable — biome not installed and no
  `biome.json` config exists (pre-existing, out of scope).
- FastAPI route tests are ENVIRONMENT-BLOCKED (pre-existing
  TestClient/httpx/starlette incompatibility).
- F2 checkpoint-metadata literal mismatch (pre-existing; unchanged).
- Live-image end-to-end verification is NOT VALIDATED (no live backend session).

---

## 20. Phase 6.5 readiness

The presentational explainability layer is functionally complete and all
expected tests pass. The warnings above are environment/tooling limitations,
not correctness defects. The phase is handed off for human review as
**READY WITH WARNINGS**.

Phase 6.4 does not claim calibrated probabilities, identity authentication,
production fraud detection, guaranteed forgery detection, fraud prevention, or
production readiness.
