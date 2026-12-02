from datetime import timedelta
from functools import wraps
from django.db import transaction
from django.db.models import F, Q
from django.http import JsonResponse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from .domain import Problem
from .models import Note, Profile, Task
from .views import body


def member_api(methods):
    def decorate(view):
        @wraps(view)
        def handle(request, *args, **kwargs):
            if request.method not in methods:
                return JsonResponse({"error": "Unsupported method."}, status=405)
            if not request.user.is_authenticated:
                return JsonResponse({"error": "Sign in again."}, status=401)
            if not Profile.objects.filter(user=request.user).exists():
                return JsonResponse({"error": "Workspace unavailable."}, status=403)
            try:
                return view(request, *args, **kwargs)
            except Problem as exc:
                return JsonResponse({"error": exc.message}, status=exc.status)

        return handle

    return decorate


def due_reminders(user=None):
    qs = Task.objects.filter(completed=False, due__lte=timezone.now(), reminded_at__isnull=True)
    if user:
        qs = qs.filter(user=user)
    return qs.update(reminded_at=timezone.now(), seen=False)


@member_api(["GET"])
def desk(request):
    user = request.user
    now = timezone.now()
    Profile.objects.filter(user=user).filter(
        Q(last_seen__isnull=True) | Q(last_seen__lt=now - timedelta(minutes=5))
    ).update(last_seen=now)
    due_reminders(user)
    tasks = Task.objects.filter(user=user).order_by("completed", F("due").asc(nulls_last=True), "-pk")
    return JsonResponse(
        {
            "tasks": list(
                tasks.values("id", "title", "due", "completed", "version", "reminded_at", "seen", "material_id", "assigned_by_id")
            ),
            "notes": list(
                Note.objects.filter(user=user).order_by("-pk").values("id", "text", "version", "updated")
            ),
            "serverTime": now,
        }
    )


@member_api(["POST"])
def guide(request):
    Profile.objects.filter(user=request.user).update(guide_done=True)
    return JsonResponse({"ok": True})


def item_for(cls, user, pk, version):
    obj = cls.objects.select_for_update().filter(user=user, pk=pk).first()
    if not obj:
        raise Problem("Item no longer exists.", 404)
    if obj.version != version:
        raise Problem("This item changed in another tab. Reload to see its latest version.", 409)
    return obj


@member_api(["POST"])
@transaction.atomic
def tasks(request, pk=None):
    data = body(request)
    op = data.get("action", "save")
    t = item_for(Task, request.user, pk, data.get("version")) if pk else Task(user=request.user)
    if t.assigned_by_id and op not in {"toggle","ack"}:
        raise Problem("Assigned tasks can be marked complete.",403)
    if op == "delete" and pk:
        t.delete()
        return JsonResponse({"ok": True})
    if op == "ack" and pk:
        if t.reminded_at:
            t.seen = True
            t.save(update_fields=["seen"])
        return JsonResponse({"ok": True})
    if op == "toggle" and pk:
        t.completed = not t.completed
        if t.completed:
            t.seen = True
    elif op == "save":
        title = data.get("title", "").strip()
        if not 1 <= len(title) <= 240:
            raise Problem("Enter a task title of 1–240 characters.")
        raw = data.get("due", "")
        try:
            due = parse_datetime(raw) if raw else None
        except (ValueError, OverflowError) as exc:
            raise Problem("Enter a valid date and time.") from exc
        if raw and (due is None or timezone.is_naive(due)):
            raise Problem("Choose a date, time and time zone.")
        if due != t.due:
            t.reminded_at = None
            t.seen = False
        t.title, t.due = title, due
    else:
        raise Problem("Unknown task action.")
    if pk:
        t.version += 1
    t.save()
    return JsonResponse({"id": t.pk, "version": t.version})


@member_api(["POST"])
@transaction.atomic
def notes(request, pk=None):
    data = body(request)
    n = item_for(Note, request.user, pk, data.get("version")) if pk else Note(user=request.user)
    if pk and data.get("action") == "delete":
        n.delete()
        return JsonResponse({"ok": True})
    value = data.get("text", "")
    if not 1 <= len(value.strip()) or len(value) > 5000:
        raise Problem("Write a note of 1–5,000 characters.")
    n.text = value
    if pk:
        n.version += 1
    n.save()
    return JsonResponse({"id": n.pk, "version": n.version})
