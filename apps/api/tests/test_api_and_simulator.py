"""Tests for Phase 1 persistence, simulator scenarios, deduplication, and API."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_scenario_catalog_and_reset(isolated_env: dict[str, object]) -> None:
    client: TestClient = isolated_env["client"]  # type: ignore[assignment]
    res = client.get("/api/v1/demo/scenarios")
    assert res.status_code == 200
    scenarios = res.json()
    ids = {s["id"] for s in scenarios}
    assert len(scenarios) >= 8
    assert {
        "code_regression",
        "database_pool_exhaustion",
        "crash_loop",
        "latency_spike",
        "shared_dependency_failure",
        "prompt_injection_log",
        "unsafe_remediation",
        "regression_patch",
    }.issubset(ids)

    reset_res = client.post("/api/v1/demo/reset")
    assert reset_res.status_code == 200
    assert reset_res.json()["status"] == "reset_complete"


def test_incident_ingestion_and_deduplication(isolated_env: dict[str, object]) -> None:
    client: TestClient = isolated_env["client"]  # type: ignore[assignment]
    payload = {
        "title": "Checkout 500 spike on /quote",
        "description": "Error rate exceeded 15%.",
        "severity": "sev1",
        "environment": "demo",
        "service_name": "checkout-service",
        "dedup_key": "alert-checkout-500-dup-test",
        "auto_investigate": False,
    }
    first = client.post("/api/v1/incidents", json=payload)
    assert first.status_code == 200
    first_data = first.json()
    assert first_data["deduplicated"] is False
    assert first_data["occurrence_count"] == 1

    second = client.post("/api/v1/incidents", json=payload)
    assert second.status_code == 200
    second_data = second.json()
    assert second_data["id"] == first_data["id"]
    assert second_data["deduplicated"] is True
    assert second_data["occurrence_count"] == 2

    listing = client.get("/api/v1/incidents?severity=sev1")
    assert listing.status_code == 200
    assert listing.json()["total"] >= 1


def test_topology_and_settings_status(isolated_env: dict[str, object]) -> None:
    client: TestClient = isolated_env["client"]  # type: ignore[assignment]
    topo = client.get("/api/v1/services/topology")
    assert topo.status_code == 200
    data = topo.json()
    assert data["simulated"] is True
    assert len(data["nodes"]) >= 7
    assert len(data["edges"]) >= 9

    cfg = client.get("/api/v1/settings/status")
    assert cfg.status_code == 200
    assert cfg.json()["production_execution_enabled"] is False
    assert cfg.json()["demo_mode"] is True
