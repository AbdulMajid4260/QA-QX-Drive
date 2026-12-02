from django.core.management.base import BaseCommand
from drive.models import Account
from drive.domain import Problem
from drive.providers import provider
from drive.sync import sync_page


class Command(BaseCommand):
    help = "Advance durable change feeds for connected accounts. Run from an enterprise scheduler."

    def add_arguments(self, parser):
        parser.add_argument(
            "--pages", type=int, default=10, help="Maximum pages per account per invocation."
        )

    def handle(self, *args, **opts):
        count = errors = 0
        for account in (
            Account.objects.filter(owner__isnull=False, subject__startswith="google:")
            .order_by("pk")
            .iterator(chunk_size=50)
        ):
            try:
                with provider(account) as drive:
                    for _ in range(max(1, opts["pages"])):
                        if not sync_page(account, drive):
                            break
                count += 1
            except Problem as exc:
                self.stderr.write(f"Account {account.pk} returned status {exc.status}.")
                errors += 1
        self.stdout.write(f"Processed {count} accounts. Account errors {errors}.")
        if errors:
            from django.core.management.base import CommandError

            raise CommandError("One or more accounts require retry or reconnection.")
