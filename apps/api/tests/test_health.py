"""Health and safety configuration tests."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from aegisops.config import Settings
from aegisops.main import create_app


def test_health_endpoint_reports_safe_demo_defaults() -> None:
    app = create_app()
    client = TestClient(app)
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "aegisops-api"
    assert payload["demo_mode"] is True
    assert payload["production_execution_enabled"] is False
    assert "X-Correlation-ID" in response.headers


def test_production_execution_cannot_be_enabled_in_mvp() -> None:
    with pytest.raises(ValueError, match="PRODUCTION_EXECUTION_ENABLED"):
        Settings(production_execution_enabled=True)
