from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..auth import require_roles
from ..database import get_db
from ..models import MenuItem, Order, OrderItem, Staff, utcnow
from ..schemas import OrderItemStatusRequest
from ..services.audit import log_audit
from ..services.billing import compute_and_upsert_bill
from ..services.session_serializer import serialize_session
from ..ws_manager import ws_manager

router = APIRouter(prefix="/api/kitchen", tags=["kitchen"])


@router.get("/queue")
def get_kitchen_queue(
    station: str = Query(default="all", pattern="^(all|kitchen|bar)$"),
    staff: Staff = Depends(require_roles("KITCHEN", "BAR", "MANAGER", "SERVER")),
    db: Session = Depends(get_db),
):
    orders = (
        db.query(Order)
        .filter(Order.status.in_(["PLACED", "PREPARING", "READY", "PARTIAL"]))
        .order_by(Order.placed_at.asc())
        .all()
    )
    result = []
    for order in orders:
        if order.session.status in {"CLOSED", "EXPIRED", "REJECTED"}:
            continue
        items = [i for i in order.items if station == "all" or i.station == station]
        if not items:
            continue
        result.append(
            {
                "order_id": order.id,
                "order_number": order.order_number,
                "session_id": order.session_id,
                "table_number": order.session.table.number,
                "server_name": order.session.server.name if order.session.server else None,
                "status": order.status,
                "placed_at": order.placed_at,
                "items": [
                    {
                        "id": i.id,
                        "item_id": i.item_id,
                        "item_name": i.item_name,
                        "station": i.station,
                        "qty": i.qty,
                        "variant_name": i.variant_name,
                        "selected_modifiers": i.selected_modifiers or [],
                        "notes": i.notes,
                        "status": i.status,
                        "rejection_reason": i.rejection_reason,
                    }
                    for i in items
                ],
            }
        )
    return result


def _recompute_order_status(order: Order) -> str:
    statuses = [i.status for i in order.items]
    if all(s == "REJECTED" for s in statuses):
        return "CANCELLED"
    non_rejected = [s for s in statuses if s != "REJECTED"]
    if all(s == "SERVED" for s in non_rejected):
        return "SERVED"
    if all(s in {"READY", "SERVED"} for s in non_rejected):
        return "READY"
    if any(s in {"PREPARING", "READY"} for s in non_rejected):
        return "PREPARING"
    return "PLACED"


@router.patch("/items/{order_item_id}")
async def update_order_item_status(
    order_item_id: int,
    body: OrderItemStatusRequest,
    staff: Staff = Depends(require_roles("KITCHEN", "BAR", "MANAGER")),
    db: Session = Depends(get_db),
):
    oi = db.get(OrderItem, order_item_id)
    if not oi:
        raise HTTPException(status_code=404, detail="Order item not found")

    old_status = oi.status
    oi.status = body.status
    if body.status == "REJECTED":
        oi.rejection_reason = body.rejection_reason or "Out of stock"
        if body.mark_item_unavailable:
            menu_item = db.get(MenuItem, oi.item_id)
            if menu_item:
                menu_item.is_available = False
        if oi.order.session.bill:
            compute_and_upsert_bill(db, oi.order.session)

    order = oi.order
    order.status = _recompute_order_status(order)
    order.session.last_activity_at = utcnow()
    log_audit(
        db,
        entity="order_items",
        entity_id=oi.id,
        action=f"ITEM_{body.status}",
        actor=staff.name,
        old_status=old_status,
        new_status=body.status,
        details=f"{oi.item_name} (Table {order.session.table.number})",
    )
    db.commit()
    db.refresh(order.session)

    serialized = serialize_session(order.session)
    event_name = "order.ready" if body.status == "READY" else ("item.rejected" if body.status == "REJECTED" else "order.updated")
    await ws_manager.emit_event(
        [f"session:{order.session_id}", "role:SERVER", "role:KITCHEN", "role:BAR", "role:MANAGER"],
        event_name,
        {
            "session": serialized.model_dump(mode="json"),
            "order_id": order.id,
            "order_item_id": oi.id,
            "item_name": oi.item_name,
            "table_number": order.session.table.number,
            "status": body.status,
            "rejection_reason": oi.rejection_reason,
        },
    )
    return serialized
