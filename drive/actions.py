import hashlib
from uuid import UUID
from urllib.parse import urlencode
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction

from .domain import FOLDER, Problem, meaningful, name_ok, signature
from .models import Account, Audit, Operation
from .sync import observe
from .workspace import Workspace


def create(account, drive, parent, name, key, upload=None):
    name = name_ok(name)
    try:
        key = UUID(str(key))
    except ValueError as exc:
        raise Problem("A valid operation ID is required.") from exc
    if upload and upload.size > settings.UPLOAD_LIMIT:
        raise Problem("File exceeds 64 MiB.", 413)
    digest = hashlib.sha256()
    if upload is not None:
        for block in upload.chunks():
            digest.update(block)
        upload.seek(0)
    sig = signature(parent, name, "folder" if upload is None else digest.hexdigest())
    # Commit a provider-assigned ID before making a remote mutation.
    with transaction.atomic():
        Account.objects.select_for_update().get(pk=account.pk)
        op = Operation.objects.filter(account=account, key=key).first()
        if not op:
            op = Operation.objects.create(account=account, key=key, gid=drive.allocate(), signature=sig)
        if op.signature != sig:
            raise Problem("This operation ID belongs to a different upload.", 409)
    with transaction.atomic():
        Account.objects.select_for_update().get(pk=account.pk)
        op = Operation.objects.select_for_update().get(pk=op.pk)
        ws = Workspace(account)
        if parent != account.root:
            folder = ws.item(parent)
            m = ws.live(drive, folder, "canAddChildren")
            if m["mime"] != FOLDER:
                raise Problem("The destination must be a folder.")
        if op.done:
            result = ws.rows.get(op.gid)
            if not result or not result.accepted:
                raise Problem("This completed upload was subsequently removed.", 409)
            return result.accepted["id"]
        meta = drive.create(op.gid, parent, name, upload)
        observe(account, op.gid, meta, own=True)
        op.done = True
        op.save(update_fields=["done"])
        Audit.objects.create(
            account=account, action="folder.create" if upload is None else "file.upload", target=op.gid
        )
        return op.gid


def operate(account, drive, gid, action, data):
    with transaction.atomic():
        Account.objects.select_for_update().get(pk=account.pk)
        ws = Workspace(account)
        row = ws.item(gid)
        caps = {
            "rename": "canRename",
            "trash": "canTrash",
            "restore": "canUntrash",
            "purge": "canDelete",
            "share": "canShare",
            "link": None,
        }
        if action not in caps:
            raise Problem("Unknown action.")
        meta = ws.live(drive, row, caps[action], allow_trash=action in {"restore", "purge"})
        if (
            action in {"rename", "trash", "restore", "purge"}
            and str(data.get("version", "")) != meta["version"]
        ):
            raise Problem(
                "This item changed since you opened it. Sync and review before trying again.", 409
            )
        if action == "link":
            addr = meta["link"] or "https://drive.google.com/open?" + urlencode(
                {"id": gid, **({"resourcekey": meta["resourceKey"]} if meta["resourceKey"] else {})}
            )
            return {"url": addr}
        if action == "share":
            email = data.get("email", "")
            try:
                validate_email(email)
            except ValidationError as exc:
                raise Problem("Enter a valid recipient email.") from exc
            role = data.get("role", "reader")
            if role not in {"reader", "commenter", "writer"}:
                raise Problem("Choose a supported access role.")
            drive.share(gid, email, role)
            after = drive.get(gid)
            if after:
                unrelated = any(
                    after[k] != meta[k]
                    for k in ("name", "parent", "trash", "mime", "size", "modified", "shared")
                )
                own = not unrelated and meaningful(row.accepted) == meaningful(meta)
                observe(account, gid, after, own=own)
        elif action == "purge":
            if not meta["trash"] or not meta["explicit"] or data.get("confirm") != meta["name"]:
                raise Problem("Type the exact name of an item explicitly placed in the bin.", 409)
            drive.delete(gid)
            observe(account, gid, None, own=True)
        else:
            if action == "restore" and (not meta["trash"] or not meta["explicit"]):
                raise Problem("Restore the enclosing trashed folder first.", 409)
            fields = (
                {"name": name_ok(data.get("name"))}
                if action == "rename"
                else {"trashed": action == "trash"}
            )
            result = drive.update(gid, fields)
            observe(account, gid, result, own=True)
        Audit.objects.create(account=account, action="item." + action, target=gid)
        return {"ok": True}
