import asyncio
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from .config import settings
from .database import SessionLocal
from .models import TableSession, utcnow
from .services.audit import log_audit
from .services.session_serializer import assign_least_busy_server, close_and_reset_table
from .ws_manager import ws_manager


def _as_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


async def check_session_timeouts_once(db: Session) -> dict[str, int]:
    """Run one sweep for 2-min confirmation timeout and 20-min idle expiry."""
    now = utcnow()
    reassigned = 0
    expired = 0

    pending = (
        db.query(TableSession)
        .filter(TableSession.status == "PENDING_CONFIRMATION", TableSession.timeout_alerted.is_(False))
        .all()
    )
    for sess in pending:
        if now - _as_utc(sess.opened_at) >= timedelta(seconds=settings.CONFIRM_TIMEOUT_SECONDS):
            old_server_id = sess.server_id
            next_server = assign_least_busy_server(db, exclude_staff_id=old_server_id)
            if next_server:
                sess.server_id = next_server.id
            sess.timeout_alerted = True
            log_audit(
                db,
                entity="table_sessions",
                entity_id=sess.id,
                action="CONFIRM_TIMEOUT_REASSIGN",
                actor="SYSTEM",
                old_status="PENDING_CONFIRMATION",
                new_status="PENDING_CONFIRMATION",
                details=f"Table {sess.table.number} unconfirmed > {settings.CONFIRM_TIMEOUT_SECONDS}s",
            )
            reassigned += 1
            await ws_manager.emit_event(
                ["role:MANAGER", "role:SERVER"],
                "session.timeout",
                {
                    "kind": "CONFIRM_TIMEOUT",
                    "session_id": sess.id,
                    "table_number": sess.table.number,
                    "new_server_id": sess.server_id,
                },
            )

    active_idle = db.query(TableSession).filter(TableSession.status == "ACTIVE").all()
    for sess in active_idle:
        if now - _as_utc(sess.last_activity_at) >= timedelta(seconds=settings.IDLE_SESSION_SECONDS):
            if not sess.orders:
                close_and_reset_table(db, sess)
                sess.status = "EXPIRED"
                log_audit(
                    db,
                    entity="table_sessions",
                    entity_id=sess.id,
                    action="IDLE_EXPIRED",
                    actor="SYSTEM",
                    old_status="ACTIVE",
                    new_status="EXPIRED",
                    details=f"Table {sess.table.number} idle > {settings.IDLE_SESSION_SECONDS}s with no orders",
                )
                expired += 1
                await ws_manager.emit_event(
                    [f"session:{sess.id}", "role:MANAGER", "role:SERVER"],
                    "session.timeout",
                    {"kind": "IDLE_EXPIRED", "session_id": sess.id, "table_number": sess.table.number},
                )

    if reassigned or expired:
        db.commit()
    return {"reassigned": reassigned, "expired": expired}


async def timeout_monitor_loop() -> None:
    while True:
        try:
            with SessionLocal() as db:
                await check_session_timeouts_once(db)
        except asyncio.CancelledError:
            break
        except Exception:
            pass
        await asyncio.sleep(15)
