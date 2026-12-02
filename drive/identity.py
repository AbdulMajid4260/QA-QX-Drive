import hashlib
import json
import secrets
from datetime import timedelta

import requests
from cryptography.fernet import Fernet
from django.conf import settings
from django.db import transaction
from django.utils import timezone
from google.auth import exceptions as google_errors
from google.auth.transport.requests import Request
from google.oauth2 import id_token
from google_auth_oauthlib.flow import Flow
from oauthlib.oauth2 import OAuth2Error

from .domain import Problem
from .models import Account, OAuthAttempt

DRIVE_SCOPE = "https://www.googleapis.com/auth/drive"
SCOPE_ALIASES = {
    "email": "https://www.googleapis.com/auth/userinfo.email",
    "profile": "https://www.googleapis.com/auth/userinfo.profile",
}
SCOPES = ["openid", *SCOPE_ALIASES.values(), DRIVE_SCOPE]
TOKEN_URL = "https://oauth2.googleapis.com/token"


def seal(value):
    return Fernet(settings.TOKEN_KEY.encode()).encrypt(json.dumps(value).encode()).decode()


def unseal(value):
    return json.loads(Fernet(settings.TOKEN_KEY.encode()).decrypt(value.encode()))


def flow(verifier):
    config = {
        "web": {
            "client_id": settings.GOOGLE_ID,
            "client_secret": settings.GOOGLE_SECRET,
            "auth_uri": "https://accounts.google.com/o/oauth2/v2/auth",
            "token_uri": TOKEN_URL,
        }
    }
    return Flow.from_client_config(
        config,
        SCOPES,
        redirect_uri=settings.ORIGIN + "/auth/callback",
        code_verifier=verifier,
        autogenerate_code_verifier=False,
    )


def start(request, purpose, email="", password_hash=""):
    if not request.session.session_key:
        request.session.create()
    verifier, nonce = secrets.token_urlsafe(64), secrets.token_urlsafe(32)
    opts = dict(access_type="offline", prompt="consent select_account", nonce=nonce)
    if email:
        opts["login_hint"] = email
    if settings.HOSTED_DOMAIN:
        opts["hd"] = settings.HOSTED_DOMAIN
    url, state = flow(verifier).authorization_url(**opts)
    OAuthAttempt.objects.filter(created__lt=timezone.now() - timedelta(minutes=10)).delete()
    OAuthAttempt.objects.create(
        state_hash=hashlib.sha256(state.encode()).hexdigest(),
        session_key=request.session.session_key,
        purpose=purpose,
        email=email,
        password_hash=password_hash,
        owner=request.user if request.user.is_authenticated else None,
        verifier=verifier,
        nonce=nonce,
    )
    return url


def exchange_code(client, code):
    try:
        # Google's web-server exchange accepts its client credentials in the POST body.
        return client.fetch_token(code=code, include_client_id=True, timeout=20)
    except Warning as exc:
        # The pinned OAuth parser raises a Warning carrying the parsed token when
        # the scope strings differ. Accept only the exact requested set, allowing
        # Google's documented short names for the email and profile scopes.
        token = getattr(exc, "token", None)
        if not isinstance(token, dict):
            raise Problem(
                "[Qx-EXCHANGE] Unexpected token response. Start a fresh sign-in.", 502
            ) from None
        scopes = token.get("scope") or []
        scopes = scopes.split() if isinstance(scopes, str) else scopes
        if {SCOPE_ALIASES.get(scope, scope) for scope in scopes} == set(SCOPES):
            return token
        if DRIVE_SCOPE not in scopes:
            raise Problem(
                "[Qx-DRIVE-ACCESS] Start again and grant Google Drive access on the consent screen.", 403
            ) from None
        raise Problem(
            "[Qx-SCOPES] Google returned a different set of permissions. Review the OAuth client's requested scopes.",
            403,
        ) from None
    except OAuth2Error as exc:
        if exc.error in {"invalid_client", "unauthorized_client", "deleted_client"}:
            raise Problem(
                "[Qx-CLIENT] Google rejected this OAuth client. Check the web client ID and matching client secret in the server configuration.",
                502,
            ) from None
        if exc.error == "invalid_grant":
            raise Problem(
                "[Qx-CODE] Google rejected the authorization code. Return to Qx-Drive and start a fresh sign-in.",
                403,
            ) from None
        if exc.error == "redirect_uri_mismatch":
            raise Problem(
                "[Qx-REDIRECT] Check that the configured app origin plus /auth/callback exactly matches the Google web client's redirect URI.",
                502,
            ) from None
        raise Problem(
            "[Qx-EXCHANGE] Google did not accept the token exchange. Check the OAuth client settings and start again.",
            502,
        ) from None
    except requests.RequestException:
        raise Problem(
            "[Qx-TOKEN-NETWORK] The server could not reach Google's token endpoint. Check Docker's HTTPS connection to oauth2.googleapis.com.",
            503,
        ) from None


def verify_identity(response):
    if not response.get("id_token"):
        raise Problem(
            "[Qx-NO-ID] Google returned no identity token. Start again and approve identity access.", 403
        )
    try:
        return id_token.verify_oauth2_token(response["id_token"], Request(), settings.GOOGLE_ID)
    except (requests.RequestException, google_errors.TransportError):
        raise Problem(
            "[Qx-KEYS] The server could not retrieve Google's signing certificates. Check Docker's HTTPS connection to www.googleapis.com.",
            503,
        ) from None
    except (ValueError, google_errors.GoogleAuthError, KeyError, TypeError):
        raise Problem(
            "[Qx-ID] The Google identity token failed verification. Check the web client ID and the host clock, then start a fresh sign-in.",
            403,
        ) from None


def finish(request):
    state = request.GET.get("state", "")
    with transaction.atomic():
        attempt = (
            OAuthAttempt.objects.select_for_update()
            .filter(
                state_hash=hashlib.sha256(state.encode()).hexdigest(),
                session_key=request.session.session_key or "",
                created__gte=timezone.now() - timedelta(minutes=10),
            )
            .first()
        )
        if not attempt:
            raise Problem("This sign-in link expired. Start again.", 403)
        attempt.delete()
    if request.GET.get("error") or not request.GET.get("code"):
        raise Problem("Google sign-in was cancelled. You can try again.", 403)
    client = flow(attempt.verifier)
    try:
        response = exchange_code(client, request.GET["code"])
    finally:
        client.oauth2session.close()
    claims = verify_identity(response)
    granted = response.get("scope", SCOPES)
    granted = granted.split() if isinstance(granted, str) else granted
    if (
        not secrets.compare_digest(str(claims.get("nonce", "")), attempt.nonce)
        or claims.get("email_verified") is not True
        or not claims.get("email")
        or not claims.get("sub")
        or DRIVE_SCOPE not in granted
        or (settings.HOSTED_DOMAIN and claims.get("hd", "").lower() != settings.HOSTED_DOMAIN)
    ):
        raise Problem(
            "This account or its approved Drive permissions do not meet this workspace's sign-in settings.",
            403,
        )
    email = claims["email"].strip().lower()
    if (attempt.email and email != attempt.email) or (
        attempt.owner_id != (request.user.pk if request.user.is_authenticated else None)
    ):
        raise Problem("The selected Google account does not match this request. Start again.", 403)
    return complete(attempt, claims, response, email)


def username(email):
    return "qi_" + hashlib.sha256(email.strip().lower().encode()).hexdigest()


@transaction.atomic
def complete(attempt, claims, response, email):
    from django.contrib.auth.models import User
    from .office_access import manager

    subject = "google:" + claims["sub"]
    if attempt.purpose != "link" or not attempt.owner_id:
        raise Problem("Start a new connection from Drive sources.",403)
    user = User.objects.select_for_update().get(pk=attempt.owner_id)
    if not manager(user):
        raise Problem("Manager access required.",403)
    account, _ = Account.objects.select_for_update().get_or_create(subject=subject)
    if account.owner_id not in (None, user.pk):
        raise Problem("This Drive is linked to another Qx-Drive user.", 409)
    old = unseal(account.token) if account.token else {}
    refresh = response.get("refresh_token") or old.get("refresh_token")
    if not refresh:
        raise Problem("Approve offline Drive access and reconnect.", 403)
    account.token = seal(
        {
            "access_token": response["access_token"],
            "refresh_token": refresh,
            "expires_at": response["expires_at"],
        }
    )
    account.owner = user
    account.name, account.email = claims.get("name") or email, email
    account.save()
    return user, account


def revoke(account):
    token = unseal(account.token)["refresh_token"]
    try:
        r = requests.post("https://oauth2.googleapis.com/revoke", data={"token": token}, timeout=15)
    except requests.RequestException as exc:
        raise Problem("Google could not be reached. Try disconnecting again.", 503) from exc
    if r.status_code != 200 and not (r.status_code == 400 and "invalid_token" in r.text):
        raise Problem("Google could not confirm revocation. Try again.", 502)
