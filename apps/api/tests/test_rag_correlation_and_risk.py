"""Tests for Phase 3 Hybrid RAG, trust isolation, correlation, and risk scoring."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from fastapi.testclient import TestClient

from aegisops.correlation.correlator import correlate_incident
from aegisops.persistence.models import Incident
from aegisops.policy.risk import compute_risk_score
from aegisops.retrieval.embedder import DisabledEmbedder
from aegisops.retrieval.hybrid_search import hybrid_search, ingest_knowledge_document


def test_hybrid_search_and_untrusted_isolation(isolated_env: dict[str, object]) -> None:
    client: TestClient = isolated_env["client"]  # type: ignore[assignment]
    session_factory = isolated_env["session_factory"]

    res = client.post(
        "/api/v1/knowledge/search",
        json={"query": "drop_database postgres index", "top_k": 5, "include_untrusted": False},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["mode"] == "hybrid"
    assert all(h["trust_status"] == "trusted" for h in data["hits"])
    assert not any(h["document_id"] == "note-unverified-drop-db" for h in data["hits"])

    # Verify degraded keyword-only mode works when embedder is unavailable
    with session_factory() as s:  # type: ignore[operator]
        ingest_knowledge_document(
            s,
            title="Unreviewed Note Should Stay Untrusted",
            source_type="unverified_note",
            source_ref="notes/test-unverified",
            content="Temporary unreviewed hypothesis about checkout pricing.",
            approved_by="someone",  # Even if caller passes approved_by, unverified_note stays untrusted!
        )
        degraded = hybrid_search(
            s,
            query="pricing division zero checkout",
            top_k=3,
            include_untrusted=False,
            embedder=DisabledEmbedder(),
        )
        assert degraded.mode == "keyword_only_degraded"
        assert degraded.degraded_reason is not None
        assert len(degraded.hits) >= 1
        assert all(h.trust_status == "trusted" for h in degraded.hits)


def test_correlation_never_infers_shared_cause_from_time_alone(
    isolated_env: dict[str, object],
) -> None:
    session_factory = isolated_env["session_factory"]
    now = datetime.now(UTC)

    with session_factory() as s:  # type: ignore[operator]
        # Two services with NO shared dependency edge in our topology:
        # payment-gateway vs redis-cache
        inc_a = Incident(
            id=f"inc-{uuid.uuid4().hex[:8]}",
            title="Payment TLS stall",
            description="TLS timeout spike",
            severity="sev2",
            status="ingested",
            environment="demo",
            service_name="payment-gateway",
            dedup_key="k-a",
            correlation_id="c-a",
            thread_id="t-a",
            created_at=now,
        )
        inc_b = Incident(
            id=f"inc-{uuid.uuid4().hex[:8]}",
            title="Redis eviction warning",
            description="Cache memory high",
            severity="sev3",
            status="ingested",
            environment="demo",
            service_name="redis-cache",
            dedup_key="k-b",
            correlation_id="c-b",
            thread_id="t-b",
            created_at=now,
        )
        s.add_all([inc_a, inc_b])
        s.commit()

        corr_unrelated = correlate_incident(s, inc_a)
        matches_b = [
            c
            for c in corr_unrelated["correlated_incidents"]
            if c["related_incident_id"] == inc_b.id  # type: ignore[index]
        ]
        assert len(matches_b) == 1
        assert matches_b[0]["shared_cause_likely"] is False
        assert matches_b[0]["correlation_score"] <= 0.2

        # Now add an incident sharing postgres-primary dependency
        inc_c = Incident(
            id=f"inc-{uuid.uuid4().hex[:8]}",
            title="Checkout DB query failure",
            description="postgres-primary query failure",
            severity="sev1",
            status="ingested",
            environment="demo",
            service_name="checkout-service",
            dedup_key="k-c",
            correlation_id="c-c",
            thread_id="t-c",
            created_at=now,
        )
        inc_d = Incident(
            id=f"inc-{uuid.uuid4().hex[:8]}",
            title="Order DB query failure",
            description="postgres-primary query failure",
            severity="sev1",
            status="ingested",
            environment="demo",
            service_name="order-service",
            dedup_key="k-d",
            correlation_id="c-d",
            thread_id="t-d",
            created_at=now,
        )
        s.add_all([inc_c, inc_d])
        s.commit()

        corr_shared = correlate_incident(s, inc_c)
        matches_d = [
            c
            for c in corr_shared["correlated_incidents"]
            if c["related_incident_id"] == inc_d.id  # type: ignore[index]
        ]
        assert len(matches_d) == 1
        assert matches_d[0]["shared_cause_likely"] is True
        assert any("shared_dependency" in sig for sig in matches_d[0]["contributing_signals"])


def test_deterministic_risk_scoring_boundaries() -> None:
    low = compute_risk_score(
        actions=[{"action_type": "inspect"}],
        environment="demo",
        fan_out=0,
        tier1_count=0,
        has_rollback=True,
        evidence_confidence=0.95,
        verification_passed=True,
    )
    high = compute_risk_score(
        actions=[{"action_type": "apply_patch"}],
        environment="production",
        fan_out=5,
        tier1_count=3,
        has_rollback=False,
        evidence_confidence=0.45,
        verification_passed=False,
        involves_schema_change=True,
    )
    assert low.score < 0.25
    assert low.level == "low"
    assert high.score >= 0.75
    assert high.level == "critical"
    assert len(high.factors) == 7
