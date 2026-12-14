"""End-to-end tests exercising all 8 demo scenarios and postmortem promotion."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient


@pytest.mark.parametrize(
    ("scenario_id", "expected_final_status"),
    [
        ("code_regression", "resolved_simulated"),
        ("database_pool_exhaustion", "resolved_simulated"),
        ("crash_loop", "resolved_simulated"),
        ("latency_spike", "resolved_simulated"),
        ("shared_dependency_failure", "resolved_simulated"),
        ("prompt_injection_log", "resolved_simulated"),
        ("unsafe_remediation", "escalated"),
        ("regression_patch", "resolved_simulated"),
    ],
)
def test_all_eight_demo_scenarios_end_to_end(
    isolated_env: dict[str, object],
    scenario_id: str,
    expected_final_status: str,
) -> None:
    client: TestClient = isolated_env["client"]  # type: ignore[assignment]

    run_res = client.post(f"/api/v1/demo/scenarios/{scenario_id}/run")
    assert run_res.status_code == 200
    inc_id = run_res.json()["id"]
    assert run_res.json()["status"] == "awaiting_diagnosis_approval"

    diag_res = client.post(
        f"/api/v1/incidents/{inc_id}/approvals/diagnosis",
        json={"decision": "approved", "actor_id": "sre-e2e", "reason": "Confirmed RCA"},
    )
    assert diag_res.status_code == 200

    if expected_final_status == "escalated":
        assert diag_res.json()["incident_status"] == "escalated"
    else:
        assert diag_res.json()["incident_status"] == "awaiting_remediation_approval"
        rem_res = client.post(
            f"/api/v1/incidents/{inc_id}/approvals/remediation",
            json={"decision": "approved", "actor_id": "sre-e2e", "reason": "Approved plan"},
        )
        assert rem_res.status_code == 200
        assert rem_res.json()["incident_status"] == expected_final_status

    detail = client.get(f"/api/v1/incidents/{inc_id}").json()
    assert detail["incident"]["status"] == expected_final_status
    assert detail["postmortem"] is not None

    if expected_final_status == "resolved_simulated":
        promote = client.post(
            f"/api/v1/incidents/{inc_id}/postmortem/review",
            json={"approved": True, "reviewer_id": "sre-lead"},
        )
        assert promote.status_code == 200
        assert promote.json()["review_status"] == "approved_for_memory"
        assert promote.json()["knowledge_document_id"] is not None
