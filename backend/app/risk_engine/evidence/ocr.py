"""OCR evidence adapter.

Normalises the dictionary returned by ``app.verification.ocr_extract.extract_ocr``.

State decisions
---------------
UNKNOWN    - ``ocr_result`` is missing or not a dict.
FAILED     - ``extract_ocr`` returned an ``error`` key.
UNAVAILABLE- no text was extracted (``raw_text`` empty) so no usable quality signal.
AVAILABLE  - text extracted with a weighted average confidence.

Pseudo-confidence handling (Phase 5.2 safety rule): per-field "confidence" values
such as regex-presence ``0.8/0.0`` are NOT calibrated and are stored in ``detail``
only. The record carries ``confidence=None`` so fusion never mistakes them for a
calibrated measurement.
"""

from typing import Any, Dict

from app.risk_engine.evidence.base import record_from_dict
from app.risk_engine.models.evidence import EvidenceRecord, EvidenceState
from app.risk_engine.policies.bands import GROUP_OCR_PASS

OCR_LIMITATIONS = [
    "Average OCR confidence is uncalibrated (tesseract) and is used only as a "
    "study-quality signal.",
    "Per-field pseudo-confidences (regex presence booleans) are never presented "
    "as calibrated.",
]


def _field_statistics(ocr_result: Dict[str, Any]) -> Dict[str, Any]:
    fields = ocr_result.get("fields") or {}
    if not isinstance(fields, dict):
        fields = {}
    present = [name for name, payload in fields.items() if isinstance(payload, dict) and payload.get("value")]
    return {
        "field_count": len(fields),
        "fields_with_value": len(present),
        "field_names_present": present,
        "pseudo_confidence_note": "Field 'confidence' values are regex-presence "
                                  "booleans, not calibrated OCR confidence.",
    }


def build_ocr_evidence(ocr_result: Any) -> EvidenceRecord:
    if ocr_result is None or not isinstance(ocr_result, dict):
        return record_from_dict(
            "ocr_quality", None, source="verification.ocr_extract", metric="ocr_avg_confidence",
            status=EvidenceState.UNKNOWN, value=None, group=GROUP_OCR_PASS,
            detail={"note": "OCR step did not run / produced no result"},
            limitations=list(OCR_LIMITATIONS),
        )

    if ocr_result.get("error"):
        return record_from_dict(
            "ocr_quality", ocr_result, source="verification.ocr_extract",
            metric="ocr_avg_confidence",
            status=EvidenceState.FAILED, value=None, group=GROUP_OCR_PASS,
            detail={"error": str(ocr_result.get("error"))},
            limitations=list(OCR_LIMITATIONS),
        )

    raw_text_value = ocr_result.get("raw_text")
    raw_text = raw_text_value.strip() if isinstance(raw_text_value, str) else ""
    if not raw_text:
        return record_from_dict(
            "ocr_quality", ocr_result, source="verification.ocr_extract",
            metric="ocr_avg_confidence",
            status=EvidenceState.UNAVAILABLE, value=None, group=GROUP_OCR_PASS,
            verdict="no_text_extracted",
            detail={
                "note": "No OCR text was extracted, so no OCR quality evidence exists.",
                **{key: value for key, value in _field_statistics(ocr_result).items()
                   if key not in ("field_names_present",)},
            },
            limitations=list(OCR_LIMITATIONS),
        )

    return record_from_dict(
        "ocr_quality", ocr_result, source="verification.ocr_extract",
        metric="ocr_avg_confidence",
        status=EvidenceState.AVAILABLE, value=ocr_result.get("avg_confidence"),
        confidence=None,  # explicitly NOT calibrated (see module docstring)
        verdict="text_extracted",
        detail=_field_statistics(ocr_result),
        group=GROUP_OCR_PASS, risk_orientation="low",
        limitations=list(OCR_LIMITATIONS),
    )