from functools import wraps
import json
import logging
from contextlib import closing
from urllib.parse import quote, urlencode

from django.conf import settings
from django.db import transaction
from django.http import FileResponse, JsonResponse
from django.views.decorators.http import require_GET

from . import actions, identity
from .domain import FOLDER, Problem
from .models import Account, Audit, Notice, Stream
from .providers import provider
from .sync import decide, sync_page
from .workspace import Workspace, download, browse_page

logger = logging.getLogger("Qx")


def csrf_failure(request, reason=""):
    return JsonResponse({"error": "Your security token expired. Reload the page and retry."}, status=403)


def account_for(request):
    pk = request.headers.get("X-Qx-Drive") or request.headers.get("X-QI-Drive", "")
    if not request.user.is_authenticated or not pk.isascii() or not pk.isdigit() or len(pk) > 18:
        return None
    acc = Account.objects.filter(pk=int(pk), owner=request.user).first()
    if not acc and request.user.is_staff:
        acc = Account.objects.filter(pk=int(pk), owner__is_staff=True).first()
    return acc


def endpoint(method):
    def decorate(func):
        @wraps(func)
        def wrapped(request, *args, **kwargs):
            if request.method != method:
                return JsonResponse(
                    {"error": "This request method is unavailable."},
                    status=405,
                    headers={"Allow": method},
                )
            account = account_for(request)
            if not account:
                return (
                    JsonResponse({"error": "Drive connection unavailable."}, status=404)
                    if request.user.is_authenticated
                    else JsonResponse({"error": "Sign in again."}, status=401)
                )
            try:
                return func(request, account, *args, **kwargs)
            except Problem as exc:
                return JsonResponse({"error": exc.message}, status=exc.status)

        return wrapped

    return decorate


def body(request):
    if request.content_type != "application/json":
        raise Problem("Use an application/json request.", 415)
    try:
        data = json.loads(request.body or b"{}")
    except (ValueError, UnicodeError) as exc:
        raise Problem("Invalid JSON request.") from exc
    if not isinstance(data, dict):
        raise Problem("Send a JSON object.")
    for key, value in data.items():
        if key == "force":
            if type(value) is not bool:
                raise Problem("The force field must be true or false.")
        elif not isinstance(value, str) and not (key == "version" and type(value) is int):
            raise Problem("Use text values for item names, identifiers and decisions.")
    return data


def positive_page(request):
    try:
        page = int(request.GET.get("page", "1"))
    except ValueError as exc:
        raise Problem("Use a positive page number.") from exc
    if not 1 <= page <= 10_000_000:
        raise Problem("Page number is outside the supported range.")
    return page


@endpoint("POST")
def disconnect(request, account):
    if body(request).get("confirm") != "DISCONNECT":
        raise Problem("Confirm disconnection first.")
    with transaction.atomic():
        account = Account.objects.select_for_update().get(pk=account.pk)
        if settings.MODE == "google":
            identity.revoke(account)
        account.delete()
    return JsonResponse({"ok": True})


@endpoint("GET")
def state(request, account):
    return JsonResponse(
        {
            "name": account.name,
            "mode": "google",
            "email": account.email,
            "root": account.root,
            "ready": account.catalogued,
            "baseline": Stream.objects.filter(
                account=account, phase__in=["snapshot", "sweep"], seed=True
            ).exists(),
            "lastSync": account.last_sync,
            "pending": Notice.objects.filter(account=account, status="pending").count(),
        }
    )


@endpoint("POST")
def sync(request, account):
    data = body(request)
    force = data.get("force") is True
    more = True
    steps = 0
    with provider(account) as drive:
        while more and steps < 30:
            more = sync_page(account, drive, force=(force if steps == 0 else False))
            steps += 1
    return JsonResponse({"more": more, "steps": steps})


@endpoint("GET")
def files(request, account):
    view = request.GET.get("view", "files")
    if view not in {"files", "shared", "bin"}:
        raise Problem("Unknown view.")
    data = browse_page(account, view, request.GET.get("parent",""), request.GET.get("q","")[:240],positive_page(request))
    from .models import Viewed, Resource
    item_gids = [x["id"] for x in data["items"]]
    seen = set(Viewed.objects.filter(user=request.user,resource__item__account=account,
            resource__item__gid__in=item_gids).values_list("resource__item__gid",flat=True))
    res_map = {
        r.item.gid: r
        for r in Resource.objects.filter(item__account=account, item__gid__in=item_gids).prefetch_related("recipients")
    }
    for x in data["items"]:
        x["viewed"] = x["id"] in seen
        r = res_map.get(x["id"])
        if r:
            x["published"] = True
            x["resourceId"] = r.pk
            x["company"] = r.company
            x["audience"] = "company" if r.company else "selected"
            x["recipients"] = [u.email for u in r.recipients.all()]
        else:
            x["published"] = False
            x["audience"] = "none"
            x["recipients"] = []
    return JsonResponse(data)


@endpoint("GET")
def inbox(request, account):
    page = positive_page(request)
    status = request.GET.get("status", "pending")
    if status not in {"pending", "history"}:
        raise Problem("Unknown inbox filter.")
    qs = Notice.objects.filter(account=account)
    qs = (
        qs.filter(status="pending")
        if status == "pending"
        else qs.filter(status__in=["accepted", "declined"])
    )
    qs = qs.order_by("-pk")
    return JsonResponse(
        {
            "items": list(
                qs.values("id", "title", "kind", "sender", "status", "created")[
                    (page - 1) * 50 : page * 50
                ]
            ),
            "total": qs.count(),
            "page": page,
        }
    )


@endpoint("POST")
def review(request, account, nid):
    decide(account, nid, body(request).get("choice"))
    return JsonResponse({"ok": True})


@endpoint("POST")
def folder(request, account):
    d = body(request)
    with provider(account) as drive:
        gid = actions.create(
            account, drive, d.get("parent") or account.root, d.get("name"), d.get("key")
        )
    return JsonResponse({"id": gid}, status=201)


@endpoint("POST")
def upload(request, account):
    file = request.FILES.get("file")
    if file is None:
        raise Problem("Choose a file.")
    with provider(account) as drive:
        gid = actions.create(
            account,
            drive,
            request.POST.get("parent") or account.root,
            file.name,
            request.POST.get("key"),
            file,
        )
    return JsonResponse({"id": gid}, status=201)


@endpoint("POST")
def action(request, account, gid, verb):
    with provider(account) as drive:
        return JsonResponse(actions.operate(account, drive, gid, verb, body(request)))


@endpoint("GET")
def preview(request, account, gid):
    ws = Workspace(account)
    row = ws.item(gid)
    with provider(account) as drive:
        meta = ws.live(drive, row)
        if meta["mime"] == FOLDER:
            raise Problem("Open this folder in the workspace.", 400)
        # Construct viewer destinations from a fixed Google origin. Metadata and file
        # contents never control the hostname, and OAuth tokens stay on the server.
        params = {"authuser": account.email}
        if meta.get("resourceKey"):
            params["resourcekey"] = meta["resourceKey"]
        file_id = quote(gid, safe="")
        query = urlencode(params)
        result = {
            "viewer": f"https://drive.google.com/file/d/{file_id}/preview?{query}",
            "open": "https://drive.google.com/open?" + urlencode({"id": gid, **params}),
        }
        if meta["caps"].get("canDownload") and meta["mime"] in {
            "text/plain", "text/csv", "text/markdown", "application/json", "text/tab-separated-values"
        }:
            limit = 64 * 1024
            content = bytearray()
            with closing(iter(drive.chunks(meta))) as chunks:
                for chunk in chunks:
                    content.extend(chunk[:limit + 1 - len(content)])
                    if len(content) > limit:
                        break
            result.update(text=bytes(content[:limit]).decode("utf-8-sig", errors="replace"),
                          truncated=len(content) > limit)
    return JsonResponse(result)


@endpoint("GET")
def attachment(request, account, gid):
    ws = Workspace(account)
    with provider(account) as drive:
        out, name = download(ws, drive, ws.item(gid))
    Audit.objects.create(account=account, action="item.download", target=gid)
    return FileResponse(out, as_attachment=True, filename=name, content_type="application/octet-stream")


@require_GET
def health(request):
    return JsonResponse({"status": "ok"})


@require_GET
def readiness(request):
    from django.db import DatabaseError, connection

    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except DatabaseError:
        return JsonResponse({"status": "unavailable"}, status=503)
    return JsonResponse({"status": "ready"})
