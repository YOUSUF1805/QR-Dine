import { useCallback, useEffect, useState } from "react";
import { BellRing, Check, CreditCard, Printer, Tag, XCircle } from "lucide-react";
import { apiFetch, connectWs } from "../api";
import { StaffLoginBar } from "../components/StaffLoginBar";
import { DiningTable, ServicePing, Staff, TableSession } from "../types";

interface Props {
  compact?: boolean;
}

export function StaffPage({ compact = false }: Props) {
  const [token, setToken] = useState<string | null>(null);
  const [, setStaff] = useState<Staff | null>(null);
  const [sessions, setSessions] = useState<TableSession[]>([]);
  const [pings, setPings] = useState<ServicePing[]>([]);
  const [tables, setTables] = useState<DiningTable[]>([]);
  const [headCounts, setHeadCounts] = useState<Record<number, number>>({});
  const [discountModal, setDiscountModal] = useState<TableSession | null>(null);
  const [discountAmt, setDiscountAmt] = useState("50");
  const [discountReason, setDiscountReason] = useState("Guest goodwill");
  const [managerPin, setManagerPin] = useState("1234");
  const [alertMsg, setAlertMsg] = useState("");
  const [error, setError] = useState("");

  const loadDashboard = useCallback(async () => {
    if (!token) return;
    try {
      const data = await apiFetch<{
        sessions: TableSession[];
        pings: ServicePing[];
        tables: DiningTable[];
      }>("/api/server/dashboard", { token });
      setSessions(data.sessions);
      setPings(data.pings);
      setTables(data.tables);
      setHeadCounts((prev) => {
        const next = { ...prev };
        for (const s of data.sessions) {
          if (next[s.id] === undefined) next[s.id] = s.people_count;
        }
        return next;
      });
    } catch (e: any) {
      setError(e.message);
    }
  }, [token]);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  useEffect(() => {
    if (!token) return;
    return connectWs("role:SERVER", (event, data) => {
      if (event === "order.ready") {
        setAlertMsg(`Table ${data.table_number}: ${data.item_name} is READY to serve!`);
      } else if (event === "session.created") {
        setAlertMsg(`New scan at Table ${data.table_number} (${data.people_count} guests) — confirm head-count!`);
      } else if (event === "meal.ended") {
        setAlertMsg(`Table ${data.table_number} requested the bill!`);
      } else if (event === "service.ping") {
        setAlertMsg(`Table ${data.table_number} requested ${data.kind}!`);
      }
      loadDashboard();
    });
  }, [token, loadDashboard]);

  const confirmSession = async (sessionId: number) => {
    if (!token) return;
    setError("");
    try {
      await apiFetch(`/api/server/sessions/${sessionId}/confirm`, {
        method: "POST",
        token,
        body: JSON.stringify({ confirmed_people_count: headCounts[sessionId] || 2 }),
      });
      loadDashboard();
    } catch (e: any) {
      setError(e.message);
    }
  };

  const rejectSession = async (sessionId: number) => {
    if (!token) return;
    try {
      await apiFetch(`/api/server/sessions/${sessionId}/reject`, { method: "POST", token });
      loadDashboard();
    } catch (e: any) {
      setError(e.message);
    }
  };

  const markServed = async (orderId: number) => {
    if (!token) return;
    await apiFetch(`/api/server/orders/${orderId}/serve`, { method: "POST", token });
    loadDashboard();
  };

  const resolvePing = async (pingId: number) => {
    if (!token) return;
    await apiFetch(`/api/server/pings/${pingId}/resolve`, { method: "POST", token });
    loadDashboard();
  };

  const waiveServiceCharge = async (sessionId: number, waived: boolean) => {
    if (!token) return;
    await apiFetch(`/api/server/sessions/${sessionId}/waive-service-charge`, {
      method: "POST",
      token,
      body: JSON.stringify({ waived }),
    });
    loadDashboard();
  };

  const applyDiscount = async () => {
    if (!token || !discountModal) return;
    setError("");
    try {
      await apiFetch(`/api/server/sessions/${discountModal.id}/discount`, {
        method: "POST",
        token,
        body: JSON.stringify({
          discount: Number(discountAmt),
          reason: discountReason,
          manager_pin: managerPin,
        }),
      });
      setDiscountModal(null);
      loadDashboard();
    } catch (e: any) {
      setError(e.message);
    }
  };

  const printBill = async (sessionId: number) => {
    if (!token) return;
    try {
      await apiFetch(`/api/server/sessions/${sessionId}/print-bill`, {
        method: "POST",
        token,
        body: JSON.stringify({}),
      });
      setAlertMsg("Bill queued & printed to thermal printer!");
      loadDashboard();
    } catch (e: any) {
      setError(e.message);
    }
  };

  const settlePayment = async (sessionId: number, mode: "CASH" | "CARD" | "UPI") => {
    if (!token) return;
    await apiFetch(`/api/server/sessions/${sessionId}/settle`, {
      method: "POST",
      token,
      body: JSON.stringify({ payment_mode: mode }),
    });
    loadDashboard();
  };

  return (
    <div className={compact ? "" : "container"}>
      <StaffLoginBar
        allowedRoles={["SERVER", "MANAGER"]}
        storageKey="staff_server_auth"
        compact={compact}
        onAuthChange={(t, s) => {
          setToken(t);
          setStaff(s);
        }}
      />

      {!token ? null : (
        <>
          {alertMsg && (
            <div className="alert-banner alert-amber">
              <span style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <BellRing size={16} /> {alertMsg}
              </span>
              <button className="btn btn-outline btn-sm" onClick={() => setAlertMsg("")}>
                Dismiss
              </button>
            </div>
          )}
          {error && <div className="alert-banner alert-red">{error}</div>}

          {/* Table strip */}
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap", marginBottom: 14 }}>
            {tables.map((t) => (
              <div
                key={t.id}
                className="card"
                style={{ padding: "8px 12px", display: "flex", alignItems: "center", gap: 8 }}
              >
                <strong>{t.label}</strong>
                <span className={`badge ${t.status === "OCCUPIED" ? "badge-amber" : "badge-emerald"}`}>
                  {t.status}
                </span>
              </div>
            ))}
          </div>

          {/* Service Pings */}
          {pings.length > 0 && (
            <div className="card" style={{ marginBottom: 14, borderColor: "var(--primary)" }}>
              <strong style={{ display: "block", marginBottom: 8 }}>Guest Service Requests</strong>
              <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
                {pings.map((p) => (
                  <div
                    key={p.id}
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: 8,
                      background: "var(--primary-soft)",
                      padding: "6px 10px",
                      borderRadius: 8,
                      fontSize: "0.84rem",
                    }}
                  >
                    <strong>Table {p.table_number}:</strong> {p.kind.replace("_", " ")}
                    <button className="btn btn-emerald btn-sm" onClick={() => resolvePing(p.id)}>
                      Done
                    </button>
                  </div>
                ))}
              </div>
            </div>
          )}

          {sessions.length === 0 ? (
            <div className="card" style={{ textAlign: "center", color: "var(--text-muted)", padding: 24 }}>
              No active tables right now. Guests can scan any Table QR (1–5) to begin.
            </div>
          ) : (
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              {sessions.map((s) => (
                <div key={s.id} className="card">
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8, flexWrap: "wrap", marginBottom: 8 }}>
                    <div>
                      <strong style={{ fontSize: "1.05rem" }}>Table {s.table_number}</strong>{" "}
                      <span className="badge badge-slate">Session #{s.id}</span>{" "}
                      <span
                        className={`badge ${
                          s.status === "PENDING_CONFIRMATION"
                            ? "badge-amber"
                            : s.status === "ACTIVE"
                              ? "badge-emerald"
                              : "badge-blue"
                        }`}
                      >
                        {s.status}
                      </span>
                    </div>
                    <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
                      Assigned: <strong>{s.server_name || "Unassigned"}</strong>
                    </div>
                  </div>

                  {s.status === "PENDING_CONFIRMATION" && (
                    <div
                      style={{
                        background: "var(--primary-soft)",
                        padding: 10,
                        borderRadius: 8,
                        display: "flex",
                        alignItems: "center",
                        justifyContent: "space-between",
                        flexWrap: "wrap",
                        gap: 8,
                      }}
                    >
                      <div style={{ display: "flex", alignItems: "center", gap: 8, fontSize: "0.86rem" }}>
                        <span>Verify head-count:</span>
                        <button
                          className="btn btn-outline btn-sm"
                          onClick={() =>
                            setHeadCounts((p) => ({ ...p, [s.id]: Math.max(1, (p[s.id] || s.people_count) - 1) }))
                          }
                        >
                          -
                        </button>
                        <strong>{headCounts[s.id] ?? s.people_count}</strong>
                        <button
                          className="btn btn-outline btn-sm"
                          onClick={() =>
                            setHeadCounts((p) => ({ ...p, [s.id]: (p[s.id] || s.people_count) + 1 }))
                          }
                        >
                          +
                        </button>
                      </div>
                      <div style={{ display: "flex", gap: 6 }}>
                        <button className="btn btn-emerald btn-sm" onClick={() => confirmSession(s.id)}>
                          <Check size={14} /> Confirm &amp; Unlock Menu
                        </button>
                        <button className="btn btn-danger btn-sm" onClick={() => rejectSession(s.id)}>
                          <XCircle size={14} /> Reject Phantom
                        </button>
                      </div>
                    </div>
                  )}

                  {/* Orders */}
                  {s.orders.length > 0 && (
                    <div style={{ marginTop: 10, display: "flex", flexDirection: "column", gap: 6 }}>
                      {s.orders.map((o) => (
                        <div
                          key={o.id}
                          style={{
                            padding: 8,
                            background: "var(--surface-muted)",
                            borderRadius: 8,
                            display: "flex",
                            justifyContent: "space-between",
                            alignItems: "center",
                            gap: 8,
                            flexWrap: "wrap",
                            fontSize: "0.83rem",
                          }}
                        >
                          <div>
                            <strong>Round #{o.order_number}</strong> ({o.status}):{" "}
                            {o.items
                              .map(
                                (i) =>
                                  `${i.qty}× ${i.item_name} [${i.status}]`
                              )
                              .join(", ")}
                          </div>
                          {o.status !== "SERVED" && o.status !== "CANCELLED" && (
                            <button className="btn btn-blue btn-sm" onClick={() => markServed(o.id)}>
                              Mark Served
                            </button>
                          )}
                        </div>
                      ))}
                    </div>
                  )}

                  {/* Billing actions */}
                  {(s.status === "BILL_REQUESTED" || s.status === "BILL_PRESENTED" || s.orders.length > 0) && (
                    <div
                      style={{
                        marginTop: 10,
                        paddingTop: 10,
                        borderTop: "1px solid var(--border)",
                        display: "flex",
                        justifyContent: "space-between",
                        alignItems: "center",
                        flexWrap: "wrap",
                        gap: 8,
                      }}
                    >
                      <div style={{ fontSize: "0.86rem" }}>
                        {s.bill ? (
                          <span>
                            <strong>{s.bill.bill_number}</strong>: ₹{s.bill.total.toFixed(2)}{" "}
                            {s.bill.service_charge_waived && <span className="badge badge-slate">SC Waived</span>}
                          </span>
                        ) : (
                          <span style={{ color: "var(--text-muted)" }}>Active dining session</span>
                        )}
                      </div>
                      <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                        {s.bill && (
                          <>
                            <button
                              className="btn btn-outline btn-sm"
                              onClick={() => waiveServiceCharge(s.id, !s.service_charge_waived)}
                            >
                              {s.service_charge_waived ? "Restore SC" : "Waive SC"}
                            </button>
                            <button className="btn btn-outline btn-sm" onClick={() => setDiscountModal(s)}>
                              <Tag size={13} /> Discount
                            </button>
                          </>
                        )}
                        <button className="btn btn-primary btn-sm" onClick={() => printBill(s.id)}>
                          <Printer size={13} /> {s.bill?.printed_at ? "Reprint Bill" : "Print Bill"}
                        </button>
                        {s.bill && (
                          <>
                            <button className="btn btn-emerald btn-sm" onClick={() => settlePayment(s.id, "CASH")}>
                              <CreditCard size={13} /> Paid Cash
                            </button>
                            <button className="btn btn-emerald btn-sm" onClick={() => settlePayment(s.id, "CARD")}>
                              Paid Card
                            </button>
                          </>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </>
      )}

      {discountModal && (
        <div
          style={{
            position: "fixed",
            inset: 0,
            background: "rgba(15,23,42,0.55)",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            padding: 16,
            zIndex: 50,
          }}
        >
          <div className="card" style={{ width: "100%", maxWidth: 360 }}>
            <h3 style={{ margin: "0 0 10px" }}>Apply Discount (Table {discountModal.table_number})</h3>
            <label style={{ fontSize: "0.8rem", fontWeight: 600 }}>Amount (₹)</label>
            <input className="input" type="number" value={discountAmt} onChange={(e) => setDiscountAmt(e.target.value)} style={{ marginBottom: 8 }} />
            <label style={{ fontSize: "0.8rem", fontWeight: 600 }}>Reason</label>
            <input className="input" value={discountReason} onChange={(e) => setDiscountReason(e.target.value)} style={{ marginBottom: 8 }} />
            <label style={{ fontSize: "0.8rem", fontWeight: 600 }}>Manager PIN (demo: 1234)</label>
            <input className="input" type="password" value={managerPin} onChange={(e) => setManagerPin(e.target.value)} style={{ marginBottom: 12 }} />
            <div style={{ display: "flex", gap: 8, justifyContent: "flex-end" }}>
              <button className="btn btn-outline" onClick={() => setDiscountModal(null)}>
                Cancel
              </button>
              <button className="btn btn-primary" onClick={applyDiscount}>
                Apply Discount
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
