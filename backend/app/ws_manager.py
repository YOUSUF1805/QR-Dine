from collections import defaultdict
from typing import Any

from fastapi import WebSocket


class ConnectionManager:
    """Manages WebSocket rooms for table sessions, staff roles, and print agents."""

    def __init__(self) -> None:
        self.channels: dict[str, set[WebSocket]] = defaultdict(set)

    async def connect(self, channel: str, websocket: WebSocket) -> None:
        await websocket.accept()
        self.channels[channel].add(websocket)

    def disconnect(self, channel: str, websocket: WebSocket) -> None:
        if channel in self.channels:
            self.channels[channel].discard(websocket)
            if not self.channels[channel]:
                del self.channels[channel]

    async def broadcast(self, channel: str, event: str, data: dict[str, Any]) -> None:
        sockets = list(self.channels.get(channel, set()))
        dead: list[WebSocket] = []
        payload = {"event": event, "data": data}
        for ws in sockets:
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(channel, ws)

    async def emit_event(self, channels: list[str], event: str, data: dict[str, Any]) -> None:
        seen: set[WebSocket] = set()
        payload = {"event": event, "data": data}
        for channel in channels:
            for ws in list(self.channels.get(channel, set())):
                if ws in seen:
                    continue
                seen.add(ws)
                try:
                    await ws.send_json(payload)
                except Exception:
                    self.disconnect(channel, ws)


ws_manager = ConnectionManager()
