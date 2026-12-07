from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class DiningTable(Base):
    __tablename__ = "tables"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    number: Mapped[int] = mapped_column(Integer, unique=True, nullable=False, index=True)
    label: Mapped[str] = mapped_column(String(50), nullable=False)
    qr_token: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="AVAILABLE", nullable=False)

    sessions: Mapped[list["TableSession"]] = relationship(back_populates="table")


class Staff(Base):
    __tablename__ = "staff"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    pin_code: Mapped[str | None] = mapped_column(String(255), nullable=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # SERVER / KITCHEN / BAR / MANAGER
    device_token: Mapped[str | None] = mapped_column(String(255), nullable=True)
    is_on_shift: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class MenuItem(Base):
    __tablename__ = "menu_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    description: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    category: Mapped[str] = mapped_column(String(60), nullable=False, index=True)
    price: Mapped[float] = mapped_column(Float, nullable=False)
    tax_rate: Mapped[float] = mapped_column(Float, default=5.0, nullable=False)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    station: Mapped[str] = mapped_column(String(20), default="kitchen", nullable=False)  # kitchen / bar
    diet_type: Mapped[str] = mapped_column(String(20), default="VEG", nullable=False)  # VEG / NON_VEG / EGG / VEGAN
    variants: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    modifiers: Mapped[list] = mapped_column(JSON, default=list, nullable=False)


class TableSession(Base):
    __tablename__ = "table_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    table_id: Mapped[int] = mapped_column(ForeignKey("tables.id"), nullable=False, index=True)
    people_count: Mapped[int] = mapped_column(Integer, nullable=False)
    confirmed_people_count: Mapped[int | None] = mapped_column(Integer, nullable=True)
    server_id: Mapped[int | None] = mapped_column(ForeignKey("staff.id"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(32), default="PENDING_CONFIRMATION", nullable=False, index=True)
    session_secret: Mapped[str] = mapped_column(String(64), nullable=False)
    service_charge_waived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    timeout_alerted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    last_activity_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    table: Mapped["DiningTable"] = relationship(back_populates="sessions")
    server: Mapped["Staff | None"] = relationship()
    devices: Mapped[list["SessionDevice"]] = relationship(back_populates="session", cascade="all, delete-orphan")
    cart_items: Mapped[list["CartItem"]] = relationship(back_populates="session", cascade="all, delete-orphan")
    orders: Mapped[list["Order"]] = relationship(back_populates="session", cascade="all, delete-orphan")
    bill: Mapped["Bill | None"] = relationship(back_populates="session", uselist=False, cascade="all, delete-orphan")


class SessionDevice(Base):
    __tablename__ = "session_devices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("table_sessions.id"), nullable=False, index=True)
    device_id: Mapped[str] = mapped_column(String(80), nullable=False)
    device_label: Mapped[str] = mapped_column(String(50), default="Guest Phone", nullable=False)
    session_token: Mapped[str] = mapped_column(String(96), unique=True, nullable=False, index=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    joined_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    session: Mapped["TableSession"] = relationship(back_populates="devices")


class CartItem(Base):
    __tablename__ = "cart_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("table_sessions.id"), nullable=False, index=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("menu_items.id"), nullable=False)
    device_id: Mapped[str] = mapped_column(String(80), nullable=False)
    device_label: Mapped[str] = mapped_column(String(50), default="Guest", nullable=False)
    qty: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    variant_name: Mapped[str | None] = mapped_column(String(60), nullable=True)
    selected_modifiers: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    notes: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    session: Mapped["TableSession"] = relationship(back_populates="cart_items")
    menu_item: Mapped["MenuItem"] = relationship()


class Order(Base):
    __tablename__ = "orders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("table_sessions.id"), nullable=False, index=True)
    order_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="PLACED", nullable=False)
    placed_by_device: Mapped[str] = mapped_column(String(80), default="Guest", nullable=False)
    placed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    session: Mapped["TableSession"] = relationship(back_populates="orders")
    items: Mapped[list["OrderItem"]] = relationship(back_populates="order", cascade="all, delete-orphan")


class OrderItem(Base):
    __tablename__ = "order_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), nullable=False, index=True)
    item_id: Mapped[int] = mapped_column(ForeignKey("menu_items.id"), nullable=False)
    item_name: Mapped[str] = mapped_column(String(120), nullable=False)
    station: Mapped[str] = mapped_column(String(20), default="kitchen", nullable=False)
    qty: Mapped[int] = mapped_column(Integer, nullable=False)
    price_at_order: Mapped[float] = mapped_column(Float, nullable=False)
    tax_rate_at_order: Mapped[float] = mapped_column(Float, default=5.0, nullable=False)
    variant_name: Mapped[str | None] = mapped_column(String(60), nullable=True)
    selected_modifiers: Mapped[list] = mapped_column(JSON, default=list, nullable=False)
    notes: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="PLACED", nullable=False)
    rejection_reason: Mapped[str | None] = mapped_column(String(160), nullable=True)

    order: Mapped["Order"] = relationship(back_populates="items")


class Bill(Base):
    __tablename__ = "bills"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("table_sessions.id"), unique=True, nullable=False)
    bill_number: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    subtotal: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    cgst: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    sgst: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    service_charge_rate: Mapped[float] = mapped_column(Float, default=5.0, nullable=False)
    service_charge: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    service_charge_waived: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    discount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    discount_reason: Mapped[str | None] = mapped_column(String(160), nullable=True)
    total: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    payment_status: Mapped[str] = mapped_column(String(24), default="UNPAID", nullable=False)
    payment_mode: Mapped[str | None] = mapped_column(String(24), nullable=True)
    payment_ref: Mapped[str | None] = mapped_column(String(100), nullable=True)
    upi_uri: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    printed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    session: Mapped["TableSession"] = relationship(back_populates="bill")


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    entity: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    old_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    new_status: Mapped[str | None] = mapped_column(String(40), nullable=True)
    actor: Mapped[str] = mapped_column(String(80), nullable=False)
    details: Mapped[str | None] = mapped_column(String(300), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class Printer(Base):
    __tablename__ = "printers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    type: Mapped[str] = mapped_column(String(24), nullable=False)  # NETWORK / BLUETOOTH / CLOUD / VIRTUAL
    address: Mapped[str] = mapped_column(String(120), nullable=False)
    paper_width: Mapped[int] = mapped_column(Integer, default=80, nullable=False)  # 58 or 80
    location: Mapped[str] = mapped_column(String(30), default="counter", nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class PrintJob(Base):
    __tablename__ = "print_jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    type: Mapped[str] = mapped_column(String(16), nullable=False)  # BILL / KOT
    session_id: Mapped[int | None] = mapped_column(ForeignKey("table_sessions.id"), nullable=True)
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id"), nullable=True)
    printer_id: Mapped[int] = mapped_column(ForeignKey("printers.id"), nullable=False)
    payload: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="QUEUED", nullable=False)
    is_reprint: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    error_message: Mapped[str | None] = mapped_column(String(240), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    printed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    printer: Mapped["Printer"] = relationship()


class ServicePing(Base):
    __tablename__ = "service_pings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("table_sessions.id"), nullable=False, index=True)
    table_number: Mapped[int] = mapped_column(Integer, nullable=False)
    kind: Mapped[str] = mapped_column(String(32), nullable=False)  # WATER / CUTLERY / CALL_SERVER
    resolved: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
