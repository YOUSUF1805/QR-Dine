from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class VariantOption(BaseModel):
    name: str
    price_delta: float = 0.0


class ModifierOption(BaseModel):
    name: str
    price_delta: float = 0.0


class MenuItemOut(BaseModel):
    id: int
    name: str
    description: str
    category: str
    price: float
    tax_rate: float
    is_available: bool
    station: str
    diet_type: str
    variants: list[dict[str, Any]]
    modifiers: list[dict[str, Any]]

    model_config = {"from_attributes": True}


class MenuItemCreate(BaseModel):
    name: str
    description: str = ""
    category: str
    price: float = Field(gt=0)
    tax_rate: float = Field(default=5.0, ge=0)
    is_available: bool = True
    station: str = "kitchen"
    diet_type: str = "VEG"
    variants: list[VariantOption] = []
    modifiers: list[ModifierOption] = []


class MenuItemUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    category: str | None = None
    price: float | None = Field(default=None, gt=0)
    tax_rate: float | None = Field(default=None, ge=0)
    is_available: bool | None = None
    station: str | None = None
    diet_type: str | None = None
    variants: list[VariantOption] | None = None
    modifiers: list[ModifierOption] | None = None


class TableOut(BaseModel):
    id: int
    number: int
    label: str
    qr_token: str
    status: str

    model_config = {"from_attributes": True}


class StaffOut(BaseModel):
    id: int
    name: str
    username: str
    role: str
    is_on_shift: bool

    model_config = {"from_attributes": True}


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    staff: StaffOut


class ShiftToggleRequest(BaseModel):
    is_on_shift: bool


class GuestSessionJoinRequest(BaseModel):
    people_count: int = Field(default=2, ge=1, le=20)
    device_id: str = Field(min_length=3, max_length=80)
    device_label: str = Field(default="Guest Phone", max_length=50)


class CartItemAddRequest(BaseModel):
    item_id: int
    qty: int = Field(default=1, ge=1, le=20)
    variant_name: str | None = None
    selected_modifiers: list[str] = []
    notes: str = Field(default="", max_length=200)


class CartItemOut(BaseModel):
    id: int
    item_id: int
    item_name: str
    diet_type: str
    station: str
    device_id: str
    device_label: str
    qty: float | int
    variant_name: str | None
    selected_modifiers: list[str]
    notes: str
    unit_price: float


class OrderItemOut(BaseModel):
    id: int
    item_id: int
    item_name: str
    station: str
    qty: int
    price_at_order: float
    tax_rate_at_order: float
    variant_name: str | None
    selected_modifiers: list[str]
    notes: str
    status: str
    rejection_reason: str | None

    model_config = {"from_attributes": True}


class OrderOut(BaseModel):
    id: int
    session_id: int
    order_number: int
    status: str
    placed_by_device: str
    placed_at: datetime
    items: list[OrderItemOut]

    model_config = {"from_attributes": True}


class BillOut(BaseModel):
    id: int
    session_id: int
    bill_number: str
    subtotal: float
    cgst: float
    sgst: float
    service_charge_rate: float
    service_charge: float
    service_charge_waived: bool
    discount: float
    discount_reason: str | None
    total: float
    payment_status: str
    payment_mode: str | None
    payment_ref: str | None
    upi_uri: str
    printed_at: datetime | None
    paid_at: datetime | None

    model_config = {"from_attributes": True}


class SessionOut(BaseModel):
    id: int
    table_id: int
    table_number: int
    people_count: int
    confirmed_people_count: int | None
    server_id: int | None
    server_name: str | None
    status: str
    service_charge_waived: bool
    opened_at: datetime
    confirmed_at: datetime | None
    last_activity_at: datetime
    closed_at: datetime | None
    devices_count: int
    cart_items: list[CartItemOut]
    orders: list[OrderOut]
    bill: BillOut | None


class GuestJoinResponse(BaseModel):
    session_token: str
    session: SessionOut


class ConfirmSessionRequest(BaseModel):
    confirmed_people_count: int = Field(ge=1, le=20)


class ServicePingRequest(BaseModel):
    kind: str = Field(pattern="^(WATER|CUTLERY|CALL_SERVER)$")


class ServicePingOut(BaseModel):
    id: int
    session_id: int
    table_number: int
    kind: str
    resolved: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class OrderItemStatusRequest(BaseModel):
    status: str = Field(pattern="^(PREPARING|READY|SERVED|REJECTED)$")
    rejection_reason: str | None = None
    mark_item_unavailable: bool = True


class ApplyDiscountRequest(BaseModel):
    discount: float = Field(ge=0)
    reason: str = Field(default="Manager discount", max_length=160)
    manager_pin: str = Field(min_length=4, max_length=20)


class WaiveServiceChargeRequest(BaseModel):
    waived: bool


class PrintBillRequest(BaseModel):
    printer_id: int | None = None
    is_reprint: bool = False


class SettlePaymentRequest(BaseModel):
    payment_mode: str = Field(pattern="^(CASH|CARD|UPI)$")
    payment_ref: str | None = None


class UpiWebhookRequest(BaseModel):
    bill_number: str
    payment_ref: str
    status: str = "SUCCESS"
    amount: float | None = None


class PrinterOut(BaseModel):
    id: int
    name: str
    type: str
    address: str
    paper_width: int
    location: str
    is_default: bool

    model_config = {"from_attributes": True}


class PrintJobOut(BaseModel):
    id: int
    type: str
    session_id: int | None
    order_id: int | None
    printer_id: int
    printer_name: str
    paper_width: int
    payload: str
    status: str
    is_reprint: bool
    attempts: int
    error_message: str | None
    created_at: datetime
    printed_at: datetime | None


class PrintJobReportRequest(BaseModel):
    status: str = Field(pattern="^(PRINTED|FAILED)$")
    error_message: str | None = None


class AuditLogOut(BaseModel):
    id: int
    entity: str
    entity_id: int
    action: str
    old_status: str | None
    new_status: str | None
    actor: str
    details: str | None
    timestamp: datetime

    model_config = {"from_attributes": True}
