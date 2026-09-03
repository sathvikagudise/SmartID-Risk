"""API contract schemas for the verification response (Phase 6.2).

These Pydantic models document the exact shape of the verification + risk
response. They are NOT wired into the FastAPI routes yet (the routes return
plain dicts from to_dict()). They serve as:

1. The canonical contract definition for frontend consumption.
2. The source of truth for type checking and documentation.
3. A future response_model if the project opts into runtime validation.

All types below are derived from the actual runtime output of
``RiskDecision.to_dict()``, ``EvidenceRecord.to_dict()``, etc.
"""

from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Evidence record (mirrors EvidenceRecord.to_dict())
# ---------------------------------------------------------------------------

class EvidenceState(str, Enum):
    """The four-state evidence vocabulary (Phase 5.2)."""
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    UNKNOWN = "UNKNOWN"
    FAILED = "FAILED"


class EvidenceRecordAPI(BaseModel):
    """One normalized evidence record, serialized for the client.

    Fields:
        id: Evidence source identifier (e.g. ``face``, ``image_forgery``).
        source: Fully qualified pipeline source path.
        metric: Metric name (e.g. ``face_match_cosine``).
        status: One of four states; only AVAILABLE contributes to risk_score.
        value: Numeric score in [0, 1], rounded to 6 decimals, or null.
        confidence: Optional numeric confidence in [0, 1] or null.
        verdict_low_level: Free-form string/bool from the adapter, or null.
        detail: Arbitrary metadata dict (no PII).
        double_count_group: Grouping key for double-count control.
        limitations: Per-record limitation strings.
        critical: Whether this source is required for a meaningful band.
        risk_orientation: ``"high"`` (value=1 means risky) or ``"low"`` (value=1 means safe).
    """
    id: str
    source: str
    metric: str
    status: EvidenceState
    value: Optional[float] = Field(None, description="Numeric score in [0,1] or null if not available")
    confidence: Optional[float] = Field(None, description="Optional confidence tier or null")
    verdict_low_level: Optional[Any] = Field(None, description="Adapter verdict (string, bool, or null)")
    detail: Dict[str, Any] = Field(default_factory=dict, description="Arbitrary metadata (no PII)")
    double_count_group: str
    limitations: List[str] = Field(default_factory=list)
    critical: bool
    risk_orientation: str = Field(..., description='"high" or "low"')


# ---------------------------------------------------------------------------
# Fired rule (mirrors FiredRule.to_dict())
# ---------------------------------------------------------------------------

class FiredRuleAPI(BaseModel):
    """A decisive gate that fired, independent of the weighted score."""
    id: str = Field(..., description='Gate identifier: "face_mismatch" or "forged_document_high"')
    message: str
    severity: str = Field("critical", description='"critical" for all current gates')
    evidence_ids: List[str]


# ---------------------------------------------------------------------------
# Evidence reason (mirrors EvidenceReason.to_dict())
# ---------------------------------------------------------------------------

class EvidenceReasonAPI(BaseModel):
    """One human-readable reason line, tied back to evidence."""
    code: str = Field(..., description='e.g. "evidence_available", "evidence_missing", "insufficient_evidence"')
    message: str
    evidence_id: Optional[str] = None
    severity: str = Field("info", description='"info", "warning", or "critical"')


# ---------------------------------------------------------------------------
# Policy snapshot (mirrors RiskPolicy.to_dict())
# ---------------------------------------------------------------------------

class RiskPolicyAPI(BaseModel):
    """Snapshot of the policy used to produce the decision.

    The ``note`` field explicitly states these are development defaults.
    The ``ml_operating_threshold`` is always null until a trained model is wired.
    """
    weights: Dict[str, float]
    band_low: float
    band_high: float
    gate_forgery_high: float
    gate_face_mismatch: float
    gate_face_confidence_min: float
    critical_evidence_ids: List[str]
    note: str
    ml_operating_threshold: Optional[float] = None


# ---------------------------------------------------------------------------
# Risk block (mirrors RiskDecision.to_dict())
# ---------------------------------------------------------------------------

class RiskBlockAPI(BaseModel):
    """The additive risk block in the verification response.

    This object is always present in ``report["risk"]`` when the risk engine
    runs successfully. When the engine raises an unexpected exception, the
    route sets ``report["risk"] = None`` (legacy response preserved).

    Fields:
        risk_score: Internal policy risk score in [0, 1], rounded to 6
            decimals, or null when INSUFFICIENT_EVIDENCE. This is NOT a
            calibrated probability.
        risk_band: One of LOW / MEDIUM / HIGH / INSUFFICIENT_EVIDENCE.
        status: Carries the same value as risk_band.
        evidence_complete: True when no critical evidence is missing.
        evidence: 5-element list of EvidenceRecordAPI (deterministic order).
        fired_rules: List of decisive gates that fired (may be empty).
        reasons: Human-readable explanation lines.
        warnings: Subset of reason messages with severity "warning".
        limitations: Deduplicated limitation strings from all evidence +
            the claim boundary note.
        policy: Snapshot of the policy thresholds and weights used.
    """
    risk_score: Optional[float] = Field(
        None,
        description="Internal risk score in [0,1] rounded to 6dp, or null if INSUFFICIENT_EVIDENCE. NOT a calibrated probability.",
    )
    risk_band: str = Field(
        ...,
        description='One of: "LOW", "MEDIUM", "HIGH", "INSUFFICIENT_EVIDENCE"',
    )
    status: str = Field(
        ...,
        description='Same value as risk_band. Present for contract stability.',
    )
    evidence_complete: bool = Field(
        ...,
        description="True when all critical evidence (face, image_forgery) is AVAILABLE.",
    )
    evidence: List[EvidenceRecordAPI]
    fired_rules: List[FiredRuleAPI]
    reasons: List[EvidenceReasonAPI]
    warnings: List[str]
    limitations: List[str]
    policy: RiskPolicyAPI


# ---------------------------------------------------------------------------
# Full verification response (additive, legacy fields preserved)
# ---------------------------------------------------------------------------

class VerificationReportAPI(BaseModel):
    """Full verification response. Legacy fields are preserved as-is.

    The ``risk`` field is additive: it is always a RiskBlockAPI dict when the
    risk engine succeeds, or null when the engine raises an unexpected exception.
    """
    request_id: str
    user_id: int
    status: str = Field(..., description='"verified" or "rejected" (legacy decision)')
    score: float = Field(..., description="Legacy combined score in [0,1]")
    face: Dict[str, Any] = Field(..., description="Raw pipeline face result (legacy, unchanged)")
    forgery: Dict[str, Any] = Field(..., description="Raw pipeline forgery result (legacy, unchanged)")
    ocr: Dict[str, Any] = Field(..., description="Raw pipeline OCR result (legacy, unchanged)")
    reasons: Any = Field(..., description="Explainability reasons (legacy, unchanged)")
    risk: Optional[RiskBlockAPI] = Field(
        None,
        description="Additive risk block. Null only when the risk engine raised an exception.",
    )
    heatmap: Optional[Dict[str, Any]] = None
    attention_map: Optional[Dict[str, Any]] = None
