import asyncio
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.background import check_session_timeouts_once
from app.database import Base, get_db
from app.main import app
from app.models import TableSession, utcnow
from app.seed import seed_initial_data


@pytest.fixture()
def client(tmp_path):
    db_file = tmp_path / "test_qr.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestingSessionLocal() as db:
        seed_initial_data(db)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        tc.testing_session_local = TestingSessionLocal  # type: ignore[attr-defined]
        yield tc
    app.dependency_overrides.clear()


def login_staff(client: TestClient, username: str) -> str:
    res = client.post("/api/auth/login", json={"username": username, "password": "demo123"})
    assert res.status_code == 200, res.text
    return res.json()["access_token"]


def test_full_dine_in_lifecycle_and_edge_cases(client: TestClient):
    server_token = login_staff(client, "arjun")
    kitchen_token = login_staff(client, "kitchen")
    manager_token = login_staff(client, "manager")

    server_hdr = {"Authorization": f"Bearer {server_token}"}
    kitchen_hdr = {"Authorization": f"Bearer {kitchen_token}"}
    manager_hdr = {"Authorization": f"Bearer {manager_token}"}

    # 1. Fixed QR scan on Table 3 + Guest Phone 1 joins
    info = client.get("/api/guest/tables/3/info")
    assert info.status_code == 200
    menu = info.json()["menu"]
    dosa = next(m for m in menu if m["name"] == "Masala Dosa")
    paneer = next(m for m in menu if m["name"] == "Paneer Tikka")
    mojito = next(m for m in menu if m["name"] == "Classic Virgin Mojito")

    join1 = client.post(
        "/api/guest/tables/3/join",
        json={"people_count": 3, "device_id": "dev-phone-1", "device_label": "Phone 1"},
    )
    assert join1.status_code == 200
    token1 = join1.json()["session_token"]
    session_id = join1.json()["session"]["id"]
    assert join1.json()["session"]["status"] == "PENDING_CONFIRMATION"

    # Cart is locked before server confirmation
    blocked = client.post(
        "/api/guest/cart",
        headers={"X-Session-Token": token1},
        json={"item_id": dosa["id"], "qty": 1},
    )
    assert blocked.status_code == 400

    # Phone 2 joins the same session
    join2 = client.post(
        "/api/guest/tables/3/join",
        json={"people_count": 3, "device_id": "dev-phone-2", "device_label": "Phone 2"},
    )
    assert join2.status_code == 200
    token2 = join2.json()["session_token"]
    assert join2.json()["session"]["id"] == session_id
    assert join2.json()["session"]["devices_count"] == 2

    # 2. Server confirms corrected head-count (4 people)
    confirm = client.post(
        f"/api/server/sessions/{session_id}/confirm",
        headers=server_hdr,
        json={"confirmed_people_count": 4},
    )
    assert confirm.status_code == 200
    assert confirm.json()["status"] == "ACTIVE"
    assert confirm.json()["confirmed_people_count"] == 4

    # 3. Both phones add to shared live cart (with variant & modifier)
    c1 = client.post(
        "/api/guest/cart",
        headers={"X-Session-Token": token1},
        json={
            "item_id": dosa["id"],
            "qty": 2,
            "variant_name": "Ghee Roast",
            "selected_modifiers": ["Cheese Topping"],
            "notes": "Crispy",
        },
    )
    assert c1.status_code == 200
    # 140 + 40 + 35 = 215 per unit
    assert c1.json()["cart_items"][0]["unit_price"] == 215.0

    c2 = client.post(
        "/api/guest/cart",
        headers={"X-Session-Token": token2},
        json={"item_id": mojito["id"], "qty": 1},
    )
    assert c2.status_code == 200
    assert len(c2.json()["cart_items"]) == 2

    # Place Round 1 order
    o1 = client.post("/api/guest/orders", headers={"X-Session-Token": token1})
    assert o1.status_code == 200
    assert len(o1.json()["orders"]) == 1
    assert len(o1.json()["cart_items"]) == 0

    # Quick service ping
    ping = client.post("/api/guest/service-ping", headers={"X-Session-Token": token2}, json={"kind": "WATER"})
    assert ping.status_code == 200

    # 4. Kitchen queue + partial out-of-stock rejection on Paneer in Round 2
    k_queue = client.get("/api/kitchen/queue?station=kitchen", headers=kitchen_hdr)
    assert k_queue.status_code == 200
    dosa_oi_id = k_queue.json()[0]["items"][0]["id"]
    client.patch(f"/api/kitchen/items/{dosa_oi_id}", headers=kitchen_hdr, json={"status": "READY"})

    # Server marks order 1 served
    order_id = o1.json()["orders"][0]["id"]
    served = client.post(f"/api/server/orders/{order_id}/serve", headers=server_hdr)
    assert served.status_code == 200

    # Round 2 add-on order with Paneer Tikka
    client.post("/api/guest/cart", headers={"X-Session-Token": token1}, json={"item_id": paneer["id"], "qty": 1})
    o2 = client.post("/api/guest/orders", headers={"X-Session-Token": token1})
    assert o2.status_code == 200
    assert len(o2.json()["orders"]) == 2
    paneer_oi_id = o2.json()["orders"][1]["items"][0]["id"]

    # Kitchen rejects Paneer Tikka as out-of-stock
    rej = client.patch(
        f"/api/kitchen/items/{paneer_oi_id}",
        headers=kitchen_hdr,
        json={"status": "REJECTED", "rejection_reason": "Sold out for dinner", "mark_item_unavailable": True},
    )
    assert rej.status_code == 200

    # 5. End Meal -> unified single bill (2*215 + 1*150 = 580 subtotal, rejected paneer excluded)
    ended = client.post("/api/guest/end-meal", headers={"X-Session-Token": token1})
    assert ended.status_code == 200
    bill = ended.json()["bill"]
    assert bill["subtotal"] == 580.0
    assert bill["cgst"] == 14.5
    assert bill["sgst"] == 14.5
    assert bill["service_charge"] == 29.0
    assert bill["total"] == 638.0

    # Waive service charge + apply Manager PIN discount (INR 80 with PIN 1234)
    waived = client.post(
        f"/api/server/sessions/{session_id}/waive-service-charge",
        headers=server_hdr,
        json={"waived": True},
    )
    assert waived.status_code == 200
    assert waived.json()["bill"]["service_charge"] == 0.0

    bad_pin = client.post(
        f"/api/server/sessions/{session_id}/discount",
        headers=server_hdr,
        json={"discount": 80, "reason": "Loyalty", "manager_pin": "0000"},
    )
    assert bad_pin.status_code == 403

    disc = client.post(
        f"/api/server/sessions/{session_id}/discount",
        headers=server_hdr,
        json={"discount": 80, "reason": "Loyalty", "manager_pin": "1234"},
    )
    assert disc.status_code == 200
    # 580 - 80 = 500 + 5% GST (25) = 525
    assert disc.json()["bill"]["total"] == 525.0

    # Print bill & verify print job + reprint flag
    p1 = client.post(f"/api/server/sessions/{session_id}/print-bill", headers=server_hdr, json={})
    assert p1.status_code == 200
    assert p1.json()["print_job"]["is_reprint"] is False

    p2 = client.post(f"/api/server/sessions/{session_id}/print-bill", headers=server_hdr, json={})
    assert p2.status_code == 200
    assert p2.json()["print_job"]["is_reprint"] is True

    # 6. UPI webhook settles bill, resets table, and invalidates old guest tokens
    bill_num = disc.json()["bill"]["bill_number"]
    webhook = client.post(
        "/api/payments/upi-webhook",
        json={"bill_number": bill_num, "payment_ref": "UPI-998877", "status": "SUCCESS"},
    )
    assert webhook.status_code == 200
    assert webhook.json()["session"]["status"] == "CLOSED"

    # Old guest tokens no longer work
    stale = client.get("/api/guest/session", headers={"X-Session-Token": token1})
    assert stale.status_code == 401

    # Table 3 is AVAILABLE again for the next guest
    t3_info = client.get("/api/guest/tables/3/info")
    assert t3_info.json()["table"]["status"] == "AVAILABLE"

    # Manager report & audit log reflect the completed bill
    rep = client.get("/api/manager/reports/summary", headers=manager_hdr)
    assert rep.status_code == 200
    assert rep.json()["paid_bills_count"] == 1
    assert rep.json()["total_revenue"] == 525.0


def test_phantom_rejection_and_timeout_reassignment(client: TestClient):
    server_token = login_staff(client, "arjun")
    server_hdr = {"Authorization": f"Bearer {server_token}"}

    join = client.post(
        "/api/guest/tables/1/join",
        json={"people_count": 2, "device_id": "prank-1", "device_label": "Unknown"},
    )
    sid = join.json()["session"]["id"]
    old_server_id = join.json()["session"]["server_id"]

    # Backdate opened_at by 3 minutes to trigger 2-minute timeout reassignment
    with client.testing_session_local() as db:  # type: ignore[attr-defined]
        sess = db.get(TableSession, sid)
        sess.opened_at = utcnow() - timedelta(minutes=3)
        db.commit()
        res = asyncio.run(check_session_timeouts_once(db))
        assert res["reassigned"] == 1
        db.refresh(sess)
        assert sess.server_id != old_server_id

    # Reject phantom scan -> table resets to AVAILABLE
    rej = client.post(f"/api/server/sessions/{sid}/reject", headers=server_hdr)
    assert rej.status_code == 200
    assert rej.json()["status"] == "REJECTED"
    assert client.get("/api/guest/tables/1/info").json()["table"]["status"] == "AVAILABLE"
