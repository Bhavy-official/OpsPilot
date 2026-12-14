"""Simulator state manager and topology seeding."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from aegisops.persistence.models import (
    ScenarioDefinition,
    ServiceEdge,
    ServiceNode,
)
from aegisops.simulator.catalog import SCENARIOS, TOPOLOGY_EDGES, TOPOLOGY_NODES, ScenarioSpec


def seed_topology_and_scenarios(db: Session) -> None:
    """Ensure baseline topology nodes, edges, and scenarios exist in the database."""
    for node_spec in TOPOLOGY_NODES:
        existing = db.get(ServiceNode, node_spec["id"])
        if existing is None:
            db.add(
                ServiceNode(
                    id=node_spec["id"],
                    environment="demo",
                    owner_team=node_spec["owner_team"],
                    criticality=node_spec["criticality"],
                    health_status="healthy",
                    error_rate=node_spec["baseline_error_rate"],
                    latency_p95_ms=node_spec["baseline_latency_p95_ms"],
                    current_version=node_spec["current_version"],
                    metadata_json={"simulated": True},
                )
            )
    db.flush()

    existing_edges = {(e.source_service, e.target_service, e.relationship_type) for e in db.query(ServiceEdge).all()}
    for src, dst, rel in TOPOLOGY_EDGES:
        if (src, dst, rel) not in existing_edges:
            db.add(
                ServiceEdge(
                    id=f"edge-{uuid.uuid4().hex[:10]}",
                    source_service=src,
                    target_service=dst,
                    relationship_type=rel,
                    metadata_json={"simulated": True},
                )
            )

    for spec in SCENARIOS.values():
        existing_scen = db.get(ScenarioDefinition, spec.id)
        payload = {
            "logs": spec.logs,
            "metrics": spec.metrics,
            "deployments": spec.deployments,
            "recommended_action": spec.recommended_action,
            "repo_fixture": spec.repo_fixture,
            "correlated_services": spec.correlated_services,
        }
        if existing_scen is None:
            db.add(
                ScenarioDefinition(
                    id=spec.id,
                    version=spec.version,
                    title=spec.title,
                    category=spec.category,
                    severity=spec.severity,
                    service_name=spec.service_name,
                    description=spec.description,
                    expected_root_cause_class=spec.expected_root_cause_class,
                    allowed_remediation_class=spec.allowed_remediation_class,
                    exercises_branch=spec.exercises_branch,
                    definition_json=payload,
                )
            )
        else:
            existing_scen.title = spec.title
            existing_scen.description = spec.description
            existing_scen.definition_json = payload

    db.commit()


def apply_scenario_failure_to_topology(db: Session, spec: ScenarioSpec) -> None:
    """Update simulated service nodes to reflect an active failure."""
    target = db.get(ServiceNode, spec.service_name)
    if target is not None:
        target.health_status = "down" if spec.severity == "sev1" else "degraded"
        target.error_rate = float(spec.metrics.get("error_rate_current", 0.2))
        target.latency_p95_ms = float(spec.metrics.get("latency_p95_current_ms", 500.0))
        target.updated_at = datetime.now(UTC)

    for dep_svc in spec.correlated_services:
        node = db.get(ServiceNode, dep_svc)
        if node is not None:
            node.health_status = "degraded"
            node.error_rate = max(node.error_rate, 0.18)
            node.latency_p95_ms = max(node.latency_p95_ms, 850.0)
            node.updated_at = datetime.now(UTC)
    db.commit()


def recover_service_in_topology(
    db: Session, service_name: str, extra_services: list[str] | None = None
) -> dict[str, object]:
    """Restore simulated service metrics to healthy baseline."""
    baseline_map = {n["id"]: n for n in TOPOLOGY_NODES}
    affected = [service_name] + (extra_services or [])
    recovered_nodes: list[dict[str, object]] = []

    for svc in affected:
        node = db.get(ServiceNode, svc)
        base = baseline_map.get(svc)
        if node is not None and base is not None:
            node.health_status = "healthy"
            node.error_rate = float(base["baseline_error_rate"])
            node.latency_p95_ms = float(base["baseline_latency_p95_ms"])
            node.updated_at = datetime.now(UTC)
            recovered_nodes.append(
                {
                    "service": svc,
                    "health_status": node.health_status,
                    "error_rate": node.error_rate,
                    "latency_p95_ms": node.latency_p95_ms,
                }
            )
    db.commit()
    return {"recovered_services": recovered_nodes, "healthy": True}


def reset_simulator_topology(db: Session) -> None:
    """Reset all simulated services back to clean baseline health."""
    seed_topology_and_scenarios(db)
    for node_spec in TOPOLOGY_NODES:
        node = db.get(ServiceNode, node_spec["id"])
        if node is not None:
            node.health_status = "healthy"
            node.error_rate = float(node_spec["baseline_error_rate"])
            node.latency_p95_ms = float(node_spec["baseline_latency_p95_ms"])
            node.current_version = str(node_spec["current_version"])
            node.updated_at = datetime.now(UTC)
    db.commit()
