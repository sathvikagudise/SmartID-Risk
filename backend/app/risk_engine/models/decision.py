"""Risk decision types (Phase 5.2).

A :class:`RiskDecision` is the complete, explainable output of the fusion layer.
It is intentionally additive: it never replaces the legacy verification
decision, it accompanies it.

Band vocabulary (design section 10.2 + Phase 5.2):

    LOW                  - all critical evidence is available and consistently low.
    MEDIUM               - assessable but with moderate risk indicators.
    HIGH                 - a decisive high-risk gate fired or weighted score >= high.
    INSUFFICIENT_EVIDENCE- critical evidence is missing/failed/unknown and no
                           decisive gate fired. A number of evidence may still be
                           shown, but ``risk_score`` is ``None`` because the data
                           cannot support a meaningful score.

A ``None`` ``risk_score`` is part of the contract for INSUFFICIENT_EVIDENCE; it
must never be silently defaulted to 0.0 ("safe").
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

from app.risk_engine.models.evidence import EvidenceRecord


class RiskStatus(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


@dataclass
class EvidenceReason:
    """One human-readable reason line, tied back to evidence where relevant."""

    code: str
    message: str
    evidence_id: Optional[str] = None
    severity: str = "info"  # "info" | "warning" | "critical"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "code": self.code,
            "message": self.message,
            "evidence_id": self.evidence_id,
            "severity": self.severity,
        }


@dataclass
class FiredRule:
    """A discrete gate that fired, regardless of the weighted score."""

    id: str
    message: str
    severity: str = "critical"
    evidence_ids: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "message": self.message,
            "severity": self.severity,
            "evidence_ids": list(self.evidence_ids),
        }


@dataclass
class RiskDecision:
    risk_score: Optional[float]
    risk_band: RiskStatus
    evidence_complete: bool
    evidence: List[EvidenceRecord] = field(default_factory=list)
    fired_rules: List[FiredRule] = field(default_factory=list)
    reasons: List[EvidenceReason] = field(default_factory=list)
    limitations: List[str] = field(default_factory=list)
    policy: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def insufficient(cls, reason: str, policy: Dict[str, Any]) -> "RiskDecision":
        return cls(
            risk_score=None,
            risk_band=RiskStatus.INSUFFICIENT_EVIDENCE,
            evidence_complete=False,
            reasons=[EvidenceReason(code="insufficient_evidence", message=reason, severity="warning")],
            policy=dict(policy),
        )

    def to_dict(self) -> Dict[str, Any]:
        band = self.risk_band.value if isinstance(self.risk_band, RiskStatus) else str(self.risk_band)
        return {
            "risk_score": self.risk_score,
            "risk_band": band,
            "status": band,
            "evidence_complete": self.evidence_complete,
            "evidence": [record.to_dict() for record in self.evidence],
            "fired_rules": [rule.to_dict() for rule in self.fired_rules],
            "reasons": [reason.to_dict() for reason in self.reasons],
            "warnings": [
                reason.message for reason in self.reasons if reason.severity == "warning"
            ],
            "limitations": list(self.limitations),
            "policy": dict(self.policy),
        }