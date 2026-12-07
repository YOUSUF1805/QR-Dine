# QR Dine-In Ordering System — Implementation Plan

Clean flow, gap fixes, data model, thermal printing, and tech stack for a 5-table hotel / restaurant.

## Core Design Principles
- **Fixed Physical QR + Rotating Session Token:** Table stickers point to fixed URLs (`/t/{table_number}`). Scanning creates or joins a `table_session` and issues a rotating `session_token` bound to that session. Closing a session invalidates all old tokens without reprinting QR stickers.
- **Server-Gated Unlock:** Guests enter head-count (`PENDING_CONFIRMATION`) and can browse the menu and stage a local draft cart while waiting. The assigned server confirms the head-count in person before ordering unlocks (`ACTIVE`).
- **Shared Live Table Cart:** All phones (`session_devices`) joined to the same `table_session` share a real-time cart over WebSockets.
- **Item-Level Kitchen/Bar Workflow:** `order_items` track `PLACED -> PREPARING -> READY -> SERVED / REJECTED` independently across `kitchen` and `bar` stations, enabling partial out-of-stock rejections without cancelling whole orders.
- **Strictly Single Unified Bill:** One bill per `table_session` (no bill splitting), with `price_at_order` snapshots, item-wise CGST/SGST, optional service charge (1-tap waive), and Manager-PIN discounts.
- **Print Job Queue + Virtual Simulator:** Decoupled `print_jobs` queue supporting a browser-based Virtual 58mm/80mm ESC/POS Simulator, a `python-escpos` LAN print agent, and an on-screen/PDF fallback.

---

## Phased Build Roadmap

### Phase 1: Foundation, Menu, Tables & QR Session Entry
- **Backend & DB:** FastAPI + SQLAlchemy + Alembic + PostgreSQL (with SQLite compatibility for local/CI tests). Core models: `tables`, `staff`, `menu_items` (`diet_type`, `station`, `tax_rate`, JSONB `variants`/`modifiers`), `table_sessions`, `session_devices`.
- **QR & Session Entry:** Fixed QR generation (`/t/1`..`/t/5`) via `qrcode`, guest head-count entry, rotating `session_token`, browse-only menu + local draft cart staging.

### Phase 2: Real-Time Server Confirmation, Shared Cart & Ordering
- **Auth & Assignment:** JWT staff auth (`SERVER`, `KITCHEN`, `MANAGER`), shift toggle (`is_on_shift`), least-busy/round-robin server auto-assignment.
- **WebSockets:** Real-time events (`session.created`, `session.confirmed`, `session.rejected`, `order.placed`, `cart.updated`, `service.ping`).
- **Features:** Server confirm head-count / reject phantom scan, shared live table cart across table phones, order submission with `price_at_order`, quick service pills (*Water/Cutlery*, *Call Server*).

### Phase 3: Kitchen & Bar Display + Live Status Tracking
- **Station Displays:** Dedicated/filterable Kitchen (`kitchen`) and Bar (`bar`) queues.
- **Item Statuses & Stock:** `PLACED -> PREPARING -> READY -> SERVED / REJECTED`. Partial out-of-stock rejection marks `menu_items.is_available = false`, excludes item from billing, and notifies guest + server.
- **Live Guest Tracker:** Real-time dish progress (`Placed -> Cooking -> Ready -> Served`) and server ready alerts.

### Phase 4: Add-On Orders & Unified Session Billing
- **Add-On Orders:** Unlimited add-on rounds merged into the same `table_session` and assigned server.
- **End Meal & Bill Generation:** `BILL_REQUESTED` locks ordering; single unified `bills` record computed from non-rejected items (`subtotal`, `CGST`, `SGST`, `service_charge`, `discount`, `total`).
- **Adjustments:** Manager-PIN discount and 1-tap waive service charge, logged to `audit_log`.

### Phase 5: Print Queue, Virtual ESC/POS Preview & UPI Payments
- **Print Queue (`printers`, `print_jobs`):** `QUEUED -> PRINTED / FAILED`, auto-retry x2, `REPRINT` tagging and audit logging.
- **Targets:** Browser Virtual 58mm/80mm ESC/POS Receipt & KOT Simulator + standalone `python-escpos` LAN agent (WebSocket client) + on-screen fallback.
- **Payments & Reset:** Dynamic `upi://pay` QR + payment webhook endpoint (`PAID`), server Cash/Card settlement, table reset to `AVAILABLE`, and `session_token` invalidation.

### Phase 6: Manager Dashboard, Timeouts, Audit Log & Portfolio Demo Mode
- **Manager Admin:** Menu/price/stock CRUD, staff shift management, table QR sheet export, `audit_log` viewer, and daily sales/GST reports.
- **Background Timeouts:** 2-minute unconfirmed session alert/reassignment and 20-minute idle session expiry monitor.
- **Portfolio `/demo` Mode:** Seeded 5-table restaurant + Split-Screen Live Simulator (Guest + Server + Kitchen/Bar + Virtual Printer in one view).
