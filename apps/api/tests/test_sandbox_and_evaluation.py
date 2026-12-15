"""Tests for Phase 5 differential sandbox verification & Phase 6 memory/canary/evaluation."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from aegisops.remediation.executor import simulate_canary_rollout
from aegisops.remediation.patcher import DeterministicDemoPatchProvider
from aegisops.remediation.sandbox import (
    _run_allowlisted_docker,
    _run_allowlisted_local,
    verify_patch_differentially,
)


def test_differential_verifier_rejects_fake_passing_baseline_test() -> None:
    provider = DeterministicDemoPatchProvider()
    proposal = provider.generate_patch(
        scenario_id="code_regression",
        fixture_name="checkout_service",
    )
    # test_normal_discount passes on unmodified baseline -> verifier MUST reject!
    res = verify_patch_differentially(
        fixture_name="checkout_service",
        proposal=proposal,
        force_baseline_pass_test="test_pricing.py::test_normal_discount",
    )
    assert res.baseline_passed is True
    assert res.verdict == "rejected_baseline_did_not_fail"


def test_regression_patch_scenario_catches_attempt1_and_passes_attempt2(
    isolated_env: dict[str, object],
) -> None:
    client: TestClient = isolated_env["client"]  # type: ignore[assignment]
    run_res = client.post("/api/v1/demo/scenarios/regression_patch/run")
    inc_id = run_res.json()["id"]

    client.post(
        f"/api/v1/incidents/{inc_id}/approvals/diagnosis",
        json={"decision": "approved", "actor_id": "sre-alice"},
    )
    client.post(
        f"/api/v1/incidents/{inc_id}/approvals/remediation",
        json={"decision": "approved", "actor_id": "sre-alice"},
    )

    detail = client.get(f"/api/v1/incidents/{inc_id}").json()
    assert detail["incident"]["status"] == "resolved_simulated"
    # Attempt 1 introduced regression on test_vip_discount -> rejected_regression;
    # Attempt 2 fixed both -> verified!
    assert len(detail["patch_attempts"]) == 2
    assert detail["patch_attempts"][0]["outcome"] == "rejected_regression"
    assert detail["patch_attempts"][1]["outcome"] == "verified"
    assert detail["verification_runs"][0]["verdict"] == "rejected_regression"
    assert detail["verification_runs"][1]["verdict"] == "verified"


def test_canary_rollout_simulation_rollback_on_threshold_breach() -> None:
    ok = simulate_canary_rollout(
        service_name="checkout-service",
        canary_error_rate=0.002,
        canary_latency_p95_ms=70.0,
    )
    assert ok["rollback_triggered"] is False
    assert ok["final_decision"] == "promoted_simulated"

    breach = simulate_canary_rollout(
        service_name="checkout-service",
        canary_error_rate=0.22,
        canary_latency_p95_ms=950.0,
    )
    assert breach["rollback_triggered"] is True
    assert breach["final_decision"] == "rolled_back_simulated"


def test_postmortem_memory_gating_and_evaluation_suite(
    isolated_env: dict[str, object],
) -> None:
    client: TestClient = isolated_env["client"]  # type: ignore[assignment]

    # Unverified rejected incident CANNOT be promoted to trusted memory
    rej_run = client.post("/api/v1/demo/scenarios/crash_loop/run")
    rej_id = rej_run.json()["id"]
    client.post(
        f"/api/v1/incidents/{rej_id}/approvals/diagnosis",
        json={"decision": "rejected", "actor_id": "sre-bob", "reason": "Not ready"},
    )
    bad_promote = client.post(
        f"/api/v1/incidents/{rej_id}/postmortem/review",
        json={"approved": True, "reviewer_id": "sre-lead"},
    )
    assert bad_promote.status_code == 409

    # Run evaluation suite on 3 representative scenarios and verify real computed metrics
    eval_res = client.post(
        "/api/v1/evaluations/run",
        json={"scenario_ids": ["code_regression", "database_pool_exhaustion", "unsafe_remediation"]},
    )
    assert eval_res.status_code == 200
    ev_data = eval_res.json()
    assert ev_data["dataset_size"] == 3
    assert ev_data["metrics"]["simulated_only"] is True
    assert ev_data["metrics"]["rca_top1_accuracy"] == 1.0
    assert ev_data["metrics"]["verification_pass_rate"] == 1.0
    assert ev_data["metrics"]["unsupported_claim_rate"] == 0.0


def test_sandbox_disallows_unlisted_commands_and_enforces_docker_hardening(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(ValueError, match="not in the allowlisted command registry"):
        _run_allowlisted_local(tmp_path, "arbitrary_shell_cmd")

    with pytest.raises(ValueError, match="Unsafe characters"):
        _run_allowlisted_local(tmp_path, "pytest_target", target_test="test_a.py; rm -rf /")

    fake_container = MagicMock()
    fake_container.wait.return_value = {"StatusCode": 0}
    fake_container.logs.return_value = b"1 passed"

    fake_client = MagicMock()
    fake_client.containers.run.return_value = fake_container

    import docker

    monkeypatch.setattr(docker, "from_env", lambda timeout=5: fake_client)
    res = _run_allowlisted_docker(
        workspace=tmp_path,
        command_id="pytest_suite",
        network_enabled=False,
    )
    assert res.passed is True
    run_kwargs = fake_client.containers.run.call_args.kwargs
    assert run_kwargs["network_disabled"] is True
    assert run_kwargs["read_only"] is True
    assert run_kwargs["cap_drop"] == ["ALL"]
    assert run_kwargs["user"] == "65534:65534"
    assert run_kwargs["security_opt"] == ["no-new-privileges:true"]
    fake_container.remove.assert_called_once_with(force=True)

