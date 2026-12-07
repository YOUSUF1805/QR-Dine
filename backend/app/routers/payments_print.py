from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import Bill, DiningTable, PrintJob, ServicePing, TableSession, utcnow
from ..schemas import PrintJobOut, PrintJobReportRequest, UpiWebhookRequest
from ..services.audit import log_audit
from ..services.session_serializer import close_and_reset_table, serialize_print_job, serialize_session
from ..ws_manager import ws_manager

router = APIRouter(prefix="/api", tags=["payments_and_print"])


@router.post("/payments/upi-webhook")
async def handle_upi_webhook(body: UpiWebhookRequest, db: Session = Depends(get_db)):
    bill = db.query(Bill).filter(Bill.bill_number == body.bill_number).first()
    if not bill:
        raise HTTPException(status_code=404, detail="Bill not found")
    if bill.payment_status == "PAID":
        return {"ok": True, "already_paid": True}
    if body.status.upper() != "SUCCESS":
        return {"ok": False, "status": body.status}

    bill.payment_status = "PAID"
    bill.payment_mode = "UPI"
    bill.payment_ref = body.payment_ref
    bill.paid_at = utcnow()
    session = bill.session
    close_and_reset_table(db, session)
    log_audit(
        db,
        entity="bills",
        entity_id=bill.id,
        action="UPI_WEBHOOK_PAID",
        actor="PAYMENT_GATEWAY",
        old_status="UNPAID",
        new_status="PAID",
        details=f"Ref {body.payment_ref}, INR {bill.total:.2f}",
    )
    db.commit()
    db.refresh(session)

    serialized = serialize_session(session)
    await ws_manager.emit_event(
        [f"session:{session.id}", "role:SERVER", "role:MANAGER"],
        "payment.done",
        serialized.model_dump(mode="json"),
    )
    return {"ok": True, "session": serialized}


@router.get("/print-jobs", response_model=list[PrintJobOut])
def list_print_jobs(status: str | None = None, limit: int = 30, db: Session = Depends(get_db)):
    q = db.query(PrintJob)
    if status:
        q = q.filter(PrintJob.status == status)
    jobs = q.order_by(PrintJob.id.desc()).limit(limit).all()
    return [serialize_print_job(j) for j in jobs]


@router.post("/print-jobs/{job_id}/report", response_model=PrintJobOut)
async def report_print_job_result(
    job_id: int,
    body: PrintJobReportRequest,
    db: Session = Depends(get_db),
):
    job = db.get(PrintJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Print job not found")

    job.attempts += 1
    if body.status == "PRINTED":
        job.status = "PRINTED"
        job.printed_at = utcnow()
        job.error_message = None
    else:
        job.error_message = body.error_message or "Printer communication error"
        # Auto-retry up to 2 failures before marking permanently FAILED
        if job.attempts < 3:
            job.status = "QUEUED"
        else:
            job.status = "FAILED"

    db.commit()
    db.refresh(job)
    out = serialize_print_job(job)
    await ws_manager.emit_event(["role:SERVER", "role:MANAGER", "printers"], "print.result", out.model_dump(mode="json"))
    return out


@router.post("/print-jobs/{job_id}/retry", response_model=PrintJobOut)
async def retry_print_job(job_id: int, db: Session = Depends(get_db)):
    job = db.get(PrintJob, job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Print job not found")
    job.status = "PRINTED" if job.printer.type == "VIRTUAL" else "QUEUED"
    job.is_reprint = True
    job.attempts += 1
    job.printed_at = utcnow() if job.status == "PRINTED" else None
    log_audit(db, "print_jobs", job.id, "JOB_RETRY", "STAFF", details=f"{job.type} #{job.id}")
    db.commit()
    db.refresh(job)
    out = serialize_print_job(job)
    await ws_manager.emit_event(["role:MANAGER", "printers"], "print.job", out.model_dump(mode="json"))
    return out


@router.post("/demo/reset-all")
async def reset_demo_state(db: Session = Depends(get_db)):
    """Resets all open table sessions and service pings for clean portfolio demos."""
    open_sessions = (
        db.query(TableSession)
        .filter(TableSession.status.in_(["PENDING_CONFIRMATION", "ACTIVE", "BILL_REQUESTED", "BILL_PRESENTED"]))
        .all()
    )
    for sess in open_sessions:
        close_and_reset_table(db, sess)
    for tbl in db.query(DiningTable).all():
        tbl.status = "AVAILABLE"
    for ping in db.query(ServicePing).filter(ServicePing.resolved.is_(False)).all():
        ping.resolved = True
    db.commit()
    await ws_manager.emit_event(["role:SERVER", "role:KITCHEN", "role:BAR", "role:MANAGER"], "demo.reset", {})
    return {"ok": True, "reset_sessions": len(open_sessions)}
