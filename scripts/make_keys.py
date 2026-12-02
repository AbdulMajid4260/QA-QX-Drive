"""Generate new secrets for a local .env or the deployment's secret manager."""

import secrets
from cryptography.fernet import Fernet

print("Qx_SECRET_KEY=" + secrets.token_urlsafe(64))
print("Qx_TOKEN_KEY=" + Fernet.generate_key().decode())
