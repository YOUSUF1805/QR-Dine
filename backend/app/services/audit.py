from sqlalchemy.orm import Session

from ..models import AuditLog


def log_audit(
    db: Session,
    entity: str,
    entity_id: int,
    action: str,
    actor: str,
    old_status: str | None = None,
    new_status: str | None = None,
    details: str | None = None,
) -> AuditLog:
    entry = AuditLog(
        entity=entity,
        entity_id=entity_id,
        action=action,
        old_status=old_status,
        new_status=new_status,
        actor=actor,
        details=details,
    )
    db.add(entry)
    return entry
