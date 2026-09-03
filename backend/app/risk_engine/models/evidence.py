"""Evidence abstraction for the risk engine (Phase 5.2).

Phase 5.1 design section 8.1 defined the EvidenceRecord shape. Phase 5.2 fixes
the evidence-state vocabulary to exactly four states:

    AVAILABLE     - a legitimate, non-degraded signal was produced and may be fused.
    UNAVAILABLE   - the signal is absent by design or is a stub (liveness), or the
                    underlying signal could not be produced (e.g. no face library,
                    no OCR text). MUST NEVER be treated as "safe".
    UNKNOWN       - the pipeline did not run / returned nothing usable, so we can
                    not determine the state.
    FAILED        - the producing step ran but raised or returned an explicit error.

Rules that are enforced in adapters:
  * Missing / failed / unknown evidence is never converted to safe.
  * Liveness is a stub (constant) and is never presented as validated liveness.
  * Pseudo-confidences (e.g. regex "0.8/0.0" OCR field presence) are recorded but
    never marked as a calibrated confidence.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict, List, Optional

import math


class EvidenceState(str, Enum):
    AVAILABLE = "AVAILABLE"
    UNAVAILABLE = "UNAVAILABLE"
    UNKNOWN = "UNKNOWN"
    FAILED = "FAILED"

    @classmethod
    def is_usable(cls, state: "EvidenceState") -> bool:
        """Only AVAILABLE evidence participates in fusion."""
        return state == cls.AVAILABLE


def sanitize_score(value: Any) -> Optional[float]:
    """Return a finite float in [0.0, 1.0] or ``None`` if invalid.

    Python booleans are rejected explicitly: ``bool`` is a subclass of ``int``,
    so ``float(True) == 1.0`` would otherwise silently turn an ``is_match`` flag
    (or any other boolean) into a perfect score - i.e. invalid input becoming the
    safest band. Booleans are not measurements and never yield a score.
    """
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(number) or number < 0.0 or number > 1.0:
        return None
    return round(number, 6)


@dataclass
class EvidenceRecord:
    """Normalised, per-source evidence for one input modality.

    ``risk_orientation`` states whether larger raw ``value`` means *higher risk*
    ("high") or *lower risk* ("low") so the fusion layer can compute a uniform
    risk-contribution without hard-coding per-source knowledge.
    """

    id: str
    source: str
    metric: str
    status: EvidenceState
    value: Optional[float] = None
    confidence: Optional[float] = None
    verdict_low_level: Optional[str] = None
    detail: Dict[str, Any] = field(default_factory=dict)
    double_count_group: str = "none"
    limitations: List[str] = field(default_factory=list)
    critical: bool = False
    risk_orientation: str = "high"  # "high" | "low"
    provenance: Dict[str, Any] = field(default_factory=dict)

    def risk_value(self) -> Optional[float]:
        """Risk-orientated contribution in [0, 1]; ``None`` if not usable."""
        if not EvidenceState.is_usable(self.status) or self.value is None:
            return None
        value = self.value
        if self.risk_orientation == "low":
            value = 1.0 - value
        if not math.isfinite(value):
            return None
        return round(min(max(value, 0.0), 1.0), 6)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "source": self.source,
            "metric": self.metric,
            "status": str(self.status.value) if isinstance(self.status, EvidenceState) else str(self.status),
            "value": self.value,
            "confidence": self.confidence,
            "verdict_low_level": self.verdict_low_level,
            "detail": dict(self.detail),
            "double_count_group": self.double_count_group,
            "limitations": list(self.limitations),
            "critical": self.critical,
            "risk_orientation": self.risk_orientation,
        }