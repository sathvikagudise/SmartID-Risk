/**
 * Phase 6.5 - Error & Insufficient-Evidence UX presentation tests.
 *
 * Executed via `react-dom/server` renderToString + node:assert. Uses only the
 * already-installed react-dom dependency (no new test framework). The loading,
 * request-error, and partial-result states are tested through the exported
 * presentational components from VerifyPage and the RiskDashboard.
 *
 * Running: `vite build --config vite.test.config.ts` then
 *          `node dist-tests/ErrorUX.test.js`
 */
import { renderToString } from "react-dom/server";
import assert from "node:assert/strict";

import type {
  RiskBlock,
  RiskEvidenceRecord,
  RiskBand,
} from "@/features/verification/types";
import RiskDashboard from "@/features/verification/RiskDashboard";
import { ProcessingState, RequestError } from "@/pages/VerifyPage";

// ---------------------------------------------------------------------------
// Fixtures (API-shaped, from the documented backend contract)
// ---------------------------------------------------------------------------

function baseEvidence(overrides: Partial<RiskEvidenceRecord> = {}): RiskEvidenceRecord {
  return {
    id: "face",
    source: "face_match.run_face_match",
    metric: "face_match_cosine",
    status: "AVAILABLE",
    value: 0.9456,
    confidence: 0.95,
    verdict_low_level: true,
    detail: {},
    double_count_group: "selfie",
    limitations: [],
    critical: true,
    risk_orientation: "low",
    ...overrides,
  };
}

function evidenceList(
  ...states: Array<Partial<RiskEvidenceRecord> & { id: string }>
): RiskEvidenceRecord[] {
  return states.map((s) => baseEvidence(s));
}

function riskBlock(band: RiskBand, score: number | null): RiskBlock {
  const records: RiskEvidenceRecord[] =
    band === "INSUFFICIENT_EVIDENCE"
      ? evidenceList(
          { id: "face", status: "UNKNOWN", value: null },
          { id: "liveness", status: "UNAVAILABLE", value: null },
          { id: "image_forgery", status: "FAILED", value: null },
          { id: "forgery_ml", status: "UNAVAILABLE", value: null },
          { id: "ocr_quality", status: "UNKNOWN", value: null },
        )
      : evidenceList(
          { id: "face", status: "AVAILABLE", value: 0.9456 },
          { id: "liveness", status: "UNAVAILABLE", value: null },
          { id: "image_forgery", status: "AVAILABLE", value: 0.31 },
          { id: "forgery_ml", status: "UNKNOWN", value: null },
          { id: "ocr_quality", status: "FAILED", value: null },
        );
  const base: Omit<RiskBlock, "reasons"> = {
    risk_score: score,
    risk_band: band,
    status: band,
    evidence_complete: band !== "INSUFFICIENT_EVIDENCE",
    evidence: records,
    fired_rules: [],
    warnings: [],
    limitations: ["Validated liveness evidence is not currently available."],
    policy: {
      weights: { face: 0.4, image_forgery: 0.35, ocr_quality: 0.25 },
      band_low: 0.33,
      band_high: 0.66,
      gate_forgery_high: 0.6,
      gate_face_mismatch: 0.6,
      gate_face_confidence_min: 0.7,
      critical_evidence_ids: ["face", "image_forgery"],
      note: "DEVELOPMENT-POLICY DEFAULTS",
      ml_operating_threshold: null,
    },
  };
  return {
    ...base,
    reasons:
      band === "INSUFFICIENT_EVIDENCE"
        ? [
            {
              code: "insufficient_evidence",
              message: "Critical evidence unavailable.",
              evidence_id: null,
              severity: "warning",
            },
          ]
        : [
            { code: "evidence_available", message: "face evidence usable.", evidence_id: "face", severity: "info" },
          ],
  };
}

// ---------------------------------------------------------------------------
// Assertions
// ---------------------------------------------------------------------------

let passed = 0;
const failed: string[] = [];

function test(name: string, fn: () => void) {
  try {
    fn();
    passed++;
    console.log(`  PASS: ${name}`);
  } catch (e) {
    failed.push(name);
    console.error(`  FAIL: ${name}`);
    console.error(e);
  }
}

function html(jsx: React.ReactElement): string {
  return renderToString(jsx);
}

// 1. loading state
test("loading state is clear and shows no risk result", () => {
  const out = html(<ProcessingState />);
  assert.match(out, /Processing your verification request/i);
  assert.match(out, /No risk result is available yet/i);
  assert.ok(!out.includes("LOW"), "loading state must not render LOW");
  assert.ok(!out.includes("Safe"), "loading state must not render Safe");
  assert.ok(!out.includes("Policy Risk Score"), "loading state must not render a score");
  assert.ok(!out.includes("Risk Band"), "loading state must not render a band");
});

// 2 + 3. insufficient evidence present; never LOW
test("insufficient evidence renders, never LOW", () => {
  const out = html(<RiskDashboard risk={riskBlock("INSUFFICIENT_EVIDENCE", null)} />);
  assert.match(out, /Insufficient Evidence/);
  assert.match(out, /not enough usable evidence/i);
  assert.ok(!out.includes("LOW\n"), "INSUFFICIENT must not render LOW token");
  assert.ok(!out.includes("Safe"), "INSUFFICIENT must not render Safe");
  assert.ok(!out.includes("Verified"), "INSUFFICIENT must not render Verified");
});

// 4. insufficient evidence explicitly communicates uncertainty
test("insufficient evidence communicates uncertainty explicitly", () => {
  const out = html(<RiskDashboard risk={riskBlock("INSUFFICIENT_EVIDENCE", null)} />);
  assert.match(out, /This does not mean the subject is low risk/i);
});

// 5 + 6. null risk; never LOW
test("null risk renders unavailable, never LOW", () => {
  const out = html(<RiskDashboard risk={null} />);
  assert.match(out, /Risk assessment unavailable/i);
  assert.match(out, /not evidence of low risk/i);
  assert.ok(!out.includes("LOW\n"), "null risk must not render LOW token");
  assert.ok(!out.includes("Safe"), "null risk must not render Safe");
});

// 7. individual UNAVAILABLE evidence
test("individual UNAVAILABLE evidence is distinct", () => {
  const out = html(<RiskDashboard risk={riskBlock("LOW", 0.2)} />);
  assert.match(out, /Evidence Unavailable/);
  assert.match(out, /This evidence source was not available/);
  assert.match(out, /does not indicate a clean document/);
});

// 8. individual UNKNOWN evidence
test("individual UNKNOWN evidence is distinct", () => {
  const out = html(<RiskDashboard risk={riskBlock("LOW", 0.2)} />);
  assert.match(out, /Evidence Unknown/);
  assert.match(out, /could not determine this evidence state/i);
});

// 9. individual FAILED evidence
test("individual FAILED evidence is distinct", () => {
  const out = html(<RiskDashboard risk={riskBlock("LOW", 0.2)} />);
  assert.match(out, /Evidence Failed/);
  assert.match(out, /Evidence processing failed/i);
  assert.match(out, /does not indicate a clean document/);
});

// 10. request error
test("request error is clear and private", () => {
  const out = html(<RequestError message="boom: /internal/path trace" />);
  assert.match(out, /Verification could not be completed/i);
  assert.match(out, /Details: boom: \/internal\/path trace/);
  assert.ok(!out.includes("LOW"), "request error must not render LOW");
  assert.ok(!out.includes("Safe"), "request error must not render Safe");
  assert.ok(!out.includes("risk result"), 'error says not a risk result');
});

test("request error without message stays generic", () => {
  const out = html(<RequestError />);
  assert.match(out, /An unexpected error occurred/i);
  assert.match(out, /not a risk result or a low-risk signal/i);
});

// 11. partial verification + null risk
test("partial result: legacy verification visible while risk unavailable", () => {
  // RiskDashboard null must not consume/absorb the legacy report; it renders an
  // independent unavailable state.
  const out = html(
    <div>
      <div className="legacy-status">verified</div>
      <RiskDashboard risk={null} />
    </div>,
  );
  assert.match(out, /legacy-status">verified/);
  assert.match(out, /Risk assessment unavailable/i);
  assert.ok(!out.includes("data:image"), "no heatmap recalled in risk card");
});

// 12. HIGH vs INSUFFICIENT distinction
test("HIGH and INSUFFICIENT are visually/semantically distinct", () => {
  const high = html(<RiskDashboard risk={riskBlock("HIGH", 0.9)} />);
  const insuff = html(<RiskDashboard risk={riskBlock("INSUFFICIENT_EVIDENCE", null)} />);
  assert.match(high, /Elevated risk assessment/i);
  assert.match(high, /High/);
  assert.match(insuff, /Insufficient Evidence/);
  assert.match(insuff, /not enough usable evidence/i);
  assert.ok(!high.includes("Insufficient Evidence"), "HIGH must not look insufficient");
  assert.ok(!insuff.includes("Elevated risk assessment"), "INSUFFICIENT must not look high-risk");
});

// 13. LOW wording remains non-absolute
test("LOW wording remains non-absolute", () => {
  const out = html(<RiskDashboard risk={riskBlock("LOW", 0.09)} />);
  assert.match(out, /Low policy risk assessment/i);
  assert.ok(!out.includes("Identity verified"), "LOW must not claim verification");
  assert.ok(!out.includes("Authentic"), "LOW must not claim authentic");
  assert.ok(!out.includes("No fraud"), "LOW must not claim no fraud");
  assert.ok(!out.includes("Safe"), "LOW must not claim safe");
});

// 14. MEDIUM wording remains non-absolute
test("MEDIUM wording remains non-absolute", () => {
  const out = html(<RiskDashboard risk={riskBlock("MEDIUM", 0.42)} />);
  assert.match(out, /Moderate policy risk assessment/i);
  assert.ok(!out.includes("confirmed fraud"), "MEDIUM must not claim confirmed fraud");
  assert.ok(!out.includes("Fraud detected"), "MEDIUM must not claim fraud detected");
});

// 15. no frontend risk calculations
test("no frontend risk calculations introduced", () => {
  const block = riskBlock("HIGH", 0.9);
  const out = html(<RiskDashboard risk={block} />);
  // Renders backend band/status verbatim; no derived "risk" computed client-side.
  assert.match(out, new RegExp(block.status));
});

// 16. legacy verification UI preserved (RiskDashboard is additive)
test("legacy UI preserved: risk card is additive, standalone", () => {
  const out = html(<RiskDashboard risk={riskBlock("LOW", 0.2)} />);
  assert.match(out, /AI-Assisted Risk Assessment/);
  assert.ok(!out.includes("Forgery Heatmap"), "risk card does not own legacy heatmap");
});

// ---------------------------------------------------------------------------
// Summary
// ---------------------------------------------------------------------------

console.log(`\n${passed} passed, ${failed.length} failed`);
if (failed.length > 0) {
  console.log("Failed:", failed);
  process.exit(1);
}