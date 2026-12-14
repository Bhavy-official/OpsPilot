"""Versioned /api/v1 routes for incidents, approvals, simulator, RAG, topology, and evaluations."""

from __future__ import annotations

import asyncio
import json
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sse_starlette.sse import EventSourceResponse

from aegisops.agents.model_adapter import ModelAdapter
from aegisops.api.schemas import (
    AlertIngestRequest,
    ApprovalDecisionRequest,
    ApprovalResponse,
    ClaimResponse,
    EvidenceItemResponse,
    IncidentEventResponse,
    IncidentListResponse,
    IncidentSummary,
    KnowledgeDocumentCreate,
    KnowledgeSearchRequest,
    ScenarioResponse,
    ScenarioRunRequest,
)
from aegisops.config import get_settings
from aegisops.evaluation.runner import run_evaluation_suite
from aegisops.memory.postmortem import generate_or_update_postmortem, review_and_promote_postmortem
from aegisops.orchestration.graph import (
    compile_incident_graph,
    record_incident_event,
    resume_graph_with_decision,
    run_graph_until_interrupt,
)
from aegisops.persistence.database import get_db
from aegisops.persistence.models import (
    ApprovalRecord,
    AuditEvent,
    Claim,
    EvaluationRun,
    EvidenceItem,
    ExecutionRecord,
    Incident,
    IncidentEvent,
    InvestigationRun,
    KnowledgeChunk,
    KnowledgeDocument,
    PatchAttempt,
    Postmortem,
    RemediationPlan,
    ScenarioDefinition,
    ServiceEdge,
    ServiceNode,
    VerificationRun,
)
from aegisops.persistence.redis_client import get_coordination_store
from aegisops.policy.approvals import (
    compute_plan_content_hash,
    create_approval_checkpoint,
    invalidate_pending_approvals_for_plan,
)
from aegisops.policy.gate import evaluate_remediation_policy
from aegisops.policy.risk import compute_risk_score
from aegisops.remediation.executor import ExecutionBlockedError, execute_approved_remediation
from aegisops.retrieval.hybrid_search import (
    build_embedder,
    hybrid_search,
    ingest_knowledge_document,
    seed_default_knowledge,
)
from aegisops.simulator.catalog import SCENARIOS
from aegisops.simulator.engine import (
    apply_scenario_failure_to_topology,
    reset_simulator_topology,
    seed_topology_and_scenarios,
)

router = APIRouter(prefix="/api/v1")


def _get_db_url(db: Session) -> str | None:
    bind = db.get_bind()
    if hasattr(bind, "url"):
        return str(bind.url)
    if hasattr(bind, "engine"):
        return str(bind.engine.url)
    return None


def _require_rate_limit(request: Request) -> None:
    settings = get_settings()
    store = get_coordination_store(settings.redis_url)
    client_host = request.client.host if request.client else "local"
    allowed, _remaining = store.check_rate_limit(
        f"rl:{client_host}",
        limit=settings.rate_limit_per_minute,
        window_seconds=60,
    )
    if not allowed:
        raise HTTPException(status_code=429, detail="Rate limit exceeded. Please retry shortly.")


def _require_operator_auth(authorization: str | None = Header(default=None)) -> str:
    settings = get_settings()
    if not settings.api_auth_required:
        return "demo-operator"
    expected = f"Bearer {settings.demo_operator_token}"
    if authorization != expected:
        raise HTTPException(status_code=401, detail="Missing or invalid operator token.")
    return "authenticated-operator"


def _to_incident_summary(inc: Incident, deduplicated: bool = False) -> IncidentSummary:
    return IncidentSummary(
        id=inc.id,
        title=inc.title,
        description=inc.description,
        severity=inc.severity,
        status=inc.status,
        environment=inc.environment,
        service_name=inc.service_name,
        scenario_id=inc.scenario_id,
        dedup_key=inc.dedup_key,
        correlation_id=inc.correlation_id,
        thread_id=inc.thread_id,
        occurrence_count=inc.occurrence_count,
        state_version=inc.state_version,
        deduplicated=deduplicated,
        created_at=inc.created_at,
        updated_at=inc.updated_at,
    )


def _to_approval_response(a: ApprovalRecord) -> ApprovalResponse:
    return ApprovalResponse(
        id=a.id,
        incident_id=a.incident_id,
        plan_id=a.plan_id,
        checkpoint_type=a.checkpoint_type,
        target_service=a.target_service,
        environment=a.environment,
        plan_version=a.plan_version,
        action_hash=a.action_hash,
        actor_id=a.actor_id,
        actor_role=a.actor_role,
        decision=a.decision,
        reason=a.reason,
        consumed=a.consumed,
        expires_at=a.expires_at,
        decided_at=a.decided_at,
        created_at=a.created_at,
    )


@router.get("/settings/status", tags=["settings"])
def settings_status() -> dict[str, Any]:
    settings = get_settings()
    store = get_coordination_store(settings.redis_url)
    model_info = ModelAdapter().describe()
    return {
        "app_env": settings.app_env,
        "demo_mode": settings.demo_mode,
        "production_execution_enabled": settings.production_execution_enabled,
        "github_app_enabled": settings.github_app_enabled,
        "sandbox_enabled": settings.sandbox_enabled,
        "sandbox_mode": settings.sandbox_mode,
        "sandbox_network_enabled": settings.sandbox_network_enabled,
        "coordination_backend": store.backend_name,
        "model": model_info,
        "embedding_provider": settings.embedding_provider,
        "limits": {
            "max_rca_revisions": settings.max_rca_revisions,
            "max_investigation_rounds": settings.max_investigation_rounds,
            "max_remediation_attempts": settings.max_remediation_attempts,
            "max_patch_attempts": settings.max_patch_attempts,
            "approval_ttl_minutes": settings.approval_ttl_minutes,
        },
    }


@router.get("/demo/scenarios", response_model=list[ScenarioResponse], tags=["demo"])
def list_scenarios(db: Session = Depends(get_db)) -> list[ScenarioResponse]:
    seed_topology_and_scenarios(db)
    rows = db.query(ScenarioDefinition).order_by(ScenarioDefinition.id.asc()).all()
    return [
        ScenarioResponse(
            id=r.id,
            version=r.version,
            title=r.title,
            category=r.category,
            severity=r.severity,
            service_name=r.service_name,
            description=r.description,
            expected_root_cause_class=r.expected_root_cause_class,
            allowed_remediation_class=r.allowed_remediation_class,
            exercises_branch=r.exercises_branch,
        )
        for r in rows
    ]


@router.post("/demo/reset", tags=["demo"])
def reset_demo(db: Session = Depends(get_db)) -> dict[str, Any]:
    reset_simulator_topology(db)
    seed_default_knowledge(db)
    store = get_coordination_store()
    flushed = store.flush_prefix("dedup:")
    return {
        "status": "reset_complete",
        "demo_mode": True,
        "flushed_dedup_keys": flushed,
    }


@router.post("/demo/scenarios/{scenario_id}/run", response_model=IncidentSummary, tags=["demo"])
def run_demo_scenario(
    scenario_id: str,
    body: ScenarioRunRequest | None = None,
    request: Request = None,  # type: ignore[assignment]
    db: Session = Depends(get_db),
) -> IncidentSummary:
    if request is not None:
        _require_rate_limit(request)
    spec = SCENARIOS.get(scenario_id)
    if spec is None:
        raise HTTPException(status_code=404, detail=f"Unknown scenario '{scenario_id}'.")

    seed_topology_and_scenarios(db)
    seed_default_knowledge(db)
    apply_scenario_failure_to_topology(db, spec)

    req_body = body or ScenarioRunRequest()
    inc_id = f"inc-{uuid.uuid4().hex[:10]}"
    inc = Incident(
        id=inc_id,
        title=spec.title,
        description=spec.description,
        severity=spec.severity,
        status="ingested",
        environment=req_body.environment,
        service_name=spec.service_name,
        scenario_id=spec.id,
        dedup_key=f"scenario:{spec.id}:{inc_id}",
        correlation_id=f"corr-{inc_id}",
        thread_id=f"thread-{inc_id}",
        alert_payload_json={"scenario_id": spec.id, "simulated": True},
    )
    db.add(inc)
    db.commit()
    db.refresh(inc)

    if req_body.auto_run_until_interrupt:
        graph = compile_incident_graph()
        run_graph_until_interrupt(graph, incident=inc, database_url=_get_db_url(db))
        db.refresh(inc)

    return _to_incident_summary(inc)


@router.post("/incidents", response_model=IncidentSummary, tags=["incidents"])
def ingest_incident(
    payload: AlertIngestRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> IncidentSummary:
    _require_rate_limit(request)
    seed_topology_and_scenarios(db)
    seed_default_knowledge(db)

    dedup_key = payload.dedup_key or f"{payload.environment}:{payload.service_name}:{payload.title.lower()[:64]}"
    store = get_coordination_store()
    is_new = store.set_if_absent(f"dedup:{dedup_key}", "1", ttl_seconds=300)

    if not is_new:
        existing = (
            db.query(Incident).filter(Incident.dedup_key == dedup_key).order_by(Incident.created_at.desc()).first()
        )
        if existing is not None:
            existing.occurrence_count += 1
            existing.state_version += 1
            db.commit()
            db.refresh(existing)
            record_incident_event(
                db,
                incident=existing,
                node_name="ingest_and_dedupe",
                event_type="alert_deduplicated",
                status="succeeded",
                summary=f"Deduplicated duplicate alert (occurrence_count={existing.occurrence_count}).",
                payload={"dedup_key": dedup_key},
            )
            return _to_incident_summary(existing, deduplicated=True)

    inc_id = f"inc-{uuid.uuid4().hex[:10]}"
    inc = Incident(
        id=inc_id,
        title=payload.title,
        description=payload.description,
        severity=payload.severity,
        status="ingested",
        environment=payload.environment,
        service_name=payload.service_name,
        scenario_id=payload.scenario_id,
        dedup_key=dedup_key,
        correlation_id=f"corr-{inc_id}",
        thread_id=f"thread-{inc_id}",
        alert_payload_json=payload.alert_payload,
    )
    db.add(inc)
    db.commit()
    db.refresh(inc)

    if payload.auto_investigate:
        graph = compile_incident_graph()
        run_graph_until_interrupt(graph, incident=inc, database_url=_get_db_url(db))
        db.refresh(inc)

    return _to_incident_summary(inc, deduplicated=False)


@router.get("/incidents", response_model=IncidentListResponse, tags=["incidents"])
def list_incidents(
    status: str | None = None,
    severity: str | None = None,
    service_name: str | None = None,
    search: str | None = None,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> IncidentListResponse:
    q = db.query(Incident)
    if status:
        q = q.filter(Incident.status == status)
    if severity:
        q = q.filter(Incident.severity == severity)
    if service_name:
        q = q.filter(Incident.service_name == service_name)
    if search:
        like = f"%{search}%"
        q = q.filter((Incident.title.ilike(like)) | (Incident.description.ilike(like)))

    total = q.count()
    items = q.order_by(Incident.created_at.desc()).offset(offset).limit(limit).all()
    return IncidentListResponse(
        items=[_to_incident_summary(i) for i in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/incidents/{incident_id}", tags=["incidents"])
def get_incident_detail(incident_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    inc = db.get(Incident, incident_id)
    if inc is None:
        raise HTTPException(status_code=404, detail="Incident not found.")

    events = db.query(IncidentEvent).filter(IncidentEvent.incident_id == inc.id).order_by(IncidentEvent.seq.asc()).all()
    evidence = db.query(EvidenceItem).filter(EvidenceItem.incident_id == inc.id).all()
    claims = db.query(Claim).filter(Claim.incident_id == inc.id).all()
    runs = (
        db.query(InvestigationRun)
        .filter(InvestigationRun.incident_id == inc.id)
        .order_by(InvestigationRun.created_at.asc())
        .all()
    )
    plans = (
        db.query(RemediationPlan)
        .filter(RemediationPlan.incident_id == inc.id)
        .order_by(RemediationPlan.version.desc())
        .all()
    )
    approvals = (
        db.query(ApprovalRecord)
        .filter(ApprovalRecord.incident_id == inc.id)
        .order_by(ApprovalRecord.created_at.asc())
        .all()
    )
    patches = (
        db.query(PatchAttempt)
        .filter(PatchAttempt.incident_id == inc.id)
        .order_by(PatchAttempt.attempt_number.asc())
        .all()
    )
    verifications = (
        db.query(VerificationRun)
        .filter(VerificationRun.incident_id == inc.id)
        .order_by(VerificationRun.created_at.asc())
        .all()
    )
    executions = (
        db.query(ExecutionRecord)
        .filter(ExecutionRecord.incident_id == inc.id)
        .order_by(ExecutionRecord.created_at.asc())
        .all()
    )
    postmortem = db.query(Postmortem).filter(Postmortem.incident_id == inc.id).first()

    return {
        "incident": _to_incident_summary(inc).model_dump(),
        "rca_report": inc.rca_report_json,
        "critic_result": inc.critic_result_json,
        "correlation": inc.correlation_json,
        "recovery_result": inc.recovery_result_json,
        "events": [
            IncidentEventResponse(
                id=e.id,
                incident_id=e.incident_id,
                seq=e.seq,
                node_name=e.node_name,
                event_type=e.event_type,
                status=e.status,
                summary=e.summary,
                payload=e.payload_json,
                correlation_id=e.correlation_id,
                created_at=e.created_at,
            ).model_dump()
            for e in events
        ],
        "evidence": [
            EvidenceItemResponse(
                id=ev.id,
                incident_id=ev.incident_id,
                source_type=ev.source_type,
                source_ref=ev.source_ref,
                content_digest=ev.content_digest,
                excerpt=ev.excerpt,
                trust_classification=ev.trust_classification,
                observed_at=ev.observed_at,
                metadata=ev.metadata_json,
            ).model_dump()
            for ev in evidence
        ],
        "claims": [
            ClaimResponse(
                id=c.id,
                incident_id=c.incident_id,
                claim_text=c.claim_text,
                claim_type=c.claim_type,
                evidence_ids=c.evidence_ids_json,
                source_type=c.source_type,
                source_timestamp=c.source_timestamp,
                confidence=c.confidence,
                verification_status=c.verification_status,
            ).model_dump()
            for c in claims
        ],
        "investigation_runs": [
            {
                "id": r.id,
                "round_number": r.round_number,
                "investigator_type": r.investigator_type,
                "result": r.result_json,
                "model_provider": r.model_provider,
                "model_name": r.model_name,
                "latency_ms": r.latency_ms,
                "token_usage": r.token_usage,
            }
            for r in runs
        ],
        "remediation_plans": [
            {
                "id": p.id,
                "version": p.version,
                "title": p.title,
                "summary": p.summary,
                "actions": p.actions_json,
                "rollback_plan": p.rollback_plan_json,
                "risk_score": p.risk_score,
                "risk_breakdown": p.risk_breakdown_json,
                "policy_decision": p.policy_decision,
                "policy_reasons": p.policy_reasons_json,
                "status": p.status,
                "content_hash": p.content_hash,
                "created_at": p.created_at,
            }
            for p in plans
        ],
        "approvals": [_to_approval_response(a).model_dump() for a in approvals],
        "patch_attempts": [
            {
                "id": pa.id,
                "attempt_number": pa.attempt_number,
                "base_revision": pa.base_revision,
                "candidate_revision": pa.candidate_revision,
                "patch_diff": pa.patch_diff,
                "changed_files": pa.changed_files_json,
                "patch_digest": pa.patch_digest,
                "sandbox_id": pa.sandbox_id,
                "outcome": pa.outcome,
            }
            for pa in patches
        ],
        "verification_runs": [
            {
                "id": v.id,
                "patch_attempt_id": v.patch_attempt_id,
                "baseline_passed": v.baseline_passed,
                "baseline_exit_code": v.baseline_exit_code,
                "baseline_output_digest": v.baseline_output_digest,
                "candidate_passed": v.candidate_passed,
                "candidate_exit_code": v.candidate_exit_code,
                "candidate_output_digest": v.candidate_output_digest,
                "regression_suite_passed": v.regression_suite_passed,
                "static_checks_passed": v.static_checks_passed,
                "verdict": v.verdict,
                "command_allowlist_id": v.command_allowlist_id,
                "duration_ms": v.duration_ms,
                "artifacts": v.artifacts_json,
            }
            for v in verifications
        ],
        "executions": [
            {
                "id": ex.id,
                "plan_id": ex.plan_id,
                "approval_id": ex.approval_id,
                "action_type": ex.action_type,
                "status": ex.status,
                "result": ex.result_json,
                "rollback_ref": ex.rollback_ref,
                "created_at": ex.created_at,
            }
            for ex in executions
        ],
        "postmortem": (
            {
                "id": postmortem.id,
                "summary": postmortem.summary,
                "confirmed_facts": postmortem.confirmed_facts_json,
                "hypotheses": postmortem.hypotheses_json,
                "operator_decisions": postmortem.operator_decisions_json,
                "unresolved_issues": postmortem.unresolved_issues_json,
                "action_items": postmortem.action_items_json,
                "verification_status": postmortem.verification_status,
                "review_status": postmortem.review_status,
                "reviewed_by": postmortem.reviewed_by,
                "reviewed_at": postmortem.reviewed_at,
            }
            if postmortem
            else None
        ),
    }


@router.get("/incidents/{incident_id}/events", response_model=list[IncidentEventResponse], tags=["incidents"])
def get_incident_events(incident_id: str, db: Session = Depends(get_db)) -> list[IncidentEventResponse]:
    inc = db.get(Incident, incident_id)
    if inc is None:
        raise HTTPException(status_code=404, detail="Incident not found.")
    events = (
        db.query(IncidentEvent).filter(IncidentEvent.incident_id == incident_id).order_by(IncidentEvent.seq.asc()).all()
    )
    return [
        IncidentEventResponse(
            id=e.id,
            incident_id=e.incident_id,
            seq=e.seq,
            node_name=e.node_name,
            event_type=e.event_type,
            status=e.status,
            summary=e.summary,
            payload=e.payload_json,
            correlation_id=e.correlation_id,
            created_at=e.created_at,
        )
        for e in events
    ]


@router.get("/incidents/{incident_id}/stream", tags=["incidents"])
async def stream_incident_events(
    incident_id: str,
    last_seq: int = Query(default=0, ge=0),
    once: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> EventSourceResponse:
    inc = db.get(Incident, incident_id)
    if inc is None:
        raise HTTPException(status_code=404, detail="Incident not found.")

    db_url = _get_db_url(db)

    async def event_generator() -> AsyncIterator[dict[str, str]]:
        from aegisops.persistence.database import get_session_factory

        cursor = last_seq
        polls = 0
        while True:
            with get_session_factory(db_url)() as s:
                rows = (
                    s.query(IncidentEvent)
                    .filter(IncidentEvent.incident_id == incident_id)
                    .filter(IncidentEvent.seq > cursor)
                    .order_by(IncidentEvent.seq.asc())
                    .all()
                )
                current_inc = s.get(Incident, incident_id)
                inc_status = current_inc.status if current_inc else "closed"

            for row in rows:
                cursor = row.seq
                yield {
                    "id": str(row.seq),
                    "event": row.event_type,
                    "data": json.dumps(
                        {
                            "id": row.id,
                            "seq": row.seq,
                            "node_name": row.node_name,
                            "event_type": row.event_type,
                            "status": row.status,
                            "summary": row.summary,
                            "payload": row.payload_json,
                            "created_at": row.created_at.isoformat(),
                        }
                    ),
                }

            if once or inc_status in ("resolved_simulated", "rejected", "escalated", "closed") and polls >= 1:
                break
            polls += 1
            if polls > 30:
                break
            await asyncio.sleep(0.5)

    return EventSourceResponse(event_generator())


@router.get("/incidents/{incident_id}/evidence", response_model=list[EvidenceItemResponse], tags=["incidents"])
def get_incident_evidence(incident_id: str, db: Session = Depends(get_db)) -> list[EvidenceItemResponse]:
    inc = db.get(Incident, incident_id)
    if inc is None:
        raise HTTPException(status_code=404, detail="Incident not found.")
    items = db.query(EvidenceItem).filter(EvidenceItem.incident_id == incident_id).all()
    return [
        EvidenceItemResponse(
            id=ev.id,
            incident_id=ev.incident_id,
            source_type=ev.source_type,
            source_ref=ev.source_ref,
            content_digest=ev.content_digest,
            excerpt=ev.excerpt,
            trust_classification=ev.trust_classification,
            observed_at=ev.observed_at,
            metadata=ev.metadata_json,
        )
        for ev in items
    ]


@router.get("/incidents/{incident_id}/report", tags=["incidents"])
def get_incident_report(incident_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    inc = db.get(Incident, incident_id)
    if inc is None:
        raise HTTPException(status_code=404, detail="Incident not found.")
    pm = db.query(Postmortem).filter(Postmortem.incident_id == incident_id).first()
    if pm is None:
        pm = generate_or_update_postmortem(db, inc)
    return {
        "incident_id": inc.id,
        "status": inc.status,
        "rca_report": inc.rca_report_json,
        "postmortem": {
            "id": pm.id,
            "summary": pm.summary,
            "confirmed_facts": pm.confirmed_facts_json,
            "hypotheses": pm.hypotheses_json,
            "operator_decisions": pm.operator_decisions_json,
            "unresolved_issues": pm.unresolved_issues_json,
            "action_items": pm.action_items_json,
            "verification_status": pm.verification_status,
            "review_status": pm.review_status,
        },
    }


def _apply_approval_and_resume(
    db: Session,
    *,
    inc: Incident,
    approval: ApprovalRecord,
    body: ApprovalDecisionRequest,
    actor: str,
) -> dict[str, Any]:
    if approval.consumed or approval.decision in ("approved", "rejected", "expired"):
        raise HTTPException(status_code=409, detail=f"Approval is already finalized ({approval.decision}).")

    now = datetime.now(UTC)
    exp = approval.expires_at if approval.expires_at.tzinfo else approval.expires_at.replace(tzinfo=UTC)
    if exp <= now:
        approval.decision = "expired"
        db.commit()
        raise HTTPException(status_code=409, detail="Approval record has expired.")

    if body.expected_action_hash and body.expected_action_hash != approval.action_hash:
        raise HTTPException(
            status_code=409,
            detail="Stale approval: action payload hash does not match current checkpoint.",
        )

    if body.decision == "modified":
        if approval.checkpoint_type != "remediation" or not approval.plan_id or not body.modified_actions:
            raise HTTPException(status_code=400, detail="Modified decision requires remediation modified_actions.")
        old_plan = db.get(RemediationPlan, approval.plan_id)
        if old_plan is None:
            raise HTTPException(status_code=404, detail="Target plan not found.")

        approval.decision = "modified"
        approval.actor_id = body.actor_id or actor
        approval.actor_role = body.actor_role
        approval.reason = body.reason or "Operator modified remediation plan."
        approval.decided_at = now
        old_plan.status = "superseded"
        invalidate_pending_approvals_for_plan(db, old_plan)

        new_version = old_plan.version + 1
        policy = evaluate_remediation_policy(
            actions=body.modified_actions,
            environment=inc.environment,
            target_service=inc.service_name,
        )
        risk = compute_risk_score(
            actions=body.modified_actions,
            environment=inc.environment,
            fan_out=0,
            tier1_count=1,
            has_rollback=bool(old_plan.rollback_plan_json),
            evidence_confidence=0.85,
        )
        new_hash = compute_plan_content_hash(
            incident_id=inc.id,
            version=new_version,
            target_service=inc.service_name,
            environment=inc.environment,
            actions=body.modified_actions,
        )
        new_plan = RemediationPlan(
            id=f"pln-{uuid.uuid4().hex[:12]}",
            incident_id=inc.id,
            version=new_version,
            title=f"{old_plan.title} (v{new_version} modified)",
            summary=old_plan.summary,
            actions_json=body.modified_actions,
            rollback_plan_json=old_plan.rollback_plan_json,
            risk_score=risk.score,
            risk_breakdown_json={"level": risk.level, "factors": risk.factors},
            policy_decision=policy.decision,
            policy_reasons_json=policy.reasons,
            status="blocked" if policy.decision == "blocked" else "awaiting_approval",
            content_hash=new_hash,
        )
        db.add(new_plan)
        db.flush()
        fresh_approval = create_approval_checkpoint(
            db,
            incident_id=inc.id,
            plan_id=new_plan.id,
            checkpoint_type="remediation",
            target_service=inc.service_name,
            environment=inc.environment,
            action_hash=new_hash,
            plan_version=new_version,
        )
        record_incident_event(
            db,
            incident=inc,
            node_name="remediation_approval_gate",
            event_type="plan_modified_requires_fresh_approval",
            status="awaiting_approval",
            summary=(
                f"Plan modified to v{new_version}; prior approval invalidated "
                f"and fresh approval {fresh_approval.id} created."
            ),
            payload={"new_plan_id": new_plan.id, "new_approval_id": fresh_approval.id, "new_hash": new_hash},
        )
        return {
            "approval": _to_approval_response(fresh_approval).model_dump(),
            "modified_from": approval.id,
            "new_plan_version": new_version,
            "incident_status": inc.status,
        }

    approval.decision = body.decision
    approval.actor_id = body.actor_id or actor
    approval.actor_role = body.actor_role
    approval.reason = body.reason
    approval.decided_at = now
    db.add(
        AuditEvent(
            id=f"aud-{uuid.uuid4().hex[:12]}",
            incident_id=inc.id,
            actor=approval.actor_id,
            actor_role=approval.actor_role,
            action=f"approval_{body.decision}",
            resource_type="approval_record",
            resource_id=approval.id,
            after_digest=approval.action_hash,
            details_json={"checkpoint_type": approval.checkpoint_type, "reason": body.reason},
            correlation_id=inc.correlation_id,
        )
    )
    db.commit()

    graph = compile_incident_graph()
    resume_graph_with_decision(
        graph,
        thread_id=inc.thread_id,
        decision_payload={
            "decision": body.decision,
            "actor_id": approval.actor_id,
            "reason": body.reason,
            "approval_id": approval.id,
        },
        database_url=_get_db_url(db),
    )
    db.refresh(inc)
    db.refresh(approval)
    return {
        "approval": _to_approval_response(approval).model_dump(),
        "incident_status": inc.status,
    }


@router.post("/incidents/{incident_id}/approvals/diagnosis", tags=["approvals"])
def decide_diagnosis_approval(
    incident_id: str,
    body: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
    actor: str = Depends(_require_operator_auth),
) -> dict[str, Any]:
    inc = db.get(Incident, incident_id)
    if inc is None:
        raise HTTPException(status_code=404, detail="Incident not found.")
    apr = (
        db.query(ApprovalRecord)
        .filter(ApprovalRecord.incident_id == incident_id)
        .filter(ApprovalRecord.checkpoint_type == "diagnosis")
        .filter(ApprovalRecord.decision == "pending")
        .order_by(ApprovalRecord.created_at.desc())
        .first()
    )
    if apr is None:
        raise HTTPException(status_code=404, detail="No pending diagnosis approval found.")
    return _apply_approval_and_resume(db, inc=inc, approval=apr, body=body, actor=actor)


@router.post("/incidents/{incident_id}/approvals/remediation", tags=["approvals"])
def decide_remediation_approval(
    incident_id: str,
    body: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
    actor: str = Depends(_require_operator_auth),
) -> dict[str, Any]:
    inc = db.get(Incident, incident_id)
    if inc is None:
        raise HTTPException(status_code=404, detail="Incident not found.")
    apr = (
        db.query(ApprovalRecord)
        .filter(ApprovalRecord.incident_id == incident_id)
        .filter(ApprovalRecord.checkpoint_type == "remediation")
        .filter(ApprovalRecord.decision == "pending")
        .order_by(ApprovalRecord.created_at.desc())
        .first()
    )
    if apr is None:
        raise HTTPException(status_code=404, detail="No pending remediation approval found.")
    return _apply_approval_and_resume(db, inc=inc, approval=apr, body=body, actor=actor)


@router.post("/approvals/{approval_id}/decision", tags=["approvals"])
def decide_by_approval_id(
    approval_id: str,
    body: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
    actor: str = Depends(_require_operator_auth),
) -> dict[str, Any]:
    apr = db.get(ApprovalRecord, approval_id)
    if apr is None:
        raise HTTPException(status_code=404, detail="Approval record not found.")
    inc = db.get(Incident, apr.incident_id)
    if inc is None:
        raise HTTPException(status_code=404, detail="Incident not found.")
    return _apply_approval_and_resume(db, inc=inc, approval=apr, body=body, actor=actor)


@router.post("/incidents/{incident_id}/resume", tags=["incidents"])
def resume_incident_workflow(
    incident_id: str,
    body: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
    actor: str = Depends(_require_operator_auth),
) -> dict[str, Any]:
    inc = db.get(Incident, incident_id)
    if inc is None:
        raise HTTPException(status_code=404, detail="Incident not found.")
    apr = (
        db.query(ApprovalRecord)
        .filter(ApprovalRecord.incident_id == incident_id)
        .filter(ApprovalRecord.decision == "pending")
        .order_by(ApprovalRecord.created_at.desc())
        .first()
    )
    if apr is None:
        raise HTTPException(status_code=409, detail="No pending checkpoint to resume.")
    return _apply_approval_and_resume(db, inc=inc, approval=apr, body=body, actor=actor)


@router.get("/incidents/{incident_id}/remediation", tags=["remediation"])
def get_remediation(incident_id: str, db: Session = Depends(get_db)) -> dict[str, Any]:
    plans = (
        db.query(RemediationPlan)
        .filter(RemediationPlan.incident_id == incident_id)
        .order_by(RemediationPlan.version.desc())
        .all()
    )
    return {
        "incident_id": incident_id,
        "plans": [
            {
                "id": p.id,
                "version": p.version,
                "title": p.title,
                "summary": p.summary,
                "actions": p.actions_json,
                "rollback_plan": p.rollback_plan_json,
                "risk_score": p.risk_score,
                "risk_breakdown": p.risk_breakdown_json,
                "policy_decision": p.policy_decision,
                "policy_reasons": p.policy_reasons_json,
                "status": p.status,
                "content_hash": p.content_hash,
            }
            for p in plans
        ],
    }


@router.get("/incidents/{incident_id}/patch", tags=["remediation"])
def get_patch_attempts(incident_id: str, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = (
        db.query(PatchAttempt)
        .filter(PatchAttempt.incident_id == incident_id)
        .order_by(PatchAttempt.attempt_number.asc())
        .all()
    )
    return [
        {
            "id": r.id,
            "attempt_number": r.attempt_number,
            "base_revision": r.base_revision,
            "candidate_revision": r.candidate_revision,
            "patch_diff": r.patch_diff,
            "changed_files": r.changed_files_json,
            "patch_digest": r.patch_digest,
            "sandbox_id": r.sandbox_id,
            "outcome": r.outcome,
        }
        for r in rows
    ]


@router.get("/incidents/{incident_id}/verification", tags=["remediation"])
def get_verifications(incident_id: str, db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = (
        db.query(VerificationRun)
        .filter(VerificationRun.incident_id == incident_id)
        .order_by(VerificationRun.created_at.asc())
        .all()
    )
    return [
        {
            "id": r.id,
            "patch_attempt_id": r.patch_attempt_id,
            "baseline_passed": r.baseline_passed,
            "baseline_exit_code": r.baseline_exit_code,
            "candidate_passed": r.candidate_passed,
            "candidate_exit_code": r.candidate_exit_code,
            "regression_suite_passed": r.regression_suite_passed,
            "static_checks_passed": r.static_checks_passed,
            "verdict": r.verdict,
            "command_allowlist_id": r.command_allowlist_id,
            "duration_ms": r.duration_ms,
            "artifacts": r.artifacts_json,
        }
        for r in rows
    ]


class SimulateExecutionRequest(BaseModel):
    idempotency_key: str = Field(..., min_length=4, max_length=128)
    simulate_canary_failure: bool = False


@router.post("/incidents/{incident_id}/simulate-execution", tags=["remediation"])
def trigger_simulated_execution(
    incident_id: str,
    body: SimulateExecutionRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    inc = db.get(Incident, incident_id)
    if inc is None:
        raise HTTPException(status_code=404, detail="Incident not found.")
    plan = (
        db.query(RemediationPlan)
        .filter(RemediationPlan.incident_id == incident_id)
        .order_by(RemediationPlan.version.desc())
        .first()
    )
    if plan is None:
        raise HTTPException(status_code=404, detail="No remediation plan exists.")
    approval = (
        db.query(ApprovalRecord)
        .filter(ApprovalRecord.incident_id == incident_id)
        .filter(ApprovalRecord.plan_id == plan.id)
        .filter(ApprovalRecord.checkpoint_type == "remediation")
        .order_by(ApprovalRecord.created_at.desc())
        .first()
    )
    if approval is None:
        raise HTTPException(status_code=409, detail="No remediation approval record found.")
    try:
        rec = execute_approved_remediation(
            db,
            incident=inc,
            plan=plan,
            approval=approval,
            idempotency_key=body.idempotency_key,
            simulate_canary_failure=body.simulate_canary_failure,
        )
    except ExecutionBlockedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    return {
        "execution_id": rec.id,
        "status": rec.status,
        "result": rec.result_json,
    }


class PostmortemReviewRequest(BaseModel):
    approved: bool
    reviewer_id: str = Field(default="sre-lead-demo", min_length=2, max_length=128)


@router.post("/incidents/{incident_id}/postmortem/review", tags=["memory"])
def review_postmortem(
    incident_id: str,
    body: PostmortemReviewRequest,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    inc = db.get(Incident, incident_id)
    if inc is None:
        raise HTTPException(status_code=404, detail="Incident not found.")
    pm = db.query(Postmortem).filter(Postmortem.incident_id == incident_id).first()
    if pm is None:
        raise HTTPException(status_code=404, detail="Postmortem not yet generated.")
    try:
        updated, doc_id = review_and_promote_postmortem(
            db,
            postmortem=pm,
            incident=inc,
            approved=body.approved,
            reviewer_id=body.reviewer_id,
        )
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return {
        "postmortem_id": updated.id,
        "review_status": updated.review_status,
        "knowledge_document_id": doc_id,
    }


@router.get("/knowledge/documents", tags=["knowledge"])
def list_knowledge_documents(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    seed_default_knowledge(db)
    docs = db.query(KnowledgeDocument).order_by(KnowledgeDocument.created_at.desc()).all()
    chunk_counts = {
        doc.id: db.query(KnowledgeChunk).filter(KnowledgeChunk.document_id == doc.id).count() for doc in docs
    }
    return [
        {
            "id": d.id,
            "title": d.title,
            "source_type": d.source_type,
            "source_ref": d.source_ref,
            "trust_status": d.trust_status,
            "version": d.version,
            "ingestion_state": d.ingestion_state,
            "approved_by": d.approved_by,
            "chunk_count": chunk_counts.get(d.id, 0),
            "updated_at": d.updated_at,
        }
        for d in docs
    ]


@router.post("/knowledge/documents", tags=["knowledge"])
def create_knowledge_document(
    body: KnowledgeDocumentCreate,
    db: Session = Depends(get_db),
    _actor: str = Depends(_require_operator_auth),
) -> dict[str, Any]:
    doc = ingest_knowledge_document(
        db,
        title=body.title,
        source_type=body.source_type,
        source_ref=body.source_ref,
        content=body.content,
        approved_by=body.approved_by,
    )
    return {
        "id": doc.id,
        "title": doc.title,
        "trust_status": doc.trust_status,
        "version": doc.version,
        "ingestion_state": doc.ingestion_state,
    }


@router.post("/knowledge/search", tags=["knowledge"])
def search_knowledge(body: KnowledgeSearchRequest, db: Session = Depends(get_db)) -> dict[str, Any]:
    seed_default_knowledge(db)
    settings = get_settings()
    embedder = build_embedder(settings.embedding_provider, dimensions=settings.embedding_dimensions)
    res = hybrid_search(
        db,
        query=body.query,
        top_k=body.top_k,
        include_untrusted=body.include_untrusted,
        embedder=embedder,
    )
    return {
        "query": res.query,
        "mode": res.mode,
        "degraded_reason": res.degraded_reason,
        "hits": [
            {
                "chunk_id": h.chunk_id,
                "document_id": h.document_id,
                "title": h.title,
                "source_type": h.source_type,
                "source_ref": h.source_ref,
                "trust_status": h.trust_status,
                "version": h.version,
                "excerpt": h.excerpt,
                "rrf_score": h.rrf_score,
                "keyword_rank": h.keyword_rank,
                "vector_rank": h.vector_rank,
            }
            for h in res.hits
        ],
    }


@router.post("/knowledge/reindex", tags=["knowledge"])
def reindex_knowledge(db: Session = Depends(get_db)) -> dict[str, Any]:
    docs = db.query(KnowledgeDocument).all()
    embedder = build_embedder(get_settings().embedding_provider)
    reindexed = 0
    for doc in docs:
        chunks = db.query(KnowledgeChunk).filter(KnowledgeChunk.document_id == doc.id).all()
        for c in chunks:
            c.embedding_json = embedder.embed_text(c.content)
        reindexed += 1
    db.commit()
    return {"status": "reindexed", "documents_reindexed": reindexed}


@router.get("/evaluations", tags=["evaluations"])
def list_evaluations(db: Session = Depends(get_db)) -> list[dict[str, Any]]:
    rows = db.query(EvaluationRun).order_by(EvaluationRun.created_at.desc()).all()
    return [
        {
            "id": r.id,
            "run_name": r.run_name,
            "dataset_size": r.dataset_size,
            "metrics": r.metrics_json,
            "results": r.results_json,
            "created_at": r.created_at,
        }
        for r in rows
    ]


class EvaluationRunRequest(BaseModel):
    scenario_ids: list[str] | None = None
    run_name: str = "aegisops-benchmark-v1"


@router.post("/evaluations/run", tags=["evaluations"])
def trigger_evaluation(body: EvaluationRunRequest | None = None, db: Session = Depends(get_db)) -> dict[str, Any]:
    req = body or EvaluationRunRequest()
    seed_topology_and_scenarios(db)
    seed_default_knowledge(db)
    evr = run_evaluation_suite(
        db,
        scenario_ids=req.scenario_ids,
        database_url=_get_db_url(db),
        graph=compile_incident_graph(),
        run_name=req.run_name,
    )
    return {
        "id": evr.id,
        "run_name": evr.run_name,
        "dataset_size": evr.dataset_size,
        "metrics": evr.metrics_json,
        "results": evr.results_json,
        "created_at": evr.created_at,
    }


@router.get("/analytics/overview", tags=["analytics"])
def analytics_overview(db: Session = Depends(get_db)) -> dict[str, Any]:
    seed_topology_and_scenarios(db)
    incidents = db.query(Incident).all()
    approvals = db.query(ApprovalRecord).all()
    verifs = db.query(VerificationRun).all()
    evals = db.query(EvaluationRun).order_by(EvaluationRun.created_at.desc()).first()
    nodes = db.query(ServiceNode).all()

    by_status: dict[str, int] = {}
    by_severity: dict[str, int] = {}
    for inc in incidents:
        by_status[inc.status] = by_status.get(inc.status, 0) + 1
        by_severity[inc.severity] = by_severity.get(inc.severity, 0) + 1

    decided = [a for a in approvals if a.decision in ("approved", "rejected")]
    approved_cnt = sum(1 for a in decided if a.decision == "approved")
    resolved_cnt = sum(1 for i in incidents if i.status == "resolved_simulated")

    return {
        "simulated_only": True,
        "total_incidents": len(incidents),
        "resolved_incidents": resolved_cnt,
        "recovery_rate": round(resolved_cnt / len(incidents), 3) if incidents else None,
        "status_distribution": by_status,
        "severity_distribution": by_severity,
        "approval_stats": {
            "total": len(approvals),
            "approved": approved_cnt,
            "rejected": sum(1 for a in decided if a.decision == "rejected"),
            "approval_rate": round(approved_cnt / len(decided), 3) if decided else None,
        },
        "verification_stats": {
            "total_runs": len(verifs),
            "verified_passes": sum(1 for v in verifs if v.verdict == "verified"),
        },
        "healthy_services": sum(1 for n in nodes if n.health_status == "healthy"),
        "total_services": len(nodes),
        "latest_evaluation": evals.metrics_json if evals else None,
    }


@router.get("/services/topology", tags=["topology"])
def get_service_topology(db: Session = Depends(get_db)) -> dict[str, Any]:
    seed_topology_and_scenarios(db)
    nodes = db.query(ServiceNode).order_by(ServiceNode.id.asc()).all()
    edges = db.query(ServiceEdge).all()
    return {
        "simulated": True,
        "nodes": [
            {
                "id": n.id,
                "environment": n.environment,
                "owner_team": n.owner_team,
                "criticality": n.criticality,
                "health_status": n.health_status,
                "error_rate": n.error_rate,
                "latency_p95_ms": n.latency_p95_ms,
                "current_version": n.current_version,
            }
            for n in nodes
        ],
        "edges": [
            {
                "id": e.id,
                "source": e.source_service,
                "target": e.target_service,
                "relationship_type": e.relationship_type,
            }
            for e in edges
        ],
    }
