"""ASGI + WebSocket entry point for Qx-Drive Office."""

import os
import django
from django.conf import settings
from django.core.management import call_command
import uvicorn


def main():
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
    django.setup()
    call_command("migrate", interactive=False)
    call_command("collectstatic", interactive=False, verbosity=0)
    port = int(os.environ.get("PORT", "8000"))

    uvicorn.run(
        "config.asgi:application",
        host="0.0.0.0",
        port=port,
        log_level="info",
        ws="auto",
        proxy_headers=True,
        forwarded_allow_ips="*",
    )


if __name__ == "__main__":
    main()
