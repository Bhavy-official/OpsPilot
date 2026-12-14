"""SQLAlchemy ORM models for AegisOps."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from aegisops.persistence.database import Base

JSONType = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    return datetime.now(UTC)


class Incident(Base):
    __tablename__ = "incidents"
    __table_args__ = (
        Index("ix_incidents_status_created", "status", "created_at"),
        Index("ix_incidents_dedup_key", "dedup_key"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="sev2")
    status: Mapped[str] = mapped_column(String(64), nullable=False, default="ingested")
    environment: Mapped[str] = mapped_column(String(32), nullable=False, default="demo")
    service_name: Mapped[str] = mapped_column(String(128), nullable=False)
    scenario_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    dedup_key: Mapped[str] = mapped_column(String(128), nullable=False)
    correlation_id: Mapped[str] = mapped_column(String(128), nullable=False)
    thread_id: Mapped[str] = mapped_column(String(128), nullable=False)
    occurrence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    state_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    alert_payload_json: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    rca_report_json: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    critic_result_json: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    correlation_json: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    recovery_result_json: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    metadata_json: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class IncidentEvent(Base):
    __tablename__ = "incident_events"
    __table_args__ = (Index("ix_incident_events_incident_seq", "incident_id", "seq"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    incident_id: Mapped[str] = mapped_column(String(64), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False)
    seq: Mapped[int] = mapped_column(Integer, nullable=False)
    node_name: Mapped[str] = mapped_column(String(64), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    payload_json: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    correlation_id: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class EvidenceItem(Base):
    __tablename__ = "evidence_items"
    __table_args__ = (Index("ix_evidence_incident_source", "incident_id", "source_type"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    incident_id: Mapped[str] = mapped_column(String(64), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_ref: Mapped[str] = mapped_column(String(256), nullable=False)
    content_digest: Mapped[str] = mapped_column(String(128), nullable=False)
    excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    trust_classification: Mapped[str] = mapped_column(String(64), nullable=False, default="untrusted_telemetry")
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    metadata_json: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Claim(Base):
    __tablename__ = "claims"
    __table_args__ = (Index("ix_claims_incident", "incident_id"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    incident_id: Mapped[str] = mapped_column(String(64), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False)
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    claim_type: Mapped[str] = mapped_column(String(32), nullable=False)
    evidence_ids_json: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    source_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False, default="hypothesis")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class InvestigationRun(Base):
    __tablename__ = "investigation_runs"
    __table_args__ = (Index("ix_inv_runs_incident", "incident_id"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    incident_id: Mapped[str] = mapped_column(String(64), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False)
    round_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    investigator_type: Mapped[str] = mapped_column(String(64), nullable=False)
    result_json: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    model_provider: Mapped[str] = mapped_column(String(64), nullable=False, default="mock")
    model_name: Mapped[str] = mapped_column(String(128), nullable=False, default="mock-v1")
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    token_usage: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ServiceNode(Base):
    __tablename__ = "service_nodes"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    environment: Mapped[str] = mapped_column(String(32), nullable=False, default="demo")
    owner_team: Mapped[str] = mapped_column(String(128), nullable=False, default="platform")
    criticality: Mapped[str] = mapped_column(String(16), nullable=False, default="tier1")
    health_status: Mapped[str] = mapped_column(String(32), nullable=False, default="healthy")
    error_rate: Mapped[float] = mapped_column(Float, nullable=False, default=0.001)
    latency_p95_ms: Mapped[float] = mapped_column(Float, nullable=False, default=45.0)
    current_version: Mapped[str] = mapped_column(String(64), nullable=False, default="v1.0.0")
    metadata_json: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class ServiceEdge(Base):
    __tablename__ = "service_edges"
    __table_args__ = (UniqueConstraint("source_service", "target_service", "relationship_type", name="uq_edge"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_service: Mapped[str] = mapped_column(
        String(128), ForeignKey("service_nodes.id", ondelete="CASCADE"), nullable=False
    )
    target_service: Mapped[str] = mapped_column(
        String(128), ForeignKey("service_nodes.id", ondelete="CASCADE"), nullable=False
    )
    relationship_type: Mapped[str] = mapped_column(String(32), nullable=False, default="depends_on")
    metadata_json: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)


class RemediationPlan(Base):
    __tablename__ = "remediation_plans"
    __table_args__ = (Index("ix_remediation_plans_incident", "incident_id", "version"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    incident_id: Mapped[str] = mapped_column(String(64), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    actions_json: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    rollback_plan_json: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    risk_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    risk_breakdown_json: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    policy_decision: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    policy_reasons_json: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="proposed")
    content_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ApprovalRecord(Base):
    __tablename__ = "approval_records"
    __table_args__ = (Index("ix_approval_incident", "incident_id", "checkpoint_type"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    incident_id: Mapped[str] = mapped_column(String(64), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False)
    plan_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("remediation_plans.id", ondelete="SET NULL"), nullable=True
    )
    checkpoint_type: Mapped[str] = mapped_column(String(32), nullable=False)
    target_service: Mapped[str] = mapped_column(String(128), nullable=False)
    environment: Mapped[str] = mapped_column(String(32), nullable=False, default="demo")
    plan_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    action_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(128), nullable=False, default="pending")
    actor_role: Mapped[str] = mapped_column(String(64), nullable=False, default="operator")
    decision: Mapped[str] = mapped_column(String(32), nullable=False, default="pending")
    reason: Mapped[str] = mapped_column(Text, nullable=False, default="")
    consumed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class PatchAttempt(Base):
    __tablename__ = "patch_attempts"
    __table_args__ = (Index("ix_patch_attempts_incident", "incident_id"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    incident_id: Mapped[str] = mapped_column(String(64), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False)
    plan_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("remediation_plans.id", ondelete="SET NULL"), nullable=True
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    base_revision: Mapped[str] = mapped_column(String(64), nullable=False)
    candidate_revision: Mapped[str] = mapped_column(String(64), nullable=False)
    patch_diff: Mapped[str] = mapped_column(Text, nullable=False)
    changed_files_json: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    patch_digest: Mapped[str] = mapped_column(String(128), nullable=False)
    sandbox_id: Mapped[str] = mapped_column(String(128), nullable=False)
    outcome: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class VerificationRun(Base):
    __tablename__ = "verification_runs"
    __table_args__ = (Index("ix_verification_runs_incident", "incident_id"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    incident_id: Mapped[str] = mapped_column(String(64), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False)
    patch_attempt_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("patch_attempts.id", ondelete="SET NULL"), nullable=True
    )
    baseline_passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    baseline_exit_code: Mapped[int] = mapped_column(Integer, nullable=False)
    baseline_output_digest: Mapped[str] = mapped_column(String(128), nullable=False)
    candidate_passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    candidate_exit_code: Mapped[int] = mapped_column(Integer, nullable=False)
    candidate_output_digest: Mapped[str] = mapped_column(String(128), nullable=False)
    regression_suite_passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    static_checks_passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    verdict: Mapped[str] = mapped_column(String(64), nullable=False)
    command_allowlist_id: Mapped[str] = mapped_column(String(64), nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    artifacts_json: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class ExecutionRecord(Base):
    __tablename__ = "execution_records"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_execution_idempotency"),
        Index("ix_execution_incident", "incident_id"),
    )

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    incident_id: Mapped[str] = mapped_column(String(64), ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False)
    plan_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("remediation_plans.id", ondelete="CASCADE"), nullable=False
    )
    approval_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("approval_records.id", ondelete="CASCADE"), nullable=False
    )
    action_type: Mapped[str] = mapped_column(String(64), nullable=False)
    target_service: Mapped[str] = mapped_column(String(128), nullable=False)
    environment: Mapped[str] = mapped_column(String(32), nullable=False, default="demo")
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    status: Mapped[str] = mapped_column(String(64), nullable=False)
    result_json: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    rollback_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class Postmortem(Base):
    __tablename__ = "postmortems"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    incident_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("incidents.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    confirmed_facts_json: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    hypotheses_json: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    operator_decisions_json: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    unresolved_issues_json: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    action_items_json: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    verification_status: Mapped[str] = mapped_column(String(64), nullable=False)
    review_status: Mapped[str] = mapped_column(String(32), nullable=False, default="pending_review")
    reviewed_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class KnowledgeDocument(Base):
    __tablename__ = "knowledge_documents"
    __table_args__ = (Index("ix_knowledge_docs_trust", "trust_status", "ingestion_state"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    source_type: Mapped[str] = mapped_column(String(64), nullable=False)
    source_ref: Mapped[str] = mapped_column(String(256), nullable=False)
    trust_status: Mapped[str] = mapped_column(String(32), nullable=False, default="untrusted")
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    ingestion_state: Mapped[str] = mapped_column(String(32), nullable=False, default="indexed")
    approved_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    content_digest: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class KnowledgeChunk(Base):
    __tablename__ = "knowledge_chunks"
    __table_args__ = (Index("ix_knowledge_chunks_doc", "document_id"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    document_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("knowledge_documents.id", ondelete="CASCADE"), nullable=False
    )
    chunk_index: Mapped[int] = mapped_column(Integer, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    embedding_json: Mapped[list | None] = mapped_column(JSONType, nullable=True)


class ScenarioDefinition(Base):
    __tablename__ = "scenario_definitions"

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    version: Mapped[str] = mapped_column(String(32), nullable=False, default="1.0.0")
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    service_name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    expected_root_cause_class: Mapped[str] = mapped_column(String(128), nullable=False)
    allowed_remediation_class: Mapped[str] = mapped_column(String(128), nullable=False)
    exercises_branch: Mapped[str] = mapped_column(String(128), nullable=False)
    definition_json: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    run_name: Mapped[str] = mapped_column(String(128), nullable=False)
    dataset_size: Mapped[int] = mapped_column(Integer, nullable=False)
    metrics_json: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    results_json: Mapped[list] = mapped_column(JSONType, nullable=False, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_events_created", "created_at"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    incident_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    actor: Mapped[str] = mapped_column(String(128), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(64), nullable=False, default="system")
    action: Mapped[str] = mapped_column(String(128), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(128), nullable=False)
    before_digest: Mapped[str | None] = mapped_column(String(128), nullable=True)
    after_digest: Mapped[str | None] = mapped_column(String(128), nullable=True)
    details_json: Mapped[dict] = mapped_column(JSONType, nullable=False, default=dict)
    correlation_id: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
