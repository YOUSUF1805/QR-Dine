import { useCallback, useEffect, useState } from "react";
import { ChefHat, Flame, Wine, XOctagon } from "lucide-react";
import { apiFetch, connectWs } from "../api";
import { StaffLoginBar } from "../components/StaffLoginBar";
import { KitchenQueueOrder, Staff } from "../types";

interface Props {
  compact?: boolean;
}

export function KitchenPage({ compact = false }: Props) {
  const [token, setToken] = useState<string | null>(null);
  const [, setStaff] = useState<Staff | null>(null);
  const [station, setStation] = useState<"all" | "kitchen" | "bar">("all");
  const [queue, setQueue] = useState<KitchenQueueOrder[]>([]);
  const [error, setError] = useState("");

  const loadQueue = useCallback(async () => {
    if (!token) return;
    try {
      const data = await apiFetch<KitchenQueueOrder[]>(`/api/kitchen/queue?station=${station}`, { token });
      setQueue(data);
    } catch (e: any) {
      setError(e.message);
    }
  }, [token, station]);

  useEffect(() => {
    loadQueue();
  }, [loadQueue]);

  useEffect(() => {
    if (!token) return;
    return connectWs("role:KITCHEN", () => loadQueue());
  }, [token, loadQueue]);

  const updateItem = async (
    itemId: number,
    status: "PREPARING" | "READY" | "REJECTED",
    reason?: string
  ) => {
    if (!token) return;
    setError("");
    try {
      await apiFetch(`/api/kitchen/items/${itemId}`, {
        method: "PATCH",
        token,
        body: JSON.stringify({
          status,
          rejection_reason: reason,
          mark_item_unavailable: status === "REJECTED",
        }),
      });
      loadQueue();
    } catch (e: any) {
      setError(e.message);
    }
  };

  return (
    <div className={compact ? "" : "container"}>
      <StaffLoginBar
        allowedRoles={["KITCHEN", "BAR", "MANAGER"]}
        storageKey="staff_kitchen_auth"
        compact={compact}
        onAuthChange={(t, s) => {
          setToken(t);
          setStaff(s);
        }}
      />

      {!token ? null : (
        <>
          <div className="tabs">
            <button className={`tab-btn ${station === "all" ? "active" : ""}`} onClick={() => setStation("all")}>
              All Stations
            </button>
            <button className={`tab-btn ${station === "kitchen" ? "active" : ""}`} onClick={() => setStation("kitchen")}>
              <ChefHat size={13} /> Kitchen
            </button>
            <button className={`tab-btn ${station === "bar" ? "active" : ""}`} onClick={() => setStation("bar")}>
              <Wine size={13} /> Bar
            </button>
          </div>

          {error && <div className="alert-banner alert-red">{error}</div>}

          {queue.length === 0 ? (
            <div className="card" style={{ textAlign: "center", color: "var(--text-muted)", padding: 24 }}>
              No pending tickets in this queue.
            </div>
          ) : (
            <div className="grid-2">
              {queue.map((ord) => (
                <div key={ord.order_id} className="card">
                  <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
                    <div>
                      <strong>Table {ord.table_number}</strong> • Round #{ord.order_number}
                    </div>
                    <span className="badge badge-amber">{ord.status}</span>
                  </div>
                  <div style={{ fontSize: "0.78rem", color: "var(--text-muted)", marginBottom: 8 }}>
                    Server: {ord.server_name || "Unassigned"}
                  </div>

                  <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
                    {ord.items.map((item) => (
                      <div
                        key={item.id}
                        style={{
                          padding: 8,
                          borderRadius: 8,
                          background: "var(--surface-muted)",
                          display: "flex",
                          justifyContent: "space-between",
                          alignItems: "center",
                          gap: 8,
                          flexWrap: "wrap",
                        }}
                      >
                        <div>
                          <div style={{ fontWeight: 600, fontSize: "0.88rem" }}>
                            {item.qty} × {item.item_name}{" "}
                            {item.variant_name ? `(${item.variant_name})` : ""}
                          </div>
                          <div style={{ fontSize: "0.75rem", color: "var(--text-muted)" }}>
                            [{item.station.toUpperCase()}] {item.selected_modifiers.join(", ")} {item.notes ? `• Note: ${item.notes}` : ""}
                          </div>
                        </div>

                        <div style={{ display: "flex", gap: 4, alignItems: "center" }}>
                          <span className="badge badge-slate">{item.status}</span>
                          {item.status === "PLACED" && (
                            <button
                              className="btn btn-primary btn-sm"
                              onClick={() => updateItem(item.id, "PREPARING")}
                            >
                              <Flame size={13} /> Prep
                            </button>
                          )}
                          {(item.status === "PLACED" || item.status === "PREPARING") && (
                            <>
                              <button
                                className="btn btn-emerald btn-sm"
                                onClick={() => updateItem(item.id, "READY")}
                              >
                                Ready
                              </button>
                              <button
                                className="btn btn-danger btn-sm"
                                title="Reject item as out-of-stock"
                                onClick={() => updateItem(item.id, "REJECTED", "Out of stock")}
                              >
                                <XOctagon size={13} /> 86
                              </button>
                            </>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </div>
  );
}
