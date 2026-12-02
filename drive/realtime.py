import asyncio
import json
import logging
from typing import Set

logger = logging.getLogger("Qx")

class WebSocketHub:
    def __init__(self):
        self.connections: Set = set()
        self.loop = None

    def set_loop(self, loop):
        self.loop = loop

    async def register(self, send_func):
        self.connections.add(send_func)
        logger.info(f"[WS] Client connected. Total active clients: {len(self.connections)}")

    async def unregister(self, send_func):
        self.connections.discard(send_func)
        logger.info(f"[WS] Client disconnected. Total active clients: {len(self.connections)}")

    async def broadcast_async(self, data: dict):
        if not self.connections:
            return
        payload = json.dumps(data)
        disconnected = set()
        for send_func in list(self.connections):
            try:
                await send_func({"type": "websocket.send", "text": payload})
            except Exception as e:
                logger.debug(f"[WS] Send failed, marking dead connection: {e}")
                disconnected.add(send_func)
        for dead in disconnected:
            self.connections.discard(dead)

    def broadcast_sync(self, data: dict):
        """Dispatches event to active WebSockets in current event loop."""
        if not self.connections:
            return
        try:
            if self.loop and self.loop.is_running():
                asyncio.run_coroutine_threadsafe(self.broadcast_async(data), self.loop)
            else:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    asyncio.run_coroutine_threadsafe(self.broadcast_async(data), loop)
                else:
                    loop.run_until_complete(self.broadcast_async(data))
        except Exception as e:
            logger.debug(f"[WS] broadcast_sync error: {e}")

hub = WebSocketHub()


def notify_clients(event: str = "refresh", **kwargs):
    """
    Broadcasts real-time event to all connected frontends.
    Dispatches immediately to active WebSocket connections in memory and via PG NOTIFY.
    """
    payload = {
        "type": "refresh",
        "event": event,
        **kwargs
    }
    # 1. In-memory broadcast for immediate dispatch
    hub.broadcast_sync(payload)

    # 2. PostgreSQL NOTIFY for inter-process sync
    try:
        from django.db import connection
        with connection.cursor() as cursor:
            cursor.execute("SELECT pg_notify('qx_office', %s)", [json.dumps(payload)])
    except Exception as e:
        logger.debug(f"[WS] pg_notify broadcast fallback: {e}")
