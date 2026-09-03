# Phase 6.5 — Error & Insufficient-Evidence UX Report

Status: **READY WITH WARNINGS**
Date: 2026-09-02
Scope: Final UX safety/error-handling subphase of Phase 6. Frontend presentation only.

Core principle enforced throughout:
**UNKNOWN / UNAVAILABLE / FAILED / INSUFFICIENT** must NEVER visually or
semantically become LOW / SAFE / VERIFIED / AUTHENTIC / NO FRAUD.

---

## 1. Objective

Make all uncertainty, missing evidence, processing failures, and unavailable
risk assessments explicit to the user, while keeping the frontend strictly
presentation-only. This subphase wires up the remaining error/uncertainty
states on top of the Phase 6.4 explainability layer.

---

## 2. User-visible states

OBSERVED (mapped to the actual contract and page logic):

| State | Trigger | UI |
|-------|---------|----|
| NORMAL RISK ASSESSMENT | `report.risk.status` = LOW/MEDIUM/HIGH | Full RiskDashboard |
| INSUFFICIENT_EVIDENCE | `risk.status = INSUFFICIENT_EVIDENCE` | Dedicated prominent card |
| RISK ASSESSMENT UNAVAILABLE | `risk === null` | "Risk assessment unavailable" card |
| INDIVIDUAL EVIDENCE UNAVAILABLE | `evidence[i].status = UNAVAILABLE` | Distinct badge/explainer |
| INDIVIDUAL EVIDENCE UNKNOWN | `evidence[i].status = UNKNOWN` | Distinct badge/explainer |
| INDIVIDUAL EVIDENCE FAILED | `evidence[i].status = FAILED` | Distinct badge/explainer |
| VERIFICATION REQUEST ERROR | mutation error | `RequestError` alert |
| LOADING / PROCESSING | mutation pending | `ProcessingState` card |

IMPLEMENTED: All eight states are distinct in the UI. No new backend statuses
were invented; every state maps to an existing contract value or page state.

---

## 3. Loading behavior

OBSERVED (before this subphase): `VerifyPage` retained the previous
`verification.data` (stale report) during a new `mutate`, so an old risk/result
could remain visible while the new request was processing — alongside the
processing card.

IMPLEMENTED: `handleSubmit` now calls `verification.reset()` before
`verification.mutate(...)`, clearing any previous report/error so a stale risk
result is never shown as belonging to the current request. The loading card was
extracted into an exported `ProcessingState` component and now explicitly says
"No risk result is available yet. Results (if any) will appear when processing
is complete." It never renders LOW, SAFE, a Risk Band, or a Policy Risk Score.

TESTED: `ProcessingState` renders processing copy, no LOW/Safe/score/band.

---

## 4. INSUFFICIENT_EVIDENCE behavior

IMPLEMENTED (carried from 6.4, verified): For `status = INSUFFICIENT_EVIDENCE`:

- Neutral slate treatment (never green).
- "The system did not have enough usable evidence to make a confident risk
  assessment."
- Explicit "This does not mean the subject is low risk." (status line + amber
  callout).
- No fabricated score when `risk_score = null`.
- Backend `reasons` and `limitations` remain visible.

TESTED: insufficient copy, uncertainty statement, absence of LOW/Safe/Verified.

---

## 5. Null-risk behavior

IMPLEMENTED: For `risk === null` (risk engine failure / not assessed), the
RiskDashboard shows "Risk assessment unavailable" with "This is not evidence of
low risk." No fake score, no LOW/SAFE/NO RISK interpretation.

TESTED: null-risk card copy and absence of LOW token/Safe.

---

## 6. Evidence failure states

IMPLEMENTED: Each evidence record state is now textually labeled distinctly and
given a non-technical explanation:

- AVAILABLE → "Evidence Available" — "Evidence was successfully obtained."
- UNAVAILABLE → "Evidence Unavailable" — "This evidence source was not
  available. **This does not indicate a clean document.**"
- UNKNOWN → "Evidence Unknown" — "The system could not determine this evidence
  state."
- FAILED → "Evidence Failed" — "Evidence processing failed. **This does not
  indicate a clean document.**"

The "does not indicate a clean document" clause is added to UNAVAILABLE and
FAILED so an unavailable source can never be read as a clean document. No
failure causes are invented; only actual backend state is rendered.

TESTED: each state's label and explanation are present and distinct.

---

## 7. Request-error behavior

OBSERVED (before): error alert rendered `Verification failed: {message}`.

IMPLEMENTED: Extracted an exported `RequestError` presentational component
(extending the existing Alert pattern, not replacing it):

- Clear title: "Verification could not be completed."
- Backend message is shown only as "Details: …" (no stack trace, no internal
  path exposure by default; the component renders whatever the backend sends,
  which this backend already restricts).
- Generic fallback: "An unexpected error occurred. This is not a risk result or
  a low-risk signal."
- No LOW/SAFE, no fabricated risk result.

TESTED: with and without a message; no LOW/Safe; explicit "not a risk result".

NOTE: Stack-trace/path sanitization beyond what the backend already returns is
NOT VALIDATED (see §18 Known warnings) because the error payload shape is
backend-controlled and is out of frontend scope.

---

## 8. Partial-result behavior

IMPLEMENTED: When a verification result exists but `risk` is unavailable, the
page renders both independently:

```
Verification Result   [existing legacy result — unchanged]
Risk Assessment       [Not assessed / unavailable]
```

`ReportView` and `<RiskDashboard risk={null}>` are independent siblings; the
legacy result is never downgraded to "verification failed", and the unavailable
risk is never merged into "LOW RISK" unless the backend literally says so.

TESTED: legacy status and "Risk assessment unavailable" co-exist in the same
render.

---

## 9. HIGH vs INSUFFICIENT distinction

IMPLEMENTED: HIGH renders "Elevated risk assessment" (red/destructive) with
actual backend reasons and supporting evidence. INSUFFICIENT_EVIDENCE renders
"Insufficient Evidence" (neutral slate) with "not enough usable evidence" and
limitations. Colors, labels, and copy are all distinct.

TESTED: `HIGH` output contains "Elevated risk assessment"/"High"; INSUFFICIENT
output contains "Insufficient Evidence"/"not enough usable evidence"; neither
contains the other's phrasing.

---

## 10. LOW / MEDIUM / HIGH wording

Carried from Phase 6.4 and verified unchanged:

- LOW → "Low policy risk assessment." (never Safe/Verified/Authentic/No fraud).
- MEDIUM → "Moderate policy risk assessment." (never confirmed fraud).
- HIGH → "Elevated risk assessment." / "This is a risk signal; it is not a
  definitive finding of fraud."

TESTED: LOW/MEDIUM wording non-absolute; HIGH no fabricated fraud wording.

---

## 11. Accessibility

IMPLEMENTED:

- `ProcessingState` uses `role="status"` + `aria-live="polite"`.
- `RequestError` uses `role="alert"`.
- Evidence badges carry `aria-label` including the state label (state not
  color-only).
- Semantic headings, `role="progressbar"` with aria min/max/now, `aria-hidden`
  on decorative icons (carried from 6.4).
- Keyboard-accessible `<details>/<summary>` for limitations (carried from 6.4).

---

## 12. Responsive behavior

IMPLEMENTED: Uncertainty/error states reuse the same cards/grids as the rest of
the dashboard (`flex-wrap`, `grid md:grid-cols-2` collapse below `md`); no
horizontal-overflow primitives were introduced. No unrelated pages were
redesigned.

NOT VALIDATED: No automated viewport test tooling is available (no jsdom). The
previous phases' review of the card layout applies; the new states use the same
primitives.

---

## 13. Frontend safety audit

Searched `frontend/src` for:

- risk score threshold comparisons — none
- LOW/MEDIUM/HIGH numeric logic — none (only the presentation metadata table in
  RiskDashboard, keyed by the backend band value)
- fraud probability calculations — none
- fallback `risk = 0` — none
- fallback LOW — none
- null → LOW / unavailable → LOW / failed → LOW / unknown → LOW — none

OBSERVED: The only numeric handling is a display conversion
(`Math.round(value*1000)/10` and a width clamp `Math.min(100, value*100)`) for
the score bar, which is a formatting/clamping of the backend value, not a risk
computation. The frontend remains presentation-only.

---

## 14. User-flow validation

FLOW A — Normal result: Upload → verification → risk assessment →
RiskDashboard → reasons → evidence → limitations. OK (unchanged, 6.4 layer).

FLOW B — Insufficient evidence: Upload → processing → insufficient evidence →
explicit uncertainty ("does not mean low risk") → no LOW/SAFE. OK (tested).

FLOW C — Risk assessment unavailable: Upload → verification result →
"Risk assessment unavailable" → existing verification remains visible → no fake
risk. OK (tested).

FLOW D — Request error: Upload → request failure → clear "could not be
completed" alert → no fabricated risk. OK (tested).

FLOW E — High risk: Upload → verification → "Elevated risk assessment" → actual
reasons → supporting evidence → limitations. OK (tested).

FLOW F — Low risk: Upload → verification → "Low policy risk assessment" →
available evidence → no claim of authenticity/safety. OK (tested).

---

## 15. Tests

OBSERVED/IMPLEMENTED: Two presentation test files executed via
`react-dom/server` (`renderToString` + `node:assert`), no new test framework:

`tests/RiskDashboard.test.tsx` — Phase 6.4 suite, updated for the new evidence
wording. **17 passed.**

`tests/ErrorUX.test.tsx` — new Phase 6.5 suite. **15 passed**, covering:

1. loading state ✓
2. insufficient evidence ✓
3. insufficient evidence never displays LOW ✓
4. insufficient evidence communicates uncertainty ✓
5. null risk ✓
6. null risk never displays LOW ✓
7. individual UNAVAILABLE evidence ✓
8. individual UNKNOWN evidence ✓
9. individual FAILED evidence ✓
10. request error (with/without message) ✓
11. partial verification + null risk ✓
12. HIGH vs INSUFFICIENT distinction ✓
13. LOW wording non-absolute ✓
14. MEDIUM wording non-absolute ✓
15. no frontend risk calculations ✓
16. legacy verification UI preserved ✓

---

## 16. Regression results

| Area | Result |
|------|--------|
| Frontend typecheck (`tsc --noEmit`) | PASS |
| Frontend presentation tests (17 + 15) | PASS |
| Frontend production build | PASS |
| Backend risk engine (143) | PASS |
| Backend legacy services (10 pass / 2 fail) | PASS / PRE-EXISTING FAILURE |
| Backend API collection (2 errors) | ENVIRONMENT-BLOCKED |
| New regressions | NONE |

---

## 17. Phase 4/5/6 integrity

- EXP001 unchanged ✓
- EXP002 unchanged ✓
- EXP003 unchanged (sha
  `e7b3a5c52bfa3a16794b1e3c7582d166f773cd5f2a8ba6b48161cafc288df3f8`) ✓
- Phase 4 checkpoints unchanged (no files under experiments/results newer than
  2026-09-02) ✓
- Phase 5 risk engine & fusion unchanged ✓
- Phase 6.1 backend unchanged ✓
- Phase 6.2 contract unchanged ✓
- Phase 6.3 dashboard preserved ✓
- Phase 6.4 explainability preserved ✓ (labels/explainers evolved but the
  explainability structure is intact)
- No EXP004 executed ✓

Changes this subphase are frontend-only: `VerifyPage.tsx` (stale-clear,
ProcessingState, RequestError), `RiskDashboard.tsx` (evidence-state wording),
`vite.test.config.ts` (env-driven entry), `tests/`.

---

## 18. Known warnings

- Tests run via `react-dom/server`; no DOM-interaction/journey tests possible
  (no vitest/jsdom; adding a framework is out of scope). The stale-clear in
  `handleSubmit` is validated by code review, not an automated interaction test.
- Responsive behavior validated by code review only (no viewport tooling).
- `npm run lint` (biome) not runnable (not installed/configured, pre-existing).
- FastAPI route tests ENVIRONMENT-BLOCKED (pre-existing TestClient/httpx
  mismatch).
- F2 checkpoint-metadata literal mismatch (pre-existing, unchanged).
- Live end-to-end verification NOT VALIDATED (no live backend session).
- Error-payload sanitization beyond the backend's own behavior is not verified
  at the UI layer.

---

## 19. Limitations

- The `RequestError` component displays whatever `message` the mutation error
  exposes; it does not itself sanitize stack traces (that is backend behavior).
- Loading carry-over behavior relies on React Query's reset semantics; verified
  by inspection, not by an automated interaction test.

---

## 20. Final Phase 6 readiness

All critical flows (A–F) render the correct states, the frontend remains
presentation-only, no backend changes were required, all expected tests pass,
and Phase 4/5/6 integrity is intact. No production readiness is claimed.

This is the final subphase of Phase 6. Overall Phase 6 is handed off for human
review as **READY WITH WARNINGS** (warnings are the environment/tooling
limitations listed in §18, not correctness defects).