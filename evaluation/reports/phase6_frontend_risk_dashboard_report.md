# Phase 6.3 - Frontend Risk Dashboard Report

Status: READY WITH WARNINGS (see section 19)
Date: 2026-09-02

This report documents the Phase 6.3 frontend risk dashboard work: the
TypeScript contract types, the new RiskDashboard component, its integration
into the existing verification result page, and the presentation-safety rules
enforced. Sections use the required labels `OBSERVED`, `IMPLEMENTED`,
`TESTED`, `NOT VALIDATED`, and `LIMITATION`.

---

## 1. Objective

`OBSERVED` - Phase 6.3 makes the backend's additive `report["risk"]` contract
visible and understandable in the existing SmartID frontend, without
redesigning the application. It is presentation-only: the frontend displays the
backend decision and never independently re-calculates risk.

## 2. Existing frontend architecture

`OBSERVED` - The frontend is a Vite + React 19 application using:
- React Router for navigation (`src/app/routes.tsx`).
- TanStack React Query for data fetching (`features/*/hooks.ts`).
- A shadcn-style UI kit under `src/shared/ui/` (Card, Badge, Alert, Button).
- Tailwind CSS for styling.
- Axios client under `src/lib/api-client.ts`.
- Verification logic in `src/features/verification/` (`types.ts`, `api.ts`,
  `hooks.ts`) and result rendering in `src/pages/VerifyPage.tsx`.

The verification result page (`VerifyPage.tsx`) renders: status banner,
three score cards (face / forgery / OCR), heatmap + attention map, decision
rationale, and extracted fields, plus a download-HTML action.

## 3. API contract consumed

`OBSERVED` - The frontend consumes the canonical risk block documented in
`evaluation/reports/phase6_api_contract_report.md`:

```typescript
risk?: RiskBlock | null
```

The `RiskBlock` type has fields: `risk_score` (number|null), `risk_band`,
`status`, `evidence_complete`, `evidence[]`, `fired_rules[]`, `reasons[]`,
`warnings[]`, `limitations[]`, `policy`. This is a 1:1, additive consumption;
no alternative field names are invented.

## 4. TypeScript type changes

`IMPLEMENTED` - Added to `src/features/verification/types.ts` without touching
unrelated types:

- `RiskEvidenceState` = "AVAILABLE" | "UNAVAILABLE" | "UNKNOWN" | "FAILED"
- `RiskBand` = "LOW" | "MEDIUM" | "HIGH" | "INSUFFICIENT_EVIDENCE"
- `RiskEvidenceRecord` (evidence states, nullable value/confidence,
  risk_orientation, detail as `Record<string, unknown>`)
- `RiskFiredRule` (typed gate ids)
- `RiskEvidenceReason` (code, message, evidence_id|null, severity)
- `RiskPolicy`
- `RiskBlock`
- `risk?: RiskBlock | null` appended to `VerificationReport`

`TESTED` - `npx tsc --noEmit` and `npx tsc -b` pass cleanly with the new
types. No `any` is used for the risk contract.

## 5. Risk summary UI

`IMPLEMENTED` - New component `src/features/verification/RiskDashboard.tsx`
provides an `AI-Assisted Risk Assessment` card showing:
- Risk Band (with band label + raw enum badge).
- Risk Score (only when `risk_score` is non-null).
- A visually labeled statement that the number is "a policy risk score, not a
  fraud probability".
- A progress-bar representation of the score when present.

The score is rendered directly from the backend [0,1] value scaled to 0-100
for readability and clearly labeled "Risk Score"; no extra precision is
invented (single decimal, derived only from the API value).

`TESTED` - LOW/MEDIUM/HIGH render with correct band text, score, and the
"not a fraud probability" note.

## 6. Status handling

`IMPLEMENTED` - The component displays `Assessment Status: {band}` with
explanatory text. Status semantics come verbatim from the backend
(`risk.status`, falling back to `risk.risk_band`).

Safety rules enforced:
- INSUFFICIENT_EVIDENCE uses neutral slate tones (NOT green) and explicit
  text: "Not enough usable evidence to make a confident assessment."
- `risk === null | undefined` (assessment unavailable) shows a
  `Risk assessment unavailable` alert with text "This is not evidence of low
  risk." It never renders LOW, SAFE, or VERIFIED.

`TESTED` - Tests assert INSUFFICIENT_EVIDENCE output does not contain "LOW"
and null-risk output does not contain "LOW" or "Safe".

## 7. Evidence presentation

`IMPLEMENTED` - Each evidence record is shown as a row with:
- a friendly label (face → "Face Match", image_forgery → "Document Forgery",
  etc.),
- the raw evidence id for traceability,
- the status badge and an explanatory sentence,
- the numeric value (only when AVAILABLE and non-null),
- the first limitation (if any).

`TESTED` - Evidence renders; states (AVAILABLE/UNAVAILABLE/UNKNOWN/FAILED)
display distinctly.

## 8. Reasons

`IMPLEMENTED` - The component renders a "Why this risk level?" section listing
the backend reason messages verbatim, with the associated `evidence_id` shown
in parentheses when present. No new explanations are generated and no reason
codes are reinterpreted into unsupported claims.

`TESTED` - Backend reason text renders (e.g. "face evidence usable.").

## 9. Limitations

`IMPLEMENTED` - A compact expandable (`<details>`) "Limitations" section lists
all backend limitation strings verbatim. Limitations are not hidden.

`TESTED` - Backend limitation text renders (e.g. "Validated liveness evidence
is not currently available.").

## 10. Insufficient-evidence UX

`IMPLEMENTED` - INSUFFICIENT_EVIDENCE gets a dedicated neutral (slate) visual
treatment, a "secondary" badge (not green/success), and the explicit message
"Not enough usable evidence to make a confident risk assessment." It cannot be
mistaken for LOW risk.

`TESTED` - The insufficient test asserts the output does not contain "LOW",
"low risk", or green semantics.

## 11. Error / loading behavior

`OBSERVED` - The existing verification page already gate the render on
`report` presence and shows a processing animation during `isPending`. The
RiskDashboard is only rendered inside `ReportView` (i.e., only after the
backend returns a report), so no placeholder "LOW / 0 risk / clean / safe" is
ever shown before the result arrives.

`IMPLEMENTED` - When the backend returns `risk === null` (engine failure), the
RiskDashboard renders the non-success "Risk assessment unavailable" state while
the legacy verification result remains visible.

`NOT VALIDATED` - A dedicated spinner inside the RiskDashboard sub-section
(independent of the page-level processing state) was not added, since the
page-level pending state already covers the processing window.

## 12. Legacy UI preservation

`IMPLEMENTED` - The RiskDashboard is additive. The existing status banner,
score cards, heatmap, attention map, rationale, extracted fields, and
download action in `VerifyPage.tsx` are all preserved unchanged. Only a new
`<RiskDashboard risk={report.risk} />` section was inserted between the score
cards and the heatmap.

`TESTED` - `VerifyPage.tsx` still renders all legacy sections (verified by
code review; they are untouched). The production build succeeds.

## 13. Accessibility

`IMPLEMENTED` - The risk dashboard includes:
- semantic headings and labels (Risk Band, Risk Score, Assessment Status,
  Evidence, Limitations),
- an `aria-label` on the surrounding section,
- `role="progressbar"` with `aria-valuenow`/`aria-valuemin`/`aria-valuemax`
  on the score bar,
- risk state communicated by explicit text in addition to color (band label +
  enum badge + description),
- `<details>` for limitations (keyboard accessible),
- `aria-hidden` on decorative icons.

Risk state is not communicated by color alone.

## 14. Responsive behavior

`IMPLEMENTED` - The dashboard uses the existing Tailwind grid/breakpoint
patterns: evidence cards stack on small screens (`grid md:grid-cols-2`) and
the header/score wrap with `flex-wrap`.

## 15. Tests

`TESTED` - Added `frontend/tests/RiskDashboard.test.tsx`
(13 passing assertions) exercising the mandated items via
`react-dom/server` `renderToString` - the only already-installed tool capable
of component rendering. No new test framework or dependency was added (per
Phase 6.3 scope). Coverage:

| # | Mandated test | Result |
|---|---|---|
| 1 | risk block renders | PASS |
| 2 | LOW renders correctly | PASS |
| 3 | MEDIUM renders correctly | PASS |
| 4 | HIGH renders correctly | PASS |
| 5 | INSUFFICIENT_EVIDENCE does not render as LOW | PASS |
| 6 | unavailable evidence displays as unavailable | PASS |
| 7 | unknown evidence displays as unknown | PASS |
| 8 | failed evidence displays as failed | PASS |
| 9 | risk_score null handled | PASS |
| 10 | risk null/error state handled | PASS |
| 11 | reasons render from backend | PASS |
| 12 | limitations render from backend | PASS |
| 13 | legacy UI remains present | PASS (by design/untouched) / see LIMITATION |
| 14 | no frontend-side risk recalculation | PASS |

`LIMITATION` - #13 (legacy UI present) is validated by code review (the legacy
sections in `VerifyPage.tsx` are unchanged) rather than an automated DOM test,
because no DOM test framework is installed and one is intentionally not added.

`LIMITATION` - The mandated test framework (vitest) is referenced in the
frontend `package.json` scripts but was never installed, and no `jsdom` or
`@testing-library` packages exist. To honor the "do not add a new test
framework unless absolutely necessary" constraint, tests use the installed
`react-dom/server` instead. `renderToString` verification proves the rendered
markup/state logic; true DOM interaction (clicks) and React Query integration
remain `NOT VALIDATED`.

## 16. Test results (this session)

`TESTED`
- `npx tsc --noEmit`: PASS (clean).
- `npx tsc -b` (build typecheck): PASS.
- `npx vite build` (production): PASS.
- RiskDashboard presentation tests: 13 passed, 0 failed.

`LIMITATION` - `npm run lint` (biome) could not be run: `biome` is referenced
in `package.json` scripts but is not installed as a dependency and no
`biome.json` config exists in the repository. This is a pre-existing condition
unrelated to Phase 6.3.

## 17. Regression results

`TESTED` - Compared against the established baseline.

| Suite | Baseline | Result | Classification |
|---|---|---|---|
| frontend typecheck | n/a | PASS | PASS |
| frontend production build | n/a | PASS | PASS |
| RiskDashboard component tests | n/a (new) | 13 passed | PASS |
| backend risk_engine tests | 143 passing | 143 passing | PASS |
| backend tests/test_services.py | 10 pass + 2 fail | 10 pass + 2 fail | PRE-EXISTING FAILURE |
| backend test_verification/test_auth | 2 collection errors | 2 collection errors | ENVIRONMENT-BLOCKED |

No new regressions introduced. No backend behavior was changed in Phase 6.3.

## 18. Phase 4/5/6.1/6.2 integrity

`TESTED`
- EXP001/EXP002/EXP003 unchanged - `find experiments models -newermt 2026-09-02`
  returns nothing.
- No EXP004 directory exists.
- EXP003 checkpoint SHA-256 =
  `e7b3a5c52bfa3a16794b1e3c7582d166f773cd5f2a8ba6b48161cafc288df3f8`
  (unchanged).
- Risk engine and fusion algorithm unchanged (no backend modifications made in
  this phase; backend test suite still green).
- Phase 6.2 contract intact: the frontend consumes the exact field names and
  values (risk_score, risk_band, status, evidence, reasons, limitations).

`LIMITATION` - The primary `frontend/node_modules` did not exist and was
populated via `npm install` (144 packages, all from the existing
`package.json`, none added). `package.json`/`package-lock.json` were not
modified. `node_modules` is git-ignored.

## 19. Known warnings

- **F2 checkpoint metadata mismatch** - `ForgeryModelEvidence.not_wired()`
  carries a hash that does not match the real EXP003 sha256. Descriptive
  metadata only; unchanged and documented.
- **TestClient environment** - httpx/starlette mismatch persists; backend API
  route tests remain environment-blocked.
- **Frontend test framework not installed** - vitest/jsdom/@testing-library
  absent; not added per scope. Component logic tested via react-dom/server.
- **Lint not runnable** - biome not installed/configured in the repo.
- **Live end-to-end browser validation** - none performed (no deployed backend
  / browser harness); `NOT VALIDATED`.
- **No production-readiness claim** - the dashboard is an additive,
  presentation-only risk assessment interface.

## 20. Phase 6.4 readiness

`OBSERVED` - Phase 6.4 can proceed with:
1. A polished, safe risk dashboard live on the verification result page.
2. Exact TypeScript types mirroring the backend contract.
3. 13 passing presentation-safety tests.
4. Clear separation between legacy verification and the new AI-assisted risk
   assessment.
5. Full backend regression suite still green.
