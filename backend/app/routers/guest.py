import secrets

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..auth import get_guest_device
from ..database import get_db
from ..models import (
    CartItem,
    DiningTable,
    MenuItem,
    Order,
    OrderItem,
    ServicePing,
    SessionDevice,
    TableSession,
    utcnow,
)
from ..schemas import (
    CartItemAddRequest,
    GuestJoinResponse,
    GuestSessionJoinRequest,
    MenuItemOut,
    ServicePingOut,
    ServicePingRequest,
    SessionOut,
    TableOut,
)
from ..services.audit import log_audit
from ..services.billing import compute_and_upsert_bill
from ..services.printing import enqueue_kot_jobs
from ..services.session_serializer import assign_least_busy_server, serialize_print_job, serialize_session
from ..ws_manager import ws_manager

router = APIRouter(prefix="/api/guest", tags=["guest"])

OPEN_SESSION_STATUSES = {"PENDING_CONFIRMATION", "ACTIVE", "BILL_REQUESTED", "BILL_PRESENTED"}


def _get_open_table_session(db: Session, table_id: int) -> TableSession | None:
    return (
        db.query(TableSession)
        .filter(TableSession.table_id == table_id, TableSession.status.in_(OPEN_SESSION_STATUSES))
        .order_by(TableSession.id.desc())
        .first()
    )


def _compute_item_unit_price(item: MenuItem, variant_name: str | None, modifiers: list[str]) -> float:
    price = item.price
    if variant_name:
        for v in item.variants or []:
            if v.get("name") == variant_name:
                price += float(v.get("price_delta", 0))
                break
    mod_map = {m.get("name"): float(m.get("price_delta", 0)) for m in (item.modifiers or [])}
    for mod in modifiers:
        if mod in mod_map:
            price += mod_map[mod]
    return max(1.0, round(price, 2))


@router.get("/tables/{table_number}/info")
def get_table_info(table_number: int, db: Session = Depends(get_db)):
    table = db.query(DiningTable).filter(DiningTable.number == table_number).first()
    if not table:
        raise HTTPException(status_code=404, detail=f"Table {table_number} not found")
    open_session = _get_open_table_session(db, table.id)
    menu = db.query(MenuItem).order_by(MenuItem.category.asc(), MenuItem.id.asc()).all()
    return {
        "table": TableOut.model_validate(table),
        "active_session_status": open_session.status if open_session else None,
        "menu": [MenuItemOut.model_validate(m) for m in menu],
    }


@router.post("/tables/{table_number}/join", response_model=GuestJoinResponse)
async def join_or_create_session(
    table_number: int,
    body: GuestSessionJoinRequest,
    db: Session = Depends(get_db),
):
    table = db.query(DiningTable).filter(DiningTable.number == table_number).first()
    if not table:
        raise HTTPException(status_code=404, detail=f"Table {table_number} not found")

    session = _get_open_table_session(db, table.id)
    is_new_session = False

    if session and session.status in {"BILL_REQUESTED", "BILL_PRESENTED", "PAID"}:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This table is currently settling its bill. Please ask your server to reset the table.",
        )

    if not session:
        is_new_session = True
        server = assign_least_busy_server(db)
        session = TableSession(
            table_id=table.id,
            people_count=body.people_count,
            server_id=server.id if server else None,
            status="PENDING_CONFIRMATION",
            session_secret=secrets.token_hex(16),
        )
        table.status = "OCCUPIED"
        db.add(session)
        db.flush()
        log_audit(
            db,
            entity="table_sessions",
            entity_id=session.id,
            action="SESSION_CREATED",
            actor=body.device_label,
            new_status="PENDING_CONFIRMATION",
            details=f"Table {table.number}, head-count={body.people_count}",
        )

    existing_device = (
        db.query(SessionDevice)
        .filter(
            SessionDevice.session_id == session.id,
            SessionDevice.device_id == body.device_id,
            SessionDevice.is_active.is_(True),
        )
        .first()
    )
    if existing_device:
        device = existing_device
    else:
        device_num = len(session.devices) + 1
        label = body.device_label if body.device_label != "Guest Phone" else f"Phone {device_num}"
        device = SessionDevice(
            session_id=session.id,
            device_id=body.device_id,
            device_label=label,
            session_token=secrets.token_urlsafe(32),
            is_active=True,
        )
        db.add(device)

    session.last_activity_at = utcnow()
    db.commit()
    db.refresh(session)

    serialized = serialize_session(session)
    if is_new_session:
        await ws_manager.emit_event(
            ["role:SERVER", "role:MANAGER"],
            "session.created",
            serialized.model_dump(mode="json"),
        )
    else:
        await ws_manager.emit_event(
            [f"session:{session.id}"],
            "session.updated",
            serialized.model_dump(mode="json"),
        )
    return GuestJoinResponse(session_token=device.session_token, session=serialized)


@router.get("/session", response_model=SessionOut)
def get_my_session(device: SessionDevice = Depends(get_guest_device)):
    return serialize_session(device.session)


@router.post("/cart", response_model=SessionOut)
async def add_to_shared_cart(
    body: CartItemAddRequest,
    device: SessionDevice = Depends(get_guest_device),
    db: Session = Depends(get_db),
):
    session = device.session
    if session.status != "ACTIVE":
        raise HTTPException(status_code=400, detail="Ordering unlocks once your server confirms the table.")

    menu_item = db.get(MenuItem, body.item_id)
    if not menu_item or not menu_item.is_available:
        raise HTTPException(status_code=400, detail="This item is currently unavailable.")

    unit_price = _compute_item_unit_price(menu_item, body.variant_name, body.selected_modifiers)

    # Merge identical line items from the same device
    existing = (
        db.query(CartItem)
        .filter(
            CartItem.session_id == session.id,
            CartItem.item_id == menu_item.id,
            CartItem.device_id == device.device_id,
            CartItem.variant_name == body.variant_name,
            CartItem.notes == body.notes,
        )
        .all()
    )
    matched = next((c for c in existing if sorted(c.selected_modifiers or []) == sorted(body.selected_modifiers)), None)
    if matched:
        matched.qty += body.qty
        matched.updated_at = utcnow()
    else:
        db.add(
            CartItem(
                session_id=session.id,
                item_id=menu_item.id,
                device_id=device.device_id,
                device_label=device.device_label,
                qty=body.qty,
                variant_name=body.variant_name,
                selected_modifiers=body.selected_modifiers,
                notes=body.notes,
                unit_price=unit_price,
            )
        )

    session.last_activity_at = utcnow()
    db.commit()
    db.refresh(session)
    serialized = serialize_session(session)
    await ws_manager.emit_event([f"session:{session.id}"], "cart.updated", serialized.model_dump(mode="json"))
    return serialized


@router.patch("/cart/{cart_item_id}", response_model=SessionOut)
async def update_cart_item_qty(
    cart_item_id: int,
    qty: int,
    device: SessionDevice = Depends(get_guest_device),
    db: Session = Depends(get_db),
):
    session = device.session
    if session.status != "ACTIVE":
        raise HTTPException(status_code=400, detail="Cart is locked.")
    ci = db.query(CartItem).filter(CartItem.id == cart_item_id, CartItem.session_id == session.id).first()
    if not ci:
        raise HTTPException(status_code=404, detail="Cart item not found")
    if qty <= 0:
        db.delete(ci)
    else:
        ci.qty = qty
        ci.updated_at = utcnow()
    session.last_activity_at = utcnow()
    db.commit()
    db.refresh(session)
    serialized = serialize_session(session)
    await ws_manager.emit_event([f"session:{session.id}"], "cart.updated", serialized.model_dump(mode="json"))
    return serialized


@router.post("/orders", response_model=SessionOut)
async def place_order_from_cart(
    device: SessionDevice = Depends(get_guest_device),
    db: Session = Depends(get_db),
):
    session = device.session
    if session.status != "ACTIVE":
        raise HTTPException(status_code=400, detail="Session must be ACTIVE to place an order.")
    if not session.cart_items:
        raise HTTPException(status_code=400, detail="Your table cart is empty.")

    for ci in session.cart_items:
        if not ci.menu_item.is_available:
            raise HTTPException(
                status_code=400,
                detail=f"{ci.menu_item.name} just went out of stock. Please remove it before placing your order.",
            )

    order_number = len(session.orders) + 1
    order = Order(
        session_id=session.id,
        order_number=order_number,
        status="PLACED",
        placed_by_device=device.device_label,
    )
    db.add(order)
    db.flush()

    for ci in list(session.cart_items):
        db.add(
            OrderItem(
                order_id=order.id,
                item_id=ci.item_id,
                item_name=ci.menu_item.name,
                station=ci.menu_item.station,
                qty=ci.qty,
                price_at_order=ci.unit_price,
                tax_rate_at_order=ci.menu_item.tax_rate,
                variant_name=ci.variant_name,
                selected_modifiers=ci.selected_modifiers or [],
                notes=ci.notes,
                status="PLACED",
            )
        )
        db.delete(ci)

    session.last_activity_at = utcnow()
    db.flush()
    kot_jobs = enqueue_kot_jobs(db, session, order)
    log_audit(
        db,
        entity="orders",
        entity_id=order.id,
        action="ORDER_PLACED",
        actor=device.device_label,
        new_status="PLACED",
        details=f"Table {session.table.number} Round #{order_number}",
    )
    db.commit()
    db.refresh(session)

    serialized = serialize_session(session)
    await ws_manager.emit_event(
        [f"session:{session.id}", "role:SERVER", "role:KITCHEN", "role:BAR", "role:MANAGER"],
        "order.placed",
        {"session": serialized.model_dump(mode="json"), "order_id": order.id},
    )
    for job in kot_jobs:
        await ws_manager.emit_event(
            ["role:MANAGER", "printers"],
            "print.job",
            serialize_print_job(job).model_dump(mode="json"),
        )
    return serialized


@router.post("/service-ping", response_model=ServicePingOut)
async def send_service_ping(
    body: ServicePingRequest,
    device: SessionDevice = Depends(get_guest_device),
    db: Session = Depends(get_db),
):
    session = device.session
    ping = ServicePing(
        session_id=session.id,
        table_number=session.table.number,
        kind=body.kind,
    )
    db.add(ping)
    session.last_activity_at = utcnow()
    db.commit()
    db.refresh(ping)

    out = ServicePingOut.model_validate(ping)
    await ws_manager.emit_event(
        ["role:SERVER", "role:MANAGER"],
        "service.ping",
        out.model_dump(mode="json"),
    )
    return out


@router.post("/end-meal", response_model=SessionOut)
async def end_meal(
    device: SessionDevice = Depends(get_guest_device),
    db: Session = Depends(get_db),
):
    session = device.session
    if session.status in {"BILL_REQUESTED", "BILL_PRESENTED"}:
        return serialize_session(session)
    if session.status != "ACTIVE":
        raise HTTPException(status_code=400, detail="Session cannot end meal in its current state.")

    old_status = session.status
    session.status = "BILL_REQUESTED"
    session.last_activity_at = utcnow()
    # Clear any unsubmitted cart items when guest taps End Meal
    for ci in list(session.cart_items):
        db.delete(ci)
    compute_and_upsert_bill(db, session)
    log_audit(
        db,
        entity="table_sessions",
        entity_id=session.id,
        action="END_MEAL",
        actor=device.device_label,
        old_status=old_status,
        new_status="BILL_REQUESTED",
        details=f"Table {session.table.number} requested bill",
    )
    db.commit()
    db.refresh(session)

    serialized = serialize_session(session)
    await ws_manager.emit_event(
        [f"session:{session.id}", "role:SERVER", "role:MANAGER"],
        "meal.ended",
        serialized.model_dump(mode="json"),
    )
    return serialized
