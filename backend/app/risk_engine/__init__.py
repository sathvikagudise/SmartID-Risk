"""Risk engine / evidence-fusion layer (Phase 5.2).

Additive, deterministic, explainable risk assessment built on the signals that
already exist in this codebase. This package is intentionally decoupled from the
verification pipeline: adapters accept the raw result dictionaries produced by
``app.verification`` and normalise them into evidence records. No image data,
OCR text, or personal information is ever logged or persisted here.
"""

from app.risk_engine.models.evidence import EvidenceRecord, EvidenceState
from app.risk_engine.models.decision import (
    EvidenceReason,
    FiredRule,
    RiskDecision,
    RiskStatus,
)
from app.risk_engine.policies.bands import RiskPolicy
from app.risk_engine.engine import build_risk_decision

__all__ = [
    "EvidenceRecord",
    "EvidenceState",
    "EvidenceReason",
    "FiredRule",
    "RiskDecision",
    "RiskStatus",
    "RiskPolicy",
    "build_risk_decision",
]