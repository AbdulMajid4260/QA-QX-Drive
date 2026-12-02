"""Use the pinned OAuth parser and Google's real signature verifier with local test responses."""

import json
import time
from base64 import urlsafe_b64encode
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import requests
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from django.test import TestCase, override_settings
from requests import Response

from drive.identity import DRIVE_SCOPE, SCOPES, TOKEN_URL
from drive.models import Account


@override_settings(
    HOSTED_DOMAIN="", GOOGLE_ID="test-web.apps.googleusercontent.com", GOOGLE_SECRET="unit-client"
)
class CallbackWireTests(TestCase):
    def setUp(self):
        self.email = "callback@example.test"
        from django.contrib.auth.models import User
        from drive.models import Profile
        self.enterContext(override_settings(OFFICE_ADMIN=self.email))
        user=User.objects.create(username="manager",email=self.email,is_staff=True)
        Profile.objects.create(user=user,primary_subject="office:1")
        self.client.force_login(user)
        start=self.client.post("/auth/connect")
        self.query = parse_qs(urlsplit(start.url).query)
        self.code = "unit-code"
        self.seen = []
        self.scopes = SCOPES
        self.identity = "placeholder"
        self.error = None
        self.public_key = b""
        self.token_network_error = False
        self.key_network_error = False

    def callback(self):
        def send(adapter, req, **kwargs):
            del adapter
            self.seen.append(req.url)
            result = Response()
            result.request, result.status_code = req, 200
            if req.url == TOKEN_URL:
                if self.token_network_error:
                    raise requests.Timeout("fixture")
                fields = parse_qs(req.body)
                self.assertEqual(fields["client_secret"], ["unit-client"])
                self.assertEqual(fields["client_id"], self.query["client_id"])
                self.assertEqual(fields["redirect_uri"], self.query["redirect_uri"])
                self.assertEqual(fields["code"], [self.code])
                import hashlib

                self.assertEqual(
                    urlsafe_b64encode(hashlib.sha256(fields["code_verifier"][0].encode()).digest())
                    .decode()
                    .rstrip("="),
                    self.query["code_challenge"][0],
                )
                if self.error:
                    result.status_code, body = (
                        400,
                        {"error": self.error, "error_description": "private-test-value"},
                    )
                else:
                    body = {
                        "token_type": "Bearer",
                        "access_token": "fixture-access",
                        "refresh_token": "fixture-refresh",
                        "expires_in": 3600,
                        "scope": " ".join(self.scopes),
                        "id_token": self.identity,
                    }
            elif req.url == "https://www.googleapis.com/oauth2/v1/certs":
                if self.key_network_error:
                    raise requests.ConnectionError("private-test-value")
                body = {"fixture-key": self.public_key.decode()}
            else:
                raise AssertionError("Unexpected network destination")
            result._content = json.dumps(body).encode()
            return result

        with patch("requests.adapters.HTTPAdapter.send", new=send):
            return self.client.get(
                "/auth/callback", {"state": self.query["state"][0], "code": self.code}
            )

    def sign(self, audience=None):
        key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        self.public_key = key.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo
        )

        def segment(data):
            return urlsafe_b64encode(data).rstrip(b"=")

        now = int(time.time())
        header = {"alg": "RS256", "kid": "fixture-key"}
        claims = {
            "iss": "https://accounts.google.com",
            "iat": now - 10,
            "exp": now + 300,
            "sub": "fixture-subject",
            "aud": audience or self.query["client_id"][0],
            "email": self.email,
            "email_verified": True,
            "nonce": self.query["nonce"][0],
        }
        msg = b".".join(segment(json.dumps(part).encode()) for part in (header, claims))
        signature = key.sign(msg, padding.PKCS1v15(), hashes.SHA256())
        self.identity = (msg + b"." + segment(signature)).decode()

    def test_signed_short_scope_response_connects_manager_drive(self):
        self.scopes = ["openid", "email", "profile", DRIVE_SCOPE]
        self.sign()
        self.assertEqual(self.callback().status_code, 302)
        self.assertEqual(Account.objects.get().email, self.email)

    def test_signed_canonical_scope_response_connects_manager_drive(self):
        self.sign()
        self.assertEqual(self.callback().status_code, 302)

    def test_ungranted_drive_is_reported_without_creating_user(self):
        self.scopes = ["openid", "email", "profile"]
        self.assertContains(self.callback(), "[Qx-DRIVE-ACCESS]", status_code=403)
        self.assertEqual(self.seen, [TOKEN_URL])
        self.assertFalse(Account.objects.exists())

    def test_wrong_audience_is_still_denied(self):
        self.sign("another-client")
        self.assertContains(self.callback(), "[Qx-ID]", status_code=403)
        self.assertFalse(Account.objects.exists())

    def test_wrong_secret_gets_safe_client_message(self):
        self.error = "invalid_client"
        response = self.callback()
        self.assertContains(response, "[Qx-CLIENT]", status_code=502)
        self.assertNotIn(b"private-test-value", response.content)

    def test_rejected_code_has_its_own_message(self):
        self.error = "invalid_grant"
        self.assertContains(self.callback(), "[Qx-CODE]", status_code=403)

    def test_token_connection_failure(self):
        self.token_network_error = True
        self.assertContains(self.callback(), "[Qx-TOKEN-NETWORK]", status_code=503)

    def test_certificate_connection_failure(self):
        self.key_network_error = True
        self.assertContains(self.callback(), "[Qx-KEYS]", status_code=503)
