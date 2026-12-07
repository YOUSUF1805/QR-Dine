"""Local LAN Thermal Print Agent (Option A).

Connects outbound via WebSocket to the backend /ws/printers channel, listens for
`print.job` events targeting NETWORK printers, renders ESC/POS output over TCP port 9100,
and reports PRINTED / FAILED back to the backend queue.
"""

import asyncio
import json
import os

import httpx
import websockets

BACKEND_HTTP = os.getenv("BACKEND_HTTP", "http://localhost:8000")
BACKEND_WS = os.getenv("BACKEND_WS", "ws://localhost:8000/ws/printers")
PRINTER_HOST = os.getenv("PRINTER_HOST", "192.168.1.50")
PRINTER_PORT = int(os.getenv("PRINTER_PORT", "9100"))
DRY_RUN = os.getenv("DRY_RUN", "true").lower() == "true"


def print_escpos_job(payload: dict) -> None:
    if DRY_RUN:
        print("\n=== ESC/POS DRY RUN ===")
        for line in payload.get("lines", []):
            print(line)
        if payload.get("upi_uri"):
            print(f"[QR] {payload['upi_uri']}")
        print("=== [CUT PAPER] ===\n")
        return

    from escpos.printer import Network

    printer = Network(PRINTER_HOST, port=PRINTER_PORT)
    try:
        for idx, line in enumerate(payload.get("lines", [])):
            printer.set(align="left", bold=(idx == 0))
            printer.text(line + "\n")
        if payload.get("upi_uri"):
            printer.set(align="center")
            printer.qr(payload["upi_uri"], size=6)
        printer.cut()
    finally:
        printer.close()


async def handle_job(client: httpx.AsyncClient, job: dict) -> None:
    job_id = job["id"]
    payload = json.loads(job["payload"])
    try:
        print_escpos_job(payload)
        await client.post(f"{BACKEND_HTTP}/api/print-jobs/{job_id}/report", json={"status": "PRINTED"})
    except Exception as exc:
        await client.post(
            f"{BACKEND_HTTP}/api/print-jobs/{job_id}/report",
            json={"status": "FAILED", "error_message": str(exc)},
        )


async def main() -> None:
    async with httpx.AsyncClient(timeout=10) as client:
        # Drain any queued jobs on startup
        resp = await client.get(f"{BACKEND_HTTP}/api/print-jobs", params={"status": "QUEUED"})
        if resp.status_code == 200:
            for job in resp.json():
                await handle_job(client, job)

        while True:
            try:
                async with websockets.connect(BACKEND_WS) as ws:
                    print(f"Connected to {BACKEND_WS} (DRY_RUN={DRY_RUN})")
                    async for raw in ws:
                        msg = json.loads(raw)
                        if msg.get("event") == "print.job" and msg["data"]["status"] == "QUEUED":
                            await handle_job(client, msg["data"])
            except Exception as exc:
                print(f"Reconnecting after error: {exc}")
                await asyncio.sleep(3)


if __name__ == "__main__":
    asyncio.run(main())
