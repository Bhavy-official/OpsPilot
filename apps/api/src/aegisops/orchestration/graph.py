"""Explicit cyclic LangGraph incident workflow with persisted checkpoints & interrupts."""

from __future__ import annotations

import sqlite3
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from typing import Any

from langchain_core.runnables import RunnableConfig
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from sqlalchemy.orm import Session

from aegisops.agents.contracts import InvestigatorFinding, RcaOutput
from aegisops.agents.workers import (
    run_critic,
    run_log_investigator,
    run_metric_investigator,
    run_planner,
    run_rca_synthesizer,
    run_topology_investigator,
    run_triage,
)
from aegisops.config import get_settings
from aegisops.correlation.correlator import correlate_incident
from aegisops.memory.postmortem import generate_or_update_postmortem
from aegisops.orchestration.state import IncidentGraphState
from aegisops.persistence.database import get_session_factory
from aegisops.persistence.models import (
    ApprovalRecord,
    AuditEvent,
    Claim,
    Incident,
    IncidentEvent,
    InvestigationRun,
    RemediationPlan,
    ServiceNode,
)
from aegisops.policy.approvals import (
    compute_plan_content_hash,
    create_approval_checkpoint,
)
from aegisops.policy.gate import evaluate_remediation_policy
from aegisops.policy.risk import compute_risk_score
from aegisops.remediation.executor import ExecutionBlockedError, execute_approved_remediation


def _get_db_url(config: RunnableConfig) -> str | None:
    configurable = config.get("configurable", {})
    val = configurable.get("database_url")
    return str(val) if val else None


def _open_db(config: RunnableConfig) -> Session:
    factory = get_session_factory(_get_db_url(config))
    return factory()


def record_incident_event(
    db: Session,
    *,
    incident: Incident,
    node_name: str,
    event_type: str,
    status: str,
    summary: str,
    payload: dict[str, Any] | None = None,
) -> IncidentEvent:
    last = (
        db.query(IncidentEvent)
        .filter(IncidentEvent.incident_id == incident.id)
        .order_by(IncidentEvent.seq.desc())
        .first()
    )
    next_seq = (last.seq + 1) if last else 1
    ev = IncidentEvent(
        incident_id=incident.id,
        seq=next_seq,
        node_name=node_name,
        event_type=event_type,
        status=status,
        summary=summary,
        payload_json=payload or {},
        correlation_id=incident.correlation_id,
    )
    db.add(ev)
    db.commit()
    db.refresh(ev)
    return ev


def _node_ingest_and_dedupe(state: IncidentGraphState, config: RunnableConfig) -> dict[str, Any]:
    with _open_db(config) as db:
        inc = db.get(Incident, state["incident_id"])
        assert inc is not None
        record_incident_event(
            db,
            incident=inc,
            node_name="ingest_and_dedupe",
            event_type="node_completed",
            status="succeeded",
            summary=f"Ingested incident on {inc.service_name} (occurrences={inc.occurrence_count}).",
            payload={"dedup_key": inc.dedup_key, "occurrence_count": inc.occurrence_count},
        )
    return {"status": "ingested"}


def _node_triage(state: IncidentGraphState, config: RunnableConfig) -> dict[str, Any]:
    started = time.perf_counter()
    with _open_db(config) as db:
        inc = db.get(Incident, state["incident_id"])
        assert inc is not None
        triage = run_triage(inc)
        inc.status = "triaged"
        inc.severity = triage.severity
        inc.state_version += 1
        db.add(
            InvestigationRun(
                id=f"inv-{uuid.uuid4().hex[:12]}",
                incident_id=inc.id,
                round_number=0,
                investigator_type="triage",
                result_json=triage.model_dump(),
                model_provider="mock",
                model_name="mock-deterministic-v1",
                latency_ms=max(1, int((time.perf_counter() - started) * 1000)),
                token_usage=120,
            )
        )
        record_incident_event(
            db,
            incident=inc,
            node_name="triage",
            event_type="node_completed",
            status="succeeded",
            summary=f"Triaged as {triage.category} ({triage.severity}).",
            payload=triage.model_dump(),
        )
    return {"triage": triage.model_dump(), "status": "triaged"}


def _node_parallel_investigations(state: IncidentGraphState, config: RunnableConfig) -> dict[str, Any]:
    db_url = _get_db_url(config)
    incident_id = state["incident_id"]
    round_num = state.get("investigation_round", 0) + 1

    def _run_logs() -> InvestigatorFinding:
        t0 = time.perf_counter()
        with get_session_factory(db_url)() as s:
            inc = s.get(Incident, incident_id)
            assert inc is not None
            res = run_log_investigator(s, inc)
            s.add(
                InvestigationRun(
                    id=f"inv-{uuid.uuid4().hex[:12]}",
                    incident_id=incident_id,
                    round_number=round_num,
                    investigator_type="logs",
                    result_json=res.model_dump(),
                    latency_ms=max(1, int((time.perf_counter() - t0) * 1000)),
                    token_usage=180,
                )
            )
            s.commit()
            return res

    def _run_metrics() -> InvestigatorFinding:
        t0 = time.perf_counter()
        with get_session_factory(db_url)() as s:
            inc = s.get(Incident, incident_id)
            assert inc is not None
            res = run_metric_investigator(s, inc)
            s.add(
                InvestigationRun(
                    id=f"inv-{uuid.uuid4().hex[:12]}",
                    incident_id=incident_id,
                    round_number=round_num,
                    investigator_type="metrics",
                    result_json=res.model_dump(),
                    latency_ms=max(1, int((time.perf_counter() - t0) * 1000)),
                    token_usage=140,
                )
            )
            s.commit()
            return res

    def _run_topology() -> InvestigatorFinding:
        t0 = time.perf_counter()
        with get_session_factory(db_url)() as s:
            inc = s.get(Incident, incident_id)
            assert inc is not None
            res = run_topology_investigator(s, inc)
            s.add(
                InvestigationRun(
                    id=f"inv-{uuid.uuid4().hex[:12]}",
                    incident_id=incident_id,
                    round_number=round_num,
                    investigator_type="topology",
                    result_json=res.model_dump(),
                    latency_ms=max(1, int((time.perf_counter() - t0) * 1000)),
                    token_usage=190,
                )
            )
            s.commit()
            return res

    with ThreadPoolExecutor(max_workers=3) as pool:
        f_logs = pool.submit(_run_logs)
        f_metrics = pool.submit(_run_metrics)
        f_topo = pool.submit(_run_topology)
        findings = [f_logs.result(), f_metrics.result(), f_topo.result()]

    ev_refs = sorted({eid for f in findings for eid in f.evidence_ids})
    with _open_db(config) as db:
        inc = db.get(Incident, incident_id)
        assert inc is not None
        inc.status = "investigating"
        record_incident_event(
            db,
            incident=inc,
            node_name="parallel_investigations",
            event_type="node_completed",
            status="succeeded",
            summary=f"Round {round_num}: 3 parallel investigators collected {len(ev_refs)} evidence items.",
            payload={"round": round_num, "evidence_count": len(ev_refs), "evidence_refs": ev_refs},
        )
    return {
        "investigation_results": [f.model_dump() for f in findings],
        "evidence_refs": ev_refs,
        "investigation_round": round_num,
        "status": "investigating",
    }


def _node_correlate_context(state: IncidentGraphState, config: RunnableConfig) -> dict[str, Any]:
    with _open_db(config) as db:
        inc = db.get(Incident, state["incident_id"])
        assert inc is not None
        corr = correlate_incident(db, inc)
        inc.correlation_json = corr
        db.commit()
        record_incident_event(
            db,
            incident=inc,
            node_name="correlate_context",
            event_type="node_completed",
            status="succeeded",
            summary=(
                f"Blast radius fan_out={corr['blast_radius']['fan_out']}; "  # type: ignore[index]
                f"correlated={len(corr['correlated_incidents'])} incident(s)."  # type: ignore[arg-type]
            ),
            payload=corr,
        )
    return {"correlation_summary": corr}


def _node_synthesize_rca(state: IncidentGraphState, config: RunnableConfig) -> dict[str, Any]:
    revision = state.get("rca_revision", 0) + 1
    findings = [InvestigatorFinding(**item) for item in state.get("investigation_results", [])]
    critic_res = state.get("critic_result")
    critic_fb = str(critic_res.get("rationale", "")) if isinstance(critic_res, dict) else ""

    with _open_db(config) as db:
        inc = db.get(Incident, state["incident_id"])
        assert inc is not None
        rca = run_rca_synthesizer(inc, findings, revision=revision, critic_feedback=critic_fb)
        inc.rca_report_json = rca.model_dump()
        inc.status = "rca_drafted"

        # Persist structured claims in the evidence ledger
        db.query(Claim).filter(Claim.incident_id == inc.id).delete()
        for c in rca.claims:
            db.add(
                Claim(
                    id=c.claim_id,
                    incident_id=inc.id,
                    claim_text=c.claim_text,
                    claim_type=c.claim_type,
                    evidence_ids_json=c.evidence_ids,
                    source_type=c.source_type,
                    confidence=c.confidence,
                    verification_status=c.verification_status,
                )
            )
        db.commit()

        record_incident_event(
            db,
            incident=inc,
            node_name="synthesize_rca",
            event_type="node_completed",
            status="succeeded",
            summary=f"Synthesized RCA revision {revision} with {len(rca.claims)} evidence-linked claims.",
            payload={"revision": revision, "overall_confidence": rca.overall_confidence},
        )
    return {
        "root_cause_report": rca.model_dump(),
        "rca_revision": revision,
        "status": "rca_drafted",
    }


def _node_critic_review(state: IncidentGraphState, config: RunnableConfig) -> dict[str, Any]:
    settings = get_settings()
    rca = RcaOutput(**(state["root_cause_report"] or {}))
    critic = run_critic(
        rca,
        investigation_round=state.get("investigation_round", 1),
        max_investigation_rounds=settings.max_investigation_rounds,
        rca_revision=state.get("rca_revision", 1),
        max_rca_revisions=settings.max_rca_revisions,
    )
    with _open_db(config) as db:
        inc = db.get(Incident, state["incident_id"])
        assert inc is not None
        inc.critic_result_json = critic.model_dump()
        db.commit()
        record_incident_event(
            db,
            incident=inc,
            node_name="critic_review",
            event_type="node_completed",
            status="succeeded",
            summary=f"Critic decision: {critic.decision} — {critic.rationale}",
            payload=critic.model_dump(),
        )
    return {"critic_result": critic.model_dump()}


def _route_after_critic(state: IncidentGraphState) -> str:
    settings = get_settings()
    critic = state.get("critic_result") or {}
    decision = critic.get("decision", "accept")
    if decision == "need_more_evidence" and state.get("investigation_round", 1) < settings.max_investigation_rounds:
        return "parallel_investigations"
    if decision == "revise" and state.get("rca_revision", 1) < settings.max_rca_revisions:
        return "synthesize_rca"
    if decision == "reject":
        return "escalate_incident"
    return "diagnosis_approval_gate"


def _node_diagnosis_approval_gate(state: IncidentGraphState, config: RunnableConfig) -> dict[str, Any]:
    with _open_db(config) as db:
        inc = db.get(Incident, state["incident_id"])
        assert inc is not None
        existing = (
            db.query(ApprovalRecord)
            .filter(ApprovalRecord.incident_id == inc.id)
            .filter(ApprovalRecord.checkpoint_type == "diagnosis")
            .order_by(ApprovalRecord.created_at.desc())
            .first()
        )
        created_now = False
        if existing is None or existing.decision in ("expired", "modified"):
            action_hash = compute_plan_content_hash(
                incident_id=inc.id,
                version=state.get("rca_revision", 1),
                target_service=inc.service_name,
                environment=inc.environment,
                actions=[{"checkpoint": "diagnosis", "rca_revision": state.get("rca_revision", 1)}],
            )
            existing = create_approval_checkpoint(
                db,
                incident_id=inc.id,
                checkpoint_type="diagnosis",
                target_service=inc.service_name,
                environment=inc.environment,
                action_hash=action_hash,
                plan_version=state.get("rca_revision", 1),
            )
            created_now = True
        if existing.decision == "pending" and (created_now or inc.status != "awaiting_diagnosis_approval"):
            inc.status = "awaiting_diagnosis_approval"
            db.commit()
            record_incident_event(
                db,
                incident=inc,
                node_name="diagnosis_approval_gate",
                event_type="interrupt_awaiting_approval",
                status="awaiting_approval",
                summary=f"Awaiting human diagnosis approval ({existing.id}).",
                payload={"approval_id": existing.id, "action_hash": existing.action_hash},
            )
        approval_id = existing.id
        action_hash = existing.action_hash

    decision_payload = interrupt(
        {
            "checkpoint_type": "diagnosis",
            "approval_id": approval_id,
            "action_hash": action_hash,
            "incident_id": state["incident_id"],
        }
    )
    decision = str(decision_payload.get("decision", "rejected"))
    with _open_db(config) as db:
        inc = db.get(Incident, state["incident_id"])
        assert inc is not None
        record_incident_event(
            db,
            incident=inc,
            node_name="diagnosis_approval_gate",
            event_type="approval_resumed",
            status="succeeded" if decision == "approved" else "failed",
            summary=f"Diagnosis approval resumed with decision='{decision}'.",
            payload=dict(decision_payload),
        )
    return {
        "diagnosis_approval_id": approval_id,
        "diagnosis_decision": decision,
        "status": "planning_remediation" if decision == "approved" else "rejected",
    }


def _route_after_diagnosis(state: IncidentGraphState) -> str:
    if state.get("diagnosis_decision") == "approved":
        return "plan_remediation"
    return "record_rejection_and_stop"


def _node_plan_remediation(state: IncidentGraphState, config: RunnableConfig) -> dict[str, Any]:
    attempts = state.get("remediation_attempts", 0) + 1
    with _open_db(config) as db:
        inc = db.get(Incident, state["incident_id"])
        assert inc is not None
        rca = RcaOutput(**(state["root_cause_report"] or {}))
        planner_out = run_planner(inc, rca)
        actions_list = [a.model_dump() for a in planner_out.actions]

        corr = state.get("correlation_summary") or {}
        blast = corr.get("blast_radius", {})
        risk = compute_risk_score(
            actions=actions_list,
            environment=planner_out.target_environment,
            fan_out=int(blast.get("fan_out", 0)),
            tier1_count=int(blast.get("tier1_services_in_blast_radius", 1)),
            has_rollback=bool(planner_out.rollback_plan),
            evidence_confidence=rca.overall_confidence,
            verification_passed=False,
            involves_schema_change=planner_out.involves_schema_change,
        )

        injection_detected = bool((state.get("triage") or {}).get("injection_detected", False))
        policy = evaluate_remediation_policy(
            actions=actions_list,
            environment=planner_out.target_environment,
            target_service=inc.service_name,
            injection_detected=injection_detected,
        )

        content_hash = compute_plan_content_hash(
            incident_id=inc.id,
            version=attempts,
            target_service=inc.service_name,
            environment=planner_out.target_environment,
            actions=actions_list,
        )
        plan = RemediationPlan(
            id=f"pln-{uuid.uuid4().hex[:12]}",
            incident_id=inc.id,
            version=attempts,
            title=planner_out.title,
            summary=planner_out.summary,
            actions_json=actions_list,
            rollback_plan_json=planner_out.rollback_plan,
            risk_score=risk.score,
            risk_breakdown_json={"level": risk.level, "factors": risk.factors},
            policy_decision=policy.decision,
            policy_reasons_json=policy.reasons,
            status="blocked" if policy.decision == "blocked" else "proposed",
            content_hash=content_hash,
        )
        db.add(plan)
        inc.status = "planning_remediation"
        db.commit()
        record_incident_event(
            db,
            incident=inc,
            node_name="plan_remediation",
            event_type="node_completed",
            status="succeeded",
            summary=f"Created remediation plan v{attempts} (risk={risk.score}, policy={policy.decision}).",
            payload={
                "plan_id": plan.id,
                "version": attempts,
                "risk_score": risk.score,
                "policy_decision": policy.decision,
                "content_hash": content_hash,
            },
        )
        plan_id = plan.id
    return {
        "remediation_plan_id": plan_id,
        "risk_assessment": {"score": risk.score, "level": risk.level, "factors": risk.factors},
        "policy_decision": policy.decision,
        "requires_human_approval": policy.requires_human_approval,
        "remediation_attempts": attempts,
    }


def _route_after_policy(state: IncidentGraphState) -> str:
    decision = state.get("policy_decision", "blocked")
    if decision == "blocked":
        return "escalate_incident"
    if state.get("requires_human_approval", True):
        return "remediation_approval_gate"
    return "execute_remediation"


def _node_remediation_approval_gate(state: IncidentGraphState, config: RunnableConfig) -> dict[str, Any]:
    with _open_db(config) as db:
        inc = db.get(Incident, state["incident_id"])
        plan = db.get(RemediationPlan, state["remediation_plan_id"])
        assert inc is not None and plan is not None
        existing = (
            db.query(ApprovalRecord)
            .filter(ApprovalRecord.incident_id == inc.id)
            .filter(ApprovalRecord.plan_id == plan.id)
            .filter(ApprovalRecord.checkpoint_type == "remediation")
            .order_by(ApprovalRecord.created_at.desc())
            .first()
        )
        created_now = False
        if existing is None or existing.decision in ("expired", "modified"):
            existing = create_approval_checkpoint(
                db,
                incident_id=inc.id,
                plan_id=plan.id,
                checkpoint_type="remediation",
                target_service=inc.service_name,
                environment=inc.environment,
                action_hash=plan.content_hash,
                plan_version=plan.version,
            )
            created_now = True
        if existing.decision == "pending" and (created_now or inc.status != "awaiting_remediation_approval"):
            plan.status = "awaiting_approval"
            inc.status = "awaiting_remediation_approval"
            db.commit()
            record_incident_event(
                db,
                incident=inc,
                node_name="remediation_approval_gate",
                event_type="interrupt_awaiting_approval",
                status="awaiting_approval",
                summary=f"Awaiting human approval for plan v{plan.version} (hash={plan.content_hash[:12]}).",
                payload={"approval_id": existing.id, "plan_id": plan.id, "action_hash": plan.content_hash},
            )
        approval_id = existing.id
        action_hash = plan.content_hash

    decision_payload = interrupt(
        {
            "checkpoint_type": "remediation",
            "approval_id": approval_id,
            "plan_id": state["remediation_plan_id"],
            "action_hash": action_hash,
            "incident_id": state["incident_id"],
        }
    )
    decision = str(decision_payload.get("decision", "rejected"))
    with _open_db(config) as db:
        inc = db.get(Incident, state["incident_id"])
        assert inc is not None
        record_incident_event(
            db,
            incident=inc,
            node_name="remediation_approval_gate",
            event_type="approval_resumed",
            status="succeeded" if decision == "approved" else "failed",
            summary=f"Remediation approval resumed with decision='{decision}'.",
            payload=dict(decision_payload),
        )
    return {
        "remediation_approval_id": approval_id,
        "remediation_decision": decision,
    }


def _route_after_remediation_approval(state: IncidentGraphState) -> str:
    if state.get("remediation_decision") == "approved":
        return "execute_remediation"
    return "record_rejection_and_stop"


def _node_execute_remediation(state: IncidentGraphState, config: RunnableConfig) -> dict[str, Any]:
    with _open_db(config) as db:
        inc = db.get(Incident, state["incident_id"])
        plan = db.get(RemediationPlan, state["remediation_plan_id"])
        approval = db.get(ApprovalRecord, state["remediation_approval_id"])
        assert inc is not None and plan is not None and approval is not None

        inc.status = "executing"
        db.commit()
        try:
            exe = execute_approved_remediation(
                db,
                incident=inc,
                plan=plan,
                approval=approval,
                idempotency_key=f"exec-{inc.id}-{plan.id}-v{plan.version}",
            )
            record_incident_event(
                db,
                incident=inc,
                node_name="execute_remediation",
                event_type="node_completed",
                status="succeeded" if exe.status == "succeeded_simulated" else "failed",
                summary=f"Simulated execution '{exe.action_type}' finished with status={exe.status}.",
                payload={"execution_id": exe.id, "status": exe.status, "result": exe.result_json},
            )
            return {"execution_status": exe.status, "status": "verifying_recovery"}
        except ExecutionBlockedError as exc:
            inc.status = "escalated"
            db.commit()
            record_incident_event(
                db,
                incident=inc,
                node_name="execute_remediation",
                event_type="execution_blocked",
                status="failed",
                summary=f"Execution blocked by policy/approval guard: {exc}",
                payload={"error": str(exc)},
            )
            return {
                "execution_status": "blocked",
                "status": "escalated",
                "errors": [*state.get("errors", []), str(exc)],
            }


def _node_verify_recovery(state: IncidentGraphState, config: RunnableConfig) -> dict[str, Any]:
    with _open_db(config) as db:
        inc = db.get(Incident, state["incident_id"])
        assert inc is not None
        node = db.get(ServiceNode, inc.service_name)
        healthy = bool(
            state.get("execution_status") == "succeeded_simulated"
            and node is not None
            and node.health_status == "healthy"
        )
        inc.recovery_result_json = {
            "healthy": healthy,
            "service": inc.service_name,
            "node_status": node.health_status if node else "unknown",
            "error_rate": node.error_rate if node else None,
            "latency_p95_ms": node.latency_p95_ms if node else None,
        }
        inc.status = "resolved_simulated" if healthy else "verifying_recovery"
        db.commit()
        record_incident_event(
            db,
            incident=inc,
            node_name="verify_recovery",
            event_type="node_completed",
            status="succeeded" if healthy else "failed",
            summary=(
                f"Simulated recovery verified healthy on {inc.service_name}."
                if healthy
                else f"Recovery check did not pass on {inc.service_name}."
            ),
            payload=inc.recovery_result_json,
        )
    return {
        "recovery_healthy": healthy,
        "status": "resolved_simulated" if healthy else "recovery_failed",
    }


def _route_after_recovery(state: IncidentGraphState) -> str:
    settings = get_settings()
    if state.get("recovery_healthy"):
        return "write_postmortem"
    if (
        state.get("execution_status") != "blocked"
        and state.get("remediation_attempts", 1) < settings.max_remediation_attempts
    ):
        return "plan_remediation"
    return "escalate_incident"


def _node_record_rejection_and_stop(state: IncidentGraphState, config: RunnableConfig) -> dict[str, Any]:
    with _open_db(config) as db:
        inc = db.get(Incident, state["incident_id"])
        assert inc is not None
        inc.status = "rejected"
        db.add(
            AuditEvent(
                id=f"aud-{uuid.uuid4().hex[:12]}",
                incident_id=inc.id,
                actor="operator",
                actor_role="operator",
                action="workflow_rejected",
                resource_type="incident",
                resource_id=inc.id,
                details_json={
                    "diagnosis": state.get("diagnosis_decision"),
                    "remediation": state.get("remediation_decision"),
                },
                correlation_id=inc.correlation_id,
            )
        )
        db.commit()
        record_incident_event(
            db,
            incident=inc,
            node_name="record_rejection_and_stop",
            event_type="node_completed",
            status="succeeded",
            summary="Operator rejected checkpoint; workflow stopped safely without mutation.",
        )
    return {"status": "rejected", "recovery_healthy": False}


def _node_escalate_incident(state: IncidentGraphState, config: RunnableConfig) -> dict[str, Any]:
    with _open_db(config) as db:
        inc = db.get(Incident, state["incident_id"])
        assert inc is not None
        inc.status = "escalated"
        db.commit()
        record_incident_event(
            db,
            incident=inc,
            node_name="escalate_incident",
            event_type="node_completed",
            status="succeeded",
            summary="Incident escalated to human on-call engineer (policy block or budget exhaustion).",
        )
    return {"status": "escalated", "recovery_healthy": False}


def _node_write_postmortem(state: IncidentGraphState, config: RunnableConfig) -> dict[str, Any]:
    with _open_db(config) as db:
        inc = db.get(Incident, state["incident_id"])
        assert inc is not None
        pm = generate_or_update_postmortem(db, inc)
        record_incident_event(
            db,
            incident=inc,
            node_name="write_postmortem",
            event_type="node_completed",
            status="succeeded",
            summary=f"Generated postmortem {pm.id} (review_status={pm.review_status}).",
            payload={"postmortem_id": pm.id, "verification_status": pm.verification_status},
        )
        pm_id = pm.id
    return {"postmortem_id": pm_id}


def build_checkpointer(checkpoint_path: str | None = None) -> Any:
    """Create a persistent PostgresSaver (when configured) or SqliteSaver."""
    settings = get_settings()
    if checkpoint_path is None and settings.checkpoint_database_url.startswith("postgresql"):
        try:
            from langgraph.checkpoint.postgres import PostgresSaver
            from psycopg import Connection
            from psycopg.rows import dict_row

            pg_conn = Connection.connect(
                settings.checkpoint_database_url,
                autocommit=True,
                row_factory=dict_row,
            )
            saver = PostgresSaver(pg_conn)
            saver.setup()
            return saver
        except Exception:
            # Fall back cleanly to persistent SQLite checkpoints if Postgres is unreachable
            pass
    path = checkpoint_path or "./aegisops_checkpoints.db"
    sqlite_conn = sqlite3.connect(path, check_same_thread=False)
    return SqliteSaver(sqlite_conn)


def compile_incident_graph(checkpointer: Any | None = None) -> Any:
    """Build and compile the AegisOps incident StateGraph."""
    builder = StateGraph(IncidentGraphState)

    builder.add_node("ingest_and_dedupe", _node_ingest_and_dedupe)
    builder.add_node("triage", _node_triage)
    builder.add_node("parallel_investigations", _node_parallel_investigations)
    builder.add_node("correlate_context", _node_correlate_context)
    builder.add_node("synthesize_rca", _node_synthesize_rca)
    builder.add_node("critic_review", _node_critic_review)
    builder.add_node("diagnosis_approval_gate", _node_diagnosis_approval_gate)
    builder.add_node("plan_remediation", _node_plan_remediation)
    builder.add_node("remediation_approval_gate", _node_remediation_approval_gate)
    builder.add_node("execute_remediation", _node_execute_remediation)
    builder.add_node("verify_recovery", _node_verify_recovery)
    builder.add_node("record_rejection_and_stop", _node_record_rejection_and_stop)
    builder.add_node("escalate_incident", _node_escalate_incident)
    builder.add_node("write_postmortem", _node_write_postmortem)

    builder.add_edge(START, "ingest_and_dedupe")
    builder.add_edge("ingest_and_dedupe", "triage")
    builder.add_edge("triage", "parallel_investigations")
    builder.add_edge("parallel_investigations", "correlate_context")
    builder.add_edge("correlate_context", "synthesize_rca")
    builder.add_edge("synthesize_rca", "critic_review")

    builder.add_conditional_edges(
        "critic_review",
        _route_after_critic,
        {
            "parallel_investigations": "parallel_investigations",
            "synthesize_rca": "synthesize_rca",
            "escalate_incident": "escalate_incident",
            "diagnosis_approval_gate": "diagnosis_approval_gate",
        },
    )
    builder.add_conditional_edges(
        "diagnosis_approval_gate",
        _route_after_diagnosis,
        {
            "plan_remediation": "plan_remediation",
            "record_rejection_and_stop": "record_rejection_and_stop",
        },
    )
    builder.add_conditional_edges(
        "plan_remediation",
        _route_after_policy,
        {
            "escalate_incident": "escalate_incident",
            "remediation_approval_gate": "remediation_approval_gate",
            "execute_remediation": "execute_remediation",
        },
    )
    builder.add_conditional_edges(
        "remediation_approval_gate",
        _route_after_remediation_approval,
        {
            "execute_remediation": "execute_remediation",
            "record_rejection_and_stop": "record_rejection_and_stop",
        },
    )
    builder.add_edge("execute_remediation", "verify_recovery")
    builder.add_conditional_edges(
        "verify_recovery",
        _route_after_recovery,
        {
            "write_postmortem": "write_postmortem",
            "plan_remediation": "plan_remediation",
            "escalate_incident": "escalate_incident",
        },
    )
    builder.add_edge("record_rejection_and_stop", "write_postmortem")
    builder.add_edge("escalate_incident", "write_postmortem")
    builder.add_edge("write_postmortem", END)

    saver = checkpointer or get_default_checkpointer()
    return builder.compile(checkpointer=saver)


@lru_cache(maxsize=1)
def get_default_checkpointer() -> Any:
    return build_checkpointer()


def initial_graph_state(incident: Incident) -> IncidentGraphState:
    return IncidentGraphState(
        state_version=1,
        incident_id=incident.id,
        thread_id=incident.thread_id,
        environment=incident.environment,
        scenario_id=incident.scenario_id,
        triage=None,
        investigation_results=[],
        evidence_refs=[],
        correlation_summary=None,
        root_cause_report=None,
        critic_result=None,
        remediation_plan_id=None,
        risk_assessment=None,
        policy_decision=None,
        requires_human_approval=True,
        diagnosis_approval_id=None,
        remediation_approval_id=None,
        diagnosis_decision=None,
        remediation_decision=None,
        execution_status=None,
        recovery_healthy=False,
        postmortem_id=None,
        investigation_round=0,
        rca_revision=0,
        remediation_attempts=0,
        status=incident.status,
        errors=[],
    )


def run_graph_until_interrupt(
    graph: Any,
    *,
    incident: Incident,
    database_url: str | None = None,
) -> dict[str, Any]:
    config: RunnableConfig = {
        "configurable": {
            "thread_id": incident.thread_id,
            "database_url": database_url,
        }
    }
    return dict(graph.invoke(initial_graph_state(incident), config=config))


def resume_graph_with_decision(
    graph: Any,
    *,
    thread_id: str,
    decision_payload: dict[str, Any],
    database_url: str | None = None,
) -> dict[str, Any]:
    config: RunnableConfig = {
        "configurable": {
            "thread_id": thread_id,
            "database_url": database_url,
        }
    }
    return dict(graph.invoke(Command(resume=decision_payload), config=config))
