"""Face evidence adapter.

Normalises the dictionary returned by ``app.verification.face_match.run_face_match``.

State decisions
---------------
UNKNOWN   - ``face_result`` is missing or not a dict (pipeline did not run).
FAILED    - the raw result carries an explicit error marker.
UNAVAILABLE
          - no face library is installed, or a face was not detected in one or
            both images. These are commonly folded into ``note`` text and are NOT
            a low score: they are simply "no evidence".
AVAILABLE - both faces were detected and a similarity score exists.

Confidence tier comes from the documented detection-level ranking
(design section 8.2): insightface ArcFace > MTCNN+ArcFace > face_recognition.
It is a *documented heuristic ranking of the measurement tier*, applied only
to gate thresholds, never invented per-request.
"""

from typing import Any, Dict

from app.risk_engine.evidence.base import record_from_dict
from app.risk_engine.models.evidence import EvidenceRecord, EvidenceState, sanitize_score
from app.risk_engine.policies.bands import GROUP_SELFIE

FACE_LIMITATION = (
    "Face similarity uses the installed library; absent a library, face is UNAVAILABLE "
    "and never treated as safe."
)

# Mapping of the method label reported by the pipeline to its documented
# reliability tier for gate gating only.
METHOD_CONFIDENCE_TIER = {
    "insightface_arcface": 0.95,
    "mtcnn": 0.80,
    "insightface": 0.80,
    "face_recognition": 0.60,
    "hog": 0.55,
}


def _detection_tier(face_result: Dict[str, Any]) -> float:
    face_details = face_result.get("face_details") or {}
    if not isinstance(face_details, dict):
        face_details = {}
    method = str(face_details.get("method", "")).lower()
    for key, tier in METHOD_CONFIDENCE_TIER.items():
        if key in method:
            return tier
    return 0.50


def _face_present_in_both(face_result: Dict[str, Any]) -> bool:
    """A face must be detected in both the ID and selfie images.

    When the detection structure is absent entirely we fall back to the runner's
    ``note`` text (the pipeline returns an early note like "face not detected in
    one or both images" before it can produce a similarity score).
    """
    face_details = face_result.get("face_details") or {}
    if not isinstance(face_details, dict):
        face_details = {}
    id_details = face_details.get("id") if isinstance(face_details.get("id"), dict) else None
    selfie_details = (
        face_details.get("selfie") if isinstance(face_details.get("selfie"), dict) else None
    )
    if id_details is not None and id_details.get("num_faces") == 0:
        return False
    if selfie_details is not None and selfie_details.get("num_faces") == 0:
        return False
    if id_details is None and selfie_details is None:
        note = str(face_result.get("note", ""))
        lowered = note.lower()
        if "not detected" in lowered or "no face" in lowered:
            return False
    return True


def build_face_evidence(face_result: Any) -> EvidenceRecord:
    if face_result is None or not isinstance(face_result, dict):
        return record_from_dict(
            "face", None, source="face_match.run_face_match", metric="face_match_cosine",
            status=EvidenceState.UNKNOWN, value=None, group=GROUP_SELFIE, critical=True,
            detail={"note": "face step did not run / produced no result"},
            limitations=[FACE_LIMITATION], risk_orientation="low",
        )

    if face_result.get("error"):
        return record_from_dict(
            "face", face_result, source="face_match.run_face_match", metric="face_match_cosine",
            status=EvidenceState.FAILED, value=None, group=GROUP_SELFIE, critical=True,
            detail={"error": str(face_result.get("error"))},
            limitations=[FACE_LIMITATION], risk_orientation="low",
        )

    note = str(face_result.get("note", ""))
    face_details = face_result.get("face_details") or {}
    if not isinstance(face_details, dict):
        face_details = {}
    method = str(face_details.get("method", "")).lower()

    no_library = "no face library available" in note.lower() or "not installed" in note.lower()
    no_faces = not _face_present_in_both(face_result)
    if no_library or no_faces:
        reason = (
            "no face library available" if no_library
            else "face not detected in one or both images"
        )
        return record_from_dict(
            "face", face_result, source="face_match.run_face_match", metric="face_match_cosine",
            status=EvidenceState.UNAVAILABLE, value=None, group=GROUP_SELFIE, critical=True,
            verdict=reason,
            detail={"note": note, "method": method, "face_details": dict(face_details)},
            limitations=[FACE_LIMITATION], risk_orientation="low",
        )

    face_score = sanitize_score(face_result.get("face_score"))
    confidence = _detection_tier(face_result)

    return record_from_dict(
        "face", face_result, source="face_match.run_face_match", metric="face_match_cosine",
        status=EvidenceState.AVAILABLE, value=face_score, confidence=confidence,
        verdict=face_result.get("is_match", "match") if face_score is not None else None,
        detail={
            "face_details": dict(face_details),
            "threshold_used": face_result.get("threshold_used"),
            "note": note,
            "confidence_note": "Detection-tier reliability ranking (documented heuristic), "
                               "used for gate routing only; not a calibrated probability.",
        },
        group=GROUP_SELFIE, critical=True, risk_orientation="low",
        limitations=[FACE_LIMITATION, "Similarity scores are not calibrated probabilities."],
    )


def build_liveness_evidence(face_result: Any) -> EvidenceRecord:
    """Liveness in this codebase is a stub (constant). NEVER presented as validated."""
    liveness = {}
    if isinstance(face_result, dict):
        liveness = face_result.get("liveness") or {}

    return record_from_dict(
        "liveness", face_result,
        source="face_match.run_face_match.liveness (stub)",
        metric="liveness_stub",
        status=EvidenceState.UNAVAILABLE,
        value=liveness.get("liveness_score") if isinstance(liveness, dict) else None,
        group=GROUP_SELFIE, critical=False,
        verdict="stub_not_validated",
        detail={
            "liveness_note": liveness.get("liveness_note") if isinstance(liveness, dict) else None,
            "reason": "Liveness is a stub (constant value), not a validated "
                      "anti-spoofing signal. Never used as evidence.",
        },
        limitations=[
            "Liveness component is a stub and is not used for risk assessment.",
            "Validated liveness evidence is not currently available.",
        ],
    )