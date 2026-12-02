"""Create .env locally without printing secrets or overwriting a configured host."""

from base64 import urlsafe_b64encode
from getpass import getpass
from pathlib import Path
from secrets import token_bytes, token_urlsafe
import os


def main():
    destination = Path(__file__).resolve().parents[1] / ".env"
    if destination.exists():
        raise SystemExit(".env already exists. Edit the existing configuration.")
    print(
        "Create a Google Web application OAuth client and authorize http://127.0.0.1:8100/auth/callback"
    )
    client = input("Google OAuth web client ID: ").strip()
    secret = getpass("Google OAuth client secret (hidden): ").strip()
    if not client.endswith(".apps.googleusercontent.com") or not secret:
        raise SystemExit("Enter your Google Web application client ID and secret.")
    if any(c in client + secret for c in "\r\n'$"):
        raise SystemExit(
            "Unexpected character in credential. Use a secret manager for custom configuration."
        )
    import re
    email = input("Official email for the one workspace manager: ").strip().lower()
    if not re.fullmatch(r"[a-z0-9._+%-]+@[a-z0-9.-]+\.[a-z]{2,}", email):
        raise SystemExit("Enter a valid official email.")
    values = {
        "Qx_ADMIN_EMAIL": email,
        "Qx_ADMIN_SETUP_CODE": token_urlsafe(40),
        "Qx_ENV": "development",
        "Qx_ORIGIN": "http://127.0.0.1:8100",
        "Qx_GOOGLE_CLIENT_ID": client,
        "Qx_GOOGLE_CLIENT_SECRET": secret,
        "Qx_TOKEN_KEY": urlsafe_b64encode(token_bytes(32)).decode(),
        "Qx_SECRET_KEY": token_urlsafe(64),
        "Qx_DB_NAME": "Qx_drive",
        "Qx_DB_USER": "Qx_drive",
        "Qx_PG_ADMIN_PASSWORD": token_urlsafe(48),
        "Qx_DB_PASSWORD": token_urlsafe(32),
        "Qx_DB_HOST": "127.0.0.1",
        "Qx_DB_PORT": "5432",
        "Qx_DB_SSLMODE": "disable",
    }
    with os.fdopen(os.open(destination, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        f.writelines(f"{key}='{value}'\n" for key, value in values.items())
    print("Local configuration created. Run docker compose up --build and open http://127.0.0.1:8100")


if __name__ == "__main__":
    main()
