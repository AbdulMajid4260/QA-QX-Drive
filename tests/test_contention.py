from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from unittest import skipUnless

from django.db import close_old_connections, connection, connections
from django.test import TransactionTestCase

from drive.domain import Problem
from drive.models import Account, Notice
from tests.fake_drive import DemoDrive
from drive.sync import decide, observe


@skipUnless(
    connection.vendor == "postgresql", "Exercises PostgreSQL row locks with two real connections"
)
class ConcurrentReviews(TransactionTestCase):
    def test_two_conflicting_reviews_have_one_winner(self):
        user = Account.objects.create(
            subject="demo:concurrent", name="Tester", email="tester@example.test"
        )
        g = DemoDrive(user)
        observe(user, "r", g.meta("r", "Review me.txt", "root", "text/plain"))
        n = Notice.objects.get(account=user)
        barrier = Barrier(2)

        def vote(choice):
            close_old_connections()
            try:
                a = Account.objects.get(pk=user.pk)
                barrier.wait(timeout=5)
                decide(a, n.pk, choice)
                return 200
            except Problem as exc:
                return exc.status
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as pool:
            self.assertEqual(sorted(pool.map(vote, ["accept", "decline"])), [200, 409])
        n.refresh_from_db()
        self.assertIn(n.status, {"accepted", "declined"})
        self.assertEqual(n.item.accepted is not None, n.status == "accepted")
