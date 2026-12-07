import { Printer, RefreshCw } from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { PrintJob } from "../types";

interface Props {
  jobs: PrintJob[];
  onRetry?: (jobId: number) => void;
}

export function VirtualPrinter({ jobs, onRetry }: Props) {
  if (jobs.length === 0) {
    return (
      <div className="card" style={{ textAlign: "center", color: "var(--text-muted)", padding: 24 }}>
        <Printer size={28} style={{ opacity: 0.4, marginBottom: 8 }} />
        <div>No print jobs yet. Place an order (KOT) or tap Print Bill to preview thermal output.</div>
      </div>
    );
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
      {jobs.map((job) => {
        let parsed: { lines?: string[]; upi_uri?: string; paper_width?: number } = {};
        try {
          parsed = JSON.parse(job.payload);
        } catch {
          parsed = { lines: [job.payload] };
        }
        const badgeClass =
          job.status === "PRINTED"
            ? "badge-emerald"
            : job.status === "FAILED"
              ? "badge-red"
              : "badge-amber";

        return (
          <div key={job.id} className="card" style={{ padding: 12 }}>
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                alignItems: "center",
                gap: 8,
                marginBottom: 8,
                flexWrap: "wrap",
              }}
            >
              <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                <span className="badge badge-slate">
                  #{job.id} {job.type}
                </span>
                <span className={`badge ${badgeClass}`}>{job.status}</span>
                {job.is_reprint && <span className="badge badge-amber">REPRINT</span>}
                <span style={{ fontSize: "0.78rem", color: "var(--text-muted)" }}>
                  {job.printer_name} ({job.paper_width}mm)
                </span>
              </div>
              {onRetry && (
                <button className="btn btn-outline btn-sm" onClick={() => onRetry(job.id)}>
                  <RefreshCw size={12} /> Reprint
                </button>
              )}
            </div>

            <div className="thermal-paper" style={{ maxWidth: job.paper_width <= 58 ? 290 : 380 }}>
              {(parsed.lines || []).join("\n")}
              {parsed.upi_uri && (
                <div style={{ marginTop: 10, textAlign: "center", whiteSpace: "normal" }}>
                  <QRCodeSVG value={parsed.upi_uri} size={108} />
                  <div style={{ fontSize: "0.68rem", marginTop: 4 }}>UPI QR</div>
                </div>
              )}
            </div>
          </div>
        );
      })}
    </div>
  );
}
