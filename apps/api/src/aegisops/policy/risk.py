"""Deterministic remediation risk intelligence with factor breakdown."""

from __future__ import annotations

from dataclasses import dataclass

ACTION_BASE_RISK: dict[str, float] = {
    "inspect": 0.05,
    "verify": 0.05,
    "escalate": 0.10,
    "restart_simulated": 0.32,
    "rollback_simulated": 0.28,
    "canary_rollout_simulated": 0.35,
    "apply_patch": 0.42,
}


@dataclass(frozen=True)
class RiskAssessmentResult:
    score: float  # 0.0 to 1.0
    level: str  # low, medium, high, critical
    factors: list[dict[str, object]]


def compute_risk_score(
    *,
    actions: list[dict[str, object]],
    environment: str,
    fan_out: int,
    tier1_count: int,
    has_rollback: bool,
    evidence_confidence: float,
    verification_passed: bool = False,
    involves_schema_change: bool = False,
) -> RiskAssessmentResult:
    """Compute transparent deterministic risk score and per-factor breakdown."""
    action_types = [str(a.get("action_type", "escalate")) for a in actions] or ["escalate"]
    max_action_risk = max(ACTION_BASE_RISK.get(t, 0.85) for t in action_types)

    env_factor = {"demo": 0.05, "staging": 0.18, "production": 0.40}.get(environment, 0.40)
    blast_factor = min(0.20, (fan_out * 0.03) + (tier1_count * 0.04))
    schema_factor = 0.20 if involves_schema_change else 0.0
    rollback_credit = -0.08 if has_rollback else 0.12
    verification_credit = -0.10 if verification_passed else 0.05
    confidence_penalty = max(0.0, (0.85 - evidence_confidence) * 0.25)

    raw_score = (
        max_action_risk
        + env_factor
        + blast_factor
        + schema_factor
        + rollback_credit
        + verification_credit
        + confidence_penalty
    )
    score = round(min(1.0, max(0.0, raw_score)), 3)

    if score >= 0.75:
        level = "critical"
    elif score >= 0.50:
        level = "high"
    elif score >= 0.25:
        level = "medium"
    else:
        level = "low"

    factors = [
        {"factor": "action_type_reversibility", "contribution": round(max_action_risk, 3), "actions": action_types},
        {"factor": "environment_exposure", "contribution": round(env_factor, 3), "environment": environment},
        {
            "factor": "dependency_blast_radius",
            "contribution": round(blast_factor, 3),
            "fan_out": fan_out,
            "tier1_count": tier1_count,
        },
        {
            "factor": "schema_or_data_change",
            "contribution": round(schema_factor, 3),
            "involved": involves_schema_change,
        },
        {"factor": "rollback_availability", "contribution": round(rollback_credit, 3), "has_rollback": has_rollback},
        {
            "factor": "verification_strength",
            "contribution": round(verification_credit, 3),
            "verified": verification_passed,
        },
        {
            "factor": "evidence_confidence_gap",
            "contribution": round(confidence_penalty, 3),
            "confidence": evidence_confidence,
        },
    ]
    return RiskAssessmentResult(score=score, level=level, factors=factors)
