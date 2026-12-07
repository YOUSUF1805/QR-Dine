import { useCallback, useEffect, useState } from "react";
import { RotateCcw } from "lucide-react";
import { apiFetch, connectWs } from "../api";
import { VirtualPrinter } from "../components/VirtualPrinter";
import { PrintJob } from "../types";
import { GuestPage } from "./GuestPage";
import { KitchenPage } from "./KitchenPage";
import { StaffPage } from "./StaffPage";

export function DemoPage() {
  const [tableNumber, setTableNumber] = useState(3);
  const [jobs, setJobs] = useState<PrintJob[]>([]);
  const [resetTick, setResetTick] = useState(0);

  const loadJobs = useCallback(() => {
    apiFetch<PrintJob[]>("/api/print-jobs?limit=8")
      .then(setJobs)
      .catch(() => {});
  }, []);

  useEffect(() => {
    loadJobs();
    return connectWs("printers", () => loadJobs());
  }, [loadJobs]);

  const resetAll = async () => {
    await apiFetch("/api/demo/reset-all", { method: "POST" });
    localStorage.removeItem(`guest_token_t${tableNumber}`);
    setResetTick((t) => t + 1);
    loadJobs();
  };

  return (
    <div style={{ padding: 14 }}>
      <div
        className="card"
        style={{
          marginBottom: 14,
          padding: "10px 16px",
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          flexWrap: "wrap",
          gap: 10,
        }}
      >
        <div>
          <strong>Split-Screen Live Restaurant Simulator</strong>
          <div style={{ fontSize: "0.8rem", color: "var(--text-muted)" }}>
            1. Guest joins Table {tableNumber} → 2. Server confirms → 3. Guest orders → 4. Kitchen marks Ready → 5. End Meal &amp; Print Bill → 6. UPI Webhook closes table.
          </div>
        </div>
        <div style={{ display: "flex", gap: 8, alignItems: "center" }}>
          <select
            className="select"
            style={{ width: 120 }}
            value={tableNumber}
            onChange={(e) => setTableNumber(Number(e.target.value))}
          >
            {[1, 2, 3, 4, 5].map((n) => (
              <option key={n} value={n}>
                Table {n}
              </option>
            ))}
          </select>
          <button className="btn btn-danger btn-sm" onClick={resetAll}>
            <RotateCcw size={14} /> Reset Demo Tables
          </button>
        </div>
      </div>

      <div className="demo-grid">
        <div className="demo-pane">
          <div className="demo-pane-header">
            <span>Guest Phone (Table {tableNumber})</span>
            <span className="badge badge-amber">/t/{tableNumber}</span>
          </div>
          <div className="demo-pane-body">
            <GuestPage key={`${tableNumber}-${resetTick}`} tableNumProp={tableNumber} compact />
          </div>
        </div>

        <div className="demo-pane">
          <div className="demo-pane-header">
            <span>Server PWA (Confirm / Serve / Bill)</span>
            <span className="badge badge-blue">WebSocket Live</span>
          </div>
          <div className="demo-pane-body">
            <StaffPage key={`staff-${resetTick}`} compact />
          </div>
        </div>

        <div style={{ display: "flex", flexDirection: "column", gap: 14 }}>
          <div className="demo-pane">
            <div className="demo-pane-header">
              <span>Kitchen &amp; Bar Display (KDS)</span>
              <span className="badge badge-emerald">KOT Live</span>
            </div>
            <div className="demo-pane-body" style={{ maxHeight: "38vh" }}>
              <KitchenPage key={`kitchen-${resetTick}`} compact />
            </div>
          </div>

          <div className="demo-pane">
            <div className="demo-pane-header">
              <span>Virtual 58/80mm ESC/POS Printer</span>
              <span className="badge badge-slate">print_jobs queue</span>
            </div>
            <div className="demo-pane-body" style={{ maxHeight: "36vh" }}>
              <VirtualPrinter jobs={jobs} />
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
