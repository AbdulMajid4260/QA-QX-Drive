import asyncio
import os
import json
import websockets

async def test_live_server_bridge():
    ws_url = "ws://127.0.0.1:8000/ws/office"
    print(f"Connecting to {ws_url}...")
    async with websockets.connect(ws_url) as ws:
        init_msg = await ws.recv()
        print("Connected greeting:", init_msg)

        # Trigger PG NOTIFY via psycopg
        import psycopg
        import django
        os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
        django.setup()
        from django.conf import settings
        db_conf = settings.DATABASES["default"]
        conn_str = f"dbname={db_conf['NAME']} user={db_conf['USER']} password={db_conf['PASSWORD']} host={db_conf['HOST']} port={db_conf['PORT']}"
        
        async with await psycopg.AsyncConnection.connect(conn_str, autocommit=True) as pconn:
            payload = json.dumps({"type": "refresh", "event": "library_updated", "source": "test_script"})
            print("Sending NOTIFY qx_office...")
            await pconn.execute("SELECT pg_notify('qx_office', %s)", [payload])
            print("NOTIFY sent!")

        print("Waiting for WebSocket broadcast...")
        broadcast = await asyncio.wait_for(ws.recv(), timeout=5.0)
        print("RECEIVED VIA WEBSOCKET:", broadcast)
        data = json.loads(broadcast)
        assert data.get("event") == "library_updated"
        print("TEST PASSED! Full end-to-end WebSocket bridge verified!")

if __name__ == "__main__":
    asyncio.run(test_live_server_bridge())
