import hashlib
import json
import re
from urllib.parse import urlsplit

FOLDER = "application/vnd.google-apps.folder"
NATIVE = "application/vnd.google-apps."
EXPORTS = {
    NATIVE + "document": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".docx",
    ),
    NATIVE + "spreadsheet": ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", ".xlsx"),
    NATIVE + "presentation": (
        "application/vnd.openxmlformats-officedocument.presentationml.presentation",
        ".pptx",
    ),
    NATIVE + "drawing": ("application/pdf", ".pdf"),
}
CAPS = ["canDownload", "canShare", "canTrash", "canUntrash", "canDelete", "canAddChildren", "canRename"]
FIELDS = (
    "id,name,mimeType,parents,trashed,explicitlyTrashed,driveId,ownedByMe,sharingUser(displayName),"
    "sharedWithMeTime,modifiedTime,size,version,webViewLink,resourceKey,hasThumbnail,thumbnailLink,"
    "capabilities(" + ",".join(CAPS) + ")"
)


class Problem(Exception):
    def __init__(self, message, status=400):
        self.message, self.status = message, status
        super().__init__(message)


GOOGLE_VIEW_HOSTS = {
    "drive.google.com", "docs.google.com", "sheets.google.com", "slides.google.com",
    "forms.google.com", "sites.google.com", "vids.google.com", "script.google.com",
    "drawings.google.com",
}


def trusted_view_link(link):
    if not isinstance(link, str) or not link or re.search(r"[\\\x00-\x20\x7f]", link):
        return ""
    try:
        url = urlsplit(link)
    except ValueError:
        return ""
    return link if url.scheme == "https" and url.netloc.lower() in GOOGLE_VIEW_HOSTS else ""


def normalized(f):
    link = trusted_view_link(f.get("webViewLink", ""))
    thumb = f.get("thumbnailLink", "")
    if thumb and "=s" in thumb:
        thumb = re.sub(r"=s\d+", "=s400", thumb)
    return {
        "id": f["id"],
        "name": f.get("name") or "Untitled",
        "mime": f.get("mimeType", "application/octet-stream"),
        "parent": next(iter(f.get("parents", [])), ""),
        "trash": bool(f.get("trashed")),
        "explicit": bool(f.get("explicitlyTrashed")),
        "drive": f.get("driveId", ""),
        "shared": f.get("sharedWithMeTime", ""),
        "sender": (f.get("sharingUser") or {}).get("displayName", ""),
        "modified": f.get("modifiedTime", ""),
        "version": str(f.get("version", "0")),
        "size": int(f.get("size", 0)),
        "link": link,
        "thumbnail": thumb,
        "resourceKey": f.get("resourceKey", ""),
        "caps": {c: bool(f.get("capabilities", {}).get(c)) for c in CAPS},
    }


def meaningful(m):
    if not m:
        return None
    fields = ("name", "mime", "parent", "trash", "shared")
    if m["mime"] != FOLDER:
        fields += ("modified", "size")
    return tuple(m[k] for k in fields)


def signature(*parts):
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()


def name_ok(name):
    if (
        not isinstance(name, str)
        or not name.strip()
        or len(name) > 240
        or name in {".", ".."}
        or re.search(r"[/\\\x00-\x1f\x7f]", name)
    ):
        raise Problem("Choose a name of 1–240 characters without slashes or control characters.")
    return name.strip()
