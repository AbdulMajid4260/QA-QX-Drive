import uuid
from datetime import datetime, timezone
from pathlib import Path

from drive.domain import CAPS, FOLDER, Problem, normalized
from drive.models import DemoChange, DemoFile


def now():
    return datetime.now(timezone.utc).isoformat()


class DemoDrive:
    def __init__(self, account):
        self.account = account

    def close(self):
        pass

    def remember(self, meta):
        pass

    def root_id(self):
        return "root"

    def drives(self):
        return []

    def allocate(self):
        return uuid.uuid4().hex

    def start_token(self, key):
        last = DemoChange.objects.filter(account=self.account).order_by("-pk").first()
        return str(last.pk if last else 0)

    def snapshot(self, key, page):
        qs = DemoFile.objects.filter(account=self.account, pk__gt=int(page or 0)).order_by("pk")
        rows = list(qs[:101])
        return [r.meta for r in rows[:100]], str(rows[99].pk) if len(rows) > 100 else ""

    def changes(self, key, page):
        qs = DemoChange.objects.filter(account=self.account, pk__gt=int(page)).order_by("pk")
        rows = list(qs[:101])
        token = str(rows[min(len(rows), 100) - 1].pk) if rows else page
        return [(r.gid, r.meta) for r in rows[:100]], token if len(rows) > 100 else "", token

    def get(self, gid):
        if gid == "root":
            return self.meta("root", "My files", "", FOLDER)
        return (
            DemoFile.objects.filter(account=self.account, gid=gid).values_list("meta", flat=True).first()
        )

    def meta(self, gid, name, parent, mime, body=b"", sender=""):
        return normalized(
            {
                "id": gid,
                "name": name,
                "mimeType": mime,
                "parents": [parent],
                "modifiedTime": now(),
                "size": str(len(body)),
                "version": "1",
                "ownedByMe": not sender,
                "sharedWithMeTime": now() if sender else "",
                "sharingUser": {"displayName": sender},
                "capabilities": {k: (not sender or k == "canDownload") for k in CAPS},
            }
        )

    def record(self, gid, meta):
        DemoChange.objects.create(account=self.account, gid=gid, meta=meta)

    def put(self, gid, name, parent, mime, body=b"", sender=""):
        m = self.meta(gid, name, parent, mime, body, sender)
        row, created = DemoFile.objects.get_or_create(
            account=self.account, gid=gid, defaults={"meta": m, "body": body}
        )
        if created:
            self.record(gid, m)
        return row.meta

    def create(self, gid, parent, name, upload=None):
        if upload is None:
            return self.put(gid, name, parent, FOLDER)
        upload.seek(0)
        return self.put(
            gid, name, parent, upload.content_type or "application/octet-stream", upload.read()
        )

    def update(self, gid, fields):
        row = DemoFile.objects.get(account=self.account, gid=gid)
        m = row.meta.copy()
        if "name" in fields:
            m["name"] = fields["name"]
        if "trashed" in fields:
            m["trash"] = m["explicit"] = fields["trashed"]
        m.update(modified=now(), version=str(int(m["version"]) + 1))
        row.meta = m
        row.save(update_fields=["meta"])
        self.record(gid, m)
        return m

    def delete(self, gid):
        # Drive deletes descendants when a folder is permanently deleted.
        ids, queue = {gid}, [gid]
        rows = list(DemoFile.objects.filter(account=self.account).values_list("gid", "meta"))
        while queue:
            current = queue.pop()
            for child, m in rows:
                if m["parent"] == current and child not in ids:
                    ids.add(child)
                    queue.append(child)
        DemoFile.objects.filter(account=self.account, gid__in=ids).delete()
        for f in ids:
            self.record(f, None)

    def share(self, gid, email, role):
        # Isolated simulation. Demo shares have no external destination.
        return

    def chunks(self, m):
        row = DemoFile.objects.get(account=self.account, gid=m["id"])
        yield bytes(row.body)

    def seed(self):
        for gid, name in [
            ("projects", "Client projects"),
            ("finance", "Finance"),
            ("handbook", "Team handbook"),
        ]:
            self.put(gid, name, "root", FOLDER)
        pdf = (Path(__file__).resolve().parent / "fixtures" / "project-brief.pdf").read_bytes()
        self.put("brief", "Project brief.pdf", "root", "application/pdf", pdf)
        self.put(
            "checklist",
            "Release checklist.csv",
            "root",
            "text/csv",
            b"Task,Status\r\nReview permissions,Open\r\n",
        )
        self.put("archive", "Archive notes.txt", "root", "text/plain", b"Archived project notes.\n")
        self.put(
            "client", "Onboarding notes.txt", "projects", "text/plain", b"Confirm the workspace owner.\n"
        )
        self.put(
            "calendar",
            "Planning calendar.csv",
            "",
            "text/csv",
            b"Week,Milestone\n1,Kickoff\n",
            "Ravi Iyer",
        )
        self.put("old", "Old agenda.txt", "root", "text/plain", b"Original agenda\n")
        self.update("old", {"trashed": True})

    def example(self, kind):
        if kind == "shares":
            for title, person in [("Launch plan.txt", "Priya Shah"), ("Research notes.txt", "Omar Ali")]:
                self.put(self.allocate(), title, "", "text/plain", (title + "\n").encode(), person)
        elif kind == "folder":
            self.put(self.allocate(), "Brand assets", "root", FOLDER)
        elif kind == "trash":
            row = self.get("archive")
            if not row or row["trash"]:
                raise Problem("The sample archive is already in the bin.", 409)
            self.update("archive", {"trashed": True})
        elif kind == "revoke":
            if not self.get("calendar"):
                raise Problem("The sample share was already withdrawn.", 409)
            self.delete("calendar")
        else:
            raise Problem("Choose one of the demo changes.")
