"""Store a Drive observation separately from the user's accepted workspace."""

from datetime import timedelta
from uuid import uuid4

from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from .domain import Problem, meaningful
from .models import Account, Audit, Item, Membership, Notice, Stream
from .providers.google import PageExpired


def observe(account, gid, meta, *, seed=False, own=False):
    item, created = Item.objects.get_or_create(account=account, gid=gid)
    old = item.observed
    if meta and old and int(meta["version"]) < int(old["version"]):
        return item
    if not own and not created and old == meta:
        return item
    item.observed = meta
    pending = Notice.objects.filter(account=account, item=item, status="pending")
    inherited = (
        old
        and meta
        and item.accepted
        and old["trash"] != meta["trash"]
        and not old["explicit"]
        and not meta["explicit"]
        and old["parent"]
        and all(old[k] == meta[k] for k in ("name", "mime", "parent", "size", "shared"))
        and meaningful(item.accepted) == meaningful(old)
        and Item.objects.filter(account=account, gid=old["parent"], accepted__isnull=False).exists()
    )
    if own or (seed and created) or inherited:
        item.accepted = meta
        pending.update(status="superseded", decided=timezone.now())
    elif meaningful(meta) != meaningful(old):
        pending.update(status="superseded", decided=timezone.now())
        if meaningful(meta) != meaningful(item.accepted):
            previous = item.accepted or old or {}
            if not meta:
                kind = "removed"
            elif meta["trash"]:
                kind = "trashed"
            elif previous.get("trash"):
                kind = "restored"
            elif meta["shared"] and (not item.accepted or meta["shared"] != previous.get("shared")):
                kind = "shared"
            elif not item.accepted:
                kind = "added"
            else:
                kind = "updated"
            # Skip trash for an item which never appeared in the user's workspace.
            if meta and not meta["trash"] or item.accepted:
                Notice.objects.create(
                    account=account,
                    item=item,
                    kind=kind,
                    title=(meta or previous).get("name", "Unavailable item"),
                    sender=(meta or {}).get("sender", ""),
                )
    elif meta and meaningful(item.accepted) == meaningful(meta):
        item.accepted = meta
    item.save()
    return item


def decide(account, nid, choice):
    with transaction.atomic():
        Account.objects.select_for_update().get(pk=account.pk)
        n = Notice.objects.select_for_update().filter(account=account, pk=nid).select_related("item").first()
        if not n:
            raise Problem("Review item not found.", 404)
        status = {"accept": "accepted", "decline": "declined"}.get(choice)
        if not status:
            raise Problem("Choose Accept or Decline.")
        if n.status == status:
            return
        if n.status != "pending":
            raise Problem("This review has changed. Refresh the inbox.", 409)
        if choice == "accept":
            n.item.accepted = n.item.observed
            n.item.save(update_fields=["accepted"])
        n.status, n.decided = status, timezone.now()
        n.save(update_fields=["status", "decided"])
        Audit.objects.create(account=account, action="review." + choice, target=n.item.gid)


def accessible_metadata(drive, gid):
    """A lost file grant ends this user's access. Quota and transport errors must retry."""
    try:
        return drive.get(gid)
    except Problem as exc:
        if exc.status in (403, 404):
            return None
        raise


def catalog(account, drive):
    initial = not account.catalogued
    if initial:
        account.root = drive.root_id()
    drives = drive.drives()
    keys = {"user", *(d["id"] for d in drives)}
    for key in sorted(keys):
        stream, created = Stream.objects.get_or_create(account=account, key=key, defaults={"seed": initial})
        if created or stream.phase == "retired":
            stream.cursor = drive.start_token(key)
            stream.generation = uuid4().hex
            stream.phase, stream.page = "snapshot", ""
            if not created:
                stream.seed = False
            stream.save()
    for d in drives:
        if not Item.objects.filter(account=account, gid=d["id"], observed__isnull=False).exists():
            # The shared drive root is a folder with the same ID as the drive.
            meta = accessible_metadata(drive, d["id"])
            if meta:
                observe(account, d["id"], meta, seed=initial)
    Stream.objects.filter(account=account).exclude(key__in=keys).exclude(phase="retired").update(
        phase="retiring"
    )
    account.catalogued, account.last_catalog = True, timezone.now()
    account.save(update_fields=["catalogued", "last_catalog", "root"])


def record(account, drive, stream, gid, m, *, initial=False):
    if gid == account.root:
        return
    included_in_stream = m is not None
    if not m:
        previous = Item.objects.filter(account=account, gid=gid).first()
        if not previous:
            return
        drive.remember(previous.observed)
        m = accessible_metadata(drive, gid)  # Another corpus can still grant access.
        Membership.objects.filter(stream=stream, item=previous).delete()
    row = observe(account, gid, m, seed=initial)
    if included_in_stream:
        Membership.objects.update_or_create(
            stream=stream, item=row, defaults={"generation": stream.generation}
        )


def step(account, drive, stream):
    was_sweep = stream.phase == "sweep"
    if stream.phase == "snapshot":
        files, page = drive.snapshot(stream.key, stream.page)
        for m in files:
            record(account, drive, stream, m["id"], m, initial=stream.seed)
        stream.page = page
        if not page:
            stream.phase = "sweep"
    elif stream.phase in {"sweep", "retiring"}:
        qs = Membership.objects.filter(stream=stream)
        if stream.phase == "sweep":
            qs = qs.exclude(generation=stream.generation)
        entries = list(qs.select_related("item")[:30])
        for member in entries:
            item = member.item
            drive.remember(item.observed)
            observe(account, item.gid, accessible_metadata(drive, item.gid))
            member.delete()
        if not entries:
            if stream.phase == "retiring":
                root = Item.objects.filter(account=account, gid=stream.key).first()
                if root:
                    observe(account, root.gid, accessible_metadata(drive, root.gid))
                stream.phase = "retired"
            else:
                stream.phase = "changes"
            stream.seed = False
    else:
        changes, page, end = drive.changes(stream.key, stream.cursor)
        for gid, m in changes:
            if gid:
                record(account, drive, stream, gid, m)
            else:
                account.last_catalog = None
                account.save(update_fields=["last_catalog"])
        stream.cursor = page or end
        if not stream.cursor:
            raise Problem("Drive omitted its next checkpoint. Retry sync.", 502)
        stream.page = page
    stream.touched = None if was_sweep and stream.phase == "changes" else timezone.now()
    stream.save()


def sync_page(account, drive, force=False):
    """One upstream page within an account-serialized checkpoint transaction."""
    with transaction.atomic():
        a = Account.objects.select_for_update().get(pk=account.pk)
        now = timezone.now()
        if force or not a.last_catalog or now - a.last_catalog > timedelta(minutes=5):
            catalog(a, drive)
        streams = Stream.objects.filter(account=a).exclude(phase="retired")
        if force:
            # A manual refresh includes every account and shared-drive feed.
            streams.filter(phase="changes").update(touched=None)
        due = streams.filter(
            ~Q(phase="changes")
            | ~Q(page="")
            | Q(touched__isnull=True)
            | Q(touched__lt=now - timedelta(seconds=25))
        )
        stream = due.order_by(F("touched").asc(nulls_first=True), "pk").first()
        if stream:
            try:
                step(a, drive, stream)
            except PageExpired:
                # Preserve all accepted and declined items. A fresh scan generates proposals.
                stream.cursor = drive.start_token(stream.key)
                stream.generation, stream.seed, stream.page, stream.phase = (
                    uuid4().hex,
                    False,
                    "",
                    "snapshot",
                )
                stream.save()
        more = due.exists()
        if not more:
            a.last_sync = now
            a.save(update_fields=["last_sync"])
        return more
