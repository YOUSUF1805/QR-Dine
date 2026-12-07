from urllib.parse import quote

from sqlalchemy.orm import Session

from ..config import settings
from ..models import Bill, TableSession


def compute_and_upsert_bill(
    db: Session,
    session: TableSession,
    discount: float | None = None,
    discount_reason: str | None = None,
) -> Bill:
    """Compute or refresh the single unified bill for a table_session."""
    bill = session.bill
    if not bill:
        bill_num = f"BILL-{1000 + session.id}"
        bill = Bill(
            session_id=session.id,
            bill_number=bill_num,
            service_charge_rate=settings.SERVICE_CHARGE_RATE,
            service_charge_waived=session.service_charge_waived,
        )
        db.add(bill)
        db.flush()

    active_items = [
        item
        for order in session.orders
        if order.status != "CANCELLED"
        for item in order.items
        if item.status != "REJECTED"
    ]

    subtotal = round(sum(item.price_at_order * item.qty for item in active_items), 2)
    if discount is not None:
        bill.discount = round(min(discount, subtotal), 2)
    else:
        bill.discount = round(min(bill.discount, subtotal), 2)

    if discount_reason is not None:
        bill.discount_reason = discount_reason

    bill.service_charge_waived = session.service_charge_waived

    discount_ratio = (subtotal - bill.discount) / subtotal if subtotal > 0 else 0.0
    total_tax = 0.0
    for item in active_items:
        line_total = item.price_at_order * item.qty
        taxable_line = line_total * discount_ratio
        total_tax += taxable_line * (item.tax_rate_at_order / 100.0)

    half_tax = round(total_tax / 2.0, 2)
    bill.subtotal = subtotal
    bill.cgst = half_tax
    bill.sgst = half_tax

    discounted_subtotal = max(0.0, round(subtotal - bill.discount, 2))
    if bill.service_charge_waived:
        bill.service_charge = 0.0
    else:
        bill.service_charge = round(discounted_subtotal * (bill.service_charge_rate / 100.0), 2)

    bill.total = round(discounted_subtotal + bill.cgst + bill.sgst + bill.service_charge, 2)
    bill.upi_uri = (
        f"upi://pay?pa={quote(settings.HOTEL_UPI_ID)}"
        f"&pn={quote(settings.HOTEL_NAME)}"
        f"&am={bill.total:.2f}&cu=INR&tn={quote(bill.bill_number)}"
    )
    db.flush()
    return bill
