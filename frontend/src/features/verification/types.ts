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
