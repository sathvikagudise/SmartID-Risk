"""Risk-band policy (Phase 5.2).

The thresholds and weights below are **development-policy defaults**. They are the
fixed, documented configuration the Phase 5.1 design requires, but they have NOT
been calibrated on a labelled validation set and MUST NOT be presented as
clinically/statistically validated. The production operator selects their own
values via ``RiskPolicy(weights=..., band_low=..., ...)``.

The ML operating threshold (e.g. EXP003 = 0.435) is deliberately kept OUT of this
policy: the risk-band policy and the future ML-model operating point are separate
concepts (design section 10.1).

Double-counting groups (design section 8.1): evidence that is correlated is
bucketed so at most one AVAILABLE record per group participates in scoring.

    group       scored records (AVAILABLE only)
    ----------  -------------------------------------------------
    selfie      face
    id_image    image_forgery (heuristic bundle only; ML is UNAVAILABLE)
    ocr_pass    ocr_quality

``critical`` evidence ids: face, image_forgery. If either is not AVAILABLE the
decision cannot be LOW/MEDIUM/HIGH unless a decisive gate fires.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, Optional


DEV_POLICY_NOTE = (
    "DEVELOPMENT-POLICY DEFAULTS - not empirically validated, not "
    "production-certified. Weights and band boundaries are placeholders awaiting "
    "calibration on a labelled hold-out set before production enablement."
)

# Critical (identity-or-document) sources: their absence means we cannot
# meaningfully assess risk.
CRITICAL_EVIDENCE_IDS = ("face", "image_forgery")

# Sources considered in the weighted score, keyed by evidence id. Weights must
# sum to 1.0 once re-normalised over whatever is actually AVAILABLE.
DEFAULT_WEIGHTS = {
    "face": 0.40,
    "image_forgery": 0.35,
    "ocr_quality": 0.25,
}

# Double-counting groups.
GROUP_SELFIE = "selfie"
GROUP_ID_IMAGE = "id_image"
GROUP_OCR_PASS = "ocr_pass"
GROUP_NONE = "none"

EVIDENCE_GROUP_MAP = {
    "face": GROUP_SELFIE,
    "liveness": GROUP_SELFIE,
    "image_forgery": GROUP_ID_IMAGE,
    "forgery_ml": GROUP_ID_IMAGE,
    "ocr_quality": GROUP_OCR_PASS,
}

# Priority when more than one record claims the same group (deterministic).
GROUP_EVIDENCE_PRIORITY = {
    GROUP_SELFIE: ("face", "liveness"),
    GROUP_ID_IMAGE: ("image_forgery", "forgery_ml"),
    GROUP_OCR_PASS: ("ocr_quality",),
}


@dataclass
class RiskPolicy:
    """Fully serialisable policy object.

    Parameters
    ----------
    weights:
        Per-evidence-id fusion weights (renormalised over available evidence).
    band_low:
        ``risk_score`` strictly below this is LOW.
    band_high:
        ``risk_score`` at or above this is HIGH; otherwise MEDIUM.
    gate_forgery_high:
        image_forgery risk value >= this fires the decisive ``forged_document_high`` gate.
    gate_face_mismatch:
        (1 - face_score) >= this fires the ``face_mismatch`` gate, but only when
        the face evidence confidence is at least ``gate_face_confidence_min``.
    """

    weights: Dict[str, float] = field(default_factory=lambda: dict(DEFAULT_WEIGHTS))
    band_low: float = 0.33
    band_high: float = 0.66
    gate_forgery_high: float = 0.60
    gate_face_mismatch: float = 0.60
    gate_face_confidence_min: float = 0.70
    critical_evidence_ids: tuple = ("face", "image_forgery")
    note: str = DEV_POLICY_NOTE

    def __post_init__(self) -> None:
        for key, weight in self.weights.items():
            if not (0.0 < weight <= 1.0):
                raise ValueError(f"Invalid weight for {key}: {weight}")
        if self.band_low < 0.0 or self.band_high > 1.0 or self.band_low >= self.band_high:
            raise ValueError(
                f"Invalid band thresholds: low={self.band_low}, high={self.band_high}"
            )
        for gate in (
            self.gate_forgery_high,
            self.gate_face_mismatch,
            self.gate_face_confidence_min,
        ):
            if not (0.0 <= gate <= 1.0):
                raise ValueError(f"Invalid gate threshold: {gate}")

    def to_dict(self) -> Dict[str, Any]:
        return {
            "weights": dict(self.weights),
            "band_low": self.band_low,
            "band_high": self.band_high,
            "gate_forgery_high": self.gate_forgery_high,
            "gate_face_mismatch": self.gate_face_mismatch,
            "gate_face_confidence_min": self.gate_face_confidence_min,
            "critical_evidence_ids": list(self.critical_evidence_ids),
            "note": self.note,
            # ML operating threshold is tracked separately from policy thresholds.
            "ml_operating_threshold": None,
        }

    @classmethod
    def from_dict(cls, data: Optional[Dict[str, Any]]) -> "RiskPolicy":
        if not data:
            return cls()
        kwargs = {key: value for key, value in data.items() if key in cls.__dataclass_fields__}
        return cls(**kwargs)