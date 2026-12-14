"""Structured post-mortems and review-gated trusted memory ingestion."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from aegisops.agents.workers import run_scribe
from aegisops.persistence.models import (
    AuditEvent,
    Claim,
    ExecutionRecord,
    Incident,
    Postmortem,
    VerificationRun,
)
from aegisops.retrieval.hybrid_search import ingest_knowledge_document


def generate_or_update_postmortem(db: Session, incident: Incident) -> Postmortem:
    """Create or update a structured post-mortem separating verified facts from hypotheses."""
    claims = db.query(Claim).filter(Claim.incident_id == incident.id).all()
    verifs = db.query(VerificationRun).filter(VerificationRun.incident_id == incident.id).all()
    execs = db.query(ExecutionRecord).filter(ExecutionRecord.incident_id == incident.id).all()

    confirmed_facts: list[str] = []
    hypotheses: list[str] = []
    for c in claims:
        if c.claim_type in ("observation", "confirmed_cause") and c.evidence_ids_json:
            confirmed_facts.append(f"{c.claim_text} [evidence: {', '.join(c.evidence_ids_json)}]")
        else:
            hypotheses.append(c.claim_text)

    for v in verifs:
        confirmed_facts.append(
            f"Differential verification ({v.verdict}): baseline_passed={v.baseline_passed}, "
            f"candidate_passed={v.candidate_passed}, suite_passed={v.regression_suite_passed}"
        )
    for e in execs:
        confirmed_facts.append(f"Simulated execution ({e.action_type}): status={e.status}")

    unresolved: list[str] = []
    if incident.status not in ("resolved_simulated", "closed"):
        unresolved.append(f"Incident ended in state '{incident.status}'; requires follow-up.")

    verif_status = (
        "verified_recovered"
        if incident.status == "resolved_simulated"
        else ("blocked_or_rejected" if incident.status in ("rejected", "escalated") else "unverified")
    )

    scribe_out = run_scribe(
        db,
        incident,
        verification_status=verif_status,
        confirmed_facts=confirmed_facts,
        hypotheses=hypotheses,
        unresolved_issues=unresolved,
    )

    existing = db.query(Postmortem).filter(Postmortem.incident_id == incident.id).first()
    if existing is None:
        pm = Postmortem(
            id=f"pm-{uuid.uuid4().hex[:12]}",
            incident_id=incident.id,
            summary=scribe_out.summary,
            confirmed_facts_json=scribe_out.confirmed_facts,
            hypotheses_json=scribe_out.hypotheses,
            operator_decisions_json=scribe_out.operator_decisions,
            unresolved_issues_json=scribe_out.unresolved_issues,
            action_items_json=scribe_out.action_items,
            verification_status=scribe_out.verification_status,
            review_status="pending_review",
        )
        db.add(pm)
    else:
        pm = existing
        pm.summary = scribe_out.summary
        pm.confirmed_facts_json = scribe_out.confirmed_facts
        pm.hypotheses_json = scribe_out.hypotheses
        pm.operator_decisions_json = scribe_out.operator_decisions
        pm.unresolved_issues_json = scribe_out.unresolved_issues
        pm.action_items_json = scribe_out.action_items
        pm.verification_status = scribe_out.verification_status

    db.commit()
    db.refresh(pm)
    return pm


def review_and_promote_postmortem(
    db: Session,
    *,
    postmortem: Postmortem,
    incident: Incident,
    approved: bool,
    reviewer_id: str,
) -> tuple[Postmortem, str | None]:
    """Only human-reviewed, verified post-mortems may enter the trusted knowledge index."""
    if approved and postmortem.verification_status != "verified_recovered":
        raise ValueError("Cannot promote an unverified post-mortem into the trusted knowledge index.")

    postmortem.reviewed_by = reviewer_id
    postmortem.reviewed_at = datetime.now(UTC)

    doc_id: str | None = None
    if approved:
        postmortem.review_status = "approved_for_memory"
        content = (
            f"Summary: {postmortem.summary}\n"
            f"Confirmed Facts: {'; '.join(postmortem.confirmed_facts_json)}\n"
            f"Operator Decisions: {'; '.join(postmortem.operator_decisions_json)}\n"
            f"Action Items: {'; '.join(postmortem.action_items_json)}"
        )
        doc = ingest_knowledge_document(
            db,
            doc_id=f"kpm-{incident.id}",
            title=f"Verified Postmortem: {incident.title}",
            source_type="verified_postmortem",
            source_ref=f"postmortems/{incident.id}",
            content=content,
            approved_by=reviewer_id,
        )
        doc_id = doc.id
    else:
        postmortem.review_status = "rejected"

    db.add(
        AuditEvent(
            id=f"aud-{uuid.uuid4().hex[:12]}",
            incident_id=incident.id,
            actor=reviewer_id,
            actor_role="operator",
            action="review_postmortem_memory",
            resource_type="postmortem",
            resource_id=postmortem.id,
            details_json={"approved": approved, "knowledge_doc_id": doc_id},
            correlation_id=incident.correlation_id,
        )
    )
    db.commit()
    db.refresh(postmortem)
    return postmortem, doc_id
