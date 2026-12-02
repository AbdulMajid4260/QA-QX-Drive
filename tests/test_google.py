from unittest.mock import MagicMock, patch
from urllib.parse import parse_qs, urlsplit

from cryptography.fernet import Fernet
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import SimpleTestCase, TestCase, override_settings

from drive.domain import EXPORTS, Problem, normalized
from drive.identity import DRIVE_SCOPE, unseal
from drive.models import Account, OAuthAttempt
from drive.providers.google import GoogleDrive, PageExpired


class WireTests(SimpleTestCase):
    def setUp(self):
        self.g = object.__new__(GoogleDrive)
        self.g.http = MagicMock()
        self.g.keys = {}
        self.raw = {
            "id": "a",
            "name": "Report",
            "mimeType": "text/plain",
            "version": "4",
            "parents": ["p"],
            "capabilities": {"canDownload": True},
        }

    def reply(self, data, status=200):
        m = MagicMock(status_code=status)
        m.json.return_value = data
        return m

    def test_snapshot_and_changes_preserve_pagination_and_sender(self):
        shared = {
            **self.raw,
            "sharingUser": {"displayName": "Riya"},
            "sharedWithMeTime": "2026-10-01T00:00:00Z",
        }
        self.g.http.request.side_effect = [
            self.reply({"files": [shared], "nextPageToken": "p2"}),
            self.reply(
                {
                    "changes": [{"fileId": "a", "removed": True}, {"changeType": "drive"}],
                    "newStartPageToken": "c2",
                }
            ),
        ]
        files, page = self.g.snapshot("team", "p1")
        self.assertEqual((files[0]["sender"], page), ("Riya", "p2"))
        self.assertEqual(self.g.http.request.call_args.kwargs["params"]["driveId"], "team")
        self.assertEqual(self.g.changes("user", "c1"), ([("a", None), ("", None)], "", "c2"))

    def test_view_links_only_allow_exact_trusted_https_origins(self):
        from drive.domain import trusted_view_link
        good = "https://docs.google.com/document/d/example/edit"
        self.assertEqual(trusted_view_link(good), good)
        for link in ("https://docs.google.com.example.test/", "http://docs.google.com/",
                     "https://user@docs.google.com/", "https://docs.google.com:4040/", "https://[", None):
            self.assertEqual(trusted_view_link(link), "")

    def test_ambiguous_inventory_is_retried(self):
        self.g.http.request.return_value = self.reply({"incompleteSearch": True})
        with self.assertRaises(Problem):
            self.g.snapshot("user", "")

    def test_link_key_and_unknown_sender(self):
        self.g.remember({"id": "a", "resourceKey": "rk"})
        self.g.http.request.return_value = self.reply(self.raw)
        self.assertEqual(self.g.get("a")["sender"], "")
        self.assertEqual(
            self.g.http.request.call_args.kwargs["headers"]["X-Goog-Drive-Resource-Keys"], "a/rk"
        )
        self.assertEqual(normalized({**self.raw, "webViewLink": "https://example.test/a"})["link"], "")

    def test_resumable_upload_session_and_stream(self):
        init = self.reply({})
        init.headers = {"Location": "https://www.googleapis.com/upload/drive/v3/files?upload_id=x"}
        self.g.http.request.side_effect = [init, self.reply(self.raw)]
        data = SimpleUploadedFile("a.txt", b"abc", content_type="text/plain")
        result = self.g.create("a", "p", "a.txt", data)
        first, second = self.g.http.request.call_args_list
        self.assertEqual(result["id"], "a")
        self.assertEqual(first.kwargs["params"]["uploadType"], "resumable")
        self.assertEqual(first.kwargs["json"]["id"], "a")
        self.assertEqual(second.args[0], "PUT")
        self.assertIs(second.kwargs["data"], data.file)

    def test_unknown_upload_origin_rejected(self):
        init = self.reply({})
        init.headers = {"Location": "https://example.test/upload"}
        self.g.http.request.return_value = init
        with self.assertRaises(Problem):
            self.g.create("a", "root", "f", SimpleUploadedFile("f", b"a"))
        self.assertEqual(self.g.http.request.call_count, 1)

    def test_duplicate_create_returns_reserved_drive_id(self):
        self.g.http.request.side_effect = [self.reply({}, 409), self.reply(self.raw)]
        self.assertEqual(self.g.create("a", "p", "folder")["id"], "a")

    def test_workspace_export_uses_declared_mime(self):
        response = self.reply({})
        response.iter_content.return_value = [b"document"]
        self.g.http.request.return_value = response
        m = normalized({**self.raw, "mimeType": "application/vnd.google-apps.document"})
        self.assertEqual(b"".join(self.g.chunks(m)), b"document")
        self.assertTrue(self.g.http.request.call_args.args[1].endswith("/export"))
        self.assertEqual(
            self.g.http.request.call_args.kwargs["params"]["mimeType"], EXPORTS[m["mime"]][0]
        )

    def test_provider_permission_request_is_recipient_scoped(self):
        self.g.http.request.return_value = self.reply({"id": "permission"})
        self.g.share("a", "r@example.test", "reader")
        call = self.g.http.request.call_args
        self.assertEqual(
            call.kwargs["json"], {"type": "user", "role": "reader", "emailAddress": "r@example.test"}
        )
        self.assertEqual(call.kwargs["params"]["sendNotificationEmail"], "true")

    def test_rate_limit_and_invalid_token_errors_are_distinct(self):
        self.g.http.request.side_effect = [
            self.reply({"error": {"errors": [{"reason": "userRateLimitExceeded"}]}}, 403),
            self.reply({}, 410),
        ]
        with self.assertRaises(Problem) as limited:
            self.g.get("a")
        self.assertEqual(limited.exception.status, 429)
        with self.assertRaises(PageExpired):
            self.g.changes("user", "old")


