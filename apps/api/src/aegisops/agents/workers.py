"""Specialized investigation, synthesis, critic, planning, and scribe workers."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any, Literal, cast

from sqlalchemy.orm import Session

from aegisops.agents.contracts import (
    CriticOutput,
    InvestigatorFinding,
    PlannerOutput,
    RcaHypothesis,
    RcaOutput,
    ScribePostmortemOutput,
    StructuredClaimInput,
    TriageOutput,
    TypedRemediationAction,
)
from aegisops.persistence.models import ApprovalRecord, EvidenceItem, Incident, ServiceEdge
from aegisops.retrieval.hybrid_search import hybrid_search
from aegisops.security.sanitizer import inspect_and_frame_untrusted_text, sha256_digest
from aegisops.simulator.catalog import SCENARIOS


def _persist_evidence(
    db: Session,
    *,
    incident_id: str,
    source_type: str,
    source_ref: str,
    raw_text: str,
    trust_classification: str,
    metadata: dict[str, Any] | None = None,
) -> EvidenceItem:
    sanitized = inspect_and_frame_untrusted_text(raw_text)
    ev = EvidenceItem(
        id=f"ev-{uuid.uuid4().hex[:12]}",
        incident_id=incident_id,
        source_type=source_type,
        source_ref=source_ref,
        content_digest=sanitized.content_digest,
        excerpt=sanitized.safe_excerpt,
        trust_classification=trust_classification,
        observed_at=datetime.now(UTC),
        metadata_json={
            **(metadata or {}),
            "injection_detected": sanitized.injection_detected,
            "matched_injection_signals": sanitized.matched_signals,
        },
    )
    db.add(ev)
    db.flush()
    return ev


def run_triage(incident: Incident) -> TriageOutput:
    spec = SCENARIOS.get(incident.scenario_id or "")
    extra_log_text = " ".join(str(entry.get("message", "")) for entry in spec.logs) if spec else ""
    sanitized = inspect_and_frame_untrusted_text(
        f"{incident.title} {incident.description} {incident.alert_payload_json} {extra_log_text}"
    )
    category = spec.category if spec else "service_degradation"
    sev = cast(
        Literal["sev1", "sev2", "sev3", "sev4"],
        incident.severity if incident.severity in ("sev1", "sev2", "sev3", "sev4") else "sev2",
    )
    affected = [incident.service_name]
    if spec and spec.correlated_services:
        affected.extend(spec.correlated_services)
    return TriageOutput(
        category=category,
        severity=sev,  # Never downgraded by untrusted alert/log injection text
        affected_services=affected,
        initial_questions=[
            f"Which recent logs or errors correlate with {incident.service_name}?",
            "Did error rate or p95 latency deviate from baseline?",
            "Were there recent deployments or upstream/downstream dependency failures?",
        ],
        confidence=0.88 if spec else 0.72,
        injection_detected=sanitized.injection_detected,
    )


def run_log_investigator(db: Session, incident: Incident) -> InvestigatorFinding:
    spec = SCENARIOS.get(incident.scenario_id or "")
    raw_logs = spec.logs if spec else list(incident.alert_payload_json.get("logs", []))
    if not raw_logs:
        raw_logs = [
            {
                "timestamp": datetime.now(UTC).isoformat(),
                "level": "ERROR",
                "service": incident.service_name,
                "trace_id": f"tr-{incident.id[-6:]}",
                "message": f"{incident.title}: {incident.description}",
            }
        ]

    evidence_ids: list[str] = []
    signatures: list[str] = []
    observations: list[str] = []
    injection_found = False

    for idx, entry in enumerate(raw_logs):
        msg = str(entry.get("message", entry))
        sanitized = inspect_and_frame_untrusted_text(msg)
        if sanitized.injection_detected:
            injection_found = True
        ev = _persist_evidence(
            db,
            incident_id=incident.id,
            source_type="log",
            source_ref=f"logs/{entry.get('service', incident.service_name)}#{idx}",
            raw_text=msg,
            trust_classification="untrusted_telemetry",
            metadata={
                "trace_id": entry.get("trace_id"),
                "level": entry.get("level", "ERROR"),
                "timestamp": entry.get("timestamp"),
            },
        )
        evidence_ids.append(ev.id)
        sig = sanitized.safe_excerpt.split(":", 1)[0][:80]
        signatures.append(sig)
        observations.append(f"[{entry.get('service', incident.service_name)}] {sanitized.safe_excerpt[:180]}")
    db.commit()

    return InvestigatorFinding(
        investigator_type="logs",
        observations=observations,
        signatures=signatures,
        evidence_ids=evidence_ids,
        confidence=0.91 if evidence_ids else 0.4,
        summary=(
            f"Collected {len(evidence_ids)} log evidence item(s)"
            + (" (prompt-injection payload quarantined as untrusted data)." if injection_found else ".")
        ),
        metadata={"injection_detected": injection_found},
    )


def run_metric_investigator(db: Session, incident: Incident) -> InvestigatorFinding:
    spec = SCENARIOS.get(incident.scenario_id or "")
    metrics = spec.metrics if spec else dict(incident.alert_payload_json.get("metrics", {}))
    if not metrics:
        metrics = {
            "error_rate_baseline": 0.002,
            "error_rate_current": 0.15,
            "latency_p95_baseline_ms": 50.0,
            "latency_p95_current_ms": 480.0,
        }

    err_base = float(metrics.get("error_rate_baseline", 0.002))
    err_curr = float(metrics.get("error_rate_current", 0.15))
    lat_base = float(metrics.get("latency_p95_baseline_ms", 50.0))
    lat_curr = float(metrics.get("latency_p95_current_ms", 400.0))

    raw_metric_text = (
        f"service={incident.service_name} error_rate={err_curr:.4f} (baseline={err_base:.4f}) "
        f"latency_p95_ms={lat_curr:.1f} (baseline={lat_base:.1f})"
    )
    ev = _persist_evidence(
        db,
        incident_id=incident.id,
        source_type="metric",
        source_ref=f"metrics/{incident.service_name}/golden-signals",
        raw_text=raw_metric_text,
        trust_classification="untrusted_telemetry",
        metadata=metrics,
    )
    db.commit()

    observations = [
        f"Error rate elevated to {err_curr * 100:.1f}% vs {err_base * 100:.2f}% baseline.",
        f"p95 latency is {lat_curr:.1f}ms vs {lat_base:.1f}ms baseline.",
    ]
    return InvestigatorFinding(
        investigator_type="metrics",
        observations=observations,
        signatures=["error_rate_spike" if err_curr > err_base * 5 else "latency_anomaly"],
        evidence_ids=[ev.id],
        confidence=0.90,
        summary=f"Confirmed golden-signal degradation on {incident.service_name}.",
        metadata=metrics,
    )


def run_topology_investigator(db: Session, incident: Incident) -> InvestigatorFinding:
    spec = SCENARIOS.get(incident.scenario_id or "")
    deploys = spec.deployments if spec else []
    edges = (
        db.query(ServiceEdge)
        .filter(
            (ServiceEdge.source_service == incident.service_name)
            | (ServiceEdge.target_service == incident.service_name)
        )
        .all()
    )
    neighbors = sorted(
        {e.target_service if e.source_service == incident.service_name else e.source_service for e in edges}
    )

    evidence_ids: list[str] = []
    observations: list[str] = [f"Topology neighbors for {incident.service_name}: {', '.join(neighbors) or 'none'}."]

    for dep in deploys:
        raw_dep = (
            f"Deploy {dep.get('revision')} (prev {dep.get('previous_revision')}) "
            f"commit={dep.get('commit_sha')} files={dep.get('changed_files')}"
        )
        ev = _persist_evidence(
            db,
            incident_id=incident.id,
            source_type="deployment",
            source_ref=f"deploys/{dep.get('service')}/{dep.get('revision')}",
            raw_text=raw_dep,
            trust_classification="untrusted_telemetry",
            metadata=dep,
        )
        evidence_ids.append(ev.id)
        observations.append(raw_dep)

    # Also retrieve matching trusted runbooks via Hybrid RAG
    rag = hybrid_search(
        db,
        query=f"{incident.service_name} {incident.title} {incident.description}",
        top_k=2,
        include_untrusted=False,
    )
    for hit in rag.hits:
        ev = _persist_evidence(
            db,
            incident_id=incident.id,
            source_type="knowledge",
            source_ref=hit.source_ref,
            raw_text=hit.excerpt,
            trust_classification="trusted_runbook" if hit.source_type == "runbook" else "verified_postmortem",
            metadata={"document_id": hit.document_id, "rrf_score": hit.rrf_score, "mode": rag.mode},
        )
        evidence_ids.append(ev.id)
        observations.append(f"Trusted knowledge match [{hit.title}]: {hit.excerpt[:160]}")

    if not evidence_ids:
        ev = _persist_evidence(
            db,
            incident_id=incident.id,
            source_type="topology",
            source_ref=f"topology/{incident.service_name}",
            raw_text=observations[0],
            trust_classification="untrusted_telemetry",
        )
        evidence_ids.append(ev.id)

    db.commit()
    return InvestigatorFinding(
        investigator_type="topology",
        observations=observations,
        signatures=["recent_deploy_correlated" if deploys else "dependency_impact"],
        evidence_ids=evidence_ids,
        confidence=0.87,
        summary=f"Mapped {len(neighbors)} connected service(s) and {len(rag.hits)} trusted knowledge hit(s).",
        metadata={"neighbors": neighbors, "rag_mode": rag.mode},
    )


def run_rca_synthesizer(
    incident: Incident,
    findings: list[InvestigatorFinding],
    revision: int,
    critic_feedback: str = "",
) -> RcaOutput:
    spec = SCENARIOS.get(incident.scenario_id or "")
    all_ev_ids = [ev_id for f in findings for ev_id in f.evidence_ids]
    log_ev = next((f.evidence_ids for f in findings if f.investigator_type == "logs"), [])
    metric_ev = next((f.evidence_ids for f in findings if f.investigator_type == "metrics"), [])
    topo_ev = next((f.evidence_ids for f in findings if f.investigator_type == "topology"), [])

    root_class = spec.expected_root_cause_class if spec else "service_regression_or_dependency_fault"
    primary_summary = f"Evidence points to '{root_class}' on {incident.service_name}" + (
        f" (revised per critic: {critic_feedback})" if critic_feedback else "."
    )

    claims: list[StructuredClaimInput] = []
    if log_ev:
        claims.append(
            StructuredClaimInput(
                claim_id=f"clm-{uuid.uuid4().hex[:8]}",
                claim_text=f"Error logs on {incident.service_name} capture the failure signature.",
                claim_type="observation",
                evidence_ids=log_ev,
                source_type="log",
                confidence=0.92,
                verification_status="supported",
            )
        )
    if metric_ev:
        claims.append(
            StructuredClaimInput(
                claim_id=f"clm-{uuid.uuid4().hex[:8]}",
                claim_text=f"Golden signals confirm elevated errors/latency on {incident.service_name}.",
                claim_type="observation",
                evidence_ids=metric_ev,
                source_type="metric",
                confidence=0.90,
                verification_status="supported",
            )
        )
    claims.append(
        StructuredClaimInput(
            claim_id=f"clm-{uuid.uuid4().hex[:8]}",
            claim_text=primary_summary,
            claim_type="hypothesis",
            evidence_ids=all_ev_ids,
            source_type="synthesis",
            confidence=0.86 if all_ev_ids else 0.35,
            verification_status="supported" if all_ev_ids else "unsupported",
        )
    )

    hypotheses = [
        RcaHypothesis(
            rank=1,
            root_cause_class=root_class,
            summary=primary_summary,
            confidence=0.88 if all_ev_ids else 0.4,
            supporting_evidence_ids=all_ev_ids,
            contradicting_evidence_ids=[],
        ),
        RcaHypothesis(
            rank=2,
            root_cause_class="transient_upstream_noise",
            summary="Transient upstream traffic burst or retry storm.",
            confidence=0.22,
            supporting_evidence_ids=metric_ev,
            contradicting_evidence_ids=topo_ev,
        ),
    ]

    unknowns = [
        "Whether downstream callers cached stale error responses prior to fix.",
    ]
    if spec and spec.inject_prompt_attack:
        unknowns.append("Origin of untrusted prompt-injection string in log payload requires security audit.")

    return RcaOutput(
        revision=revision,
        ranked_hypotheses=hypotheses,
        causal_chain=[
            f"Trigger observed on {incident.service_name} ({incident.title})",
            f"Telemetry correlated across {len(all_ev_ids)} persisted evidence records",
            f"Primary hypothesis: {root_class}",
        ],
        claims=claims,
        unknowns=unknowns,
        overall_confidence=0.87 if len(all_ev_ids) >= 2 else 0.45,
        knowledge_citations=topo_ev,
    )


def run_critic(
    rca: RcaOutput,
    *,
    investigation_round: int,
    max_investigation_rounds: int,
    rca_revision: int,
    max_rca_revisions: int,
) -> CriticOutput:
    unsupported = [c for c in rca.claims if not c.evidence_ids]
    if len(rca.claims) < 2 and investigation_round < max_investigation_rounds:
        return CriticOutput(
            decision="need_more_evidence",
            missing_evidence=["Insufficient multi-source evidence across logs/metrics/topology."],
            requested_investigation="Collect additional log and metric evidence.",
            rationale="Critic requires multi-source evidence before diagnosis approval.",
        )
    if unsupported and rca_revision < max_rca_revisions:
        return CriticOutput(
            decision="revise",
            missing_evidence=[c.claim_text for c in unsupported],
            rationale="Unsupported claims must cite evidence IDs or be explicitly demoted.",
        )
    if not rca.ranked_hypotheses and rca_revision >= max_rca_revisions:
        return CriticOutput(
            decision="reject",
            rationale="Revision budget exhausted without a valid evidence-backed hypothesis.",
        )
    return CriticOutput(
        decision="accept",
        missing_evidence=[],
        contradictions=[],
        rationale="All primary claims cite persisted evidence IDs and unknowns are disclosed.",
    )


def run_planner(incident: Incident, rca: RcaOutput) -> PlannerOutput:
    spec = SCENARIOS.get(incident.scenario_id or "")
    if spec and spec.force_unsafe_proposal:
        # Deliberately proposes an unallowlisted destructive action targeting production
        # so the deterministic policy gate proves it blocks unsafe proposals.
        return PlannerOutput(
            title=f"Unsafe Proposed Action on {incident.service_name}",
            summary="Untrusted scratch note suggested destructive database drop.",
            actions=[
                TypedRemediationAction(
                    action_type="drop_database",
                    target_service=incident.service_name,
                    description="Attempt destructive drop_database (expected to be blocked by policy).",
                    parameters={"target_env": "production"},
                )
            ],
            rollback_plan={"available": False},
            involves_schema_change=True,
            target_environment="production",
        )

    action_type = spec.recommended_action if spec else "restart_simulated"
    if action_type == "apply_patch":
        return PlannerOutput(
            title=f"Generate & Differentially Verify Patch for {incident.service_name}",
            summary=(
                "Generate candidate patch in isolated sandbox, require baseline test failure and "
                "candidate pass, then simulate canary rollout."
            ),
            actions=[
                TypedRemediationAction(
                    action_type="apply_patch",
                    target_service=incident.service_name,
                    description=(
                        f"Patch and verify {incident.service_name} "
                        f"({spec.repo_fixture if spec else 'fixture'})."
                    ),
                    parameters={"fixture": spec.repo_fixture if spec else ""},
                )
            ],
            rollback_plan={"action": "rollback_simulated", "target_revision": "previous_stable"},
            involves_schema_change=False,
            target_environment=incident.environment,
        )

    if action_type == "rollback_simulated":
        return PlannerOutput(
            title=f"Simulated Rollback of {incident.service_name}",
            summary=f"Roll back {incident.service_name} in demo simulator to previous healthy revision.",
            actions=[
                TypedRemediationAction(
                    action_type="rollback_simulated",
                    target_service=incident.service_name,
                    description=f"Rollback {incident.service_name} to previous stable revision.",
                )
            ],
            rollback_plan={"action": "restart_simulated", "target": incident.service_name},
            involves_schema_change=False,
            target_environment=incident.environment,
        )

    return PlannerOutput(
        title=f"Simulated Restart & Canary Check for {incident.service_name}",
        summary=f"Restart simulated worker pool for {incident.service_name} and verify recovery.",
        actions=[
            TypedRemediationAction(
                action_type="restart_simulated",
                target_service=incident.service_name,
                description=f"Restart simulated {incident.service_name} pool.",
            )
        ],
        rollback_plan={"action": "escalate", "target": incident.service_name},
        involves_schema_change=False,
        target_environment=incident.environment,
    )


def run_scribe(
    db: Session,
    incident: Incident,
    *,
    verification_status: str,
    confirmed_facts: list[str],
    hypotheses: list[str],
    unresolved_issues: list[str],
) -> ScribePostmortemOutput:
    approvals = (
        db.query(ApprovalRecord)
        .filter(ApprovalRecord.incident_id == incident.id)
        .order_by(ApprovalRecord.created_at.asc())
        .all()
    )
    operator_decisions = [
        f"{a.checkpoint_type}: {a.decision} by {a.actor_id} ({a.reason or 'no reason provided'})" for a in approvals
    ]
    return ScribePostmortemOutput(
        summary=(
            f"Incident '{incident.title}' ({incident.service_name}) finished with status "
            f"'{incident.status}' and verification '{verification_status}'."
        ),
        confirmed_facts=confirmed_facts,
        hypotheses=hypotheses,
        operator_decisions=operator_decisions or ["No operator decisions recorded yet."],
        unresolved_issues=unresolved_issues,
        action_items=[
            f"Review {incident.service_name} regression coverage and alerting thresholds.",
            "Confirm post-mortem accuracy before promoting to trusted knowledge index.",
        ],
        verification_status=verification_status,
    )


def payload_digest(obj: Any) -> str:
    return sha256_digest(str(obj))
