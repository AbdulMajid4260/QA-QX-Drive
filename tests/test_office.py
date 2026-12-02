import io
import zipfile
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import Client, TestCase, override_settings

from drive.models import Account, Bulletin, EmailOTP, Notice, OAuthAttempt, Task, Viewed
from drive.office_access import DEFAULT_ADMIN_EMAIL
from drive.sync import sync_page
from tests.fake_drive import DemoDrive

ADMIN = DEFAULT_ADMIN_EMAIL
CODE = "local-manager-test-code-of-at-least-32-characters"
PW = "Long-Random-Fixture-Password-294"


@override_settings(OFFICE_ADMIN=ADMIN, SETUP_CODE=CODE)
class OfficeTests(TestCase):
    def post(self, c, path, **data):
        return c.post(path, data, content_type="application/json")

    def otp_auth(self, c, email, purpose="register", first_name="Test", last_name="User"):
        r_send = self.post(c, "/office/auth/send-otp", email=email, purpose=purpose)
        self.assertEqual(r_send.status_code, 200, r_send.content)
        otp = EmailOTP.objects.filter(email__iexact=email, used=False).order_by("-id").first().otp
        r_ver = self.post(
            c,
            "/office/auth/verify-otp",
            email=email,
            otp=otp,
            purpose=purpose,
            first_name=first_name,
            last_name=last_name,
        )
        self.assertEqual(r_ver.status_code, 200, r_ver.content)
        return r_ver

    def setUp(self):
        self.admin = Client()
        self.otp_auth(self.admin, ADMIN, purpose="register", first_name="Abdul", last_name="Admin")
        self.user, self.other = Client(), Client()
        for i, c in enumerate((self.user, self.other)):
            email = f"person{i}@test.example"
            self.otp_auth(c, email, purpose="register", first_name=f"Person{i}", last_name="Tester")
        self.u = User.objects.get(email="person0@test.example")
        self.a = Account.objects.create(
            owner=User.objects.get(email=ADMIN),
            subject="google:test",
            email=ADMIN,
            name="Admin",
        )
        self.drive = DemoDrive(self.a)
        self.drive.seed()
        while sync_page(self.a, self.drive):
            pass
        self.enterContext(patch("drive.providers.GoogleDrive", DemoDrive))

    def publish(self, gid, audience="selected"):
        return self.post(
            self.admin,
            "/office/publish",
            account=self.a.pk,
            gid=gid,
            audience=audience,
            users=[self.u.pk],
        )

    def lib(self, c):
        return c.get("/office/library").json()["items"]

    def test_membership_and_source_boundary(self):
        self.assertEqual(self.user.get("/office/session").json()["role"], "employee")
        self.assertFalse(Account.objects.filter(owner=self.u).exists())
        self.assertEqual(self.user.post("/auth/connect").status_code, 403)
        self.assertEqual(self.user.get("/api/files", HTTP_X_Qx_DRIVE=str(self.a.pk)).status_code, 403)
        self.assertEqual(self.user.get("/office/directory").status_code, 403)
        self.assertEqual(self.user.get("/office/superadmin/users").status_code, 403)
        self.assertEqual(self.user.get("/office/admins").status_code, 403)
        self.assertEqual(
            self.post(Client(), "/office/auth/login", email=ADMIN, password=PW).status_code, 400
        )
        self.assertEqual(self.admin.post("/auth/connect").status_code, 302)
        self.assertEqual(OAuthAttempt.objects.get().purpose, "link")

    def test_targeted_publication_and_forwarded_link(self):
        self.assertEqual(self.lib(self.user), [])
        self.assertEqual(self.publish("brief").status_code, 200)
        item = self.lib(self.user)[0]
        path = f"/office/resources/{item['id']}"
        self.assertEqual(self.lib(self.other), [])
        self.assertEqual(self.other.get(path + "/content").status_code, 404)
        self.assertEqual(self.other.get(path + "/thumb").status_code, 404)
        self.assertEqual(Client().get(path + "/content").status_code, 401)
        self.assertEqual(Client().get(path + "/thumb").status_code, 401)
        self.assertTrue(b"".join(self.user.get(path + "/content").streaming_content).startswith(b"%PDF-"))
        self.post(self.user, path + "/view")
        self.assertTrue(self.lib(self.user)[0]["lastViewed"])
        self.assertFalse(Viewed.objects.exclude(user=self.u).exists())
        self.publish("brief", "private")
        self.assertEqual(self.user.get(path + "/content").status_code, 404)

    def test_folder_zip_respects_child_restrictions(self):
        self.publish("projects", "company")
        self.publish("client", "selected")
        folder = next(i for i in self.lib(self.other) if i["folder"])
        data = b"".join(self.other.get(f"/office/resources/{folder['id']}/content").streaming_content)
        names = zipfile.ZipFile(io.BytesIO(data)).namelist()
        self.assertFalse(any("Onboarding notes" in n for n in names))

    def test_review_and_assign(self):
        self.drive.example("shares")
        sync_page(self.a, self.drive, force=True)
        n = Notice.objects.filter(account=self.a, kind="shared").first()
        path = f"/office/review/{n.pk}"
        self.assertEqual(
            self.post(self.user, path, choice="accept", audience="company").status_code, 403
        )
        self.assertEqual(
            self.post(
                self.admin, path, choice="accept", audience="selected", users=[self.u.pk]
            ).status_code,
            200,
        )
        self.assertEqual(len(self.lib(self.user)), 1)
        self.assertEqual(self.lib(self.other), [])
        self.assertEqual(
            self.post(self.admin, path, choice="accept", audience="company").status_code, 409
        )
        self.post(self.admin, "/office/assign", title="Complete course", users=[self.u.pk])
        self.assertEqual(Task.objects.get().user, self.u)
        self.assertTrue(Bulletin.objects.filter(user=self.u).exists())
        self.assertFalse(self.other.get("/office/activity").json()["notices"])

    def test_ticket_and_personal_tools(self):
        tid = self.post(self.user, "/office/tickets", question="Where are the slides?").json()["id"]
        self.assertEqual(self.other.get("/office/activity").json()["tickets"], [])
        self.assertEqual(self.other.get(f"/office/tickets/{tid}/attachment").status_code, 403)
        self.assertEqual(
            self.post(self.other, f"/office/tickets/{tid}/action", action="resolve", reply="closed").status_code,
            403,
        )
        self.assertEqual(
            self.post(
                self.admin,
                f"/office/tickets/{tid}/action",
                action="resolve",
                reply="The course folder contains them.",
            ).status_code,
            200,
        )
        self.assertTrue(self.user.get("/office/activity").json()["tickets"][0]["closed"])
        self.post(self.user, "/api/notes", text="Private recap")
        self.assertEqual(self.other.get("/api/desk").json()["notes"], [])
        self.assertEqual(self.admin.get("/api/desk").json()["notes"], [])

    def test_antiforgery_and_session(self):
        c = Client(enforce_csrf_checks=True)
        self.assertEqual(
            self.post(c, "/office/auth/send-otp", email=ADMIN, purpose="login").status_code, 403
        )
        token = c.get("/office/session").json()["csrf"]
        r1 = c.post(
            "/office/auth/send-otp",
            {"email": ADMIN, "purpose": "login"},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(r1.status_code, 200, r1.content)
        otp = EmailOTP.objects.filter(email__iexact=ADMIN, used=False).order_by("-id").first().otp
        r2 = c.post(
            "/office/auth/verify-otp",
            {"email": ADMIN, "otp": otp, "purpose": "login"},
            content_type="application/json",
            HTTP_X_CSRFTOKEN=token,
        )
        self.assertEqual(r2.status_code, 200, r2.content)
        self.assertEqual(c.get("/office/session").json()["role"], "admin")
