from django.core.management.base import BaseCommand
from django.core.management import call_command, CommandError
from django.db import close_old_connections
from drive.organizer import due_reminders
from time import monotonic, sleep


class Command(BaseCommand):
    help = "Process reminders and incremental Drive sync. Run one instance per deployment."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")
        parser.add_argument("--reminders-only", action="store_true")

    def handle(self, *args, **opts):
        next_sync = 0.0
        while True:
            close_old_connections()
            due_reminders()
            if not opts["reminders_only"] and monotonic() >= next_sync:
                try:
                    call_command("sync_drive", pages=10)
                except CommandError as exc:
                    self.stderr.write(str(exc))
                next_sync = monotonic() + 5
            if opts["once"]:
                return
            sleep(3)
