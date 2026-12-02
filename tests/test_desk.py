from datetime import timedelta
from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TransactionTestCase, Client
from django.utils import timezone
from drive.models import Account, Task
from tests.support import member


class DeskTests(TransactionTestCase):
    def setUp(self):
        self.user, self.account = member(self.client, seed=False)
        self.other = Client()
        self.other_user, self.other_drive = member(self.other, seed=False)

    def post(self, path, payload, client=None):
        return (client or self.client).post(path, payload, content_type="application/json")

    def test_guests_have_no_desk(self):
        self.assertEqual(Client().get("/api/desk").status_code, 401)

    def test_sticky_note_is_personal_and_conflicts_are_reported(self):
        r = self.post("/api/notes", {"text": "Review release notes"}).json()
        path = "/api/notes/" + str(r["id"])
        self.assertEqual(self.post(path, {"text": "edit", "version": 1}).json()["version"], 2)
        self.assertEqual(self.post(path, {"text": "stale", "version": 1}).status_code, 409)
        self.assertEqual(self.post(path, {"text": "private", "version": 2}, self.other).status_code, 404)
        self.assertFalse(self.other.get("/api/desk").json()["notes"])
        self.assertEqual(self.post(path, {"action": "delete", "version": 2}).status_code, 200)

    def test_task_reminder_completion_and_reschedule(self):
        due = (timezone.now() - timedelta(minutes=1)).isoformat()
        pk = self.post("/api/tasks", {"title": "Ship release", "due": due}).json()["id"]
        path = "/api/tasks/" + str(pk)
        call_command("desk_worker", once=True, reminders_only=True)
        t = Task.objects.get(pk=pk)
        first = t.reminded_at
        self.assertIsNotNone(first)
        self.post(path, {"action": "ack", "version": 1})
        call_command("desk_worker", once=True, reminders_only=True)
        t.refresh_from_db()
        self.assertEqual(t.reminded_at, first)
        self.assertTrue(t.seen)
        self.post(
            path,
            {
                "title": "Ship tomorrow",
                "due": (timezone.now() + timedelta(days=1)).isoformat(),
                "version": 1,
            },
        )
        t.refresh_from_db()
        self.assertIsNone(t.reminded_at)
        self.post(path, {"action": "toggle", "version": 2})
        t.refresh_from_db()
        self.assertTrue(t.completed)
        self.assertEqual(
            self.post(path, {"action": "delete", "version": 3}, self.other).status_code, 404
        )

    def test_due_requires_timezone_and_valid_date(self):
        for when in ["tomorrow", "2026-09-20T09:45", "2026-15-12T10:00Z"]:
            self.assertEqual(self.post("/api/tasks", {"title": "Meeting", "due": when}).status_code, 400)

    def test_guide_skip_persists(self):
        self.assertFalse(self.client.get("/office/session").json()["guide"])
        self.post("/api/guide", {})
        self.assertTrue(self.client.get("/office/session").json()["guide"])
