"""Shared helpers for the evidence adapters.

Adapters normalise the raw dictionaries produced by ``app.verification`` into
:class:`EvidenceRecord` instances. They never touch image files, never log OCR
text or personal information, and refuse to manufacture confidence values.
"""

import logging
from typing import Any, Dict

from app.risk_engine.models.evidence import EvidenceRecord, EvidenceState, sanitize_score

logger = logging.getLogger("smartid")


def record_from_dict(
    record_id: str,
    raw: Any,
    *,
    source: str,
    metric: str,
    status: EvidenceState,
    value: Any,
    confidence: Any = None,
    verdict: str = None,
    detail: Dict[str, Any] = None,
    group: str,
    limitations: list = None,
    critical: bool = False,
    risk_orientation: str = "high",
    provenance: Dict[str, Any] = None,
) -> EvidenceRecord:
    """Build a validated record; a non-finite/out-of-range value degrades to FAILED."""
    clean_value = sanitize_score(value)
    detail = dict(detail or {})

    if clean_value is None:
        if status == EvidenceState.AVAILABLE:
            status = EvidenceState.FAILED
            detail.setdefault(
                "invalid_value_note",
                f"raw value {value!r} is not a finite score in [0,1]; treated as invalid",
            )
            verdict = "invalid_score"

    return EvidenceRecord(
        id=record_id,
        source=source,
        metric=metric,
        status=status,
        value=clean_value,
        confidence=sanitize_score(confidence),
        verdict_low_level=verdict,
        detail=detail,
        double_count_group=group,
        limitations=list(limitations or []),
        critical=critical,
        risk_orientation=risk_orientation,
        provenance=dict(provenance or {}),
    )