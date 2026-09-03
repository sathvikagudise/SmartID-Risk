# Manual Testing — Results

This folder is for **manually recorded observations** from running cases through the existing
SmartID-Risk UI. It is not an automated test suite and not part of the frozen evaluation.

## Rules

- Store observations as **sanitized** text/Markdown files (e.g., `case_01.md`, `case_02.md`).
- Do **not** store: real PII, raw API responses containing sensitive information, secrets,
  credentials, or personal identity information.
- Record only what the UI displayed (observed behavior). Do not invent or normalise results.
- Do not create fake result reports.
- Manual observations are descriptive only and must not be used as experiment/benchmark metrics.

## Manual Test Result Template

```markdown
# Manual Test Result

Case:
Date:

Input:
- document:
- selfie:

Observed legacy result:
- status:
- confidence:
- face match:
- forgery risk:
- OCR accuracy:

AI-Assisted Risk Assessment:
- risk band:
- policy risk score:
- assessment status:

Evidence:
- face:
- liveness:
- document forgery:
- forgery ML:
- OCR:

Reasons:

Limitations:

Observed interpretation:

IMPORTANT:
This is a manual observation, not a formal evaluation metric.
```

## Expected observations (for reference, not fabricated results)

- `Forgery ML` — always **UNAVAILABLE** (EXP003 is evaluation-only and not integrated).
- `Liveness` — always **UNAVAILABLE** (stub; not validated).
- The legacy "Verified"/"Confidence %" banner reflects the original heuristic pipeline, **not** the
  AI risk assessment.
- Face matching on synthetic cartoon selfies may be limited (see `../README.md`).
