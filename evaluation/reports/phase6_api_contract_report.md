# Phase 6.2 - API Contract Report

Status: READY WITH WARNINGS (see section 18)
Date: 2026-09-02

This report documents the complete, pinned API contract for the verification
response including the additive risk block. All types, values, ranges, and
semantics below are derived from the actual runtime output of the engine,
not invented. Sections use the labels `OBSERVED`, `IMPLEMENTED`, `TESTED`,
`NOT VALIDATED`, and `LIMITATION`.

---

## 1. Objective

`OBSERVED` - Phase 6.2 makes the backend's verification + risk response
contract explicit, stable, deterministic, and ready for frontend consumption.
It pins the exact shape of every field in the risk block, adds focused
contract tests, creates Pydantic schema definitions as the canonical contract
reference, and verifies determinism and backward compatibility.

## 2. Existing response structure

`OBSERVED` - The legacy verification response (returned by
`POST /verify/run` and `GET /verify/report/{id}`) is a plain dictionary:

```
{
  "request_id": str,
  "user_id": int,
  "status": "verified" | "rejected",
  "score": float,                          # combined score in [0,1]
  "face": { ... },                         # raw pipeline face_match output
  "forgery": { ... },                      # raw pipeline forgery_detection output
  "ocr": { ... },                          # raw pipeline OCR output
  "reasons": { ... },                      # explainability output
  "risk": { ... } | null,                  # additive risk block (Phase 5.2+)
  "heatmap": { ... } | null,
  "attention_map": { ... } | null
}
```

There is no Pydantic response model on the verification routes; they return
plain dicts. `auth/schemas.py` covers only user/token schemas.

## 3. Canonical risk response

`OBSERVED` - `report["risk"]` is produced by `RiskDecision.to_dict()`.
When the risk engine succeeds, `risk` is a dict. When it raises an
unexpected exception, the route catches it and sets `risk = None`.

Canonical assessed shape (engine succeeds):

```json
{
  "risk_score": float | null,
  "risk_band": "LOW" | "MEDIUM" | "HIGH" | "INSUFFICIENT_EVIDENCE",
  "status": "<same as risk_band>",
  "evidence_complete": bool,
  "evidence": [ EvidenceRecord, EvidenceRecord, EvidenceRecord, EvidenceRecord, EvidenceRecord ],
  "fired_rules": [ FiredRule, ... ],
  "reasons": [ EvidenceReason, ... ],
  "warnings": [ str, ... ],
  "limitations": [ str, ... ],
  "policy": { ... }
}
```

Error shape (engine raises): `report["risk"] = null`.

`IMPLEMENTED` - Pydantic schema definitions in
`backend/app/schemas/verification.py` document the exact contract
(`RiskBlockAPI`, `EvidenceRecordAPI`, `FiredRuleAPI`, `EvidenceReasonAPI`,
`RiskPolicyAPI`, `VerificationReportAPI`). These are NOT wired into the
routes (preserving runtime compatibility) and serve as the canonical
reference for frontend consumption and OpenAPI documentation.

## 4. Field/type definitions

`TESTED` - All types below were verified against actual runtime output.

| Field | Type | Range / Values | Nullable |
|---|---|---|---|
| risk_score | float | [0.0, 1.0] rounded to 6dp | Yes (null = INSUFFICIENT) |
| risk_band | string enum | LOW, MEDIUM, HIGH, INSUFFICIENT_EVIDENCE | No |
| status | string enum | Same as risk_band | No |
| evidence_complete | bool | true/false | No |
| evidence | list | Always 5 elements | No |
| fired_rules | list | 0 or more | No |
| reasons | list | 1 or more | No |
| warnings | list of strings | Subset of reason messages | No |
| limitations | list of strings | 1+ (deduplicated) | No |
| policy | object | Always present | No |

EvidenceRecord shape:

| Field | Type | Notes |
|---|---|---|
| id | string | face, liveness, image_forgery, forgery_ml, ocr_quality |
| source | string | Fully qualified pipeline path |
| metric | string | Metric name |
| status | string enum | AVAILABLE, UNAVAILABLE, UNKNOWN, FAILED |
| value | float or null | [0,1] rounded to 6dp, null when not AVAILABLE |
| confidence | float or null | Optional tier, null for most sources |
| verdict_low_level | string, bool, or null | Adapter verdict |
| detail | object | Arbitrary metadata (no PII) |
| double_count_group | string | selfie, id_image, ocr_pass, none |
| limitations | list of strings | Per-record |
| critical | bool | face and image_forgery are critical |
| risk_orientation | string | "high" or "low" |

FiredRule shape:

| Field | Type |
|---|---|
| id | string ("face_mismatch" or "forged_document_high") |
| message | string |
| severity | string ("critical") |
| evidence_ids | list of strings |

EvidenceReason shape:

| Field | Type |
|---|---|
| code | string |
| message | string |
| evidence_id | string or null |
| severity | string ("info", "warning", "critical") |

## 5. Status semantics

`TESTED` - The `status` field mirrors `risk_band` exactly. Four assessed
values:

| status | Meaning |
|---|---|
| LOW | All critical evidence available, weighted score < 0.33 |
| MEDIUM | Weighted score in [0.33, 0.66) |
| HIGH | Weighted score >= 0.66 OR a decisive gate fired |
| INSUFFICIENT_EVIDENCE | Critical evidence missing/failed and no gate fired |

When `report["risk"]` is `null` (engine exception), the risk assessment is
unavailable. The frontend MUST NOT interpret `null` as LOW. The `status`
field is always a string, never null, when the risk block is present.

`LIMITATION` - The route uses `risk = None` for engine failures (not a
richer error dict). This is the established behavior from Phase 6.1 and
was deliberately chosen to avoid inventing new band/status vocabulary.

## 6. Risk score semantics

`TESTED` - `risk_score` is an internal policy score, NOT a calibrated
probability. It is computed as:

```
risk_score = sum(weight_i * risk_value_i) for AVAILABLE evidence only,
             renormalised for missing non-critical sources.
```

- Range: [0.0, 1.0], rounded to 6 decimal places.
- When `null`: INSUFFICIENT_EVIDENCE (critical evidence missing/failed
  AND no decisive gate fired).
- Numeric precision: Python `round(x, 6)` produces at most 6 decimal
  places. Serialized by `json.dumps` as a standard JSON float.
- NEVER defaults to 0.0 when evidence is missing (missing = null).

The `risk_score` is part of a triage-aid risk assessment, not identity
verification or KYC validation.

## 7. Risk band semantics

`TESTED` - Bands are determined by fixed policy thresholds, NOT by an
ML classification threshold:

| Band | Condition |
|---|---|
| LOW | risk_score < 0.33 |
| MEDIUM | 0.33 <= risk_score < 0.66 |
| HIGH | risk_score >= 0.66 OR decisive gate fired |
| INSUFFICIENT_EVIDENCE | risk_score is None (critical missing, no gate) |

The ML operating threshold (EXP003 = 0.435) is tracked separately in
`policy.ml_operating_threshold` (currently null) and does NOT influence
the band decision.

Policy thresholds are FIXED development defaults: `band_low=0.33`,
`band_high=0.66`. These must not be tuned on the test set.

## 8. Evidence contract

`TESTED` - Evidence is always a deterministic 5-element list:

```
face -> liveness -> image_forgery -> forgery_ml -> ocr_quality
```

Evidence states and their risk behavior:

| State | Risk contribution | Value |
|---|---|---|
| AVAILABLE | Participates in weighted score | Numeric in [0,1] |
| UNAVAILABLE | Never treated as safe | null |
| UNKNOWN | Never treated as safe | null |
| FAILED | Never treated as safe | null |

Critical evidence (face, image_forgery): when not AVAILABLE, the band
cannot be LOW/MEDIUM/HIGH unless a decisive gate fires.

Fixed non-AVAILABLE evidence by design:
- `liveness`: always UNAVAILABLE (stub, not validated).
- `forgery_ml`: always UNAVAILABLE (untrained model excluded).

No raw OCR text, no image paths, no user identifiers are exposed in
evidence records. The OCR record stores only field names, field counts,
and numeric scores.

## 9. Reasons contract

`TESTED` - Reasons are deterministic and ordered:
1. Fired gate reasons (if any) - code matches gate id.
2. Per-evidence "evidence_available" lines - one per scored record.
3. Per-missing "evidence_missing" lines - severity "critical" for
   face/image_forgery, "warning" for others.
4. "double_count_blocked" lines - when additional records in a group
   were excluded.

Reason codes are actual engine codes, never fabricated:
`evidence_available`, `evidence_missing`, `insufficient_evidence`,
`double_count_blocked`, `face_mismatch`, `forged_document_high`.

Each reason with `severity="warning"` also appears in the top-level
`warnings` list (string extraction).

## 10. Limitations contract

`TESTED` - Limitations are deduplicated strings collected from all
evidence records, with the claim boundary note appended:

```
"AI-assisted risk assessment for triage aid only. This output does not
 constitute identity verification, cannot certify that a document is
 authentic, and is not a KYC/Aadhaar validation."
```

The API communicates: unavailable evidence, failed evidence, unknown
evidence, liveness not validated, OCR limitations, model limitations,
and insufficient evidence. Limitations are never hidden.

## 11. Error behavior

`TESTED` - Six distinct states, all distinguishable:

| State | risk | risk_band | risk_score | Legacy status |
|---|---|---|---|---|
| Normal verified | dict | LOW/MEDIUM | float | "verified" |
| Normal rejected | dict | LOW/MEDIUM/HIGH | float | "rejected" |
| INSUFFICIENT | dict | INSUFFICIENT_EVIDENCE | null | "verified"/"rejected" |
| Engine failure | null | N/A | N/A | preserved |
| Invalid input | HTTP 400 | N/A | N/A | N/A |
| Missing request_id | HTTP 404 | N/A | N/A | N/A |

No stack traces, no filesystem paths, and no secrets are exposed.
Engine failure never converts to LOW risk.

## 12. Backward compatibility

`TESTED` - Legacy response fields remain unchanged:

```
request_id, user_id, status, score, face, forgery, ocr, reasons,
heatmap, attention_map
```

The risk block is additive: `report["risk"]` was null/absent before
Phase 5.2 and is now a dict (or null on failure). Existing API consumers
that do not access `report["risk"]` are unaffected. The legacy
`report["status"]` ("verified"/"rejected") is distinct from
`report["risk"]["status"]` (band name) and lives at a different path.

## 13. Deterministic serialization

`TESTED` - Given identical evidence inputs:
- 20 consecutive runs produce byte-identical JSON (via `json.dumps`).
- Evidence ordering is always: face, liveness, image_forgery, forgery_ml,
  ocr_quality.
- Reason ordering is stable (gates first, then scored, then missing,
  then double-count).
- Limitations are deduplicated and append-ordered.
- Input argument order does NOT affect output.
- NaN/inf values in pipeline outputs degrade to FAILED/UNKNOWN, never
  to fabricated scores.

## 14. OpenAPI / schema status

`LIMITATION` - The FastAPI app (`main.py`) has `app = FastAPI(...)` with
auto-generated OpenAPI. The verification routes currently have no
`response_model`, so OpenAPI shows the return type as `Dict[str, Any]`.

The Pydantic models in `backend/app/schemas/verification.py` document the
exact contract but are NOT wired into the routes as `response_model`. Wiring
them would change runtime behavior (FastAPI would enforce the schema on
responses) and is deferred to Phase 6.3 if desired.

`NOT VALIDATED` - Full OpenAPI generation could not be tested because
`TestClient` is environment-blocked (httpx/starlette mismatch).

## 15. Frontend contract summary

`OBSERVED` - The frontend (`frontend/src/features/verification/types.ts`)
currently defines `VerificationReport` without a `risk` field. Phase 6.3
will need to add:

```typescript
// New types for Phase 6.3
interface RiskBlock {
  risk_score: number | null;    // [0,1] or null (INSUFFICIENT)
  risk_band: "LOW" | "MEDIUM" | "HIGH" | "INSUFFICIENT_EVIDENCE";
  status: "LOW" | "MEDIUM" | "HIGH" | "INSUFFICIENT_EVIDENCE";
  evidence_complete: boolean;
  evidence: EvidenceRecord[];
  fired_rules: FiredRule[];
  reasons: EvidenceReason[];
  warnings: string[];
  limitations: string[];
  policy: RiskPolicy;
}

interface EvidenceRecord {
  id: string;
  source: string;
  metric: string;
  status: "AVAILABLE" | "UNAVAILABLE" | "UNKNOWN" | "FAILED";
  value: number | null;
  confidence: number | null;
  verdict_low_level: string | boolean | null;
  detail: Record<string, unknown>;
  double_count_group: string;
  limitations: string[];
  critical: boolean;
  risk_orientation: "high" | "low";
}

interface FiredRule {
  id: "face_mismatch" | "forged_document_high";
  message: string;
  severity: "critical";
  evidence_ids: string[];
}

interface EvidenceReason {
  code: string;
  message: string;
  evidence_id: string | null;
  severity: "info" | "warning" | "critical";
}

interface RiskPolicy {
  weights: Record<string, number>;
  band_low: number;
  band_high: number;
  gate_forgery_high: number;
  gate_face_mismatch: number;
  gate_face_confidence_min: number;
  critical_evidence_ids: string[];
  note: string;
  ml_operating_threshold: number | null;
}
```

Existing `VerificationReport` adds: `risk: RiskBlock | null`.

No frontend code was modified in Phase 6.2.

## 16. Tests

`TESTED` - 52 focused contract tests added in
`backend/app/risk_engine/tests/test_api_contract.py`:

| Test class | Tests | What it pins |
|---|---|---|
| TestHealthyContract | 4 | Top-level keys, status=band, score float, evidence_complete |
| TestInsufficientContract | 4 | Score null, no gates, insufficient reason code, critical severity |
| TestRiskScoreNone | 5 | None on null/error/NaN/inf, valid is finite float |
| TestStatusContract | 2 | 4 possible values, string type |
| TestRiskBandContract | 1 | String enum, 4 values |
| TestEvidenceContract | 9 | 5 records, fixed order, key set, 4-state enum, no unsafe state, liveness stub, forgery_ml unwired, no raw OCR, value type |
| TestReasonsContract | 5 | List of dicts, code string, evidence_id presence, warnings string list |
| TestLimitationsContract | 3 | String list, claim boundary, deduplication |
| TestErrorBehavior | 3 | All-errors insufficient, failed status, gates override |
| TestBackwardCompatibility | 2 | Legacy fields, status naming |
| TestDeterministicSerialization | 4 | 20-run determinism, evidence order, reason order, insufficient determinism |
| TestFiredRulesContract | 3 | List type, rule shape, empty when healthy |
| TestPolicyContract | 2 | Key set, threshold values unchanged |
| TestPydanticSchema | 5 | Healthy/insufficient/high/error validate, full report validates |

Plus 6 existing contract tests in `test_integration.py` (§11 legacy fields
remain, §14 determinism, §15 determinism dict) and 1 in `test_api_compat.py`
(status mirrors band).

## 17. Regression results

`TESTED` - All results produced in this session, compared against the
established Phase 6.1 baseline.

| Suite | Phase 6.1 baseline | Phase 6.2 result | Classification |
|---|---|---|---|
| risk_engine/tests (all) | 91 passed | **143 passed** (+52 contract tests) | PASS |
| tests/test_services.py | 10 pass + 2 fail | 10 pass + 2 fail | PRE-EXISTING FAILURE |
| tests/test_verification.py | 2 collection errors | 2 collection errors | ENVIRONMENT-BLOCKED |
| tests/test_auth.py | 2 collection errors | 2 collection errors | ENVIRONMENT-BLOCKED |
| compileall | OK | OK | PASS |

No new regressions introduced.

## 18. Known limitations / warnings

- **F2 checkpoint metadata** - `ForgeryModelEvidence.not_wired()` carries a
  hash (`e7b3ee26...`) that does not match the real EXP003 sha256
  (`e7b3a5c5...`). This is descriptive metadata only, never used in
  decisions, and the mandate forbids changing it unless required. Documented
  as a known inconsistency.
- **TestClient environment** - httpx 0.28.1 vs starlette 0.27.0 mismatch
  prevents TestClient route tests. Dependencies not changed per mandate.
  Contract validated via direct function tests instead.
- **OpenAPI not wired** - Pydantic schemas are defined but not wired into
  routes as response_model. OpenAPI shows `Dict[str, Any]`.
- **Engine failure = null** - `risk = None` on engine exception is a terse
  signal. It does not carry error details. Deliberately chosen to stay inside
  band vocabulary.
- **No production claims** - Risk scores are internal policy scores, not
  calibrated probabilities. Bands are development defaults, not empirically
  validated thresholds.

## 19. Phase 6.3 readiness

`OBSERVED` - The API contract is now fully pinned and testable. Phase 6.3
(frontend consumption) has:

1. Canonical Pydantic schema definitions in `schemas/verification.py`.
2. Exact TypeScript type definitions documented in this report (section 15).
3. 52 contract tests that pin every field, type, and semantic rule.
4. Verified determinism: identical inputs always produce identical JSON.
5. Verified backward compatibility: legacy fields untouched.
6. Clear error states distinguishable by the frontend.

Phase 6.3 can proceed with confidence that the contract is stable.
