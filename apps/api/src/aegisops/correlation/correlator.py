"""Explainable cross-service incident correlation and blast radius analysis."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy.orm import Session

from aegisops.persistence.models import EvidenceItem, Incident, ServiceEdge, ServiceNode


@dataclass(frozen=True)
class CorrelatedIncidentSignal:
    related_incident_id: str
    related_service: str
    correlation_score: float
    shared_cause_likely: bool
    contributing_signals: list[str]
    explanation: str


def compute_blast_radius(db: Session, service_name: str) -> dict[str, object]:
    """Traverse upstream callers (who depends on service_name) and downstream dependencies."""
    edges = db.query(ServiceEdge).all()
    nodes = {n.id: n for n in db.query(ServiceNode).all()}

    upstream_map: dict[str, list[str]] = {}
    downstream_map: dict[str, list[str]] = {}
    for edge in edges:
        downstream_map.setdefault(edge.source_service, []).append(edge.target_service)
        upstream_map.setdefault(edge.target_service, []).append(edge.source_service)

    def _bfs(start: str, adj: dict[str, list[str]]) -> list[str]:
        visited: list[str] = []
        seen = {start}
        queue: deque[str] = deque([start])
        while queue:
            curr = queue.popleft()
            for nxt in adj.get(curr, []):
                if nxt not in seen:
                    seen.add(nxt)
                    visited.append(nxt)
                    queue.append(nxt)
        return visited

    impacted_callers = _bfs(service_name, upstream_map)
    dependencies = _bfs(service_name, downstream_map)
    tier1_count = sum(
        1 for svc in [service_name, *impacted_callers] if nodes.get(svc) and nodes[svc].criticality == "tier1"
    )
    return {
        "root_service": service_name,
        "upstream_impacted_services": impacted_callers,
        "downstream_dependencies": dependencies,
        "fan_out": len(impacted_callers),
        "tier1_services_in_blast_radius": tier1_count,
    }


def correlate_incident(db: Session, incident: Incident) -> dict[str, object]:
    """Correlate an incident with nearby incidents and dependency topology.

    Crucially, timestamp overlap alone never triggers `shared_cause_likely=True`.
    """
    blast = compute_blast_radius(db, incident.service_name)
    edges = db.query(ServiceEdge).all()
    deps_by_service: dict[str, set[str]] = {}
    for edge in edges:
        deps_by_service.setdefault(edge.source_service, set()).add(edge.target_service)

    current_deps = deps_by_service.get(incident.service_name, set()) | {incident.service_name}
    current_evidence = db.query(EvidenceItem).filter(EvidenceItem.incident_id == incident.id).all()
    current_traces = {
        str(ev.metadata_json.get("trace_id")) for ev in current_evidence if ev.metadata_json.get("trace_id")
    }
    current_tokens = set(incident.title.lower().split()) | set(incident.description.lower().split())

    window_start = incident.created_at - timedelta(minutes=30)
    window_end = incident.created_at + timedelta(minutes=30)
    others = (
        db.query(Incident)
        .filter(Incident.id != incident.id)
        .filter(Incident.created_at >= window_start)
        .filter(Incident.created_at <= window_end)
        .all()
    )

    correlated: list[dict[str, object]] = []
    for other in others:
        signals: list[str] = ["time_window_overlap_30m"]
        score = 0.15  # Time overlap alone is weak and never enough

        other_deps = deps_by_service.get(other.service_name, set()) | {other.service_name}
        shared_deps = sorted(current_deps & other_deps)
        if shared_deps:
            signals.append(f"shared_dependency:{','.join(shared_deps)}")
            score += 0.35

        other_ev = db.query(EvidenceItem).filter(EvidenceItem.incident_id == other.id).all()
        other_traces = {str(ev.metadata_json.get("trace_id")) for ev in other_ev if ev.metadata_json.get("trace_id")}
        if current_traces & other_traces:
            signals.append("shared_trace_id")
            score += 0.30

        other_tokens = set(other.title.lower().split()) | set(other.description.lower().split())
        overlap_terms = {t for t in (current_tokens & other_tokens) if len(t) > 5}
        if len(overlap_terms) >= 2:
            signals.append("similar_error_signature")
            score += 0.20

        capped_score = round(min(1.0, score), 3)
        # Never infer shared cause from timestamp overlap alone (requires >=1 structural/trace signal)
        shared_likely = len(signals) > 1 and capped_score >= 0.50
        correlated.append(
            {
                "related_incident_id": other.id,
                "related_service": other.service_name,
                "correlation_score": capped_score,
                "shared_cause_likely": shared_likely,
                "contributing_signals": signals,
                "explanation": (
                    f"Correlated via {', '.join(signals)}."
                    if shared_likely
                    else "Timestamp overlap only; insufficient structural evidence for shared cause."
                ),
            }
        )

    return {
        "blast_radius": blast,
        "correlated_incidents": correlated,
    }
