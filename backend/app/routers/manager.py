from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from ..auth import require_roles
from ..background import check_session_timeouts_once
from ..database import get_db
from ..models import AuditLog, Bill, DiningTable, MenuItem, OrderItem, Printer, Staff, TableSession
from ..schemas import (
    AuditLogOut,
    MenuItemCreate,
    MenuItemOut,
    MenuItemUpdate,
    PrinterOut,
    ShiftToggleRequest,
    StaffOut,
    TableOut,
)
from ..services.audit import log_audit
from ..services.qr_service import generate_qr_png_bytes, table_qr_url
from ..ws_manager import ws_manager

router = APIRouter(prefix="/api/manager", tags=["manager"])


@router.get("/menu", response_model=list[MenuItemOut])
def get_menu(db: Session = Depends(get_db)):
    items = db.query(MenuItem).order_by(MenuItem.category.asc(), MenuItem.id.asc()).all()
    return [MenuItemOut.model_validate(i) for i in items]


@router.post("/menu", response_model=MenuItemOut)
async def create_menu_item(
    body: MenuItemCreate,
    staff: Staff = Depends(require_roles("MANAGER")),
    db: Session = Depends(get_db),
):
    item = MenuItem(
        name=body.name,
        description=body.description,
        category=body.category,
        price=body.price,
        tax_rate=body.tax_rate,
        is_available=body.is_available,
        station=body.station,
        diet_type=body.diet_type,
        variants=[v.model_dump() for v in body.variants],
        modifiers=[m.model_dump() for m in body.modifiers],
    )
    db.add(item)
    db.flush()
    log_audit(db, "menu_items", item.id, "MENU_CREATED", staff.name, details=item.name)
    db.commit()
    db.refresh(item)
    out = MenuItemOut.model_validate(item)
    await ws_manager.emit_event(["role:MANAGER", "role:SERVER", "role:KITCHEN"], "menu.updated", out.model_dump(mode="json"))
    return out


@router.patch("/menu/{item_id}", response_model=MenuItemOut)
async def update_menu_item(
    item_id: int,
    body: MenuItemUpdate,
    staff: Staff = Depends(require_roles("MANAGER", "KITCHEN", "BAR")),
    db: Session = Depends(get_db),
):
    item = db.get(MenuItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    data = body.model_dump(exclude_unset=True)
    for k, v in data.items():
        if k in {"variants", "modifiers"} and v is not None:
            setattr(item, k, [opt.model_dump() if hasattr(opt, "model_dump") else opt for opt in v])
        else:
            setattr(item, k, v)
    log_audit(db, "menu_items", item.id, "MENU_UPDATED", staff.name, details=f"{item.name}: {list(data.keys())}")
    db.commit()
    db.refresh(item)
    out = MenuItemOut.model_validate(item)
    await ws_manager.emit_event(["role:MANAGER", "role:SERVER", "role:KITCHEN"], "menu.updated", out.model_dump(mode="json"))
    return out


@router.delete("/menu/{item_id}")
def delete_menu_item(
    item_id: int,
    staff: Staff = Depends(require_roles("MANAGER")),
    db: Session = Depends(get_db),
):
    item = db.get(MenuItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Menu item not found")
    item.is_available = False
    log_audit(db, "menu_items", item.id, "MENU_DISABLED", staff.name, details=item.name)
    db.commit()
    return {"ok": True}


@router.get("/tables")
def list_tables_with_qr(db: Session = Depends(get_db)):
    tables = db.query(DiningTable).order_by(DiningTable.number.asc()).all()
    return [
        {
            **TableOut.model_validate(t).model_dump(),
            "qr_url": table_qr_url(t.number),
            "qr_image_url": f"/api/manager/tables/{t.number}/qr.png",
        }
        for t in tables
    ]


@router.get("/tables/{table_number}/qr.png")
def get_table_qr_png(table_number: int, db: Session = Depends(get_db)):
    table = db.query(DiningTable).filter(DiningTable.number == table_number).first()
    if not table:
        raise HTTPException(status_code=404, detail="Table not found")
    png = generate_qr_png_bytes(table_qr_url(table.number))
    return Response(content=png, media_type="image/png")


@router.get("/staff", response_model=list[StaffOut])
def list_staff(
    staff: Staff = Depends(require_roles("MANAGER")),
    db: Session = Depends(get_db),
):
    return [StaffOut.model_validate(s) for s in db.query(Staff).order_by(Staff.id.asc()).all()]


@router.patch("/staff/{staff_id}/shift", response_model=StaffOut)
def update_staff_shift(
    staff_id: int,
    body: ShiftToggleRequest,
    manager: Staff = Depends(require_roles("MANAGER")),
    db: Session = Depends(get_db),
):
    target = db.get(Staff, staff_id)
    if not target:
        raise HTTPException(status_code=404, detail="Staff not found")
    target.is_on_shift = body.is_on_shift
    log_audit(
        db,
        "staff",
        target.id,
        "SHIFT_CHANGED",
        manager.name,
        new_status="ON_SHIFT" if body.is_on_shift else "OFF_SHIFT",
    )
    db.commit()
    db.refresh(target)
    return StaffOut.model_validate(target)


@router.get("/printers", response_model=list[PrinterOut])
def list_printers(db: Session = Depends(get_db)):
    return [PrinterOut.model_validate(p) for p in db.query(Printer).order_by(Printer.id.asc()).all()]


@router.get("/audit-log", response_model=list[AuditLogOut])
def get_audit_log(
    limit: int = 80,
    staff: Staff = Depends(require_roles("MANAGER")),
    db: Session = Depends(get_db),
):
    entries = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(limit).all()
    return [AuditLogOut.model_validate(e) for e in entries]


@router.get("/reports/summary")
def get_reports_summary(
    staff: Staff = Depends(require_roles("MANAGER")),
    db: Session = Depends(get_db),
):
    paid_bills = db.query(Bill).filter(Bill.payment_status == "PAID").all()
    total_revenue = round(sum(b.total for b in paid_bills), 2)
    total_gst = round(sum(b.cgst + b.sgst for b in paid_bills), 2)
    total_discounts = round(sum(b.discount for b in paid_bills), 2)

    active_sessions = (
        db.query(TableSession)
        .filter(TableSession.status.in_(["PENDING_CONFIRMATION", "ACTIVE", "BILL_REQUESTED", "BILL_PRESENTED"]))
        .count()
    )

    item_counts: dict[str, dict] = {}
    for oi in db.query(OrderItem).filter(OrderItem.status != "REJECTED").all():
        entry = item_counts.setdefault(oi.item_name, {"name": oi.item_name, "qty": 0, "revenue": 0.0})
        entry["qty"] += oi.qty
        entry["revenue"] = round(entry["revenue"] + oi.price_at_order * oi.qty, 2)
    top_items = sorted(item_counts.values(), key=lambda x: x["qty"], reverse=True)[:5]

    return {
        "paid_bills_count": len(paid_bills),
        "total_revenue": total_revenue,
        "total_gst": total_gst,
        "total_discounts": total_discounts,
        "active_sessions": active_sessions,
        "top_items": top_items,
    }


@router.post("/run-timeouts")
async def trigger_timeout_sweep(
    staff: Staff = Depends(require_roles("MANAGER")),
    db: Session = Depends(get_db),
):
    return await check_session_timeouts_once(db)
