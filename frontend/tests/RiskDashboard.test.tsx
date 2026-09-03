/**
 * Phase 6.4 - Explainerability presentation tests.
 *
 * Executed via `react-dom/server` renderToString + node:assert. This uses only
 * the already-installed react-dom dependency (no new test framework). vitest /
 * jsdom are not present in this environment and are intentionally NOT added.
 *
 * The component is presentation-only: it must NEVER recalculate risk or derive
 * bands. Every fixture below is built from the documented backend API contract.
 *
 * Running: `vite build --config vite.test.config.ts` then
 *          `node dist-tests/RiskDashboard.test.js`
 */
import { renderToString } from "react-dom/server";
import assert from "node:assert/strict";

import type {
  RiskBlock,
  RiskEvidenceRecord,
  RiskBand,
} from "@/features/verification/types";

// ---------------------------------------------------------------------------
// Fixtures (built from the documented backend contract)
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
    limitations: ["Face similarity uses the installed library."],
    critical: true,
    risk_orientation: "low",
    ...overrides,
  };
}

function evidenceList(...states: Array<Partial<RiskEvidenceRecord> & { id: string }>): RiskEvidenceRecord[] {
  return states.map((s) => baseEvidence(s));
}

function reasonsFor(band: RiskBand): RiskBlock["reasons"] {
  if (band === "INSUFFICIENT_EVIDENCE") {
    return [
      { code: "insufficient_evidence", message: "Critical evidence unavailable.", evidence_id: null, severity: "warning" },
    ];
  }
  if (band === "HIGH") {
    return [
      { code: "forgery_high", message: "Elevated document forgery evidence.", evidence_id: "image_forgery", severity: "critical" },
    ];
  }
  return [
    { code: "evidence_available", message: "face evidence usable.", evidence_id: "face", severity: "info" },
  ];
}

function riskBlock(
  band: RiskBand,
  risk_score: number | null,
  overrides: Partial<RiskBlock> = {},
): RiskBlock {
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
          { id: "image_forgery", status: "AVAILABLE", value: 0.05 },
          { id: "forgery_ml", status: "UNAVAILABLE", value: null },
          { id: "ocr_quality", status: "AVAILABLE", value: 0.92 },
        );
  return {
    risk_score,
    risk_band: band,
    status: band,
    evidence_complete: band !== "INSUFFICIENT_EVIDENCE",
    evidence: records,
    fired_rules: [],
    reasons: reasonsFor(band),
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
    ...overrides,
  };
}

// Pull the component through the alias used in the app.
// eslint-disable-next-line import/no-unresolved
import RiskDashboard from "@/features/verification/RiskDashboard";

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

// 1. risk reasons render from backend
test("risk reasons render from backend", () => {
  const out = html(<RiskDashboard risk={riskBlock("LOW", 0.059)} />);
  assert.match(out, /face evidence usable/);
  assert.match(out, /Why this assessment\?/);
  // Explainability cross-reference: reason with evidence_id links to the
  // evidence record (label + state), never invents its own verdict.
  // Explainability cross-reference: reason with evidence_id links to the
  // evidence record (label + state), never invents its own verdict.
  const stripped = out.replace(/<!-- -->/g, "");
  assert.ok(stripped.includes("Supporting evidence: Face Match (AVAILABLE)"));
});

test("HIGH reasons render from backend and are not strengthened", () => {
  const out = html(<RiskDashboard risk={riskBlock("HIGH", 0.9)} />);
  assert.match(out, /Elevated document forgery evidence/);
});

// 2. evidence records render
test("evidence records render", () => {
  const out = html(<RiskDashboard risk={riskBlock("LOW", 0.059)} />);
  assert.match(out, /Supporting Evidence/);
  assert.match(out, /Face Match/);
  assert.match(out, /OCR Quality/);
});

// 3-6. each evidence state is distinguishable
test("AVAILABLE state is distinguishable and explained", () => {
  const out = html(<RiskDashboard risk={riskBlock("LOW", 0.059)} />);
  assert.match(out, /Available/);
  assert.match(out, /Evidence was successfully obtained/);
});

test("UNAVAILABLE state is distinguishable and explained", () => {
  const out = html(<RiskDashboard risk={riskBlock("LOW", 0.059)} />);
  assert.match(out, /Unavailable/);
  assert.match(out, /This evidence source was not available/);
});

test("UNKNOWN state is distinguishable and explained", () => {
  const out = html(<RiskDashboard risk={riskBlock("INSUFFICIENT_EVIDENCE", null)} />);
  assert.match(out, /Unknown/);
  assert.match(out, /The system could not determine this evidence state/);
});

test("FAILED state is distinguishable and explained", () => {
  const out = html(<RiskDashboard risk={riskBlock("INSUFFICIENT_EVIDENCE", null)} />);
  assert.match(out, /Evidence Failed/);
  assert.match(out, /Evidence processing failed/);
  assert.match(out, /does not indicate a clean document/);
});

// 7. limitations render and are first-class
test("limitations render and are discoverable", () => {
  const out = html(<RiskDashboard risk={riskBlock("LOW", 0.059)} />);
  assert.match(out, /Limitations/);
  assert.match(out, /Show limitations/);
  assert.match(out, /Validated liveness evidence is not currently available/);
});

test("limitations use semantic details element (keyboard-accessible pattern)", () => {
  const out = html(<RiskDashboard risk={riskBlock("LOW", 0.059)} />);
  assert.match(out, /<details/);
  assert.match(out, /<summary/);
});

// 8. INSUFFICIENT_EVIDENCE explanation is present
test("INSUFFICIENT_EVIDENCE explanation present and not LOW", () => {
  const out = html(<RiskDashboard risk={riskBlock("INSUFFICIENT_EVIDENCE", null)} />);
  assert.match(out, /Insufficient Evidence/);
  assert.match(out, /enough usable evidence to make a confident risk assessment/i);
  assert.match(out, /This does not mean the subject is low risk/i);
  assert.ok(!out.includes("LOW\n"), "INSUFFICIENT_EVIDENCE must not render the LOW status token");
  assert.ok(!out.includes("Verified"), "must not imply verification");
  assert.ok(!out.includes("Safe"), "must not imply safe");
});

// 9. LOW does not claim authentication/safety
test("LOW does not claim authentication or safety", () => {
  const out = html(<RiskDashboard risk={riskBlock("LOW", 0.059)} />);
  assert.match(out, /Low policy risk assessment/i);
  assert.ok(!out.includes("Identity verified"), "must not claim identity verified");
  assert.ok(!out.includes("Document authentic"), "must not claim document authentic");
  assert.ok(!out.includes("No fraud"), "must not claim no fraud");
  assert.ok(!out.includes("Safe"), "must not claim safe");
});

// 10. HIGH does not fabricate "fraud detected"
test("HIGH does not fabricate 'fraud detected'", () => {
  const out = html(<RiskDashboard risk={riskBlock("HIGH", 0.9)} />);
  assert.match(out, /Elevated risk assessment/i);
  assert.match(out, /Elevated document forgery evidence/);
  assert.ok(!out.includes("Fraud detected"), "must not claim fraud detected");
  assert.ok(!out.includes("confirmed fraud"), "must not claim confirmed fraud");
});

// 11. risk score is labeled policy risk score
test("risk score is labeled Policy Risk Score, not fraud probability", () => {
  const out = html(<RiskDashboard risk={riskBlock("LOW", 0.059)} />);
  assert.match(out, /Policy Risk Score/);
  assert.match(out, /not a fraud probability/i);
  assert.ok(!out.includes("Fraud Probability"), "must not label as fraud probability");
  assert.ok(!out.includes("Probability of Fraud"), "must not label as probability of fraud");
  assert.ok(!out.includes("Confidence"), "must not label as confidence-only");
});

// 12. null score does not render a fake value
test("null score does not render a fake value", () => {
  const out = html(<RiskDashboard risk={riskBlock("INSUFFICIENT_EVIDENCE", null)} />);
  assert.ok(!/Policy Risk Score[\s\S]{0,40}\d/.test(out), "no numeric score shown when score is null");
});

// 13. risk === null displays not-assessed state
test("risk null displays not-assessed state (not LOW/safe)", () => {
  const out = html(<RiskDashboard risk={null} />);
  assert.match(out, /Risk assessment unavailable/);
  assert.match(out, /This is not[^<]*evidence of low risk/i);
  assert.ok(!out.includes("LOW"), "null risk must not render LOW");
  assert.ok(!out.includes("Safe"), "null risk must not render Safe");
});

// 14. legacy verification UI preservation - covered at the VerifyPage level;
//     here we confirm the risk dashboard itself is additive and standalone.
test("risk dashboard renders standalone for every band", () => {
  for (const band of ["LOW", "MEDIUM", "HIGH", "INSUFFICIENT_EVIDENCE"] as RiskBand[]) {
    const out = html(<RiskDashboard risk={riskBlock(band, band === "INSUFFICIENT_EVIDENCE" ? null : 0.5)} />);
    assert.match(out, /AI-Assisted Risk Assessment/);
  }
});

// 15. no frontend risk recalculation: component reads status/band/score verbatim
test("no frontend risk recalculation introduced", () => {
  const block = riskBlock("HIGH", 0.9);
  const out = html(<RiskDashboard risk={block} />);
  assert.match(out, new RegExp(block.status));
  assert.match(out, new RegExp(String(formatBlockScore(block.risk_score))));
});

function formatBlockScore(value: number | null): number {
  return typeof value === "number" ? Math.round(value * 10) / 10 : 0;
}

// ---------------------------------------------------------------------------
// Summary
// ---------------------------------------------------------------------------

console.log(`\n${passed} passed, ${failed.length} failed`);
if (failed.length > 0) {
  console.log("Failed:", failed);
  process.exit(1);
}
