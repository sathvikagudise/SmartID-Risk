export type RiskEvidenceState = "AVAILABLE" | "UNAVAILABLE" | "UNKNOWN" | "FAILED";
export type RiskBand = "LOW" | "MEDIUM" | "HIGH" | "INSUFFICIENT_EVIDENCE";

export interface RiskEvidenceRecord {
  id: string;
  source: string;
  metric: string;
  status: RiskEvidenceState;
  value: number | null;
  confidence: number | null;
  verdict_low_level: string | boolean | null;
  detail: Record<string, unknown>;
  double_count_group: string;
  limitations: string[];
  critical: boolean;
  risk_orientation: "high" | "low";
}

export interface RiskFiredRule {
  id: "face_mismatch" | "forged_document_high";
  message: string;
  severity: "critical";
  evidence_ids: string[];
}

export interface RiskEvidenceReason {
  code: string;
  message: string;
  evidence_id: string | null;
  severity: "info" | "warning" | "critical";
}

export interface RiskPolicy {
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

export interface RiskBlock {
  risk_score: number | null;
  risk_band: RiskBand;
  status: RiskBand;
  evidence_complete: boolean;
  evidence: RiskEvidenceRecord[];
  fired_rules: RiskFiredRule[];
  reasons: RiskEvidenceReason[];
  warnings: string[];
  limitations: string[];
  policy: RiskPolicy;
}

export interface UploadResponse {
  request_id: string;
  meta: {
    id_path: string;
    selfie_path: string;
    user_id: number;
    req_id: string;
  };
}

export interface VerificationReport {
  request_id: string;
  user_id: number;
  status: "verified" | "rejected";
  score: number;
  face: {
    face_score: number;
    adjusted_face_score?: number;
    is_match?: boolean;
    face_details?: Record<string, unknown>;
    liveness?: { liveness_score: number };
  };
  forgery: {
    forgery_score: number;
    heuristic_score?: number;
    ml_score?: number;
    verdict: string;
    details?: Record<string, unknown>;
  };
  ocr: {
    raw_text?: string;
    avg_confidence: number;
    fields: Record<string, { value: string; confidence: number }>;
  };
  reasons: {
    summary: string;
    action_recommendation: string;
    rationale: Array<{ component: string; severity: string; message: string; score: number }>;
    field_summary: Record<string, { value: string; confidence: number }>;
  };
  heatmap?: {
    heatmap_b64: string;
    method: string;
    signals?: string[];
    width: number;
    height: number;
  };
  attention_map?: {
    attention_b64: string;
    method: string;
    signals?: string[];
    width: number;
    height: number;
  };
  risk?: RiskBlock | null;
}

export interface HistoryItem {
  id: number;
  request_id: string;
  status: string;
  score: number;
  created_at: string;
}

export interface HistoryResponse {
  items: HistoryItem[];
  total: number;
  page: number;
  per_page: number;
}
