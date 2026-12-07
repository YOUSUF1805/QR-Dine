import { Order } from "../types";

const STEPS = ["PLACED", "PREPARING", "READY", "SERVED"] as const;

export function StatusTimeline({ order }: { order: Order }) {
  const activeStepIdx = Math.max(
    0,
    STEPS.indexOf(
      order.status === "PARTIAL" ? "PREPARING" : (order.status as (typeof STEPS)[number])
    )
  );

  return (
    <div className="card" style={{ padding: 12, marginBottom: 10 }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 8 }}>
        <strong>Order Round #{order.order_number}</strong>
        <span
          className={`badge ${
            order.status === "SERVED"
              ? "badge-emerald"
              : order.status === "READY"
                ? "badge-blue"
                : order.status === "CANCELLED"
                  ? "badge-red"
                  : "badge-amber"
          }`}
        >
          {order.status}
        </span>
      </div>

      {order.status !== "CANCELLED" && (
        <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 4, marginBottom: 10 }}>
          {STEPS.map((step, idx) => {
            const done = idx <= activeStepIdx;
            return (
              <div key={step} style={{ textAlign: "center" }}>
                <div
                  style={{
                    height: 5,
                    borderRadius: 99,
                    background: done ? "var(--emerald)" : "var(--border)",
                    marginBottom: 4,
                  }}
                />
                <div
                  style={{
                    fontSize: "0.68rem",
                    fontWeight: done ? 700 : 500,
                    color: done ? "var(--emerald)" : "var(--text-muted)",
                  }}
                >
                  {step}
                </div>
              </div>
            );
          })}
        </div>
      )}

      <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
        {order.items.map((item) => (
          <div
            key={item.id}
            style={{
              display: "flex",
              justifyContent: "space-between",
              alignItems: "center",
              fontSize: "0.84rem",
              padding: "4px 0",
              borderTop: "1px solid var(--surface-muted)",
              textDecoration: item.status === "REJECTED" ? "line-through" : "none",
              color: item.status === "REJECTED" ? "var(--danger)" : "inherit",
            }}
          >
            <div>
              <span>
                {item.qty} × {item.item_name}
                {item.variant_name ? ` (${item.variant_name})` : ""}
              </span>
              {item.selected_modifiers.length > 0 && (
                <div style={{ fontSize: "0.74rem", color: "var(--text-muted)" }}>
                  + {item.selected_modifiers.join(", ")}
                </div>
              )}
              {item.status === "REJECTED" && (
                <div style={{ fontSize: "0.74rem", color: "var(--danger)" }}>
                  Unavailable: {item.rejection_reason || "Out of stock"} (removed from bill)
                </div>
              )}
            </div>
            <span
              className={`badge ${
                item.status === "SERVED"
                  ? "badge-emerald"
                  : item.status === "READY"
                    ? "badge-blue"
                    : item.status === "REJECTED"
                      ? "badge-red"
                      : "badge-slate"
              }`}
            >
              {item.status}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}
