from contextlib import closing
from datetime import datetime, timezone
import re
from urllib.parse import quote, urlsplit

import requests
from django.conf import settings
from google.auth.exceptions import RefreshError, TransportError
from google.auth.transport.requests import AuthorizedSession
from google.oauth2.credentials import Credentials

from drive.domain import EXPORTS, FIELDS, FOLDER, NATIVE, Problem, normalized
from drive.identity import SCOPES, TOKEN_URL, seal, unseal

API = "https://www.googleapis.com/drive/v3"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
ALL = {"supportsAllDrives": "true"}


class PageExpired(Problem):
    pass


class GoogleDrive:
    def __init__(self, account):
        self.account = account
        t = unseal(account.token)
        self.creds = Credentials(
            t["access_token"],
            refresh_token=t["refresh_token"],
            token_uri=TOKEN_URL,
            client_id=settings.GOOGLE_ID,
            client_secret=settings.GOOGLE_SECRET,
            scopes=SCOPES,
            expiry=datetime.fromtimestamp(t["expires_at"], timezone.utc).replace(tzinfo=None),
        )
        self.initial_token = self.creds.token
        self.http = AuthorizedSession(self.creds, refresh_timeout=15)
        self.keys = {}

    def close(self):
        self.http.close()
        if self.creds.token != self.initial_token and self.creds.expiry:
            data = {
                "access_token": self.creds.token,
                "refresh_token": self.creds.refresh_token,
                "expires_at": self.creds.expiry.replace(tzinfo=timezone.utc).timestamp(),
            }
            # A concurrent reconnect owns the newer credentials.
            type(self.account).objects.filter(pk=self.account.pk, token=self.account.token).update(
                token=seal(data)
            )

    def remember(self, m):
        if m and m.get("resourceKey"):
            self.keys[m["id"]] = m["resourceKey"]

    def request(self, method, url, *, resource=None, allow=(), **kwargs):
        headers = kwargs.pop("headers", {})
        if resource in self.keys:
            headers["X-Goog-Drive-Resource-Keys"] = resource + "/" + self.keys[resource]
        try:
            r = self.http.request(
                method, url, headers=headers, timeout=(5, 30), allow_redirects=False, **kwargs
            )
        except RefreshError as exc:
            raise Problem(
                "Google authorization expired. Open Current Drive, choose Connect another Google Drive and approve this account again.",
                401,
            ) from exc
        except (requests.RequestException, TransportError) as exc:
            raise Problem("Google Drive could not be reached. Try again.", 503) from exc
        if 200 <= r.status_code < 300 or r.status_code in allow:
            return r
        status = r.status_code
        try:
            reasons = {e.get("reason") for e in r.json().get("error", {}).get("errors", [])}
        except (ValueError, AttributeError):
            reasons = set()
        r.close()
        if status == 410 or (
            status == 400 and kwargs.get("params", {}).get("pageToken") and "invalidPageToken" in reasons
        ):
            raise PageExpired("Drive requested a fresh change scan.", 409)
        if status == 429 or reasons & {
            "rateLimitExceeded",
            "userRateLimitExceeded",
            "dailyLimitExceeded",
        }:
            raise Problem("Google Drive temporarily limited requests. Try again shortly.", 429)
        if status in (401, 403, 404):
            raise Problem(
                {
                    401: "Reconnect your Google account.",
                    403: "Drive does not allow this action.",
                    404: "This item is no longer available in Drive.",
                }[status],
                status,
            )
        raise Problem("Drive could not complete this request. Refresh and try again.", 502)

    def root_id(self):
        return self.request("GET", API + "/files/root", params={"fields": "id"}).json()["id"]

    def drives(self):
        page, result = "", []
        while True:
            p = {"pageSize": 100, "fields": "nextPageToken,drives(id,name)"}
            if page:
                p["pageToken"] = page
            data = self.request("GET", API + "/drives", params=p).json()
            result.extend(data.get("drives", []))
            page = data.get("nextPageToken")
            if not page:
                return result

    def start_token(self, key):
        p = dict(ALL)
        if key != "user":
            p["driveId"] = key
        return self.request("GET", API + "/changes/startPageToken", params=p).json()["startPageToken"]

    def snapshot(self, key, page):
        p = {
            **ALL,
            "spaces": "drive",
            "includeItemsFromAllDrives": "true",
            "corpora": "user" if key == "user" else "drive",
            "pageSize": 100,
            "fields": f"nextPageToken,incompleteSearch,files({FIELDS})",
        }
        if key != "user":
            p["driveId"] = key
        if page:
            p["pageToken"] = page
        data = self.request("GET", API + "/files", params=p).json()
        if data.get("incompleteSearch"):
            raise Problem("Google returned an incomplete inventory. Sync will retry this page.", 503)
        return [normalized(f) for f in data.get("files", [])], data.get("nextPageToken", "")

    def changes(self, key, page):
        p = {
            **ALL,
            "spaces": "drive",
            "includeItemsFromAllDrives": "true",
            "includeRemoved": "true",
            "pageToken": page,
            "pageSize": 100,
            "fields": f"nextPageToken,newStartPageToken,changes(changeType,fileId,removed,file({FIELDS}))",
        }
        if key != "user":
            p["driveId"] = key
        data = self.request("GET", API + "/changes", params=p).json()
        rows = [
            (c["fileId"], normalized(c["file"]) if c.get("file") and not c.get("removed") else None)
            for c in data.get("changes", [])
            if c.get("fileId")
        ]
        if any(c.get("changeType") == "drive" for c in data.get("changes", [])):
            rows.append(("", None))
        return rows, data.get("nextPageToken", ""), data.get("newStartPageToken", "")

    def get(self, gid):
        r = self.request(
            "GET",
            API + "/files/" + quote(gid, safe=""),
            resource=gid,
            params={**ALL, "fields": FIELDS},
            allow=(404,),
        )
        return normalized(r.json()) if r.status_code != 404 else None

    def allocate(self):
        return self.request(
            "GET", API + "/files/generateIds", params={"count": 1, "space": "drive", "type": "files"}
        ).json()["ids"][0]

    def create(self, gid, parent, name, upload=None):
        meta = {"id": gid, "name": name, "parents": [parent]}
        params = {**ALL, "fields": FIELDS}
        if upload is None:
            meta["mimeType"] = FOLDER
            r = self.request(
                "POST", API + "/files", resource=parent, json=meta, params=params, allow=(409,)
            )
        elif upload.size == 0:
            meta["mimeType"] = "application/octet-stream"
            r = self.request(
                "POST", API + "/files", resource=parent, json=meta, params=params, allow=(409,)
            )
        else:
            mime = upload.content_type or "application/octet-stream"
            if not re.fullmatch(r"[A-Za-z0-9.+_-]+/[A-Za-z0-9.+_-]+", mime):
                mime = "application/octet-stream"
            init = self.request(
                "POST",
                UPLOAD,
                resource=parent,
                params={**params, "uploadType": "resumable"},
                json=meta,
                headers={"X-Upload-Content-Type": mime, "X-Upload-Content-Length": str(upload.size)},
                allow=(409,),
            )
            if init.status_code == 409:
                r = init
            else:
                url = init.headers.get("Location", "")
                dest = urlsplit(url)
                if (
                    dest.scheme != "https"
                    or dest.hostname != "www.googleapis.com"
                    or dest.username
                    or dest.password
                ):
                    raise Problem("Google returned an unexpected upload destination.", 502)
                # Stream a single bounded request to the resumable endpoint. A client retry reuses gid.
                upload.seek(0)
                r = self.request(
                    "PUT",
                    url,
                    data=upload.file,
                    headers={"Content-Type": mime, "Content-Length": str(upload.size)},
                    allow=(409,),
                )
        if r.status_code == 409:
            result = self.get(gid)
            if result:
                return result
            raise Problem("Upload outcome is pending in Drive. Retry the same upload.", 409)
        return normalized(r.json())

    def update(self, gid, fields):
        return normalized(
            self.request(
                "PATCH",
                API + "/files/" + quote(gid, safe=""),
                resource=gid,
                params={**ALL, "fields": FIELDS},
                json=fields,
            ).json()
        )

    def delete(self, gid):
        self.request("DELETE", API + "/files/" + quote(gid, safe=""), resource=gid, params=ALL)

    def share(self, gid, email, role):
        self.request(
            "POST",
            API + "/files/" + quote(gid, safe="") + "/permissions",
            resource=gid,
            params={**ALL, "sendNotificationEmail": "true", "fields": "id"},
            json={"type": "user", "role": role, "emailAddress": email},
        )

    def chunks(self, m):
        path = API + "/files/" + quote(m["id"], safe="")
        if m["mime"] in EXPORTS:
            url, params = path + "/export", {"mimeType": EXPORTS[m["mime"]][0]}
        elif m["mime"].startswith(NATIVE):
            raise Problem(
                "Open this Google file type in Drive to use its available export options.", 422
            )
        else:
            url, params = path, {**ALL, "alt": "media"}
        with closing(self.request("GET", url, resource=m["id"], params=params, stream=True)) as response:
            try:
                yield from response.iter_content(chunk_size=128 * 1024)
            except requests.RequestException as exc:
                raise Problem("The transfer was interrupted. Try downloading again.", 503) from exc
