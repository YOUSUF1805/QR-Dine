import { useCallback, useEffect, useMemo, useState } from "react";
import { useParams } from "react-router-dom";
import {
  Bell,
  CheckCircle2,
  Clock,
  Droplets,
  Plus,
  Receipt,
  ShoppingBag,
  Sparkles,
  Utensils,
} from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { apiFetch, connectWs } from "../api";
import { StatusTimeline } from "../components/StatusTimeline";
import { MenuItem, TableSession } from "../types";

interface DraftItem {
  key: string;
  item: MenuItem;
  qty: number;
  variant_name: string | null;
  selected_modifiers: string[];
  notes: string;
  unit_price: number;
}

interface Props {
  tableNumProp?: number;
  compact?: boolean;
}

export function GuestPage({ tableNumProp, compact = false }: Props) {
  const params = useParams();
  const tableNumber = tableNumProp ?? Number(params.tableNumber || 1);
  const tokenKey = `guest_token_t${tableNumber}`;
  const deviceKey = `guest_device_t${tableNumber}`;

  const [deviceId] = useState(() => {
    const existing = localStorage.getItem(deviceKey);
    if (existing) return existing;
    const created = `dev-${Math.random().toString(36).slice(2, 10)}`;
    localStorage.setItem(deviceKey, created);
    return created;
  });

  const [deviceLabel, setDeviceLabel] = useState("Phone 1");
  const [peopleCount, setPeopleCount] = useState(2);
  const [sessionToken, setSessionToken] = useState<string | null>(() => localStorage.getItem(tokenKey));
  const [session, setSession] = useState<TableSession | null>(null);
  const [menu, setMenu] = useState<MenuItem[]>([]);
  const [activeCategory, setActiveCategory] = useState("All");
  const [dietFilter, setDietFilter] = useState("ALL");
  const [draftCart, setDraftCart] = useState<DraftItem[]>([]);
  const [customizing, setCustomizing] = useState<MenuItem | null>(null);
  const [selVariant, setSelVariant] = useState<string | null>(null);
  const [selModifiers, setSelModifiers] = useState<string[]>([]);
  const [itemNotes, setItemNotes] = useState("");
  const [toast, setToast] = useState<string>("");
  const [error, setError] = useState<string>("");
  const [closedMessage, setClosedMessage] = useState<string>("");

  const showToast = (msg: string) => {
    setToast(msg);
    window.setTimeout(() => setToast(""), 3500);
  };

  const loadTableInfo = useCallback(async () => {
    try {
      const data = await apiFetch<{ menu: MenuItem[]; active_session_status: string | null }>(
        `/api/guest/tables/${tableNumber}/info`
      );
      setMenu(data.menu);
    } catch (e: any) {
      setError(e.message);
    }
  }, [tableNumber]);

  const loadSession = useCallback(async () => {
    if (!sessionToken) return;
    try {
      const s = await apiFetch<TableSession>("/api/guest/session", { sessionToken });
      setSession(s);
      setClosedMessage("");
    } catch {
      localStorage.removeItem(tokenKey);
      setSessionToken(null);
      setSession(null);
    }
  }, [sessionToken, tokenKey]);

  useEffect(() => {
    loadTableInfo();
  }, [loadTableInfo]);

  useEffect(() => {
    loadSession();
  }, [loadSession]);

  // Flush locally staged draft cart automatically once server confirms session
  useEffect(() => {
    if (session?.status === "ACTIVE" && sessionToken && draftCart.length > 0) {
      const itemsToSync = [...draftCart];
      setDraftCart([]);
      (async () => {
        let latest = session;
        for (const d of itemsToSync) {
          latest = await apiFetch<TableSession>("/api/guest/cart", {
            method: "POST",
            sessionToken,
            body: JSON.stringify({
              item_id: d.item.id,
              qty: d.qty,
              variant_name: d.variant_name,
              selected_modifiers: d.selected_modifiers,
              notes: d.notes,
            }),
          });
        }
        setSession(latest);
        showToast("Table confirmed! Your staged items moved to the live cart.");
      })().catch((e) => setError(e.message));
    }
  }, [session?.status, sessionToken]);

  // WebSocket subscription for live table session updates
  useEffect(() => {
    if (!session?.id) return;
    return connectWs(`session:${session.id}`, (event, data) => {
      if (event === "session.confirmed") {
        setSession(data);
        showToast("Server confirmed your table! Menu unlocked.");
      } else if (event === "session.rejected") {
        localStorage.removeItem(tokenKey);
        setSessionToken(null);
        setSession(null);
        setClosedMessage("Session was cancelled by the server. Scan QR again when seated.");
      } else if (event === "payment.done") {
        localStorage.removeItem(tokenKey);
        setSessionToken(null);
        setSession(null);
        setClosedMessage("Payment received! Thank you for dining with us.");
      } else if (event === "session.timeout") {
        if (data.kind === "IDLE_EXPIRED") {
          localStorage.removeItem(tokenKey);
          setSessionToken(null);
          setSession(null);
          setClosedMessage("Session expired due to inactivity. Scan QR to start again.");
        }
      } else if (event === "cart.updated" || event === "meal.ended" || event === "bill.updated" || event === "bill.printed" || event === "session.updated") {
        setSession(data);
      } else if (event === "order.placed" || event === "order.ready" || event === "order.served" || event === "order.updated") {
        if (data.session) setSession(data.session);
        if (event === "order.ready") {
          showToast(`${data.item_name} is ready!`);
        }
      } else if (event === "item.rejected") {
        if (data.session) setSession(data.session);
        loadTableInfo();
        showToast(`Notice: ${data.item_name} is out of stock and removed from your bill.`);
      }
    });
  }, [session?.id, tokenKey, loadTableInfo]);

  const joinTable = async () => {
    setError("");
    setClosedMessage("");
    try {
      const res = await apiFetch<{ session_token: string; session: TableSession }>(
        `/api/guest/tables/${tableNumber}/join`,
        {
          method: "POST",
          body: JSON.stringify({
            people_count: peopleCount,
            device_id: deviceId,
            device_label: deviceLabel,
          }),
        }
      );
      localStorage.setItem(tokenKey, res.session_token);
      setSessionToken(res.session_token);
      setSession(res.session);
    } catch (e: any) {
      setError(e.message);
    }
  };

  const categories = useMemo(
    () => ["All", ...Array.from(new Set(menu.map((m) => m.category)))],
    [menu]
  );

  const filteredMenu = useMemo(() => {
    return menu.filter((m) => {
      if (activeCategory !== "All" && m.category !== activeCategory) return false;
      if (dietFilter === "VEG" && m.diet_type !== "VEG" && m.diet_type !== "VEGAN") return false;
      if (dietFilter === "NON_VEG" && m.diet_type !== "NON_VEG") return false;
      return true;
    });
  }, [menu, activeCategory, dietFilter]);

  const openCustomize = (item: MenuItem) => {
    if (!item.variants.length && !item.modifiers.length) {
      addItemToCart(item, item.variants[0]?.name || null, [], "");
      return;
    }
    setCustomizing(item);
    setSelVariant(item.variants[0]?.name || null);
    setSelModifiers([]);
    setItemNotes("");
  };

  const computeCustomPrice = (item: MenuItem, variant: string | null, mods: string[]) => {
    let p = item.price;
    const v = item.variants.find((x) => x.name === variant);
    if (v) p += v.price_delta;
    for (const mName of mods) {
      const m = item.modifiers.find((x) => x.name === mName);
      if (m) p += m.price_delta;
    }
    return Math.max(1, p);
  };

  const addItemToCart = async (
    item: MenuItem,
    variant_name: string | null,
    selected_modifiers: string[],
    notes: string
  ) => {
    setError("");
    if (session?.status === "PENDING_CONFIRMATION") {
      const unit_price = computeCustomPrice(item, variant_name, selected_modifiers);
      const key = `${item.id}-${variant_name || ""}-${selected_modifiers.sort().join(",")}-${notes}`;
      setDraftCart((prev) => {
        const idx = prev.findIndex((x) => x.key === key);
        if (idx >= 0) {
          const copy = [...prev];
          copy[idx] = { ...copy[idx], qty: copy[idx].qty + 1 };
          return copy;
        }
        return [...prev, { key, item, qty: 1, variant_name, selected_modifiers, notes, unit_price }];
      });
      setCustomizing(null);
      showToast(`Staged ${item.name} in draft cart (unlocks after server confirms)`);
      return;
    }

    if (!sessionToken) return;
    try {
      const updated = await apiFetch<TableSession>("/api/guest/cart", {
        method: "POST",
        sessionToken,
        body: JSON.stringify({
          item_id: item.id,
          qty: 1,
          variant_name,
          selected_modifiers,
          notes,
        }),
      });
      setSession(updated);
      setCustomizing(null);
    } catch (e: any) {
      setError(e.message);
    }
  };

  const updateCartQty = async (cartItemId: number, qty: number) => {
    if (!sessionToken) return;
    try {
      const updated = await apiFetch<TableSession>(`/api/guest/cart/${cartItemId}?qty=${qty}`, {
        method: "PATCH",
        sessionToken,
      });
      setSession(updated);
    } catch (e: any) {
      setError(e.message);
    }
  };

  const placeOrder = async () => {
    if (!sessionToken) return;
    setError("");
    try {
      const updated = await apiFetch<TableSession>("/api/guest/orders", {
        method: "POST",
        sessionToken,
      });
      setSession(updated);
      showToast("Order sent to Kitchen & Bar!");
    } catch (e: any) {
      setError(e.message);
    }
  };

  const sendPing = async (kind: "WATER" | "CUTLERY" | "CALL_SERVER") => {
    if (!sessionToken) return;
    try {
      await apiFetch("/api/guest/service-ping", {
        method: "POST",
        sessionToken,
        body: JSON.stringify({ kind }),
      });
      showToast(`Sent "${kind.replace("_", " ")}" request to your server.`);
    } catch (e: any) {
      setError(e.message);
    }
  };

  const endMeal = async () => {
    if (!sessionToken) return;
    setError("");
    try {
      const updated = await apiFetch<TableSession>("/api/guest/end-meal", {
        method: "POST",
        sessionToken,
      });
      setSession(updated);
      showToast("Bill requested! Your server has been notified.");
    } catch (e: any) {
      setError(e.message);
    }
  };

  const simulateUpiPayment = async () => {
    if (!session?.bill) return;
    try {
      await apiFetch("/api/payments/upi-webhook", {
        method: "POST",
        body: JSON.stringify({
          bill_number: session.bill.bill_number,
          payment_ref: `UPI-${Math.floor(100000 + Math.random() * 900000)}`,
          status: "SUCCESS",
        }),
      });
    } catch (e: any) {
      setError(e.message);
    }
  };

  // Pre-scan / Closed screen
  if (!session) {
    return (
      <div className={compact ? "" : "mobile-shell"}>
        <div className="card" style={{ padding: 20 }}>
          <div className="badge badge-amber" style={{ marginBottom: 8 }}>
            Table {tableNumber} • Spice Garden Bistro
          </div>
          <h2 style={{ margin: "0 0 6px", fontSize: "1.3rem" }}>Welcome! Ready to dine?</h2>
          <p style={{ margin: "0 0 16px", fontSize: "0.86rem", color: "var(--text-muted)" }}>
            Enter how many guests are at Table {tableNumber}. Your assigned server will confirm in person to unlock ordering.
          </p>

          {closedMessage && (
            <div className="alert-banner alert-emerald">
              <span>{closedMessage}</span>
            </div>
          )}
          {error && <div className="alert-banner alert-red">{error}</div>}

          <label style={{ display: "block", fontSize: "0.82rem", fontWeight: 600, marginBottom: 6 }}>
            Number of Guests
          </label>
          <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 14 }}>
            <button className="btn btn-outline" onClick={() => setPeopleCount((p) => Math.max(1, p - 1))}>
              -
            </button>
            <strong style={{ fontSize: "1.2rem", minWidth: 28, textAlign: "center" }}>{peopleCount}</strong>
            <button className="btn btn-outline" onClick={() => setPeopleCount((p) => Math.min(20, p + 1))}>
              +
            </button>
          </div>

          <label style={{ display: "block", fontSize: "0.82rem", fontWeight: 600, marginBottom: 6 }}>
            Your Phone Label (helps with shared table cart)
          </label>
          <input
            className="input"
            style={{ marginBottom: 14 }}
            value={deviceLabel}
            onChange={(e) => setDeviceLabel(e.target.value)}
            placeholder="e.g., Phone 1 / Yousuf"
          />

          <button className="btn btn-primary" style={{ width: "100%", padding: 12 }} onClick={joinTable}>
            Start / Join Table {tableNumber}
          </button>
        </div>
      </div>
    );
  }

  const isPending = session.status === "PENDING_CONFIRMATION";
  const isBilling = session.status === "BILL_REQUESTED" || session.status === "BILL_PRESENTED";
  const sharedCartTotal = session.cart_items.reduce((acc, c) => acc + c.unit_price * c.qty, 0);

  return (
    <div className={compact ? "" : "mobile-shell"}>
      {/* Header status */}
      <div className="card" style={{ marginBottom: 12, padding: 12 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", gap: 8 }}>
          <div>
            <div style={{ fontWeight: 700 }}>
              Table {session.table_number} •{" "}
              {session.confirmed_people_count || session.people_count} Guests
            </div>
            <div style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>
              Server: <strong>{session.server_name || "Assigning..."}</strong> • {session.devices_count} phone(s) joined
            </div>
          </div>
          <span
            className={`badge ${
              isPending ? "badge-amber" : isBilling ? "badge-blue" : "badge-emerald"
            }`}
          >
            {session.status}
          </span>
        </div>
      </div>

      {toast && <div className="alert-banner alert-emerald">{toast}</div>}
      {error && <div className="alert-banner alert-red">{error}</div>}

      {isPending && (
        <div className="alert-banner alert-amber">
          <div>
            <strong>Waiting for {session.server_name || "server"} to confirm head-count…</strong>
            <div style={{ fontSize: "0.78rem" }}>
              Browse the menu and pre-stage items in your draft cart. Ordering unlocks automatically once confirmed.
            </div>
          </div>
          <Clock size={20} />
        </div>
      )}

      {/* Quick service pills when active */}
      {session.status === "ACTIVE" && (
        <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 12 }}>
          <button className="btn btn-outline btn-sm" onClick={() => sendPing("WATER")}>
            <Droplets size={14} /> Water
          </button>
          <button className="btn btn-outline btn-sm" onClick={() => sendPing("CUTLERY")}>
            <Utensils size={14} /> Cutlery
          </button>
          <button className="btn btn-outline btn-sm" onClick={() => sendPing("CALL_SERVER")}>
            <Bell size={14} /> Call Server
          </button>
        </div>
      )}

      {/* Unified Bill View (Strictly 1 bill per session) */}
      {isBilling && session.bill && (
        <div className="card" style={{ marginBottom: 14, borderColor: "var(--blue)" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
            <h3 style={{ margin: 0, display: "flex", alignItems: "center", gap: 6 }}>
              <Receipt size={18} /> Unified Table Bill ({session.bill.bill_number})
            </h3>
            <span className="badge badge-blue">{session.bill.payment_status}</span>
          </div>

          <div style={{ fontSize: "0.86rem", display: "flex", flexDirection: "column", gap: 4, marginBottom: 10 }}>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span>Subtotal</span>
              <span>₹{session.bill.subtotal.toFixed(2)}</span>
            </div>
            {session.bill.discount > 0 && (
              <div style={{ display: "flex", justifyContent: "space-between", color: "var(--emerald)" }}>
                <span>Discount ({session.bill.discount_reason || "Applied"})</span>
                <span>-₹{session.bill.discount.toFixed(2)}</span>
              </div>
            )}
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span>CGST (2.5%)</span>
              <span>₹{session.bill.cgst.toFixed(2)}</span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span>SGST (2.5%)</span>
              <span>₹{session.bill.sgst.toFixed(2)}</span>
            </div>
            <div style={{ display: "flex", justifyContent: "space-between" }}>
              <span>Service Charge</span>
              <span>
                {session.bill.service_charge_waived ? "Waived" : `₹${session.bill.service_charge.toFixed(2)}`}
              </span>
            </div>
            <hr style={{ width: "100%", border: "none", borderTop: "1px dashed var(--border)" }} />
            <div style={{ display: "flex", justifyContent: "space-between", fontWeight: 800, fontSize: "1.05rem" }}>
              <span>Grand Total</span>
              <span>₹{session.bill.total.toFixed(2)}</span>
            </div>
          </div>

          {session.bill.payment_status === "UNPAID" && (
            <div style={{ textAlign: "center", padding: 12, background: "var(--surface-muted)", borderRadius: 8 }}>
              <QRCodeSVG value={session.bill.upi_uri} size={130} />
              <div style={{ fontSize: "0.78rem", color: "var(--text-muted)", margin: "6px 0 10px" }}>
                Scan with any UPI app or pay Cash/Card via your server
              </div>
              <div style={{ display: "flex", gap: 8, justifyContent: "center", flexWrap: "wrap" }}>
                <button className="btn btn-emerald btn-sm" onClick={simulateUpiPayment}>
                  <CheckCircle2 size={14} /> Simulate UPI Payment (Webhook)
                </button>
                <button className="btn btn-outline btn-sm" onClick={() => window.print()}>
                  Save / Print PDF Fallback
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Draft Cart (while pending confirmation) */}
      {isPending && draftCart.length > 0 && (
        <div className="card" style={{ marginBottom: 12, borderColor: "var(--primary)" }}>
          <div style={{ fontWeight: 700, marginBottom: 6 }}>
            Draft Cart ({draftCart.reduce((s, d) => s + d.qty, 0)} items) — will unlock on confirmation
          </div>
          {draftCart.map((d) => (
            <div key={d.key} style={{ display: "flex", justifyContent: "space-between", fontSize: "0.84rem", padding: "3px 0" }}>
              <span>
                {d.qty} × {d.item.name} {d.variant_name ? `(${d.variant_name})` : ""}
              </span>
              <span>₹{(d.unit_price * d.qty).toFixed(0)}</span>
            </div>
          ))}
        </div>
      )}

      {/* Shared Live Table Cart (when ACTIVE) */}
      {session.status === "ACTIVE" && session.cart_items.length > 0 && (
        <div className="card" style={{ marginBottom: 12, borderColor: "var(--emerald)" }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
            <strong style={{ display: "flex", alignItems: "center", gap: 6 }}>
              <ShoppingBag size={16} /> Shared Table Cart
            </strong>
            <strong>₹{sharedCartTotal.toFixed(0)}</strong>
          </div>
          {session.cart_items.map((ci) => (
            <div
              key={ci.id}
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                fontSize: "0.84rem",
                padding: "6px 0",
                borderTop: "1px solid var(--surface-muted)",
              }}
            >
              <div>
                <div>
                  <strong>{ci.item_name}</strong>
                  {ci.variant_name ? ` (${ci.variant_name})` : ""}
                </div>
                <div style={{ fontSize: "0.74rem", color: "var(--text-muted)" }}>
                  Added by {ci.device_label}
                  {ci.selected_modifiers.length ? ` • +${ci.selected_modifiers.join(", ")}` : ""}
                </div>
              </div>
              <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <button className="btn btn-outline btn-sm" onClick={() => updateCartQty(ci.id, ci.qty - 1)}>
                  -
                </button>
                <span>{ci.qty}</span>
                <button className="btn btn-outline btn-sm" onClick={() => updateCartQty(ci.id, ci.qty + 1)}>
                  +
                </button>
              </div>
            </div>
          ))}
          <button className="btn btn-emerald" style={{ width: "100%", marginTop: 10 }} onClick={placeOrder}>
            Confirm &amp; Send Order to Kitchen
          </button>
        </div>
      )}

      {/* Live Order Tracker + End Meal button */}
      {session.orders.length > 0 && (
        <div style={{ marginBottom: 14 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
            <strong style={{ fontSize: "0.92rem" }}>Live Orders ({session.orders.length})</strong>
            {session.status === "ACTIVE" && (
              <button className="btn btn-primary btn-sm" onClick={endMeal}>
                <Receipt size={14} /> End Meal &amp; Get Bill
              </button>
            )}
          </div>
          {session.orders.map((ord) => (
            <StatusTimeline key={ord.id} order={ord} />
          ))}
        </div>
      )}

      {/* Menu browsing (unlocked for both PENDING browse & ACTIVE ordering) */}
      {!isBilling && (
        <div>
          <div style={{ display: "flex", gap: 6, flexWrap: "wrap", marginBottom: 8 }}>
            {categories.map((cat) => (
              <button
                key={cat}
                className={`tab-btn ${activeCategory === cat ? "active" : ""}`}
                onClick={() => setActiveCategory(cat)}
              >
                {cat}
              </button>
            ))}
          </div>
          <div style={{ display: "flex", gap: 6, marginBottom: 12 }}>
            {["ALL", "VEG", "NON_VEG"].map((d) => (
              <button
                key={d}
                className={`btn btn-sm ${dietFilter === d ? "btn-primary" : "btn-outline"}`}
                onClick={() => setDietFilter(d)}
              >
                {d === "ALL" ? "All" : d === "VEG" ? "Veg / Vegan" : "Non-Veg"}
              </button>
            ))}
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
            {filteredMenu.map((item) => (
              <div
                key={item.id}
                className="card"
                style={{
                  padding: 12,
                  opacity: item.is_available ? 1 : 0.55,
                  display: "flex",
                  justifyContent: "space-between",
                  alignItems: "center",
                  gap: 10,
                }}
              >
                <div>
                  <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                    <span className={`diet-dot diet-${item.diet_type}`} />
                    <strong>{item.name}</strong>
                    <span className="badge badge-slate">{item.station}</span>
                  </div>
                  <div style={{ fontSize: "0.78rem", color: "var(--text-muted)", margin: "2px 0 4px" }}>
                    {item.description}
                  </div>
                  <div style={{ fontWeight: 700, fontSize: "0.88rem" }}>₹{item.price.toFixed(0)}</div>
                </div>

                {item.is_available ? (
                  <button className="btn btn-outline btn-sm" onClick={() => openCustomize(item)}>
                    <Plus size={14} /> Add
                  </button>
                ) : (
                  <span className="badge badge-red">Out of stock</span>
                )}
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Customization drawer/modal */}
      {customizing && (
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
          <div className="card" style={{ width: "100%", maxWidth: 400 }}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
              <strong>
                <Sparkles size={15} /> Customize {customizing.name}
              </strong>
              <button className="btn btn-outline btn-sm" onClick={() => setCustomizing(null)}>
                Close
              </button>
            </div>

            {customizing.variants.length > 0 && (
              <div style={{ marginBottom: 10 }}>
                <div style={{ fontSize: "0.8rem", fontWeight: 600, marginBottom: 4 }}>Portion / Variant</div>
                <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                  {customizing.variants.map((v) => (
                    <button
                      key={v.name}
                      className={`btn btn-sm ${selVariant === v.name ? "btn-primary" : "btn-outline"}`}
                      onClick={() => setSelVariant(v.name)}
                    >
                      {v.name} {v.price_delta !== 0 ? `(${v.price_delta > 0 ? "+" : ""}₹${v.price_delta})` : ""}
                    </button>
                  ))}
                </div>
              </div>
            )}

            {customizing.modifiers.length > 0 && (
              <div style={{ marginBottom: 10 }}>
                <div style={{ fontSize: "0.8rem", fontWeight: 600, marginBottom: 4 }}>Add-ons &amp; Preferences</div>
                <div style={{ display: "flex", gap: 6, flexWrap: "wrap" }}>
                  {customizing.modifiers.map((m) => {
                    const active = selModifiers.includes(m.name);
                    return (
                      <button
                        key={m.name}
                        className={`btn btn-sm ${active ? "btn-emerald" : "btn-outline"}`}
                        onClick={() =>
                          setSelModifiers((prev) =>
                            active ? prev.filter((x) => x !== m.name) : [...prev, m.name]
                          )
                        }
                      >
                        {m.name} {m.price_delta > 0 ? `(+₹${m.price_delta})` : ""}
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            <input
              className="input"
              placeholder="Kitchen notes (e.g., less spicy)"
              value={itemNotes}
              onChange={(e) => setItemNotes(e.target.value)}
              style={{ marginBottom: 12 }}
            />

            <button
              className="btn btn-primary"
              style={{ width: "100%" }}
              onClick={() => addItemToCart(customizing, selVariant, selModifiers, itemNotes)}
            >
              Add — ₹{computeCustomPrice(customizing, selVariant, selModifiers).toFixed(0)}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
