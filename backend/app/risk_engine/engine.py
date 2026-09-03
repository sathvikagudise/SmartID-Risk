"""Public entry point for the risk engine (Phase 5.2).

``build_risk_decision`` takes exactly the result dictionaries that the existing
``app.verification`` pipeline already produces and returns a serialisable
:class:`RiskDecision`. It is pure and deterministic.
"""

import logging
from typing import Any, Dict, Optional

from app.risk_engine.evidence.registry import collect_evidence
from app.risk_engine.fusion.fusion import fuse
from app.risk_engine.models.decision import RiskDecision
from app.risk_engine.policies.bands import RiskPolicy

logger = logging.getLogger("smartid")


def build_risk_decision(
    face_result: Any,
    forgery_result: Any,
    ocr_result: Any,
    policy: Optional[RiskPolicy] = None,
) -> RiskDecision:
    """Collect normalised evidence and fuse it into a risk decision.

    Never raises on malformed inputs: unknown/malformed signal dictionaries are
    normalised into UNKNOWN/FAILED evidence, which fuse into INSUFFICIENT_EVIDENCE.
    """
    effective_policy = policy or RiskPolicy()
    records = collect_evidence(face_result, forgery_result, ocr_result)
    decision = fuse(records, effective_policy)
    logger.info(
        "risk decision produced: band=%s evidence_complete=%s evidence=%s",
        getattr(decision.risk_band, "value", decision.risk_band),
        decision.evidence_complete,
        [record.id for record in decision.evidence],
    )
    return decision


def build_risk_decision_dict(
    face_result: Any,
    forgery_result: Any,
    ocr_result: Any,
    policy: Optional[RiskPolicy] = None,
) -> Dict[str, Any]:
    """Convenience wrapper returning the JSON-able dict (no PII ever serialised)."""
    return build_risk_decision(face_result, forgery_result, ocr_result, policy=policy).to_dict()