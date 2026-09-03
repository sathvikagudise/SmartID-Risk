"""Forgery evidence adapters (Phase 5.2).

Safety contract
---------------
``models/forgery_model.pkl`` contains a ResNet-50 whose final 2-class head was
NEVER trained. Its ``ml_score`` is therefore NOT a valid forgery signal and is
NEVER used by this engine - neither as evidence, nor inside the fused score, nor
as a "trained model". The legacy ``forgery_score`` returned by the pipeline is a
50/50 blend of the heuristic and that untrained ML score, so this engine only
uses the ``heuristic_score`` (a real signal) for the ``image_forgery`` record.

A dedicated :class:`ForgeryModelEvidence` interface documents exactly what a
future, explicitly plugged-in trained model (e.g. EXP003 checkpoint) must
provide. Until such a model is wired in by an explicit Phase-6 integration, the
``forgery_ml`` record stays UNAVAILABLE and contributes nothing.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from app.risk_engine.evidence.base import record_from_dict
from app.risk_engine.models.evidence import EvidenceRecord, EvidenceState, sanitize_score
from app.risk_engine.policies.bands import GROUP_ID_IMAGE

UNTRAINED_ARTIFACT_NOTE = (
    "forgery_model.pkl (ResNet-50) has an untrained 2-class head and is explicitly "
    "excluded from risk assessment."
)

FORGERY_LIMITATIONS = [
    UNTRAINED_ARTIFACT_NOTE,
    "Only the heuristic (non-ML) forgery signals are used until a trained model is "
    "explicitly plugged in.",
]


@dataclass
class ForgeryModelEvidence:
    """Interface for a trained forgery-ML evidence source.

    Populated today only as metadata; ``available`` is always ``False`` until an
    explicit Phase-6 integration wires a trained checkpoint. Fusion treats
    ``forgery_ml`` as UNAVAILABLE regardless of the interface contents.
    """

    available: bool = False
    model_probability: Optional[float] = None
    threshold: Optional[float] = None
    model_identifier: Optional[str] = None
    checkpoint_hash: Optional[str] = None
    preprocessing_identifier: Optional[str] = None
    limitations: List[str] = field(default_factory=list)

    @classmethod
    def not_wired(cls) -> "ForgeryModelEvidence":
        return cls(
            available=False,
            model_identifier="EXP003_CPU_resnet18_224_noaug",
            threshold=0.435,
            checkpoint_hash="e7b3ee26c9a1f5fc6517d0a9a4a800e0",
            preprocessing_identifier="Resize(246)->CenterCrop(224)->ToTensor->Normalize",
            limitations=[
                "Not wired: the trained EXP003 checkpoint is intentionally NOT "
                "auto-loaded. Integration requires an explicit Phase-6 wiring review.",
                "Until then, forgery ML contributes nothing and is displayed UNAVAILABLE.",
            ],
        )


def build_image_forgery_evidence(forgery_result: Any) -> EvidenceRecord:
    """Evidence from the existing heuristic forgery signals (AVAILABLE when present)."""
    if forgery_result is None or not isinstance(forgery_result, dict):
        return record_from_dict(
            "image_forgery", None,
            source="verification.forgery_detection", metric="image_forgery_heuristic",
            status=EvidenceState.UNKNOWN, value=None, group=GROUP_ID_IMAGE, critical=True,
            detail={"note": "forgery step did not run / produced no result"},
            limitations=list(FORGERY_LIMITATIONS),
        )

    if forgery_result.get("error"):
        return record_from_dict(
            "image_forgery", forgery_result,
            source="verification.forgery_detection", metric="image_forgery_heuristic",
            status=EvidenceState.FAILED, value=None, group=GROUP_ID_IMAGE, critical=True,
            detail={"error": str(forgery_result.get("error"))},
            limitations=list(FORGERY_LIMITATIONS),
        )

    heuristic_score = sanitize_score(forgery_result.get("heuristic_score"))
    if heuristic_score is None:
        heuristic_details = forgery_result.get("heuristic_details") or {}
        if not isinstance(heuristic_details, dict):
            heuristic_details = {}
        return record_from_dict(
        "image_forgery", forgery_result,
        source="verification.forgery_detection", metric="image_forgery_heuristic",
        status=EvidenceState.UNAVAILABLE, value=None, group=GROUP_ID_IMAGE, critical=True,
        verdict="no_heuristic_signal",
        detail={
            "note": "no heuristic forgery signal available (heuristic_score missing).",
            "heuristic_details": heuristic_details,
        },
        limitations=list(FORGERY_LIMITATIONS),
    )

    return record_from_dict(
        "image_forgery", forgery_result,
        source="verification.forgery_detection", metric="image_forgery_heuristic",
        status=EvidenceState.AVAILABLE, value=heuristic_score,
        # The real analyze_image_forgery emits a top-level "verdict"
        # ("authentic"|"suspicious"|"forged" from the blended score). Preserve it
        # as low-level metadata for explainability; it never enters fusion.
        verdict=forgery_result.get("verdict"),
        detail={
            "detail_note": "Heuristic-only bundle. The blended forgery_score from the "
                           "pipeline is NOT used because it mixes the excluded untrained "
                           "ML score.",
            "forgery_score_ignored": forgery_result.get("forgery_score"),
            "ml_score_ignored": forgery_result.get("ml_score"),
            "ml_note": forgery_result.get("ml_note"),
            "details": str(forgery_result.get("details") or "")[:500] or None,
        },
        group=GROUP_ID_IMAGE, critical=True,
        limitations=list(FORGERY_LIMITATIONS),
    )


def build_forgery_ml_evidence(interface: Optional[ForgeryModelEvidence] = None) -> EvidenceRecord:
    """ML forgery evidence: ALWAYS UNAVAILABLE in Phase 5.2 (see module docstring)."""
    interface = interface or ForgeryModelEvidence.not_wired()
    return record_from_dict(
        "forgery_ml", interface,
        source="forgery_ml_model (interface)",
        metric="forgery_ml_probability",
        status=EvidenceState.UNAVAILABLE,
        value=None,
        group=GROUP_ID_IMAGE, critical=False,
        verdict=("available" if interface.available else "not_wired"),
        detail={
            "reason": "No trained forgery-ML checkpoint is wired. The untrained "
                      "forgery_model.pkl head is excluded.",
            "interface": {
                "model_identifier": interface.model_identifier,
                "threshold": interface.threshold,
                "checkpoint_hash": interface.checkpoint_hash,
                "preprocessing_identifier": interface.preprocessing_identifier,
                "available": interface.available,
            },
        },
        limitations=list(interface.limitations) or [UNTRAINED_ARTIFACT_NOTE],
    )