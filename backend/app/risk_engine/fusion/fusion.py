"""Candidate B fusion - rule (gate) + evidence hybrid (Phase 5.1 recommended).

Deterministic, explainable, additive. The algorithm:

1. **Double-counting control.** Evidence is bucketed by ``double_count_group``.
   At most one AVAILABLE record per group may participate; deterministically the
   first group-priority record wins and any additional AVAILABLE record in the
   same group is reported as a warning instead of being fused.

2. **Decisive gates.** Discrete, hard-to-argue rules fire independent of the
   weighted score:
     * ``face_mismatch``        - high-confidence face mismatch
     * ``forged_document_high`` - heuristic forgery signal at/above the gate

3. **Insufficient evidence.** If a critical source (face or image_forgery) is not
   AVAILABLE and no decisive gate fired, the decision is INSUFFICIENT_EVIDENCE
   with ``risk_score=None``. Missing/failed/unknown is NEVER turned into "safe".

4. **Weighted score.** Over whatever is AVAILABLE, risk contributions (evidence
   ``risk_value()`` in [0,1], higher = riskier) are combined with the policy
   weights, renormalised for missing non-critical sources. The result is mapped
   to LOW / MEDIUM / HIGH with the policy band thresholds.

No randomness, no external state: identical inputs produce identical outputs.
"""

from typing import Dict, List, Optional

from app.risk_engine.models.decision import (
    EvidenceReason,
    FiredRule,
    RiskDecision,
    RiskStatus,
)
from app.risk_engine.models.evidence import EvidenceRecord, EvidenceState
from app.risk_engine.policies.bands import (
    GROUP_EVIDENCE_PRIORITY,
    RiskPolicy,
)

CLAIM_BOUNDARY_NOTE = (
    "AI-assisted risk assessment for triage aid only. This output does not "
    "constitute identity verification, cannot certify that a document is authentic, "
    "and is not a KYC/Aadhaar validation."
)


def _select_scored_evidence(
    records: List[EvidenceRecord], policy: RiskPolicy
) -> Dict[str, EvidenceRecord]:
    """One AVAILABLE record per double-count group, keyed by record id."""
    chosen: Dict[str, EvidenceRecord] = {}
    for group, priority_order in GROUP_EVIDENCE_PRIORITY.items():
        candidates = [
            record
            for record in records
            if record.double_count_group == group and EvidenceState.is_usable(record.status)
        ]
        candidates.sort(
            key=lambda item: priority_order.index(item.id) if item.id in priority_order else len(priority_order)
        )
        for candidate in candidates:
            if group not in {record.double_count_group for record in chosen.values()}:
                chosen[candidate.id] = candidate
    return chosen


def _renormalised_weights(
    scored: Dict[str, EvidenceRecord], policy: RiskPolicy
) -> Dict[str, float]:
    total = sum(policy.weights[key] for key in scored if key in policy.weights)
    if total <= 0.0:
        return {}
    return {
        key: round(policy.weights[key] / total, 6)
        for key in scored
        if key in policy.weights
    }


def _weighted_risk_score(scored: Dict[str, EvidenceRecord], policy: RiskPolicy) -> Optional[float]:
    weights = _renormalised_weights(scored, policy)
    risk_values = {key: record.risk_value() for key, record in scored.items()}
    weighted = [
        weights[key] * risk_values[key]
        for key in scored
        if key in weights and risk_values.get(key) is not None
    ]
    if not weighted:
        return None
    return round(sum(weighted), 6)


def _band_for(score: Optional[float], policy: RiskPolicy) -> RiskStatus:
    if score is None:
        return RiskStatus.INSUFFICIENT_EVIDENCE
    if score < policy.band_low:
        return RiskStatus.LOW
    if score < policy.band_high:
        return RiskStatus.MEDIUM
    return RiskStatus.HIGH


def _gates(scored: Dict[str, EvidenceRecord], policy: RiskPolicy) -> List[FiredRule]:
    fired: List[FiredRule] = []

    face = scored.get("face")
    if face is not None:
        risk = face.risk_value()
        if risk is not None and risk >= policy.gate_face_mismatch:
            confidence = face.confidence or 0.0
            if confidence >= policy.gate_face_confidence_min:
                fired.append(
                    FiredRule(
                        id="face_mismatch",
                        message=(
                            f"High-confidence face mismatch (risk contribution {risk:.3f} with "
                            f"confidence tier {confidence:.2f})."
                        ),
                        severity="critical",
                        evidence_ids=["face"],
                    )
                )

    forgery = scored.get("image_forgery")
    if forgery is not None:
        risk = forgery.risk_value()
        if risk is not None and risk >= policy.gate_forgery_high:
            fired.append(
                FiredRule(
                    id="forged_document_high",
                    message=(
                        f"Heuristic forgery signal at/above policy gate "
                        f"(risk contribution {risk:.3f})."
                    ),
                    severity="critical",
                    evidence_ids=["image_forgery"],
                )
            )

    return fired


def _critical_unavailable(records: List[EvidenceRecord], scored: Dict[str, EvidenceRecord]) -> List[EvidenceRecord]:
    scored_ids = {record.id for record in scored.values()}
    return [record for record in records if record.critical and record.id not in scored_ids]


def _reasons(
    records: List[EvidenceRecord],
    scored: Dict[str, EvidenceRecord],
    missing: List[EvidenceRecord],
    policy: RiskPolicy,
) -> List[EvidenceReason]:
    reasons: List[EvidenceReason] = []

    for record in scored.values():
        risk = record.risk_value()
        weight = policy.weights.get(record.id)
        weight_text = f" (weight {weight:.2f})" if weight else ""
        reasons.append(
            EvidenceReason(
                code="evidence_available",
                message=(
                    f"{record.id} evidence usable: value={record.value}, "
                    f"risk_contribution={risk}{weight_text}."
                ),
                evidence_id=record.id,
            )
        )

    for record in missing:
        severity = "critical" if record.critical else "warning"
        reasons.append(
            EvidenceReason(
                code="evidence_missing",
                message=(
                    f"{record.id} evidence is {record.status.value}; this is not evidence "
                    f"of safety and blocks a meaningful band unless a decisive gate fired."
                ),
                evidence_id=record.id,
                severity=severity,
            )
        )

    for group, excluded in _excluded_per_group(records, scored).items():
        reasons.append(
            EvidenceReason(
                code="double_count_blocked",
                message=(
                    f"{len(excluded)} additional record(s) in group '{group}' share "
                    f"correlated signals and were not double-counted: "
                    f"{[e.id for e in excluded]}."
                ),
                severity="info",
            )
        )

    return reasons


def _excluded_per_group(
    records: List[EvidenceRecord], scored: Dict[str, EvidenceRecord]
) -> Dict[str, List[EvidenceRecord]]:
    scored_ids = {record.id for record in scored.values()}
    grouped: Dict[str, List[EvidenceRecord]] = {}
    for record in records:
        if record.id in scored_ids:
            continue
        if EvidenceState.is_usable(record.status):
            grouped.setdefault(record.double_count_group, []).append(record)
    return grouped


def _limitations(records: List[EvidenceRecord]) -> List[str]:
    merged: List[str] = []
    seen = set()
    for record in records:
        for item in record.limitations:
            if item not in seen:
                seen.add(item)
                merged.append(item)
    merged.append(CLAIM_BOUNDARY_NOTE)
    return merged


def fuse(records: List[EvidenceRecord], policy: RiskPolicy) -> RiskDecision:
    policy_dict = policy.to_dict()
    policy_dict["note"] = policy.note

    scored = _select_scored_evidence(records, policy)
    fired = _gates(scored, policy)
    missing = _critical_unavailable(records, scored)
    weight_scores = _weighted_risk_score(scored, policy)

    decisive_gate_fired = any(
        rule.severity == "critical" for rule in fired
    )

    if decisive_gate_fired:
        band = RiskStatus.HIGH
        risk_score = weight_scores
        reasons = _reasons(records, scored, missing, policy)
        reasons[:0] = [
            EvidenceReason(code=rule.id, message=rule.message, severity="critical")
            for rule in fired
        ]
    elif missing:
        reasons = _reasons(records, scored, missing, policy)
        reasons[:0] = [EvidenceReason(
            code="insufficient_evidence",
            message=(
                "Critical evidence unavailable and no decisive gate fired: risk band "
                "and score cannot be meaningfully produced."
            ),
            severity="warning",
        )]
        return RiskDecision(
            risk_score=None,
            risk_band=RiskStatus.INSUFFICIENT_EVIDENCE,
            evidence_complete=False,
            evidence=list(records),
            fired_rules=fired,
            reasons=reasons,
            limitations=_limitations(records),
            policy=policy_dict,
        )
    else:
        band = _band_for(weight_scores, policy)
        risk_score = weight_scores
        reasons = _reasons(records, scored, missing, policy)

    return RiskDecision(
        risk_score=risk_score,
        risk_band=band,
        evidence_complete=True if not missing else False,
        evidence=list(records),
        fired_rules=fired,
        reasons=reasons,
        limitations=_limitations(records),
        policy=policy_dict,
    )