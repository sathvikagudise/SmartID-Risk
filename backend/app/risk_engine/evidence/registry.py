"""Collects all evidence records for one verification from the pipeline outputs.

The registry is the single place that instantiates every adapter, so a new signal
(Face match is fine today; liveness stays a stub; forgery ML stays UNAVAILABLE)
only touches this module.
"""

from typing import Any, Dict, List

from app.risk_engine.evidence.face import build_face_evidence, build_liveness_evidence
from app.risk_engine.evidence.forgery import (
    ForgeryModelEvidence,
    build_forgery_ml_evidence,
    build_image_forgery_evidence,
)
from app.risk_engine.evidence.ocr import build_ocr_evidence
from app.risk_engine.models.evidence import EvidenceRecord


def collect_evidence(
    face_result: Any,
    forgery_result: Any,
    ocr_result: Any,
    forgery_model_interface: ForgeryModelEvidence = None,
) -> List[EvidenceRecord]:
    """Return the normalised evidence records in a deterministic order."""
    return [
        build_face_evidence(face_result),
        build_liveness_evidence(face_result),
        build_image_forgery_evidence(forgery_result),
        build_forgery_ml_evidence(forgery_model_interface),
        build_ocr_evidence(ocr_result),
    ]