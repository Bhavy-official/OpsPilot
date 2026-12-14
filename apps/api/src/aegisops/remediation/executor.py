"""Allowlisted simulated executor and progressive canary rollout simulation."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from aegisops.config import get_settings
from aegisops.persistence.models import (
    ApprovalRecord,
    AuditEvent,
    ExecutionRecord,
    Incident,
    PatchAttempt,
    RemediationPlan,
    VerificationRun,
)
from aegisops.policy.approvals import validate_and_consume_approval
from aegisops.policy.registry import is_allowlisted_action, is_dangerous_action
from aegisops.remediation.patcher import DeterministicDemoPatchProvider
from aegisops.remediation.sandbox import verify_patch_differentially
from aegisops.simulator.catalog import SCENARIOS
from aegisops.simulator.engine import recover_service_in_topology


class ExecutionBlockedError(RuntimeError):
    """Raised when policy, environment, or approval guards block execution."""


def run_code_patch_subgraph(
    db: Session,
    *,
    incident: Incident,
    plan: RemediationPlan,
    fixture_name: str,
    first_patch_introduces_regression: bool = False,
) -> tuple[PatchAttempt, VerificationRun]:
    """Execute bounded code-patch generation + differential verification subgraph."""
    settings = get_settings()
    provider = DeterministicDemoPatchProvider()
    max_attempts = settings.max_patch_attempts
    feedback = ""
    last_attempt: PatchAttempt | None = None
    last_verif: VerificationRun | None = None

    for attempt_num in range(1, max_attempts + 1):
        proposal = provider.generate_patch(
            scenario_id=incident.scenario_id or "code_regression",
            fixture_name=fixture_name,
            attempt_number=attempt_num,
            failure_feedback=feedback,
            first_patch_introduces_regression=first_patch_introduces_regression,
        )
        verif = verify_patch_differentially(fixture_name=fixture_name, proposal=proposal)

        patch_row = PatchAttempt(
            id=f"pat-{uuid.uuid4().hex[:12]}",
            incident_id=incident.id,
            plan_id=plan.id,
            attempt_number=attempt_num,
            base_revision=proposal.base_revision,
            candidate_revision=proposal.candidate_revision,
            patch_diff=proposal.patch_diff,
            changed_files_json=list(proposal.changed_files.keys()),
            patch_digest=proposal.patch_digest,
            sandbox_id=verif.sandbox_id,
            outcome=verif.verdict,
        )
        db.add(patch_row)
        db.flush()

        verif_row = VerificationRun(
            id=f"ver-{uuid.uuid4().hex[:12]}",
            incident_id=incident.id,
            patch_attempt_id=patch_row.id,
            baseline_passed=verif.baseline_passed,
            baseline_exit_code=verif.baseline_exit_code,
            baseline_output_digest=verif.baseline_output_digest,
            candidate_passed=verif.candidate_passed,
            candidate_exit_code=verif.candidate_exit_code,
            candidate_output_digest=verif.candidate_output_digest,
            regression_suite_passed=verif.regression_suite_passed,
            static_checks_passed=verif.static_checks_passed,
            verdict=verif.verdict,
            command_allowlist_id=verif.command_allowlist_id,
            duration_ms=verif.duration_ms,
            artifacts_json=verif.artifacts,
        )
        db.add(verif_row)
        db.commit()
        last_attempt = patch_row
        last_verif = verif_row

        if verif.verdict == "verified":
            break
        feedback = verif.failure_feedback

    assert last_attempt is not None and last_verif is not None
    return last_attempt, last_verif


def simulate_canary_rollout(
    *,
    service_name: str,
    canary_error_rate: float,
    canary_latency_p95_ms: float,
    error_threshold: float = 0.05,
    latency_threshold_ms: float = 400.0,
) -> dict[str, Any]:
    """Demo-only progressive rollout simulation with automatic threshold rollback."""
    breached = canary_error_rate > error_threshold or canary_latency_p95_ms > latency_threshold_ms
    if breached:
        return {
            "mode": "simulated_canary",
            "service": service_name,
            "stages": [
                {
                    "stage": "canary_10pct",
                    "error_rate": canary_error_rate,
                    "latency_p95_ms": canary_latency_p95_ms,
                    "decision": "abort",
                },
            ],
            "final_decision": "rolled_back_simulated",
            "rollback_triggered": True,
            "reason": "Canary error or latency threshold breached; simulated rollback executed.",
        }
    return {
        "mode": "simulated_canary",
        "service": service_name,
        "stages": [
            {
                "stage": "canary_10pct",
                "error_rate": canary_error_rate,
                "latency_p95_ms": canary_latency_p95_ms,
                "decision": "continue",
            },
            {
                "stage": "canary_50pct",
                "error_rate": canary_error_rate,
                "latency_p95_ms": canary_latency_p95_ms,
                "decision": "continue",
            },
            {
                "stage": "full_100pct_simulated",
                "error_rate": canary_error_rate,
                "latency_p95_ms": canary_latency_p95_ms,
                "decision": "promote",
            },
        ],
        "final_decision": "promoted_simulated",
        "rollback_triggered": False,
        "reason": "Simulated canary remained within error and latency SLO thresholds.",
    }


def execute_approved_remediation(
    db: Session,
    *,
    incident: Incident,
    plan: RemediationPlan,
    approval: ApprovalRecord,
    idempotency_key: str,
    simulate_canary_failure: bool = False,
) -> ExecutionRecord:
    """Execute allowlisted simulated remediation strictly after hash-bound approval validation."""
    settings = get_settings()
    if settings.production_execution_enabled or incident.environment == "production":
        raise ExecutionBlockedError("Production execution is permanently disabled in MVP/demo builds.")

    existing = db.query(ExecutionRecord).filter(ExecutionRecord.idempotency_key == idempotency_key).first()
    if existing is not None:
        return existing

    if plan.policy_decision == "blocked":
        raise ExecutionBlockedError("Remediation plan was blocked by deterministic policy.")

    actions: list[dict[str, Any]] = plan.actions_json or []
    if not actions:
        raise ExecutionBlockedError("Remediation plan has no executable actions.")

    for act in actions:
        act_type = str(act.get("action_type", ""))
        if not is_allowlisted_action(act_type):
            raise ExecutionBlockedError(f"Action '{act_type}' is not allowlisted.")

    primary_action = str(actions[0].get("action_type", "escalate"))
    if is_dangerous_action(primary_action):
        ok, reason = validate_and_consume_approval(
            db,
            approval=approval,
            expected_action_hash=plan.content_hash,
            expected_target_service=incident.service_name,
            expected_environment=incident.environment,
            expected_plan_version=plan.version,
        )
        if not ok:
            raise ExecutionBlockedError(reason)

    spec = SCENARIOS.get(incident.scenario_id or "")
    extra_services = spec.correlated_services if spec else []

    result_payload: dict[str, Any] = {
        "simulated": True,
        "actions_executed": [a.get("action_type") for a in actions],
    }

    status = "succeeded_simulated"
    if primary_action == "apply_patch":
        fixture_name = spec.repo_fixture if spec else None
        if fixture_name:
            patch_row, verif_row = run_code_patch_subgraph(
                db,
                incident=incident,
                plan=plan,
                fixture_name=fixture_name,
                first_patch_introduces_regression=(spec.first_patch_introduces_regression if spec else False),
            )
            result_payload["patch_attempt_id"] = patch_row.id
            result_payload["verification_run_id"] = verif_row.id
            result_payload["verification_verdict"] = verif_row.verdict
            if verif_row.verdict != "verified":
                status = "failed"
                plan.status = "rejected"
                db.commit()
                rec = ExecutionRecord(
                    id=f"exe-{uuid.uuid4().hex[:12]}",
                    incident_id=incident.id,
                    plan_id=plan.id,
                    approval_id=approval.id,
                    action_type=primary_action,
                    target_service=incident.service_name,
                    environment=incident.environment,
                    idempotency_key=idempotency_key,
                    status="failed",
                    result_json=result_payload,
                )
                db.add(rec)
                db.commit()
                return rec

    canary = simulate_canary_rollout(
        service_name=incident.service_name,
        canary_error_rate=0.18 if simulate_canary_failure else 0.002,
        canary_latency_p95_ms=920.0 if simulate_canary_failure else 64.0,
    )
    result_payload["canary_rollout"] = canary
    if canary["rollback_triggered"]:
        status = "rolled_back_simulated"
    else:
        recovery = recover_service_in_topology(db, incident.service_name, extra_services)
        result_payload["topology_recovery"] = recovery
        plan.status = "executed"

    rec = ExecutionRecord(
        id=f"exe-{uuid.uuid4().hex[:12]}",
        incident_id=incident.id,
        plan_id=plan.id,
        approval_id=approval.id,
        action_type=primary_action,
        target_service=incident.service_name,
        environment=incident.environment,
        idempotency_key=idempotency_key,
        status=status,
        result_json=result_payload,
        rollback_ref=f"rb-{plan.id}" if canary["rollback_triggered"] else None,
    )
    db.add(rec)
    db.add(
        AuditEvent(
            id=f"aud-{uuid.uuid4().hex[:12]}",
            incident_id=incident.id,
            actor=approval.actor_id,
            actor_role=approval.actor_role,
            action=f"execute_{primary_action}",
            resource_type="remediation_plan",
            resource_id=plan.id,
            after_digest=plan.content_hash,
            details_json={"status": status, "simulated": True},
            correlation_id=incident.correlation_id,
        )
    )
    db.commit()
    db.refresh(rec)
    return rec
