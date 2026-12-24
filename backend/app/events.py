"""Thread-safe bridge from camera worker threads to connected WebSocket dashboards."""
import asyncio
import json
import logging

from fastapi import WebSocket

log = logging.getLogger("campusguard.events")


class Broadcaster:
    def __init__(self):
        self.clients: set[WebSocket] = set()
        self.loop: asyncio.AbstractEventLoop | None = None

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.clients.add(ws)

    def disconnect(self, ws: WebSocket):
        self.clients.discard(ws)

    async def _send_all(self, message: str):
        for ws in list(self.clients):
            try:
                await ws.send_text(message)
            except Exception:
                self.clients.discard(ws)

    def publish(self, event_type: str, data: dict):
        """Callable from any thread."""
        if not self.loop:
            return
        msg = json.dumps({"type": event_type, "data": data}, default=str)
        asyncio.run_coroutine_threadsafe(self._send_all(msg), self.loop)


broadcaster = Broadcaster()
