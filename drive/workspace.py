from collections import defaultdict
from pathlib import PurePosixPath
import re
import unicodedata
from tempfile import SpooledTemporaryFile
from zipfile import ZipFile, ZIP_STORED

from django.conf import settings

from .domain import EXPORTS, FOLDER, Problem
from .models import Item


class Workspace:
    """Only accepted metadata is browsable. Unknown ancestors are mount points."""

    def __init__(self, account, rows=None):
        self.root = account.root
        if rows is None:
            rows = Item.objects.filter(account=account).only("gid", "accepted", "observed")
        self.rows = {i.gid: i for i in rows}
        self.children = defaultdict(list)
        for row in self.rows.values():
            if row.accepted:
                self.children[row.accepted["parent"]].append(row)

    def path(self, row):
        chain, visited = [], set()
        while row:
            if row.gid in visited or row.accepted is None:
                return []
            visited.add(row.gid)
            chain.append(row)
            parent = row.accepted["parent"]
            if not parent or parent == self.root:
                break
            row = self.rows.get(parent)
        return list(reversed(chain))

    def item(self, gid):
        row = self.rows.get(gid)
        if not row or not self.path(row):
            raise Problem("This item is outside your accepted workspace.", 404)
        return row

    @staticmethod
    def in_bin(path):
        # Inherited trash follows the accepted parent. A separately mounted
        # shared item can be the first accessible part of a trashed tree.
        return any(
            r.accepted["trash"] and (i == 0 or r.accepted["explicit"]) for i, r in enumerate(path)
        )

    def public(self, row, path=None):
        path = path or self.path(row)
        m = row.accepted
        usable = all(x.observed is not None and x.observed["trash"] == x.accepted["trash"] for x in path)
        return {
            k: m[k]
            for k in ("id", "name", "mime", "parent", "modified", "size", "shared", "sender", "version")
        } | {
            "available": usable,
            "trash": self.in_bin(path),
            "explicitTrash": m["explicit"],
            "folder": m["mime"] == FOLDER,
            "caps": row.observed["caps"] if usable else {},
            "thumbnail": m.get("thumbnail", ""),
        }

    def list(self, view, parent, query, page):
        folder = self.item(parent) if parent else None
        if folder and folder.accepted["mime"] != FOLDER:
            raise Problem("Select a folder.")
        trail = self.path(folder) if folder else []
        records = []
        for row in self.rows.values():
            if not row.accepted:
                continue
            path = self.path(row)
            if not path:
                continue
            m = row.accepted
            trashed = self.in_bin(path)
            if view == "bin":
                if not trashed:
                    continue
                if parent:
                    if m["parent"] != parent:
                        continue
                elif not query and self.in_bin(path[:-1]):
                    continue
            else:
                if trashed:
                    continue
                if query:
                    if view == "shared" and not any(x.accepted["shared"] for x in path):
                        continue
                elif parent:
                    if m["parent"] != parent:
                        continue
                elif view == "shared":
                    if not m["shared"]:
                        continue
                elif len(path) > 1:
                    continue
            if query and query.casefold() not in m["name"].casefold():
                continue
            records.append(self.public(row, path))
        records.sort(key=lambda m: (not m["folder"], m["name"].casefold(), m["id"]))
        can_create = view == "files" and not folder
        if folder:
            current = self.public(folder, trail)
            can_create = (
                view != "bin" and not current["trash"] and current["caps"].get("canAddChildren", False)
            )
        return {
            "canCreate": bool(can_create),
            "items": records[(page - 1) * 50 : page * 50],
            "total": len(records),
            "page": page,
            "breadcrumbs": [{"id": r.gid, "name": r.accepted["name"]} for r in trail],
        }

    def live(self, drive, row, cap=None, allow_trash=False):
        public = self.public(row)
        if not public["available"]:
            raise Problem(
                "Drive changed access or trash status. Review the change before using this item.", 409
            )
        if public["trash"] and not allow_trash:
            raise Problem("Restore this item from the recycle bin first.", 409)
        drive.remember(row.observed)
        meta = drive.get(row.gid)
        if not meta:
            raise Problem("Google Drive no longer grants access to this item.", 404)
        inherited_current = (
            not meta["explicit"] and public["trash"] == meta["trash"] and len(self.path(row)) > 1
        )
        if (meta["trash"] != row.observed["trash"] and not inherited_current) or meta[
            "parent"
        ] != row.observed["parent"]:
            raise Problem("The item moved in Drive. Sync and review the change first.", 409)
        if cap and not meta["caps"].get(cap):
            raise Problem("Drive permissions do not allow this action.", 403)
        return meta


def disk_name(name):
    name = unicodedata.normalize("NFC", name)
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f]', "_", name).strip(" .")[:150] or "item"
    if name.split(".")[0].upper() in {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }:
        name = "_" + name
    return name


def unique_name(name, used):
    candidate, i = name, 2
    p = PurePosixPath(name)
    while candidate.casefold() in used:
        candidate = f"{p.stem} ({i}){p.suffix}"
        i += 1
    used.add(candidate.casefold())
    return candidate


def download(workspace, drive, row):
    target = SpooledTemporaryFile(max_size=2 * 1024 * 1024, mode="w+b")
    total = 0
    count = 0

    def write_bytes(m, output):
        nonlocal total
        for chunk in drive.chunks(m):
            total += len(chunk)
            if total > settings.DOWNLOAD_LIMIT:
                raise Problem("Download exceeds the 128 MiB transfer limit.", 413)
            output.write(chunk)

    def visit(folder, prefix, seen, archive):
        nonlocal count
        if folder.gid in seen or len(seen) > 64:
            raise Problem("Folder nesting exceeds the archive limit.", 422)
        seen = seen | {folder.gid}
        used = set()
        for child in sorted(workspace.children[folder.gid], key=lambda c: c.gid):
            if child.accepted["trash"] and child.accepted["explicit"]:
                continue
            count += 1
            if count > settings.ARCHIVE_LIMIT:
                raise Problem("A folder download supports up to 500 entries.", 413)
            meta = workspace.live(drive, child, allow_trash=True)
            if meta["parent"] != folder.gid:
                raise Problem("A child moved. Review folder changes before downloading.", 409)
            is_folder = meta["mime"] == FOLDER
            name = disk_name(child.accepted["name"] + EXPORTS.get(meta["mime"], ("", ""))[1])
            path = prefix + unique_name(name, used)
            if is_folder:
                archive.writestr(path + "/", b"")
                visit(child, path + "/", seen, archive)
            else:
                if not meta["caps"]["canDownload"]:
                    raise Problem("A child is restricted from download.", 403)
                with archive.open(path, "w") as out:
                    write_bytes(meta, out)

    try:
        meta = workspace.live(drive, row, allow_trash=True)
        name = disk_name(row.accepted["name"])
        if meta["mime"] == FOLDER:
            with ZipFile(target, "w", compression=ZIP_STORED) as archive:
                archive.writestr(name + "/", b"")
                visit(row, name + "/", set(), archive)
            filename = name + ".zip"
        else:
            if not meta["caps"]["canDownload"]:
                raise Problem("Drive restricts downloads of this file.", 403)
            write_bytes(meta, target)
            filename = name + EXPORTS.get(meta["mime"], ("", ""))[1]
        target.seek(0)
        return target, filename
    except BaseException:
        target.close()
        raise


def browse_page(account, view, parent, query, page):
    """Keep the common root and folder pages bounded at the SQL boundary."""
    if query or view == "bin" or (view == "shared" and not parent):
        return Workspace(account).list(view, parent, query, page)
    from django.db.models import Case, When, Value, IntegerField, Exists, OuterRef, Q
    from django.db.models.fields.json import KT
    from django.db.models.functions import Collate, Lower

    items = Item.objects.filter(account=account).only("gid", "accepted", "observed")
    ws = Workspace(account, rows=[])
    ancestor = parent
    while ancestor and ancestor != account.root and ancestor not in ws.rows:
        row = items.filter(gid=ancestor).first()
        if not row:
            if ancestor == parent:
                raise Problem("Folder not found.", 404)
            break
        ws.rows[row.gid] = row
        ancestor = row.accepted["parent"] if row.accepted else ""
    trail = ws.path(ws.item(parent)) if parent else []
    if trail and trail[-1].accepted["mime"] != FOLDER:
        raise Problem("Select a folder.")
    qs = items.filter(accepted__isnull=False).alias(parent_id_text=KT("accepted__parent"))
    if parent:
        qs = qs.filter(parent_id_text=parent).exclude(accepted__trash=True, accepted__explicit=True)
        if ws.in_bin(trail):
            qs = qs.none()
    else:
        known = Item.objects.filter(account=account, gid=OuterRef("parent_id_text"))
        qs = qs.filter(Q(parent_id_text__in=["", account.root]) | ~Exists(known)).exclude(
            accepted__trash=True
        )
    qs = qs.order_by(
        Case(When(accepted__mime=FOLDER, then=Value(0)), default=Value(1), output_field=IntegerField()),
        Collate(Lower(KT("accepted__name")), "C"),
        "gid",
    )
    total = qs.count()
    batch = list(qs[(page - 1) * 50 : page * 50])
    current = ws.public(trail[-1], trail) if trail else None
    return {
        "items": [ws.public(r, trail + [r]) for r in batch],
        "page": page,
        "total": total,
        "canCreate": bool(current["caps"].get("canAddChildren") and not current["trash"])
        if current
        else view == "files",
        "breadcrumbs": [{"id": r.gid, "name": r.accepted["name"]} for r in trail],
    }
