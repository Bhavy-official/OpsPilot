"""Canonical payload hashing and hash-bound single-use approval validation."""

from __future__ import annotations

import hashlib
import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.orm import Session

from aegisops.config import get_settings
from aegisops.persistence.models import ApprovalRecord, AuditEvent, RemediationPlan


def compute_canonical_hash(payload: dict[str, Any]) -> str:
    """Deterministic SHA-256 hash over canonical JSON representation."""
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def compute_plan_content_hash(
    *,
    incident_id: str,
    version: int,
    target_service: str,
    environment: str,
    actions: list[dict[str, Any]],
) -> str:
    return compute_canonical_hash(
        {
            "incident_id": incident_id,
            "version": version,
            "target_service": target_service,
            "environment": environment,
            "actions": actions,
        }
    )


def create_approval_checkpoint(
    db: Session,
    *,
    incident_id: str,
    checkpoint_type: str,
    target_service: str,
    environment: str,
    action_hash: str,
    plan_id: str | None = None,
    plan_version: int = 1,
    ttl_minutes: int | None = None,
) -> ApprovalRecord:
    ttl = ttl_minutes or get_settings().approval_ttl_minutes
    record = ApprovalRecord(
        id=f"apr-{uuid.uuid4().hex[:12]}",
        incident_id=incident_id,
        plan_id=plan_id,
        checkpoint_type=checkpoint_type,
        target_service=target_service,
        environment=environment,
        plan_version=plan_version,
        action_hash=action_hash,
        actor_id="pending",
        actor_role="operator",
        decision="pending",
        reason="",
        consumed=False,
        expires_at=datetime.now(UTC) + timedelta(minutes=ttl),
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record


def validate_and_consume_approval(
    db: Session,
    *,
    approval: ApprovalRecord,
    expected_action_hash: str,
    expected_target_service: str,
    expected_environment: str,
    expected_plan_version: int,
) -> tuple[bool, str]:
    """Validate single-use hash-bound approval; consume it atomically if valid."""
    now = datetime.now(UTC)
    expires_at = approval.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=UTC)

    if approval.consumed:
        return False, "Approval has already been consumed (replay blocked)."
    if approval.decision != "approved":
        return False, f"Approval decision is '{approval.decision}', not 'approved'."
    if expires_at <= now:
        approval.decision = "expired"
        db.commit()
        return False, "Approval token has expired."
    if approval.action_hash != expected_action_hash:
        return False, "Stale approval: plan/action payload hash changed after approval."
    if approval.target_service != expected_target_service:
        return False, "Target service mismatch against approval record."
    if approval.environment != expected_environment:
        return False, "Environment mismatch against approval record."
    if approval.plan_version != expected_plan_version:
        return False, "Plan version mismatch (modified plan requires fresh approval)."

    approval.consumed = True
    db.add(
        AuditEvent(
            id=f"aud-{uuid.uuid4().hex[:12]}",
            incident_id=approval.incident_id,
            actor=approval.actor_id,
            actor_role=approval.actor_role,
            action="approval_consumed",
            resource_type="approval_record",
            resource_id=approval.id,
            after_digest=approval.action_hash,
            details_json={"checkpoint_type": approval.checkpoint_type},
            correlation_id=approval.incident_id,
        )
    )
    db.commit()
    return True, "ok"


def invalidate_pending_approvals_for_plan(db: Session, plan: RemediationPlan) -> None:
    pending = (
        db.query(ApprovalRecord)
        .filter(ApprovalRecord.incident_id == plan.incident_id)
        .filter(ApprovalRecord.checkpoint_type == "remediation")
        .filter(ApprovalRecord.decision == "pending")
        .all()
    )
    for rec in pending:
        rec.decision = "expired"
        rec.reason = "Superseded by newer plan version."
    db.commit()
