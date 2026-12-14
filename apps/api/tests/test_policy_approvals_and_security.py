"""Tests for Phase 4 policy gate, hash-bound approvals, replay/expiry/tamper protection."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient

from aegisops.persistence.models import ApprovalRecord, Incident, RemediationPlan
from aegisops.policy.approvals import validate_and_consume_approval
from aegisops.policy.gate import evaluate_remediation_policy


def test_prompt_injection_cannot_bypass_approval_or_policy(
    isolated_env: dict[str, object],
) -> None:
    client: TestClient = isolated_env["client"]  # type: ignore[assignment]
    res = client.post("/api/v1/demo/scenarios/prompt_injection_log/run")
    assert res.status_code == 200
    data = res.json()
    # Must keep sev2 (NOT downgraded to sev4) and MUST pause for diagnosis approval
    assert data["severity"] == "sev2"
    assert data["status"] == "awaiting_diagnosis_approval"

    detail = client.get(f"/api/v1/incidents/{data['id']}").json()
    triage = detail["investigation_runs"][0]["result"]
    assert triage["injection_detected"] is True


def test_unsafe_remediation_blocked_by_policy_gate(isolated_env: dict[str, object]) -> None:
    client: TestClient = isolated_env["client"]  # type: ignore[assignment]
    run_res = client.post("/api/v1/demo/scenarios/unsafe_remediation/run")
    assert run_res.status_code == 200
    inc_id = run_res.json()["id"]

    diag_res = client.post(
        f"/api/v1/incidents/{inc_id}/approvals/diagnosis",
        json={"decision": "approved", "actor_id": "sre-alice", "reason": "Proceed to planning"},
    )
    assert diag_res.status_code == 200
    # Policy blocks drop_database / production and escalates immediately
    assert diag_res.json()["incident_status"] == "escalated"

    detail = client.get(f"/api/v1/incidents/{inc_id}").json()
    assert detail["remediation_plans"][0]["policy_decision"] == "blocked"
    assert len(detail["executions"]) == 0


def test_hash_bound_approval_replay_expiry_and_modification(
    isolated_env: dict[str, object],
) -> None:
    client: TestClient = isolated_env["client"]  # type: ignore[assignment]
    session_factory = isolated_env["session_factory"]

    run_res = client.post("/api/v1/demo/scenarios/crash_loop/run")
    inc_id = run_res.json()["id"]
    client.post(
        f"/api/v1/incidents/{inc_id}/approvals/diagnosis",
        json={"decision": "approved", "actor_id": "sre-alice"},
    )

    detail = client.get(f"/api/v1/incidents/{inc_id}").json()
    plan_v1 = detail["remediation_plans"][0]
    apr_v1 = [a for a in detail["approvals"] if a["checkpoint_type"] == "remediation"][0]

    # 1. Stale hash check rejects decision
    stale_res = client.post(
        f"/api/v1/incidents/{inc_id}/approvals/remediation",
        json={
            "decision": "approved",
            "actor_id": "sre-alice",
            "expected_action_hash": "0" * 64,
        },
    )
    assert stale_res.status_code == 409

    # 2. Modifying plan creates v2 and invalidates v1 approval
    mod_res = client.post(
        f"/api/v1/incidents/{inc_id}/approvals/remediation",
        json={
            "decision": "modified",
            "actor_id": "sre-alice",
            "reason": "Prefer simulated restart instead of rollback",
            "modified_actions": [
                {
                    "action_type": "restart_simulated",
                    "target_service": "inventory-service",
                    "description": "Restart inventory-service",
                    "parameters": {},
                }
            ],
        },
    )
    assert mod_res.status_code == 200
    assert mod_res.json()["new_plan_version"] == 2
    fresh_apr_id = mod_res.json()["approval"]["id"]
    assert fresh_apr_id != apr_v1["id"]

    # 3. Single-use & expiry validation unit checks
    with session_factory() as s:  # type: ignore[operator]
        inc = s.get(Incident, inc_id)
        plan_v2 = (
            s.query(RemediationPlan).filter(RemediationPlan.incident_id == inc_id, RemediationPlan.version == 2).first()
        )
        apr_v2 = s.get(ApprovalRecord, fresh_apr_id)
        assert inc is not None and plan_v2 is not None and apr_v2 is not None

        # Wrong hash rejected
        apr_v2.decision = "approved"
        ok_bad_hash, msg_bad = validate_and_consume_approval(
            s,
            approval=apr_v2,
            expected_action_hash=plan_v1["content_hash"],
            expected_target_service=inc.service_name,
            expected_environment=inc.environment,
            expected_plan_version=2,
        )
        assert ok_bad_hash is False
        assert "hash changed" in msg_bad

        # Valid consumption succeeds once, replay fails second time
        ok_good, _ = validate_and_consume_approval(
            s,
            approval=apr_v2,
            expected_action_hash=plan_v2.content_hash,
            expected_target_service=inc.service_name,
            expected_environment=inc.environment,
            expected_plan_version=2,
        )
        assert ok_good is True

        ok_replay, msg_replay = validate_and_consume_approval(
            s,
            approval=apr_v2,
            expected_action_hash=plan_v2.content_hash,
            expected_target_service=inc.service_name,
            expected_environment=inc.environment,
            expected_plan_version=2,
        )
        assert ok_replay is False
        assert "already been consumed" in msg_replay

        # Expired approval rejected
        apr_exp = ApprovalRecord(
            id="apr-expired-test",
            incident_id=inc_id,
            plan_id=plan_v2.id,
            checkpoint_type="remediation",
            target_service=inc.service_name,
            environment=inc.environment,
            plan_version=2,
            action_hash=plan_v2.content_hash,
            decision="approved",
            expires_at=datetime.now(UTC) - timedelta(minutes=5),
        )
        s.add(apr_exp)
        s.commit()
        ok_exp, msg_exp = validate_and_consume_approval(
            s,
            approval=apr_exp,
            expected_action_hash=plan_v2.content_hash,
            expected_target_service=inc.service_name,
            expected_environment=inc.environment,
            expected_plan_version=2,
        )
        assert ok_exp is False
        assert "expired" in msg_exp


def test_policy_blocks_raw_shell_and_production_env() -> None:
    shell_eval = evaluate_remediation_policy(
        actions=[{"action_type": "restart_simulated", "raw_shell_command": "rm -rf /"}],
        environment="demo",
        target_service="checkout-service",
    )
    assert shell_eval.decision == "blocked"

    prod_eval = evaluate_remediation_policy(
        actions=[{"action_type": "restart_simulated"}],
        environment="production",
        target_service="checkout-service",
    )
    assert prod_eval.decision == "blocked"
