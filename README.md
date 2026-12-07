# QR Dine-In Ordering System

Full-stack QR dine-in ordering, kitchen/bar display (KDS), unified GST billing, thermal printing queue, and live split-screen simulator for a 5-table hotel / restaurant.

## Features Implemented (Phases 1–6)
- **Fixed Table QR + Rotating Session Token:** Permanent `/t/{1..5}` QR codes; closing or rejecting a session invalidates all prior guest tokens.
- **Server-Gated Confirmation:** Guests enter head-count (`PENDING_CONFIRMATION`), browse the menu, and stage a local draft cart while waiting. Assigned server verifies head-count in person to unlock ordering (`ACTIVE`), or rejects phantom scans.
- **Shared Live Table Cart:** Multiple phones at the same table (`session_devices`) share a real-time cart over WebSockets.
- **Kitchen & Bar Display (KDS):** Station-routed tickets (`kitchen` vs `bar`), item-level statuses (`PLACED -> PREPARING -> READY -> SERVED`), and partial out-of-stock (`86`) rejections that automatically exclude the item from the bill.
- **Add-On Orders & Single Unified Bill:** Unlimited add-on rounds merge into one `table_session` and one unified GST bill (`CGST 2.5% + SGST 2.5%`, optional `service_charge`, 1-tap waive, Manager-PIN discount).
- **Thermal Print Queue & Virtual ESC/POS Simulator:** Decoupled `print_jobs` queue with browser-based 58/80mm thermal preview, standalone `python-escpos` LAN agent (`print_agent/agent.py`), `REPRINT` logging, and auto-retry.
- **UPI Webhook & Table Reset:** Dynamic `upi://pay` QR, webhook endpoint (`/api/payments/upi-webhook`), cash/card settlement, and automatic table reset.
- **Background Timeouts & Portfolio `/demo`:** 2-minute unconfirmed alert/reassign, 20-minute idle expiry, Manager reports/audit log, and a Split-Screen Live Simulator at `/demo`.

## Quick Start (Local Dev)

### 1. Backend (FastAPI)
```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
*(Uses SQLite `qr_dinein.db` by default; set `DATABASE_URL` to PostgreSQL in `.env` or use `docker-compose up`.)*

### 2. Frontend (React + Vite)
```powershell
cd frontend
npm run dev
```
Open `http://localhost:5173` (or `http://localhost:5173/demo` for the split-screen simulator).

### Demo Credentials
- **Staff Password (all demo accounts):** `demo123`
- **Usernames:** `arjun` (Server), `priya` (Server), `kitchen` (Kitchen), `bar` (Bar), `manager` (Manager)
- **Manager PIN (for discounts):** `1234`

## Free Cloud Deployment (Neon + Render + Vercel / Cloudflare Pages)

1. **Database — Neon (Free PostgreSQL):**
   - Create a free project on [neon.tech](https://neon.tech) and copy the connection string (`postgresql://...`).
2. **Backend — Render (Free Web Service):**
   - Push this repo to GitHub and create a **New Blueprint** (uses `render.yaml`) or **New Web Service** with root directory `backend`:
     - Build Command: `pip install -r requirements.txt`
     - Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
   - Set environment variables:
     - `DATABASE_URL`: your Neon connection string (auto-normalized to `postgresql+psycopg://`)
     - `JWT_SECRET`: random secret string
     - `PUBLIC_BASE_URL`: your frontend URL (added after step 3)
     - `CORS_ORIGINS`: your frontend URL (or `*`)
3. **Frontend — Vercel or Cloudflare Pages:**
   - Set **Root Directory** to `frontend`, Build Command to `npm run build`, Output Directory to `dist`.
   - Set environment variable `VITE_API_URL` = `https://your-backend.onrender.com` (no trailing slash).
   - `frontend/vercel.json` (for Vercel) and `frontend/public/_redirects` (for Cloudflare Pages) handle SPA routing for `/t/3`, `/staff`, `/kitchen`, `/manager`, and `/demo`.
4. **Update Render `PUBLIC_BASE_URL` & `CORS_ORIGINS`:**
   - Paste your deployed Vercel/Cloudflare URL (e.g. `https://qr-dinein.vercel.app`) into Render's `PUBLIC_BASE_URL` and `CORS_ORIGINS` env vars so downloadable PNG QRs and CORS point to your live site.

## Running Tests
```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest -v
```
