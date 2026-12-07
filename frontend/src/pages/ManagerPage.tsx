import { useCallback, useEffect, useState } from "react";
import { QRCodeSVG } from "qrcode.react";
import { apiFetch, apiUrl, connectWs } from "../api";
import { StaffLoginBar } from "../components/StaffLoginBar";
import { VirtualPrinter } from "../components/VirtualPrinter";
import { AuditLogEntry, DiningTable, MenuItem, PrintJob, Staff } from "../types";

export function ManagerPage() {
  const [token, setToken] = useState<string | null>(null);
  const [, setStaff] = useState<Staff | null>(null);
  const [tab, setTab] = useState<"reports" | "menu" | "tables" | "printers" | "staff" | "audit">("reports");
  const [summary, setSummary] = useState<any>(null);
  const [menu, setMenu] = useState<MenuItem[]>([]);
  const [tables, setTables] = useState<DiningTable[]>([]);
  const [jobs, setJobs] = useState<PrintJob[]>([]);
  const [staffList, setStaffList] = useState<Staff[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);

  const [newName, setNewName] = useState("");
  const [newCat, setNewCat] = useState("Mains");
  const [newPrice, setNewPrice] = useState("220");
  const [newStation, setNewStation] = useState<"kitchen" | "bar">("kitchen");
  const [newDiet, setNewDiet] = useState<"VEG" | "NON_VEG" | "VEGAN" | "EGG">("VEG");

  const loadAll = useCallback(async () => {
    if (!token) return;
    const [rep, m, t, pj, st, al] = await Promise.all([
      apiFetch("/api/manager/reports/summary", { token }),
      apiFetch<MenuItem[]>("/api/manager/menu", { token }),
      apiFetch<DiningTable[]>("/api/manager/tables", { token }),
      apiFetch<PrintJob[]>("/api/print-jobs", { token }),
      apiFetch<Staff[]>("/api/manager/staff", { token }),
      apiFetch<AuditLogEntry[]>("/api/manager/audit-log", { token }),
    ]);
    setSummary(rep);
    setMenu(m);
    setTables(t);
    setJobs(pj);
    setStaffList(st);
    setAuditLogs(al);
  }, [token]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  useEffect(() => {
    if (!token) return;
    return connectWs("role:MANAGER", () => loadAll());
  }, [token, loadAll]);

  const toggleAvailability = async (item: MenuItem) => {
    if (!token) return;
    await apiFetch(`/api/manager/menu/${item.id}`, {
      method: "PATCH",
      token,
      body: JSON.stringify({ is_available: !item.is_available }),
    });
    loadAll();
  };

  const addMenuItem = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!token || !newName.trim()) return;
    await apiFetch("/api/manager/menu", {
      method: "POST",
      token,
      body: JSON.stringify({
        name: newName.trim(),
        category: newCat,
        price: Number(newPrice),
        station: newStation,
        diet_type: newDiet,
      }),
    });
    setNewName("");
    loadAll();
  };

  const toggleShift = async (target: Staff) => {
    if (!token) return;
    await apiFetch(`/api/manager/staff/${target.id}/shift`, {
      method: "PATCH",
      token,
      body: JSON.stringify({ is_on_shift: !target.is_on_shift }),
    });
    loadAll();
  };

  const retryPrintJob = async (jobId: number) => {
    await apiFetch(`/api/print-jobs/${jobId}/retry`, { method: "POST" });
    loadAll();
  };

  return (
    <div className="container">
      <StaffLoginBar
        allowedRoles={["MANAGER"]}
        storageKey="staff_manager_auth"
        onAuthChange={(t, s) => {
          setToken(t);
          setStaff(s);
        }}
      />

      {!token ? null : (
        <>
          <div className="tabs">
            {(
              [
                ["reports", "Reports & KPIs"],
                ["menu", "Menu & Stock (86)"],
                ["tables", "Tables & Fixed QRs"],
                ["printers", `Virtual Printer (${jobs.length})`],
                ["staff", "Staff Shifts"],
                ["audit", "Audit Log"],
              ] as const
            ).map(([k, label]) => (
              <button key={k} className={`tab-btn ${tab === k ? "active" : ""}`} onClick={() => setTab(k)}>
                {label}
              </button>
            ))}
          </div>

          {tab === "reports" && summary && (
            <div>
              <div className="grid-3" style={{ marginBottom: 16 }}>
                <div className="card">
                  <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>Paid Revenue</div>
                  <div style={{ fontSize: "1.6rem", fontWeight: 800 }}>₹{summary.total_revenue.toFixed(2)}</div>
                </div>
                <div className="card">
                  <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>GST Collected</div>
                  <div style={{ fontSize: "1.6rem", fontWeight: 800 }}>₹{summary.total_gst.toFixed(2)}</div>
                </div>
                <div className="card">
                  <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>Paid Bills / Active Tables</div>
                  <div style={{ fontSize: "1.6rem", fontWeight: 800 }}>
                    {summary.paid_bills_count} / {summary.active_sessions}
                  </div>
                </div>
              </div>
              <div className="card">
                <h3 style={{ margin: "0 0 10px" }}>Top Selling Items</h3>
                {summary.top_items.length === 0 ? (
                  <div style={{ color: "var(--text-muted)" }}>No orders placed yet.</div>
                ) : (
                  summary.top_items.map((ti: any) => (
                    <div key={ti.name} style={{ display: "flex", justifyContent: "space-between", padding: "6px 0", borderTop: "1px solid var(--surface-muted)" }}>
                      <span>
                        {ti.name} ({ti.qty} sold)
                      </span>
                      <strong>₹{ti.revenue.toFixed(2)}</strong>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}

          {tab === "menu" && (
            <div>
              <form className="card" onSubmit={addMenuItem} style={{ marginBottom: 14, display: "flex", gap: 8, flexWrap: "wrap" }}>
                <input className="input" style={{ flex: 2, minWidth: 160 }} placeholder="New Dish Name" value={newName} onChange={(e) => setNewName(e.target.value)} />
                <input className="input" style={{ flex: 1, minWidth: 110 }} placeholder="Category" value={newCat} onChange={(e) => setNewCat(e.target.value)} />
                <input className="input" style={{ width: 90 }} type="number" placeholder="Price" value={newPrice} onChange={(e) => setNewPrice(e.target.value)} />
                <select className="select" style={{ width: 110 }} value={newStation} onChange={(e) => setNewStation(e.target.value as any)}>
                  <option value="kitchen">Kitchen</option>
                  <option value="bar">Bar</option>
                </select>
                <select className="select" style={{ width: 110 }} value={newDiet} onChange={(e) => setNewDiet(e.target.value as any)}>
                  <option value="VEG">Veg</option>
                  <option value="NON_VEG">Non-Veg</option>
                  <option value="VEGAN">Vegan</option>
                  <option value="EGG">Egg</option>
                </select>
                <button className="btn btn-primary" type="submit">
                  Add Dish
                </button>
              </form>
              <div className="grid-2">
                {menu.map((item) => (
                  <div key={item.id} className="card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                    <div>
                      <strong>{item.name}</strong> <span className="badge badge-slate">{item.station}</span>
                      <div style={{ fontSize: "0.82rem", color: "var(--text-muted)" }}>
                        {item.category} • ₹{item.price.toFixed(0)}
                      </div>
                    </div>
                    <button
                      className={`btn btn-sm ${item.is_available ? "btn-emerald" : "btn-danger"}`}
                      onClick={() => toggleAvailability(item)}
                    >
                      {item.is_available ? "In Stock" : "Out of Stock (86)"}
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}

          {tab === "tables" && (
            <div className="grid-3">
              {tables.map((t) => {
                const url = `${window.location.origin}/t/${t.number}`;
                return (
                  <div key={t.id} className="card" style={{ textAlign: "center" }}>
                    <h3>{t.label}</h3>
                    <QRCodeSVG value={url} size={130} />
                    <div style={{ fontSize: "0.78rem", color: "var(--text-muted)", margin: "8px 0" }}>{url}</div>
                    <a
                      className="btn btn-outline btn-sm"
                      href={apiUrl(`/api/manager/tables/${t.number}/qr.png`)}
                      download={`table-${t.number}-qr.png`}
                    >
                      Download PNG QR
                    </a>
                  </div>
                );
              })}
            </div>
          )}

          {tab === "printers" && <VirtualPrinter jobs={jobs} onRetry={retryPrintJob} />}

          {tab === "staff" && (
            <div className="grid-2">
              {staffList.map((s) => (
                <div key={s.id} className="card" style={{ display: "flex", justifyContent: "space-between", alignItems: "center" }}>
                  <div>
                    <strong>{s.name}</strong> <span className="badge badge-blue">{s.role}</span>
                    <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>@{s.username}</div>
                  </div>
                  <button
                    className={`btn btn-sm ${s.is_on_shift ? "btn-emerald" : "btn-outline"}`}
                    onClick={() => toggleShift(s)}
                  >
                    {s.is_on_shift ? "On Shift" : "Off Shift"}
                  </button>
                </div>
              ))}
            </div>
          )}

          {tab === "audit" && (
            <div className="card" style={{ overflowX: "auto" }}>
              <table style={{ width: "100%", borderCollapse: "collapse", fontSize: "0.82rem" }}>
                <thead>
                  <tr style={{ textAlign: "left", borderBottom: "1px solid var(--border)" }}>
                    <th style={{ padding: 6 }}>Action</th>
                    <th style={{ padding: 6 }}>Actor</th>
                    <th style={{ padding: 6 }}>Details</th>
                    <th style={{ padding: 6 }}>Time</th>
                  </tr>
                </thead>
                <tbody>
                  {auditLogs.map((al) => (
                    <tr key={al.id} style={{ borderBottom: "1px solid var(--surface-muted)" }}>
                      <td style={{ padding: 6 }}>
                        <span className="badge badge-slate">{al.action}</span>
                      </td>
                      <td style={{ padding: 6 }}>{al.actor}</td>
                      <td style={{ padding: 6 }}>{al.details || `${al.old_status || ""} -> ${al.new_status || ""}`}</td>
                      <td style={{ padding: 6 }}>{new Date(al.timestamp).toLocaleTimeString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
}
