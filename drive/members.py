from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import salted_hmac
from .models import AuthWindow
from .domain import Problem


def throttle(request, email):
    now = timezone.now()
    # Hash keys and bound each bucket in the database across all web workers.
    AuthWindow.objects.filter(started__lt=now - timedelta(days=1)).delete()
    for source, cap in (("address:" + request.META.get("REMOTE_ADDR", ""), 160), ("email:" + email, 20)):
        key = salted_hmac("auth-window", source).hexdigest()
        with transaction.atomic():
            row, _ = AuthWindow.objects.select_for_update().get_or_create(
                key=key, defaults={"started": now}
            )
            if row.started < now - timedelta(minutes=10):
                row.started, row.attempts = now, 0
            if row.attempts >= cap:
                raise Problem("Too many attempts. Try again in ten minutes.", 429)
            row.attempts += 1
            row.save()


