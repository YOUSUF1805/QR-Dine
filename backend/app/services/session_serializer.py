import secrets
from sqlalchemy.orm import Session

from ..models import PrintJob, Staff, TableSession, utcnow
from ..schemas import BillOut, CartItemOut, OrderItemOut, OrderOut, PrintJobOut, SessionOut


def assign_least_busy_server(db: Session, exclude_staff_id: int | None = None) -> Staff | None:
    query = db.query(Staff).filter(Staff.role == "SERVER", Staff.is_on_shift.is_(True))
    if exclude_staff_id is not None:
        query = query.filter(Staff.id != exclude_staff_id)
    servers = query.order_by(Staff.id.asc()).all()
    if not servers:
        return None

    active_statuses = {"PENDING_CONFIRMATION", "ACTIVE", "BILL_REQUESTED", "BILL_PRESENTED"}
    counts: dict[int, int] = {}
    for srv in servers:
        counts[srv.id] = (
            db.query(TableSession)
            .filter(TableSession.server_id == srv.id, TableSession.status.in_(active_statuses))
            .count()
        )
    return min(servers, key=lambda s: (counts[s.id], s.id))


def serialize_session(session: TableSession) -> SessionOut:
    cart_items = [
        CartItemOut(
            id=ci.id,
            item_id=ci.item_id,
            item_name=ci.menu_item.name,
            diet_type=ci.menu_item.diet_type,
            station=ci.menu_item.station,
            device_id=ci.device_id,
            device_label=ci.device_label,
            qty=ci.qty,
            variant_name=ci.variant_name,
            selected_modifiers=ci.selected_modifiers or [],
            notes=ci.notes,
            unit_price=ci.unit_price,
        )
        for ci in session.cart_items
    ]
    orders = [
        OrderOut(
            id=o.id,
            session_id=o.session_id,
            order_number=o.order_number,
            status=o.status,
            placed_by_device=o.placed_by_device,
            placed_at=o.placed_at,
            items=[OrderItemOut.model_validate(oi) for oi in o.items],
        )
        for o in sorted(session.orders, key=lambda x: x.order_number)
    ]
    bill = BillOut.model_validate(session.bill) if session.bill else None
    active_devices = sum(1 for d in session.devices if d.is_active)
    return SessionOut(
        id=session.id,
        table_id=session.table_id,
        table_number=session.table.number,
        people_count=session.people_count,
        confirmed_people_count=session.confirmed_people_count,
        server_id=session.server_id,
        server_name=session.server.name if session.server else None,
        status=session.status,
        service_charge_waived=session.service_charge_waived,
        opened_at=session.opened_at,
        confirmed_at=session.confirmed_at,
        last_activity_at=session.last_activity_at,
        closed_at=session.closed_at,
        devices_count=active_devices,
        cart_items=cart_items,
        orders=orders,
        bill=bill,
    )


def serialize_print_job(job: PrintJob) -> PrintJobOut:
    return PrintJobOut(
        id=job.id,
        type=job.type,
        session_id=job.session_id,
        order_id=job.order_id,
        printer_id=job.printer_id,
        printer_name=job.printer.name if job.printer else "Printer",
        paper_width=job.printer.paper_width if job.printer else 80,
        payload=job.payload,
        status=job.status,
        is_reprint=job.is_reprint,
        attempts=job.attempts,
        error_message=job.error_message,
        created_at=job.created_at,
        printed_at=job.printed_at,
    )


def close_and_reset_table(db: Session, session: TableSession) -> None:
    """Close session, reset table to AVAILABLE, and rotate tokens so old scans stop working."""
    session.status = "CLOSED"
    session.closed_at = utcnow()
    session.session_secret = secrets.token_hex(16)
    for dev in session.devices:
        dev.is_active = False
    session.table.status = "AVAILABLE"
    session.table.qr_token = secrets.token_hex(12)
    db.flush()
