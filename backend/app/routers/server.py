from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..auth import require_roles, verify_secret
from ..database import get_db
from ..models import Order, ServicePing, Staff, TableSession, utcnow
from ..schemas import (
    ApplyDiscountRequest,
    ConfirmSessionRequest,
    PrintBillRequest,
    PrintJobOut,
    ServicePingOut,
    SessionOut,
    SettlePaymentRequest,
    TableOut,
    WaiveServiceChargeRequest,
)
from ..services.audit import log_audit
from ..services.billing import compute_and_upsert_bill
from ..services.printing import enqueue_bill_print_job
from ..services.session_serializer import close_and_reset_table, serialize_print_job, serialize_session
from ..ws_manager import ws_manager

router = APIRouter(prefix="/api/server", tags=["server"])


@router.get("/dashboard")
def get_server_dashboard(
    staff: Staff = Depends(require_roles("SERVER", "MANAGER")),
    db: Session = Depends(get_db),
):
    from ..models import DiningTable

    open_statuses = {"PENDING_CONFIRMATION", "ACTIVE", "BILL_REQUESTED", "BILL_PRESENTED"}
    sessions = (
        db.query(TableSession)
        .filter(TableSession.status.in_(open_statuses))
        .order_by(TableSession.opened_at.asc())
        .all()
    )
    pings = (
        db.query(ServicePing)
        .filter(ServicePing.resolved.is_(False))
        .order_by(ServicePing.created_at.desc())
        .all()
    )
    tables = db.query(DiningTable).order_by(DiningTable.number.asc()).all()
    return {
        "sessions": [serialize_session(s) for s in sessions],
        "pings": [ServicePingOut.model_validate(p) for p in pings],
        "tables": [TableOut.model_validate(t) for t in tables],
    }


@router.post("/sessions/{session_id}/confirm", response_model=SessionOut)
async def confirm_head_count(
    session_id: int,
    body: ConfirmSessionRequest,
    staff: Staff = Depends(require_roles("SERVER", "MANAGER")),
    db: Session = Depends(get_db),
):
    session = db.get(TableSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.status != "PENDING_CONFIRMATION":
        raise HTTPException(status_code=400, detail="Session is not awaiting confirmation")

    session.confirmed_people_count = body.confirmed_people_count
    session.server_id = staff.id if staff.role == "SERVER" else (session.server_id or staff.id)
    session.status = "ACTIVE"
    session.confirmed_at = utcnow()
    session.last_activity_at = utcnow()
    log_audit(
        db,
        entity="table_sessions",
        entity_id=session.id,
        action="SESSION_CONFIRMED",
        actor=staff.name,
        old_status="PENDING_CONFIRMATION",
        new_status="ACTIVE",
        details=f"Confirmed {body.confirmed_people_count} guests (entered {session.people_count})",
    )
    db.commit()
    db.refresh(session)

    serialized = serialize_session(session)
    await ws_manager.emit_event(
        [f"session:{session.id}", "role:SERVER", "role:MANAGER"],
        "session.confirmed",
        serialized.model_dump(mode="json"),
    )
    return serialized


@router.post("/sessions/{session_id}/reject", response_model=SessionOut)
async def reject_phantom_session(
    session_id: int,
    staff: Staff = Depends(require_roles("SERVER", "MANAGER")),
    db: Session = Depends(get_db),
):
    session = db.get(TableSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.status != "PENDING_CONFIRMATION":
        raise HTTPException(status_code=400, detail="Only pending sessions can be rejected")

    close_and_reset_table(db, session)
    session.status = "REJECTED"
    log_audit(
        db,
        entity="table_sessions",
        entity_id=session.id,
        action="PHANTOM_SCAN_REJECTED",
        actor=staff.name,
        old_status="PENDING_CONFIRMATION",
        new_status="REJECTED",
        details=f"Table {session.table.number} reset",
    )
    db.commit()
    db.refresh(session)

    serialized = serialize_session(session)
    await ws_manager.emit_event(
        [f"session:{session.id}", "role:SERVER", "role:MANAGER"],
        "session.rejected",
        serialized.model_dump(mode="json"),
    )
    return serialized


@router.post("/orders/{order_id}/serve", response_model=SessionOut)
async def mark_order_served(
    order_id: int,
    staff: Staff = Depends(require_roles("SERVER", "MANAGER")),
    db: Session = Depends(get_db),
):
    order = db.get(Order, order_id)
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    for item in order.items:
        if item.status != "REJECTED":
            item.status = "SERVED"
    if all(i.status == "REJECTED" for i in order.items):
        order.status = "CANCELLED"
    else:
        order.status = "SERVED"

    order.session.last_activity_at = utcnow()
    log_audit(
        db,
        entity="orders",
        entity_id=order.id,
        action="ORDER_SERVED",
        actor=staff.name,
        new_status=order.status,
    )
    db.commit()
    db.refresh(order.session)

    serialized = serialize_session(order.session)
    await ws_manager.emit_event(
        [f"session:{order.session_id}", "role:SERVER", "role:KITCHEN", "role:BAR"],
        "order.served",
        {"session": serialized.model_dump(mode="json"), "order_id": order.id},
    )
    return serialized


@router.post("/pings/{ping_id}/resolve")
async def resolve_service_ping(
    ping_id: int,
    staff: Staff = Depends(require_roles("SERVER", "MANAGER")),
    db: Session = Depends(get_db),
):
    ping = db.get(ServicePing, ping_id)
    if not ping:
        raise HTTPException(status_code=404, detail="Ping not found")
    ping.resolved = True
    db.commit()
    await ws_manager.emit_event(["role:SERVER", "role:MANAGER"], "service.ping.resolved", {"id": ping_id})
    return {"ok": True}


@router.post("/sessions/{session_id}/waive-service-charge", response_model=SessionOut)
async def waive_service_charge(
    session_id: int,
    body: WaiveServiceChargeRequest,
    staff: Staff = Depends(require_roles("SERVER", "MANAGER")),
    db: Session = Depends(get_db),
):
    session = db.get(TableSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    session.service_charge_waived = body.waived
    compute_and_upsert_bill(db, session)
    log_audit(
        db,
        entity="bills",
        entity_id=session.bill.id if session.bill else session.id,
        action="WAIVE_SERVICE_CHARGE" if body.waived else "RESTORE_SERVICE_CHARGE",
        actor=staff.name,
        details=f"Table {session.table.number}",
    )
    db.commit()
    db.refresh(session)

    serialized = serialize_session(session)
    await ws_manager.emit_event(
        [f"session:{session.id}", "role:SERVER", "role:MANAGER"],
        "bill.updated",
        serialized.model_dump(mode="json"),
    )
    return serialized


@router.post("/sessions/{session_id}/discount", response_model=SessionOut)
async def apply_manager_discount(
    session_id: int,
    body: ApplyDiscountRequest,
    staff: Staff = Depends(require_roles("SERVER", "MANAGER")),
    db: Session = Depends(get_db),
):
    session = db.get(TableSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")

    managers = db.query(Staff).filter(Staff.role == "MANAGER", Staff.pin_code.isnot(None)).all()
    if not any(m.pin_code and verify_secret(body.manager_pin, m.pin_code) for m in managers):
        raise HTTPException(status_code=403, detail="Invalid Manager PIN")

    compute_and_upsert_bill(db, session, discount=body.discount, discount_reason=body.reason)
    log_audit(
        db,
        entity="bills",
        entity_id=session.bill.id if session.bill else session.id,
        action="DISCOUNT_APPLIED",
        actor=staff.name,
        details=f"Discount INR {body.discount:.2f}: {body.reason}",
    )
    db.commit()
    db.refresh(session)

    serialized = serialize_session(session)
    await ws_manager.emit_event(
        [f"session:{session.id}", "role:SERVER", "role:MANAGER"],
        "bill.updated",
        serialized.model_dump(mode="json"),
    )
    return serialized


@router.post("/sessions/{session_id}/print-bill")
async def print_session_bill(
    session_id: int,
    body: PrintBillRequest,
    staff: Staff = Depends(require_roles("SERVER", "MANAGER")),
    db: Session = Depends(get_db),
):
    session = db.get(TableSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.status in {"CLOSED", "EXPIRED", "REJECTED"}:
        raise HTTPException(status_code=400, detail="Session is closed")

    bill = compute_and_upsert_bill(db, session)
    already_printed = bill.printed_at is not None
    is_reprint = body.is_reprint or already_printed
    if not bill.printed_at:
        bill.printed_at = utcnow()
    if session.status in {"ACTIVE", "BILL_REQUESTED"}:
        session.status = "BILL_PRESENTED"

    job = enqueue_bill_print_job(db, session, bill, printer_id=body.printer_id, is_reprint=is_reprint)
    log_audit(
        db,
        entity="print_jobs",
        entity_id=job.id,
        action="BILL_REPRINTED" if is_reprint else "BILL_PRINTED",
        actor=staff.name,
        details=f"{bill.bill_number} for Table {session.table.number}",
    )
    db.commit()
    db.refresh(session)
    db.refresh(job)

    serialized = serialize_session(session)
    job_out = serialize_print_job(job)
    await ws_manager.emit_event(
        [f"session:{session.id}", "role:SERVER", "role:MANAGER"],
        "bill.printed",
        serialized.model_dump(mode="json"),
    )
    await ws_manager.emit_event(
        ["role:MANAGER", "printers"],
        "print.job",
        job_out.model_dump(mode="json"),
    )
    return {"session": serialized, "print_job": PrintJobOut.model_validate(job_out)}


@router.post("/sessions/{session_id}/settle", response_model=SessionOut)
async def settle_payment(
    session_id: int,
    body: SettlePaymentRequest,
    staff: Staff = Depends(require_roles("SERVER", "MANAGER")),
    db: Session = Depends(get_db),
):
    session = db.get(TableSession, session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    if session.status in {"CLOSED", "EXPIRED", "REJECTED"}:
        raise HTTPException(status_code=400, detail="Session already closed")

    bill = compute_and_upsert_bill(db, session)
    bill.payment_status = "PAID"
    bill.payment_mode = body.payment_mode
    bill.payment_ref = body.payment_ref or f"{body.payment_mode}-{bill.bill_number}"
    bill.paid_at = utcnow()

    close_and_reset_table(db, session)
    log_audit(
        db,
        entity="bills",
        entity_id=bill.id,
        action="PAYMENT_SETTLED",
        actor=staff.name,
        old_status="UNPAID",
        new_status="PAID",
        details=f"{body.payment_mode} INR {bill.total:.2f}",
    )
    db.commit()
    db.refresh(session)

    serialized = serialize_session(session)
    await ws_manager.emit_event(
        [f"session:{session.id}", "role:SERVER", "role:MANAGER"],
        "payment.done",
        serialized.model_dump(mode="json"),
    )
    return serialized
