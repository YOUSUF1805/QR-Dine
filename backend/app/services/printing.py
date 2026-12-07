import json
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from ..config import settings
from ..models import Bill, Order, Printer, PrintJob, TableSession


def _fmt_lr(left: str, right: str, width: int) -> str:
    space = max(1, width - len(left) - len(right))
    return f"{left}{' ' * space}{right}"


def build_bill_payload(session: TableSession, bill: Bill, paper_width: int = 80, is_reprint: bool = False) -> str:
    cols = 42 if paper_width >= 80 else 32
    sep = "-" * cols
    lines: list[str] = []
    if is_reprint:
        lines.append("*** REPRINT ***".center(cols))
    lines.append(settings.HOTEL_NAME.upper().center(cols))
    lines.append(settings.HOTEL_ADDRESS[:cols].center(cols))
    lines.append(f"GSTIN: {settings.HOTEL_GSTIN}".center(cols))
    lines.append(sep)
    now_str = datetime.now(timezone.utc).strftime("%d-%b-%Y %H:%M")
    lines.append(_fmt_lr(f"Table {session.table.number}", bill.bill_number, cols))
    server_name = session.server.name if session.server else "Unassigned"
    lines.append(_fmt_lr(f"Server: {server_name}", now_str, cols))
    lines.append(sep)

    for order in session.orders:
        if order.status == "CANCELLED":
            continue
        for item in order.items:
            if item.status == "REJECTED":
                continue
            label = f"{item.qty}x {item.item_name}"
            if item.variant_name:
                label += f" ({item.variant_name})"
            amt = f"{item.price_at_order * item.qty:.2f}"
            max_left = cols - len(amt) - 1
            lines.append(_fmt_lr(label[:max_left], amt, cols))

    lines.append(sep)
    lines.append(_fmt_lr("Subtotal", f"{bill.subtotal:.2f}", cols))
    if bill.discount > 0:
        lines.append(_fmt_lr("Discount", f"-{bill.discount:.2f}", cols))
    lines.append(_fmt_lr("CGST (2.5%)", f"{bill.cgst:.2f}", cols))
    lines.append(_fmt_lr("SGST (2.5%)", f"{bill.sgst:.2f}", cols))
    if bill.service_charge_waived:
        lines.append(_fmt_lr("Service Charge", "WAIVED", cols))
    else:
        lines.append(_fmt_lr(f"Service Chg ({bill.service_charge_rate:.0f}%)", f"{bill.service_charge:.2f}", cols))
    lines.append(sep)
    lines.append(_fmt_lr("GRAND TOTAL (INR)", f"{bill.total:.2f}", cols))
    lines.append(sep)
    if bill.payment_status == "PAID":
        lines.append(f"PAID VIA {bill.payment_mode or 'UPI'}".center(cols))
    else:
        lines.append("Scan UPI QR below to pay".center(cols))
    lines.append("Thank you for dining with us!".center(cols))

    return json.dumps(
        {
            "job_type": "BILL",
            "paper_width": paper_width,
            "is_reprint": is_reprint,
            "bill_number": bill.bill_number,
            "table_number": session.table.number,
            "total": bill.total,
            "upi_uri": bill.upi_uri if bill.payment_status != "PAID" else "",
            "lines": lines,
        }
    )


def build_kot_payload(session: TableSession, order: Order, station: str, paper_width: int = 80) -> str:
    cols = 42 if paper_width >= 80 else 32
    sep = "-" * cols
    lines: list[str] = [
        f"KOT - {station.upper()}".center(cols),
        sep,
        _fmt_lr(f"Table {session.table.number}", f"Order #{order.order_number}", cols),
        _fmt_lr(
            f"Guests: {session.confirmed_people_count or session.people_count}",
            datetime.now(timezone.utc).strftime("%H:%M:%S"),
            cols,
        ),
        sep,
    ]
    for item in order.items:
        if item.station != station:
            continue
        title = f"{item.qty} x {item.item_name}"
        if item.variant_name:
            title += f" [{item.variant_name}]"
        lines.append(title[:cols])
        if item.selected_modifiers:
            lines.append(f"  + {', '.join(item.selected_modifiers)}"[:cols])
        if item.notes:
            lines.append(f"  NOTE: {item.notes}"[:cols])
    lines.append(sep)

    return json.dumps(
        {
            "job_type": "KOT",
            "station": station,
            "paper_width": paper_width,
            "table_number": session.table.number,
            "order_number": order.order_number,
            "lines": lines,
        }
    )


def enqueue_bill_print_job(
    db: Session,
    session: TableSession,
    bill: Bill,
    printer_id: int | None = None,
    is_reprint: bool = False,
) -> PrintJob:
    printer = db.get(Printer, printer_id) if printer_id else None
    if not printer:
        printer = (
            db.query(Printer)
            .filter(Printer.location == "counter")
            .order_by(Printer.is_default.desc(), Printer.id.asc())
            .first()
        )
    if not printer:
        printer = db.query(Printer).first()
    if not printer:
        printer = Printer(
            name="Virtual Counter Printer (80mm)",
            type="VIRTUAL",
            address="browser://virtual-counter",
            paper_width=80,
            location="counter",
            is_default=True,
        )
        db.add(printer)
        db.flush()

    payload = build_bill_payload(session, bill, paper_width=printer.paper_width, is_reprint=is_reprint)
    status = "PRINTED" if printer.type == "VIRTUAL" else "QUEUED"
    job = PrintJob(
        type="BILL",
        session_id=session.id,
        printer_id=printer.id,
        payload=payload,
        status=status,
        is_reprint=is_reprint,
        attempts=1 if status == "PRINTED" else 0,
        printed_at=datetime.now(timezone.utc) if status == "PRINTED" else None,
    )
    db.add(job)
    db.flush()
    return job


def enqueue_kot_jobs(db: Session, session: TableSession, order: Order) -> list[PrintJob]:
    stations = sorted({item.station for item in order.items})
    jobs: list[PrintJob] = []
    for station in stations:
        printer = (
            db.query(Printer)
            .filter(Printer.location == station)
            .order_by(Printer.is_default.desc(), Printer.id.asc())
            .first()
        )
        if not printer:
            printer = db.query(Printer).filter(Printer.type == "VIRTUAL").first()
        if not printer:
            continue
        payload = build_kot_payload(session, order, station=station, paper_width=printer.paper_width)
        status = "PRINTED" if printer.type == "VIRTUAL" else "QUEUED"
        job = PrintJob(
            type="KOT",
            session_id=session.id,
            order_id=order.id,
            printer_id=printer.id,
            payload=payload,
            status=status,
            attempts=1 if status == "PRINTED" else 0,
            printed_at=datetime.now(timezone.utc) if status == "PRINTED" else None,
        )
        db.add(job)
        jobs.append(job)
    db.flush()
    return jobs
