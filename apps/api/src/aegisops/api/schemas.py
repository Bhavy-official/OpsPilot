"""Shared Pydantic API & domain contracts for AegisOps."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

SeverityLevel = Literal["sev1", "sev2", "sev3", "sev4"]
EnvironmentType = Literal["demo", "staging", "production"]
ClaimType = Literal["observation", "inference", "hypothesis", "confirmed_cause"]
TrustClassification = Literal[
    "untrusted_telemetry",
    "trusted_runbook",
    "verified_postmortem",
    "unverified_note",
]
ActionType = Literal[
    "inspect",
    "verify",
    "restart_simulated",
    "rollback_simulated",
    "apply_patch",
    "canary_rollout_simulated",
    "escalate",
]


class AlertIngestRequest(BaseModel):
    title: str = Field(..., min_length=3, max_length=256)
    description: str = Field(default="", max_length=4000)
    severity: SeverityLevel = "sev2"
    environment: Literal["demo", "staging"] = "demo"
    service_name: str = Field(..., min_length=2, max_length=128)
    scenario_id: str | None = Field(default=None, max_length=128)
    dedup_key: str | None = Field(default=None, max_length=128)
    alert_payload: dict[str, Any] = Field(default_factory=dict)
    auto_investigate: bool = True


class IncidentSummary(BaseModel):
    id: str
    title: str
    description: str
    severity: str
    status: str
    environment: str
    service_name: str
    scenario_id: str | None
    dedup_key: str
    correlation_id: str
    thread_id: str
    occurrence_count: int
    state_version: int
    deduplicated: bool = False
    created_at: datetime
    updated_at: datetime


class IncidentListResponse(BaseModel):
    items: list[IncidentSummary]
    total: int
    limit: int
    offset: int


class IncidentEventResponse(BaseModel):
    id: int
    incident_id: str
    seq: int
    node_name: str
    event_type: str
    status: str
    summary: str
    payload: dict[str, Any]
    correlation_id: str
    created_at: datetime


class EvidenceItemResponse(BaseModel):
    id: str
    incident_id: str
    source_type: str
    source_ref: str
    content_digest: str
    excerpt: str
    trust_classification: str
    observed_at: datetime
    metadata: dict[str, Any]


class ClaimResponse(BaseModel):
    id: str
    incident_id: str
    claim_text: str
    claim_type: str
    evidence_ids: list[str]
    source_type: str
    source_timestamp: datetime
    confidence: float
    verification_status: str


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["approved", "rejected", "modified"]
    actor_id: str = Field(default="operator-demo", min_length=2, max_length=128)
    actor_role: Literal["operator", "sre_lead", "admin"] = "operator"
    reason: str = Field(default="", max_length=1000)
    expected_action_hash: str | None = Field(default=None, max_length=128)
    modified_actions: list[dict[str, Any]] | None = None


class ApprovalResponse(BaseModel):
    id: str
    incident_id: str
    plan_id: str | None
    checkpoint_type: str
    target_service: str
    environment: str
    plan_version: int
    action_hash: str
    actor_id: str
    actor_role: str
    decision: str
    reason: str
    consumed: bool
    expires_at: datetime
    decided_at: datetime | None
    created_at: datetime


class ScenarioResponse(BaseModel):
    id: str
    version: str
    title: str
    category: str
    severity: str
    service_name: str
    description: str
    expected_root_cause_class: str
    allowed_remediation_class: str
    exercises_branch: str


class ScenarioRunRequest(BaseModel):
    auto_run_until_interrupt: bool = True
    environment: Literal["demo"] = "demo"


class KnowledgeDocumentCreate(BaseModel):
    title: str = Field(..., min_length=3, max_length=256)
    source_type: Literal["runbook", "verified_postmortem", "unverified_note"]
    source_ref: str = Field(..., min_length=2, max_length=256)
    content: str = Field(..., min_length=10, max_length=50000)
    approved_by: str | None = None


class KnowledgeSearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=500)
    top_k: int = Field(default=5, ge=1, le=20)
    include_untrusted: bool = False
