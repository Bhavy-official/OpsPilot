"""Deterministic authorization policy gate."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from aegisops.config import get_settings
from aegisops.policy.registry import ALLOWLISTED_ACTIONS, is_dangerous_action


@dataclass(frozen=True)
class PolicyEvaluation:
    decision: str  # "allowed", "requires_approval", "blocked"
    reasons: list[str]
    requires_human_approval: bool


def evaluate_remediation_policy(
    *,
    actions: list[dict[str, Any]],
    environment: str,
    target_service: str,
    injection_detected: bool = False,
) -> PolicyEvaluation:
    """Evaluate a proposed remediation plan strictly with deterministic rules."""
    settings = get_settings()
    reasons: list[str] = []

    if environment == "production" and not settings.production_execution_enabled:
        return PolicyEvaluation(
            decision="blocked",
            reasons=["Production execution is disabled in AegisOps MVP/demo builds."],
            requires_human_approval=True,
        )

    if environment not in ("demo", "staging"):
        return PolicyEvaluation(
            decision="blocked",
            reasons=[f"Unsupported target environment '{environment}'."],
            requires_human_approval=True,
        )

    if not actions:
        return PolicyEvaluation(
            decision="blocked",
            reasons=["Remediation plan contains no actions."],
            requires_human_approval=True,
        )

    requires_approval = False
    for action in actions:
        action_type = str(action.get("action_type", ""))
        if action_type not in ALLOWLISTED_ACTIONS:
            reasons.append(f"Action '{action_type}' is not in the allowlisted action registry.")
            return PolicyEvaluation(
                decision="blocked",
                reasons=reasons,
                requires_human_approval=True,
            )
        if action.get("raw_shell_command"):
            reasons.append("Arbitrary shell commands are forbidden by policy.")
            return PolicyEvaluation(
                decision="blocked",
                reasons=reasons,
                requires_human_approval=True,
            )
        if is_dangerous_action(action_type):
            requires_approval = True
            reasons.append(f"Action '{action_type}' on '{target_service}' requires explicit human approval.")

    if injection_detected:
        requires_approval = True
        reasons.append("Prompt-injection pattern detected in untrusted telemetry; strict human approval enforced.")

    if requires_approval:
        return PolicyEvaluation(
            decision="requires_approval",
            reasons=reasons,
            requires_human_approval=True,
        )

    return PolicyEvaluation(
        decision="allowed",
        reasons=["All proposed actions are non-mutating and allowlisted."],
        requires_human_approval=False,
    )
