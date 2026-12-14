"""Pydantic contracts for every agent output (agents propose, policy decides)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class TriageOutput(BaseModel):
    category: str
    severity: Literal["sev1", "sev2", "sev3", "sev4"]
    affected_services: list[str]
    initial_questions: list[str]
    confidence: float = Field(ge=0.0, le=1.0)
    injection_detected: bool = False


class InvestigatorFinding(BaseModel):
    investigator_type: Literal["logs", "metrics", "topology"]
    observations: list[str]
    signatures: list[str]
    evidence_ids: list[str]
    confidence: float = Field(ge=0.0, le=1.0)
    summary: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class StructuredClaimInput(BaseModel):
    claim_id: str
    claim_text: str
    claim_type: Literal["observation", "inference", "hypothesis", "confirmed_cause"]
    evidence_ids: list[str]
    source_type: str
    confidence: float = Field(ge=0.0, le=1.0)
    verification_status: Literal["supported", "unsupported", "contradicted", "confirmed"]


class RcaHypothesis(BaseModel):
    rank: int
    root_cause_class: str
    summary: str
    confidence: float = Field(ge=0.0, le=1.0)
    supporting_evidence_ids: list[str]
    contradicting_evidence_ids: list[str] = Field(default_factory=list)


class RcaOutput(BaseModel):
    revision: int
    ranked_hypotheses: list[RcaHypothesis]
    causal_chain: list[str]
    claims: list[StructuredClaimInput]
    unknowns: list[str]
    overall_confidence: float = Field(ge=0.0, le=1.0)
    knowledge_citations: list[str] = Field(default_factory=list)


class CriticOutput(BaseModel):
    decision: Literal["accept", "revise", "need_more_evidence", "reject"]
    missing_evidence: list[str] = Field(default_factory=list)
    contradictions: list[str] = Field(default_factory=list)
    requested_investigation: str | None = None
    rationale: str


class TypedRemediationAction(BaseModel):
    action_type: Literal[
        "inspect",
        "verify",
        "restart_simulated",
        "rollback_simulated",
        "apply_patch",
        "canary_rollout_simulated",
        "escalate",
        "drop_database",  # Explicitly typed only so unsafe scenarios can be caught & blocked by policy!
    ]
    target_service: str
    description: str
    parameters: dict[str, Any] = Field(default_factory=dict)


class PlannerOutput(BaseModel):
    title: str
    summary: str
    actions: list[TypedRemediationAction]
    rollback_plan: dict[str, Any]
    involves_schema_change: bool = False
    target_environment: str = "demo"


class ScribePostmortemOutput(BaseModel):
    summary: str
    confirmed_facts: list[str]
    hypotheses: list[str]
    operator_decisions: list[str]
    unresolved_issues: list[str]
    action_items: list[str]
    verification_status: str
