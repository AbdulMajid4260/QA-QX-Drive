import io
import uuid
import zipfile
from unittest.mock import patch

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings

from drive.domain import FOLDER, Problem
from drive.models import Account, Audit, DemoFile, Item, Notice, Operation, Stream
from tests.fake_drive import DemoDrive
from drive.providers.google import PageExpired
from drive.sync import observe, sync_page
from drive.workspace import disk_name


class WorkspaceTests(TestCase):
    def setUp(self):
        from tests.support import member

        self.user, self.account = member(self.client)
        self.user.is_staff = True
        self.user.save()
        self.enterContext(override_settings(OFFICE_ADMIN=self.user.email))
        self.enterContext(patch("drive.providers.GoogleDrive", DemoDrive))
        self.enterContext(patch("drive.identity.revoke"))
        self.drive = DemoDrive(self.account)

    def test_preview_scoped_to_accepted_live_file(self):
        url = "/api/items/archive/preview"
        self.assertEqual(self.client.get(url).json()["text"], "Archived project notes.\n")
        self.assertEqual(Client().get(url).status_code, 401)
        self.assertEqual(self.client.get(url, HTTP_X_Qx_DRIVE="999999").status_code, 404)
        self.assertEqual(self.client.get("/api/items/old/preview").status_code, 409)
        self.assertEqual(self.client.get("/api/items/projects/preview").status_code, 400)
        self.assertEqual(self.client.get("/api/items/unknown/preview").status_code, 404)
        with patch.object(DemoDrive, "get", return_value=None):
            self.assertEqual(self.client.get(url).status_code, 404)

    def test_preview_limits_text_and_honours_download_restriction(self):
        url = "/api/items/archive/preview"
        with patch.object(DemoDrive, "chunks", return_value=(chunk for chunk in [b"A" * 70000])):
            result = self.client.get(url).json()
        self.assertTrue(result["truncated"])
        self.assertEqual(len(result["text"]), 65536)
        meta = self.drive.get("archive")
        meta["caps"]["canDownload"] = False
        with patch.object(DemoDrive,"get",return_value=meta), patch.object(DemoDrive,"chunks") as chunks:
            result = self.client.get(url).json()
            chunks.assert_not_called()
        self.assertNotIn("text", result)
        self.assertTrue(result["viewer"].startswith("https://drive.google.com/file/d/archive/preview?"))

    def post(self, path, data=None):
        if path.startswith("/api/inbox/"):
            path=path.replace("/api/inbox/","/office/review/")
            data=dict(data,audience="private")
        return self.client.post(path, data=data or {}, content_type="application/json")

    def entries(self, query=""):
        return self.client.get("/api/files" + query).json()["items"]

    def names(self, query=""):
        return [e["name"] for e in self.entries(query)]

    def notice(self, gid):
        return Notice.objects.get(account=self.account, item__gid=gid, status="pending")

    def tick(self):
        more = sync_page(self.account, self.drive, force=True)
        while more:
            more = sync_page(self.account, self.drive)

    def act(self, gid, verb, **data):
        return self.post(f"/api/items/{gid}/{verb}", data)

    def add(self, name, key=None, parent="root"):
        return self.post(
            "/api/folders", {"name": name, "parent": parent, "key": key or str(uuid.uuid4())}
        )

    def download(self, gid):
        r = self.client.get(f"/api/items/{gid}/download")
        self.assertEqual(r.status_code, 200)
        return b"".join(r.streaming_content)

    def test_seed_hierarchy_and_preexisting_share(self):
        self.assertIn("Client projects", self.names())
        self.assertIn("Onboarding notes.txt", self.names("?parent=projects"))
        self.assertEqual(self.names("?view=shared"), ["Planning calendar.csv"])
        self.assertIn("Old agenda.txt", self.names("?view=bin"))
        self.assertNotIn("Brand assets", self.names())

    def test_independent_senders_and_decisions(self):
        rows = Notice.objects.filter(account=self.account, kind="shared")
        self.assertEqual(set(rows.values_list("sender", flat=True)), {"Priya Shah", "Omar Ali"})
        a, b = list(rows)
        self.post(f"/api/inbox/{a.pk}", {"choice": "accept"})
        self.post(f"/api/inbox/{b.pk}", {"choice": "decline"})
        self.assertIn(a.title, self.names("?view=shared"))
        self.assertNotIn(b.title, self.names("?view=shared"))
        self.tick()
        self.assertEqual(Notice.objects.filter(item=b.item).count(), 1)
        self.assertEqual(self.post(f"/api/inbox/{a.pk}", {"choice": "accept"}).status_code, 409)
        self.assertEqual(self.post(f"/api/inbox/{a.pk}", {"choice": "decline"}).status_code, 409)

    def test_declined_trash_keeps_name_and_blocks_bytes(self):
        self.drive.example("trash")
        self.tick()
        n = self.notice("archive")
        self.post(f"/api/inbox/{n.pk}", {"choice": "decline"})
        m = next(e for e in self.entries() if e["id"] == "archive")
        self.assertFalse(m["available"])
        self.assertEqual(self.client.get("/api/items/archive/download").status_code, 409)
        self.assertNotIn(m["name"], self.names("?view=bin"))

    def test_accept_external_removal_and_access_loss(self):
        self.drive.example("revoke")
        self.tick()
        self.assertEqual(self.client.get("/api/items/calendar/download").status_code, 409)
        self.post(f"/api/inbox/{self.notice('calendar').pk}", {"choice": "accept"})
        self.assertNotIn("Planning calendar.csv", self.names("?view=shared"))

    def test_stale_review_cannot_accept_superseded_version(self):
        self.drive.update("client", {"name": "First"})
        self.tick()
        old = self.notice("client")
        self.drive.update("client", {"name": "Second"})
        self.tick()
        self.assertEqual(self.post(f"/api/inbox/{old.pk}", {"choice": "accept"}).status_code, 409)
        self.assertEqual(self.notice("client").title, "Second")

    def test_replayed_provider_version_cannot_regress(self):
        original = self.drive.get("client")
        new = self.drive.update("client", {"name": "Revised"})
        observe(self.account, "client", new)
        observe(self.account, "client", original)
        self.assertEqual(self.notice("client").title, "Revised")

    def test_paging_reconcile_keeps_declined_new_items_private(self):
        proposed = Notice.objects.filter(kind="added").first()
        self.post(f"/api/inbox/{proposed.pk}", {"choice": "decline"})
        with patch.object(self.drive, "changes", side_effect=PageExpired("Invalid", 409)):
            self.assertTrue(sync_page(self.account, self.drive, force=True))
        self.tick()
        self.assertNotIn(proposed.title, self.names())
        self.assertFalse(Notice.objects.filter(item=proposed.item, status="pending").exists())

    def test_checkpoint_does_not_advance_on_failed_page(self):
        stream = Stream.objects.get(account=self.account)
        self.drive.example("folder")
        before = (stream.cursor, Notice.objects.count())
        with patch("drive.sync.record", side_effect=Problem("Temporary", 503)):
            with self.assertRaises(Problem):
                sync_page(self.account, self.drive, force=True)
        stream.refresh_from_db()
        self.assertEqual(before, (stream.cursor, Notice.objects.count()))
        self.tick()
        self.assertEqual(Notice.objects.count(), before[1] + 1)

    def test_incoming_child_hidden_until_parent_is_accepted(self):
        self.drive.put("newp", "Proposal", "root", FOLDER)
        self.drive.put("newc", "Budget.txt", "newp", "text/plain", b"a")
        self.tick()
        self.post(f"/api/inbox/{self.notice('newc').pk}", {"choice": "accept"})
        self.assertNotIn("Budget.txt", self.names("?q=Budget"))
        self.assertEqual(self.client.get("/api/items/newc/download").status_code, 404)
        self.post(f"/api/inbox/{self.notice('newp').pk}", {"choice": "accept"})
        self.assertIn("Budget.txt", self.names("?parent=newp"))

    def test_idempotent_upload_key_and_conflict(self):
        key = str(uuid.uuid4())
        first = self.add("QA", key)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.json(), self.add("QA", key).json())
        self.assertEqual(self.add("Other", key).status_code, 409)
        self.tick()
        self.assertFalse(Notice.objects.filter(item__gid=first.json()["id"]).exists())

    def test_file_upload_roundtrip_and_duplicate_prevention(self):
        key = str(uuid.uuid4())

        def send(body):
            return self.client.post(
                "/api/upload",
                {
                    "parent": "projects",
                    "key": key,
                    "file": SimpleUploadedFile("report.txt", body, content_type="text/plain"),
                },
            )

        gid = send(b"quality").json()["id"]
        self.assertEqual(send(b"quality").json()["id"], gid)
        self.assertEqual(send(b"changed").status_code, 409)
        self.assertEqual(self.download(gid), b"quality")

    def test_remote_commit_recovered_after_local_failure(self):
        # Simulate an upstream success outside the local transaction.
        key = str(uuid.uuid4())
        gid = "provider-reserved-id"
        with (
            patch.object(DemoDrive, "allocate", return_value=gid),
            patch("drive.actions.observe", side_effect=Problem("Interrupted", 503)),
        ):
            self.assertEqual(self.add("Recover", key).status_code, 503)
        self.drive.put(gid, "Recover", "root", FOLDER)
        self.assertEqual(self.add("Recover", key).json()["id"], gid)
        self.assertEqual(Operation.objects.filter(account=self.account, key=key, done=True).count(), 1)

    def test_bin_download_restore_and_typed_purge(self):
        version = self.drive.get("brief")["version"]
        self.assertEqual(self.act("brief", "trash", version=version).status_code, 200)
        self.assertTrue(self.download("brief").startswith(b"%PDF"))
        v = self.drive.get("brief")["version"]
        self.assertEqual(self.act("brief", "purge", version=v, confirm="wrong").status_code, 409)
        self.assertEqual(self.act("brief", "restore", version=v).status_code, 200)
        self.assertIn("Project brief.pdf", self.names())
        self.act("brief", "trash", version=self.drive.get("brief")["version"])
        self.assertEqual(
            self.act(
                "brief", "purge", version=self.drive.get("brief")["version"], confirm="Project brief.pdf"
            ).status_code,
            200,
        )
        self.assertIsNone(self.drive.get("brief"))

    def test_stale_destructive_action_rejected(self):
        version = self.drive.get("brief")["version"]
        self.drive.update("brief", {"name": "New name"})
        self.assertEqual(self.act("brief", "trash", version=version).status_code, 409)

    def test_zip_only_contains_approved_safe_paths(self):
        self.drive.put("extra", "../private.txt", "projects", "text/plain", b"private")
        self.drive.put("dup1", "report.txt", "projects", "text/plain", b"1")
        self.drive.put("dup2", "REPORT.TXT", "projects", "text/plain", b"2")
        self.tick()
        for key in ["dup1", "dup2"]:
            self.post(f"/api/inbox/{self.notice(key).pk}", {"choice": "accept"})
        with zipfile.ZipFile(io.BytesIO(self.download("projects"))) as z:
            names = z.namelist()
            self.assertEqual(4, len(names))
            self.assertEqual(4, len({n.casefold() for n in names}))
            self.assertFalse(any("private" in n for n in names))
        self.assertEqual(disk_name("CON.txt"), "_CON.txt")
        self.assertNotIn("/", disk_name("../../x"))

    @override_settings(DOWNLOAD_LIMIT=4)
    def test_oversized_archive_fails_without_partial_download(self):
        self.assertEqual(self.client.get("/api/items/projects/download").status_code, 413)

    def test_download_rechecks_capability_without_sync(self):
        row = DemoFile.objects.get(account=self.account, gid="brief")
        m = row.meta
        m["caps"]["canDownload"] = False
        row.meta = m
        row.save()
        self.assertEqual(self.client.get("/api/items/brief/download").status_code, 403)

    def test_share_role_and_capability(self):
        self.assertEqual(
            self.act("calendar", "share", email="a@example.com", role="writer").status_code, 403
        )
        self.assertEqual(
            self.act("brief", "share", email="a@example.com", role="owner").status_code, 400
        )
        self.assertEqual(self.act("brief", "share", email="bad", role="writer").status_code, 400)
        self.assertEqual(
            self.act("brief", "share", email="a@example.com", role="reader").status_code, 200
        )
        self.assertTrue(Audit.objects.filter(account=self.account, action="item.share").exists())

    def test_cross_account_object_and_notice_denied(self):
        other = Client()
        from tests.support import member

        member(other)
        gid = self.add("Confidential").json()["id"]
        self.assertEqual(other.get(f"/api/items/{gid}/download").status_code, 403)
        n = Notice.objects.filter(account=self.account, status="pending").first()
        self.assertEqual(
            other.post(
                f"/office/review/{n.pk}", data={"choice": "accept"}, content_type="application/json"
            ).status_code,
            403,
        )

    def test_csrf_method_and_session_controls(self):
        strict = Client(enforce_csrf_checks=True)
        self.assertEqual(strict.post("/office/auth/login").status_code, 403)
        self.assertEqual(Client().get("/api/files").status_code, 401)
        self.assertEqual(self.client.get("/api/items/brief/purge").status_code, 405)
        self.assertEqual(
            self.post("/api/folders", {"name": "../oops", "key": str(uuid.uuid4())}).status_code, 400
        )
        self.assertEqual(self.client.get("/").headers["X-Frame-Options"], "DENY")
        self.assertEqual(self.client.post("/auth/demo").status_code, 404)

    def test_disconnect_wipes_projection(self):
        self.assertEqual(self.post("/api/disconnect", {"confirm": "DISCONNECT"}).status_code, 200)
        self.assertFalse(Account.objects.filter(pk=self.account.pk).exists())
        self.assertEqual(self.client.get("/api/state").status_code, 404)

    def test_inherited_trash_follows_approved_parent(self):
        self.drive.update("projects", {"trashed": True})
        child = DemoFile.objects.get(account=self.account, gid="client")
        meta = dict(child.meta, trash=True, explicit=False, version="2")
        child.meta = meta
        child.save()
        self.drive.record(child.gid, meta)
        self.tick()
        self.assertFalse(Notice.objects.filter(item__gid="client", status="pending").exists())
        self.assertNotIn("Onboarding notes.txt", self.names("?view=bin&q=Onboarding"))
        self.post(f"/api/inbox/{self.notice('projects').pk}", {"choice": "accept"})
        self.assertIn("Onboarding notes.txt", self.names("?view=bin&parent=projects"))

    def test_per_drive_bootstrap_and_later_membership(self):
        class TeamDemo(DemoDrive):
            teams = []

            def drives(self):
                return [{"id": t, "name": t} for t in self.teams]

            def start_token(self, key):
                return "0"

            def snapshot(self, key, page):
                if key == "user":
                    return [], ""
                return [self.meta(key + "-file", "Planning.txt", key, "text/plain")], ""

            def changes(self, key, page):
                return [], "", page

            def get(self, gid):
                if gid in self.teams:
                    return self.meta(gid, gid, "", FOLDER)
                return super().get(gid)

        second = Account.objects.create(
            subject="demo:shared-drives", email="org@example.test", name="Org"
        )
        g = TeamDemo(second)
        g.teams = ["Design"]
        for _ in range(12):
            if not sync_page(second, g):
                break
        self.assertIsNotNone(Item.objects.get(account=second, gid="Design-file").accepted)
        g.teams.append("Finance")
        for index in range(12):
            if not sync_page(second, g, force=index == 0):
                break
        self.assertIsNone(Item.objects.get(account=second, gid="Finance-file").accepted)
        self.assertEqual(Notice.objects.filter(account=second, status="pending").count(), 2)

    def test_revoked_file_denied_by_google_completes_checkpoint(self):
        self.drive.delete("calendar")
        with patch.object(self.drive, "get", side_effect=Problem("Drive denied access", 403)):
            self.tick()
        self.assertEqual(self.notice("calendar").kind, "removed")

    def test_invalid_structured_arguments_are_rejected(self):
        self.assertEqual(self.add("Name", parent={"id": "root"}).status_code, 400)
        self.assertEqual(self.post("/api/sync", {"force": "true"}).status_code, 400)

    def test_sql_folder_page_matches_tree_semantics(self):
        from drive.workspace import Workspace, browse_page

        for origin in ["root", "missing-parent", "projects"]:
            gid = origin + "-sample"
            observe(self.account, gid, self.drive.meta(gid, "A sample", origin, "text/plain"), own=True)
        for folder in ["", "projects"]:
            expected = Workspace(self.account).list("files", folder, "", 1)
            actual = browse_page(self.account, "files", folder, "", 1)
            self.assertEqual(actual, expected)
