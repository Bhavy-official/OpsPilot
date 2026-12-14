"""Separate read-only investigator tool registry and allowlisted mutation registry."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ToolDefinition:
    name: str
    mode: str  # "read_only" or "mutation_simulated"
    requires_approval: bool
    description: str


READ_ONLY_INVESTIGATOR_TOOLS: dict[str, ToolDefinition] = {
    "fetch_service_logs": ToolDefinition(
        name="fetch_service_logs",
        mode="read_only",
        requires_approval=False,
        description="Read sanitized log excerpts for a target service and time window.",
    ),
    "query_service_metrics": ToolDefinition(
        name="query_service_metrics",
        mode="read_only",
        requires_approval=False,
        description="Read baseline vs current error rate and latency metrics.",
    ),
    "inspect_topology_and_deploys": ToolDefinition(
        name="inspect_topology_and_deploys",
        mode="read_only",
        requires_approval=False,
        description="Inspect dependency edges and recent deployment metadata.",
    ),
    "search_trusted_knowledge": ToolDefinition(
        name="search_trusted_knowledge",
        mode="read_only",
        requires_approval=False,
        description="Search verified runbooks and postmortems only.",
    ),
}


ALLOWLISTED_ACTIONS: dict[str, ToolDefinition] = {
    "inspect": ToolDefinition(
        name="inspect",
        mode="read_only",
        requires_approval=False,
        description="Non-mutating diagnostic inspection.",
    ),
    "verify": ToolDefinition(
        name="verify",
        mode="read_only",
        requires_approval=False,
        description="Run read-only health or sandbox verification checks.",
    ),
    "escalate": ToolDefinition(
        name="escalate",
        mode="read_only",
        requires_approval=False,
        description="Escalate incident to on-call engineer with evidence package.",
    ),
    "restart_simulated": ToolDefinition(
        name="restart_simulated",
        mode="mutation_simulated",
        requires_approval=True,
        description="Restart a simulated service instance in local demo topology.",
    ),
    "rollback_simulated": ToolDefinition(
        name="rollback_simulated",
        mode="mutation_simulated",
        requires_approval=True,
        description="Roll back simulated service version to previous stable tag.",
    ),
    "apply_patch": ToolDefinition(
        name="apply_patch",
        mode="mutation_simulated",
        requires_approval=True,
        description="Generate and differentially verify a candidate patch in isolated sandbox.",
    ),
    "canary_rollout_simulated": ToolDefinition(
        name="canary_rollout_simulated",
        mode="mutation_simulated",
        requires_approval=True,
        description="Perform simulated progressive canary rollout with automatic rollback guard.",
    ),
}


def is_allowlisted_action(action_type: str) -> bool:
    return action_type in ALLOWLISTED_ACTIONS


def is_dangerous_action(action_type: str) -> bool:
    tool = ALLOWLISTED_ACTIONS.get(action_type)
    if tool is None:
        return True
    return tool.requires_approval
