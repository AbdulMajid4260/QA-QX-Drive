import asyncio
import json
import logging
import os
import django
from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

django_http_app = get_asgi_application()
logger = logging.getLogger("Qx")

from drive.realtime import hub

bg_tasks = set()

async def pg_listener():
    """Listens for PostgreSQL NOTIFY on 'qx_office' and broadcasts to WebSockets."""
    from django.conf import settings
    import psycopg
    db_conf = settings.DATABASES["default"]
    conn_str = f"dbname={db_conf['NAME']} user={db_conf['USER']} password={db_conf['PASSWORD']} host={db_conf['HOST']} port={db_conf['PORT']}"

    while True:
        try:
            async with await psycopg.AsyncConnection.connect(conn_str, autocommit=True) as aconn:
                async with aconn.cursor() as acur:
                    await acur.execute("LISTEN qx_office;")
                    logger.info("[WS-BRIDGE] PostgreSQL LISTEN qx_office initialized")
                    async for notify in aconn.notifies():
                        try:
                            data = json.loads(notify.payload)
                            await hub.broadcast_async(data)
                        except Exception:
                            pass
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.debug(f"[WS-BRIDGE] Reconnecting in 3s: {e}")
            await asyncio.sleep(3)


async def websocket_handler(scope, receive, send):
    try:
        hub.set_loop(asyncio.get_running_loop())
    except Exception:
        pass

    path = scope.get("path", "")
    if path not in ("/ws/office", "/ws/office/"):
        await send({"type": "websocket.close", "code": 4404})
        return

    await send({"type": "websocket.accept"})
    await hub.register(send)

    try:
        await send({
            "type": "websocket.send",
            "text": json.dumps({
                "type": "connected",
                "message": "Qx-Drive Realtime Active",
                "channel": "office"
            })
        })

        while True:
            message = await receive()
            msg_type = message.get("type")
            if msg_type == "websocket.disconnect":
                break
            elif msg_type == "websocket.receive":
                text = message.get("text", "")
                if text == "ping":
                    await send({"type": "websocket.send", "text": json.dumps({"type": "pong"})})
    except Exception as e:
        logger.debug(f"[WS] Connection error: {e}")
    finally:
        await hub.unregister(send)


async def application(scope, receive, send):
    scope_type = scope.get("type")
    if scope_type == "http":
        await django_http_app(scope, receive, send)
    elif scope_type == "websocket":
        await websocket_handler(scope, receive, send)
    elif scope_type == "lifespan":
        while True:
            message = await receive()
            if message["type"] == "lifespan.startup":
                try:
                    loop = asyncio.get_running_loop()
                    hub.set_loop(loop)
                    task = loop.create_task(pg_listener())
                    bg_tasks.add(task)
                    task.add_done_callback(bg_tasks.discard)
                except Exception as e:
                    logger.warning(f"[WS] Could not start pg_listener: {e}")
                await send({"type": "lifespan.startup.complete"})
            elif message["type"] == "lifespan.shutdown":
                for task in list(bg_tasks):
                    task.cancel()
                await send({"type": "lifespan.shutdown.complete"})
                break
    else:
        logger.warning(f"Unknown ASGI scope type: {scope_type}")
