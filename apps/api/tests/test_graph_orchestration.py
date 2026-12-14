"""Tests for Phase 2 LangGraph orchestration, interrupts, process restart, and SSE."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from aegisops.orchestration.graph import (
    build_checkpointer,
    compile_incident_graph,
    resume_graph_with_decision,
    run_graph_until_interrupt,
)
from aegisops.persistence.models import Incident


def test_full_scenario_with_interrupt_process_restart_and_recovery(
    isolated_env: dict[str, object],
) -> None:
    client: TestClient = isolated_env["client"]  # type: ignore[assignment]
    db_url = str(isolated_env["db_url"])
    ckpt_file: Path = isolated_env["ckpt_file"]  # type: ignore[assignment]
    session_factory = isolated_env["session_factory"]

    # 1. Start code_regression scenario until diagnosis interrupt
    run_res = client.post("/api/v1/demo/scenarios/code_regression/run")
    assert run_res.status_code == 200
    inc_id = run_res.json()["id"]
    assert run_res.json()["status"] == "awaiting_diagnosis_approval"

    detail = client.get(f"/api/v1/incidents/{inc_id}").json()
    assert len(detail["investigation_runs"]) >= 4  # triage + 3 parallel investigators
    assert len(detail["evidence"]) >= 3
    assert len(detail["claims"]) >= 2
    assert all(c["evidence_ids"] for c in detail["claims"])

    # 2. Simulate process restart: build a brand new checkpointer & graph instance from disk
    restarted_graph = compile_incident_graph(checkpointer=build_checkpointer(str(ckpt_file)))
    with session_factory() as s:  # type: ignore[operator]
        inc = s.get(Incident, inc_id)
        assert inc is not None
        thread_id = inc.thread_id

    # Approve diagnosis via API or restarted graph resume
    diag_res = client.post(
        f"/api/v1/incidents/{inc_id}/approvals/diagnosis",
        json={"decision": "approved", "actor_id": "sre-alice", "reason": "Evidence confirmed"},
    )
    assert diag_res.status_code == 200
    assert diag_res.json()["incident_status"] == "awaiting_remediation_approval"

    # Verify plan & risk breakdown exist before remediation approval
    rem = client.get(f"/api/v1/incidents/{inc_id}/remediation").json()
    assert len(rem["plans"]) == 1
    plan = rem["plans"][0]
    assert plan["policy_decision"] == "requires_approval"
    assert len(plan["risk_breakdown"]["factors"]) >= 5

    # 3. Approve remediation and resume using restarted graph directly to prove checkpoint durability
    with session_factory() as s:  # type: ignore[operator]
        from aegisops.persistence.models import ApprovalRecord

        apr = (
            s.query(ApprovalRecord)
            .filter(ApprovalRecord.incident_id == inc_id)
            .filter(ApprovalRecord.checkpoint_type == "remediation")
            .first()
        )
        assert apr is not None
        apr.decision = "approved"
        apr.actor_id = "sre-alice"
        apr.reason = "Approved patch and verification"
        s.commit()
        apr_id = apr.id

    resume_graph_with_decision(
        restarted_graph,
        thread_id=thread_id,
        decision_payload={"decision": "approved", "actor_id": "sre-alice", "approval_id": apr_id},
        database_url=db_url,
    )

    final_detail = client.get(f"/api/v1/incidents/{inc_id}").json()
    assert final_detail["incident"]["status"] == "resolved_simulated"
    assert len(final_detail["patch_attempts"]) == 1
    assert len(final_detail["verification_runs"]) == 1
    verif = final_detail["verification_runs"][0]
    assert verif["baseline_passed"] is False
    assert verif["candidate_passed"] is True
    assert verif["regression_suite_passed"] is True
    assert verif["verdict"] == "verified"
    assert final_detail["postmortem"] is not None

    # 4. Verify SSE endpoint emits persisted events
    sse_res = client.get(f"/api/v1/incidents/{inc_id}/stream?once=true")
    assert sse_res.status_code == 200
    assert "node_completed" in sse_res.text


def test_diagnosis_rejection_stops_without_execution(isolated_env: dict[str, object]) -> None:
    client: TestClient = isolated_env["client"]  # type: ignore[assignment]
    run_res = client.post("/api/v1/demo/scenarios/crash_loop/run")
    assert run_res.status_code == 200
    inc_id = run_res.json()["id"]

    rej = client.post(
        f"/api/v1/incidents/{inc_id}/approvals/diagnosis",
        json={"decision": "rejected", "actor_id": "sre-bob", "reason": "False alarm"},
    )
    assert rej.status_code == 200
    assert rej.json()["incident_status"] == "rejected"

    detail = client.get(f"/api/v1/incidents/{inc_id}").json()
    assert len(detail["executions"]) == 0
    assert len(detail["remediation_plans"]) == 0
    assert detail["postmortem"] is not None


def test_critic_loop_bounded_exhaustion(isolated_env: dict[str, object]) -> None:
    from aegisops.agents.contracts import RcaOutput, StructuredClaimInput
    from aegisops.agents.workers import run_critic

    # Claim with NO evidence_ids triggers revise, then stops at max_rca_revisions
    empty_rca = RcaOutput(
        revision=1,
        ranked_hypotheses=[],
        causal_chain=[],
        claims=[
            StructuredClaimInput(
                claim_id="c1",
                claim_text="Unsubstantiated guess",
                claim_type="hypothesis",
                evidence_ids=[],
                source_type="synthesis",
                confidence=0.2,
                verification_status="unsupported",
            ),
            StructuredClaimInput(
                claim_id="c2",
                claim_text="Second guess",
                claim_type="hypothesis",
                evidence_ids=[],
                source_type="synthesis",
                confidence=0.2,
                verification_status="unsupported",
            ),
        ],
        unknowns=["Everything"],
        overall_confidence=0.2,
    )
    c1 = run_critic(
        empty_rca,
        investigation_round=1,
        max_investigation_rounds=2,
        rca_revision=1,
        max_rca_revisions=2,
    )
    assert c1.decision == "revise"

    c2 = run_critic(
        empty_rca,
        investigation_round=2,
        max_investigation_rounds=2,
        rca_revision=2,
        max_rca_revisions=2,
    )
    assert c2.decision == "reject"
    assert run_graph_until_interrupt is not None
