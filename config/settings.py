import logging
import os
import secrets
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env", override=False)
DATA = Path(os.environ.get("Qx_DATA_DIR", BASE_DIR / ".local"))
DATA.mkdir(mode=0o700, parents=True, exist_ok=True)
PRODUCTION = os.getenv("Qx_ENV", "development") == "production"
MODE = "google"


def required(key):
    alt = key.replace("Qx_", "QI_") if "Qx_" in key else key.replace("QI_", "Qx_")
    value = os.getenv(key) or os.getenv(alt)
    if not value:
        raise ImproperlyConfigured(f"Set {key} in the deployment environment.")
    return value


def get_config(key, default=""):
    alt = key.replace("Qx_", "QI_") if "Qx_" in key else key.replace("QI_", "Qx_")
    return os.getenv(key) or os.getenv(alt) or default


def local_secret():
    path = DATA / "django.key"
    try:
        with path.open("x") as handle:
            handle.write(secrets.token_urlsafe(64))
        path.chmod(0o600)
    except FileExistsError:
        pass
    return path.read_text().strip()


SECRET_KEY = required("Qx_SECRET_KEY") if PRODUCTION else os.getenv("Qx_SECRET_KEY") or local_secret()
DEBUG = False
ORIGIN = os.getenv("Qx_ORIGIN", "http://127.0.0.1:8000").rstrip("/")
origin = urlsplit(ORIGIN)
if (
    not origin.hostname
    or origin.username
    or origin.password
    or origin.path
    or origin.query
    or origin.fragment
):
    raise ImproperlyConfigured("Qx_ORIGIN must be a single origin.")
if origin.scheme != "https" and (
    PRODUCTION
    or origin.scheme != "http"
    or origin.hostname not in {"localhost", "127.0.0.1", "[::1]", "::1"}
):
    raise ImproperlyConfigured("Use HTTPS for public origins. HTTP is supported on loopback.")
ALLOWED_HOSTS = (
    [origin.hostname] if PRODUCTION else list({origin.hostname, "localhost", "127.0.0.1", "[::1]"})
)
CSRF_TRUSTED_ORIGINS = [ORIGIN]
GOOGLE_ID = os.getenv("Qx_GOOGLE_CLIENT_ID", "")
GOOGLE_SECRET = os.getenv("Qx_GOOGLE_CLIENT_SECRET", "")
TOKEN_KEY = os.getenv("Qx_TOKEN_KEY", "")
HOSTED_DOMAIN = os.getenv("Qx_GOOGLE_DOMAIN", "").strip().lower()
from cryptography.fernet import Fernet

for key in ("Qx_GOOGLE_CLIENT_ID", "Qx_GOOGLE_CLIENT_SECRET", "Qx_TOKEN_KEY"):
    required(key)
Fernet(TOKEN_KEY.encode())
if PRODUCTION and len(SECRET_KEY) < 50:
    raise ImproperlyConfigured("Generate a random Qx_SECRET_KEY of at least 50 characters.")
def get_db_host():
    host = get_config("Qx_DB_HOST", "db")
    try:
        import socket
        socket.gethostbyname("db")
        if host in ("127.0.0.1", "localhost"):
            return "db"
    except Exception:
        pass
    return host


DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": required("Qx_DB_NAME"),
        "USER": required("Qx_DB_USER"),
        "PASSWORD": required("Qx_DB_PASSWORD"),
        "HOST": get_db_host(),
        "PORT": os.getenv("Qx_DB_PORT", "5432"),
        "OPTIONS": {"sslmode": os.getenv("Qx_DB_SSLMODE", "verify-full" if PRODUCTION else "prefer")},
        "CONN_MAX_AGE": 60,
        "CONN_HEALTH_CHECKS": True,
    }
}
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation." + n}
    for n in ("UserAttributeSimilarityValidator", "CommonPasswordValidator", "NumericPasswordValidator")
]
AUTH_PASSWORD_VALIDATORS.append(
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
        "OPTIONS": {"min_length": 12},
    }
)
LOGIN_URL = "/"
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.messages",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.staticfiles",
    "drive",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "drive.middleware.SecurityHeaders",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]
ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
TIME_ZONE = "UTC"
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "collected-static"
SESSION_COOKIE_NAME = "Qx_office_session"
CSRF_COOKIE_NAME = "Qx_office_csrf"
SESSION_COOKIE_AGE = 8 * 60 * 60
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = PRODUCTION or origin.scheme == "https"
SECURE_SSL_REDIRECT = PRODUCTION
SECURE_HSTS_SECONDS = 31536000 if PRODUCTION else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = PRODUCTION
SECURE_HSTS_PRELOAD = False
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
# Enable only behind a proxy that strips incoming forwarding headers.
if os.getenv("Qx_TRUST_PROXY") == "1":
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
CSRF_FAILURE_VIEW = "drive.views.csrf_failure"
UPLOAD_LIMIT = 64 * 1024 * 1024
DOWNLOAD_LIMIT = 128 * 1024 * 1024
ARCHIVE_LIMIT = 500
FILE_UPLOAD_MAX_MEMORY_SIZE = 512 * 1024
DATA_UPLOAD_MAX_MEMORY_SIZE = 512 * 1024
DATA_UPLOAD_MAX_NUMBER_FILES = 1


class PrivateAccessLog(logging.Filter):
    def filter(self, record):
        if "/auth/callback" in record.getMessage():
            record.msg, record.args = "OAuth callback request", ()
        return True


LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"private": {"()": "config.settings.PrivateAccessLog"}},
    "handlers": {"console": {"class": "logging.StreamHandler", "filters": ["private"]}},
    "loggers": {
        "django.server": {"handlers": ["console"], "propagate": False, "level": "INFO"},
        "Qx": {"handlers": ["console"], "propagate": False, "level": "INFO"},
    },
}

OFFICE_ADMIN = os.environ.get("Qx_ADMIN_EMAIL", "").strip().lower()
SETUP_CODE = os.environ.get("Qx_ADMIN_SETUP_CODE", "")
PORTAL_ORIGIN = os.environ.get("Qx_PORTAL_ORIGIN", ORIGIN).rstrip("/")
if PORTAL_ORIGIN != ORIGIN:
    portal = urlsplit(PORTAL_ORIGIN)
    if portal.scheme != "https" or not portal.hostname or portal.path or portal.query or portal.fragment or portal.username:
        raise ImproperlyConfigured("Qx_PORTAL_ORIGIN must be an HTTPS origin.")
    CSRF_TRUSTED_ORIGINS.append(PORTAL_ORIGIN)
MIDDLEWARE.insert(0, "drive.office_access.OfficeBoundary")

# Real Email Delivery Configuration
EMAIL_BACKEND = os.environ.get(
    "EMAIL_BACKEND",
    "django.core.mail.backends.smtp.EmailBackend" if os.environ.get("EMAIL_HOST_USER") else "django.core.mail.backends.console.EmailBackend"
)
EMAIL_HOST = os.environ.get("EMAIL_HOST", "smtp.gmail.com")
EMAIL_PORT = int(os.environ.get("EMAIL_PORT", 587))
EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "true").lower() in ("true", "1", "yes")
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
DEFAULT_FROM_EMAIL = os.environ.get("DEFAULT_FROM_EMAIL", "Qx-Drive <no-reply@qualitrix.com>")

