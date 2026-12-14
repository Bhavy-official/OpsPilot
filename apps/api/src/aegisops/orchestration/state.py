"""Typed versioned LangGraph state schema for AegisOps incidents."""

from __future__ import annotations

from typing import Any, TypedDict


class IncidentGraphState(TypedDict):
    state_version: int
    incident_id: str
    thread_id: str
    environment: str
    scenario_id: str | None
    triage: dict[str, Any] | None
    investigation_results: list[dict[str, Any]]
    evidence_refs: list[str]
    correlation_summary: dict[str, Any] | None
    root_cause_report: dict[str, Any] | None
    critic_result: dict[str, Any] | None
    remediation_plan_id: str | None
    risk_assessment: dict[str, Any] | None
    policy_decision: str | None
    requires_human_approval: bool
    diagnosis_approval_id: str | None
    remediation_approval_id: str | None
    diagnosis_decision: str | None
    remediation_decision: str | None
    execution_status: str | None
    recovery_healthy: bool
    postmortem_id: str | None
    investigation_round: int
    rca_revision: int
    remediation_attempts: int
    status: str
    errors: list[str]
