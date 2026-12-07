import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ChefHat, LayoutDashboard, MonitorPlay, QrCode, Smartphone, UtensilsCrossed } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { apiFetch } from "../api";
import { DiningTable } from "../types";

export function LandingPage() {
  const [tables, setTables] = useState<DiningTable[]>([]);

  useEffect(() => {
    apiFetch<DiningTable[]>("/api/manager/tables")
      .then(setTables)
      .catch(() => {});
  }, []);

  return (
    <div className="container">
      <div className="card" style={{ marginBottom: 20, padding: 24, background: "linear-gradient(135deg, #0f172a, #1e293b)", color: "#fff" }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: 16 }}>
          <div>
            <div className="badge badge-amber" style={{ marginBottom: 8 }}>
              5-Table Hotel & Restaurant System
            </div>
            <h1 style={{ margin: "0 0 6px", fontSize: "1.65rem" }}>Spice Garden Bistro — QR Dine-In Platform</h1>
            <p style={{ margin: 0, color: "#cbd5e1", maxWidth: 680, fontSize: "0.92rem" }}>
              Scan a fixed table QR, verify head-count with the assigned server, share a live table cart across phones,
              route tickets to Kitchen &amp; Bar, and settle one unified GST bill with ESC/POS thermal printing &amp; UPI.
            </p>
          </div>
          <Link to="/demo" className="btn btn-primary" style={{ padding: "12px 18px", fontSize: "0.95rem" }}>
            <MonitorPlay size={18} /> Open Split-Screen Live Demo
          </Link>
        </div>
      </div>

      <h2 style={{ fontSize: "1.05rem", marginBottom: 10, display: "flex", alignItems: "center", gap: 8 }}>
        <QrCode size={18} /> Guest Table QR Entry (Scan or Click)
      </h2>
      <div className="grid-3" style={{ marginBottom: 24 }}>
        {(tables.length ? tables : [1, 2, 3, 4, 5].map((n) => ({ id: n, number: n, label: `Table ${n}`, status: "AVAILABLE", qr_token: "" }))).map((t) => {
          const tableUrl = `${window.location.origin}/t/${t.number}`;
          return (
            <Link key={t.number} to={`/t/${t.number}`} className="card" style={{ display: "flex", alignItems: "center", gap: 14 }}>
              <div style={{ padding: 6, background: "#fff", border: "1px solid var(--border)", borderRadius: 8 }}>
                <QRCodeSVG value={tableUrl} size={64} />
              </div>
              <div>
                <div style={{ fontWeight: 700, fontSize: "1rem" }}>{t.label}</div>
                <span className={`badge ${t.status === "OCCUPIED" ? "badge-amber" : "badge-emerald"}`}>
                  {t.status}
                </span>
                <div style={{ fontSize: "0.78rem", color: "var(--text-muted)", marginTop: 4 }}>/t/{t.number} →</div>
              </div>
            </Link>
          );
        })}
      </div>

      <h2 style={{ fontSize: "1.05rem", marginBottom: 10 }}>Role Consoles</h2>
      <div className="grid-3">
        <Link to="/staff" className="card">
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 6 }}>
            <Smartphone size={20} color="#d97706" />
            <strong>Server PWA</strong>
          </div>
          <p style={{ margin: 0, fontSize: "0.85rem", color: "var(--text-muted)" }}>
            Confirm head-count, reject phantom scans, deliver ready dishes, waive service charge, print bills &amp; settle payments.
          </p>
        </Link>
        <Link to="/kitchen" className="card">
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 6 }}>
            <ChefHat size={20} color="#059669" />
            <strong>Kitchen &amp; Bar KDS</strong>
          </div>
          <p style={{ margin: 0, fontSize: "0.85rem", color: "var(--text-muted)" }}>
            Station-filtered KOT tickets, Preparing / Ready toggles, and partial out-of-stock item rejection.
          </p>
        </Link>
        <Link to="/manager" className="card">
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 6 }}>
            <LayoutDashboard size={20} color="#2563eb" />
            <strong>Manager &amp; Virtual Printer</strong>
          </div>
          <p style={{ margin: 0, fontSize: "0.85rem", color: "var(--text-muted)" }}>
            Menu &amp; 86-stock controls, QR downloads, 58/80mm ESC/POS receipt simulator, audit log &amp; daily GST reports.
          </p>
        </Link>
      </div>
      <div style={{ marginTop: 18, fontSize: "0.8rem", color: "var(--text-muted)", display: "flex", alignItems: "center", gap: 6 }}>
        <UtensilsCrossed size={14} /> Demo staff password: <code>demo123</code> | Manager PIN for discounts: <code>1234</code>
      </div>
    </div>
  );
}
