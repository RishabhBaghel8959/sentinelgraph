from sqlalchemy.orm import Session

from sentinelgraph.models.records import AuditEvent


def record_audit_event(
    db: Session,
    *,
    actor_user_id: int | None,
    action: str,
    resource_type: str,
    resource_id: str | int | None = None,
    details: dict | None = None,
) -> AuditEvent:
    """Add a structured audit event to the caller's current database transaction."""
    event = AuditEvent(
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        details=details or {},
    )
    db.add(event)
    return event
