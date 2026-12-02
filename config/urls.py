from django.conf import settings
from django.urls import path, re_path
from django.views.static import serve
from drive import office as o, organizer as desk, views as v

urlpatterns = [
    path("",o.shell), path("tools",o.shell), path("tools/",o.shell), path("auth/connect",o.connect),path("auth/callback",o.callback),
    path("office/session",o.session),path("office/auth/send-otp",o.send_otp),path("office/auth/verify-otp",o.verify_otp),path("office/auth/<str:mode>",o.authenticate_member),
    path("office/superadmin/users",o.superadmin_users),path("office/superadmin/role",o.superadmin_role),
    path("office/invite",o.invite),path("office/directory",o.directory),path("office/library",o.catalog),
    path("office/resources/<int:pk>/content",o.content),path("office/resources/<int:pk>/media",o.media),
    path("office/resources/<int:pk>/pdf",o.pdf_export),path("office/resources/<int:pk>/view",o.view_mark),
    path("office/resources/<int:pk>/thumb",o.thumb),
    path("office/source-reader",o.source_reader),path("office/publish",o.publish),path("office/review/<int:pk>",o.review),path("office/assign",o.assign),
    path("office/activity",o.activity),path("office/read",o.read),path("office/tickets",o.ticket),
    path("office/tickets/<int:pk>/action",o.ticket_action),path("office/tickets/<int:pk>/attachment",o.ticket_attachment),
    path("office/admins",o.admins_endpoint),
    path("api/desk",desk.desk),path("api/guide",desk.guide),path("api/tasks",desk.tasks),
    path("api/tasks/<int:pk>",desk.tasks),path("api/notes",desk.notes),path("api/notes/<int:pk>",desk.notes),
    path("healthz",v.health),path("readyz",v.readiness),
    path("favicon.ico", serve, {"document_root": settings.BASE_DIR / "drive/static/portal", "path": "favicon.ico"}),
    path("favicon.png", serve, {"document_root": settings.BASE_DIR / "drive/static/portal", "path": "favicon.png"}),
    path("logo.png", serve, {"document_root": settings.BASE_DIR / "drive/static/portal", "path": "logo.png"}),
    re_path(r"^static/portal/(?P<path>.+)$", serve, {"document_root": settings.BASE_DIR / "drive/static/portal"}),
]
# Every inherited source operation has both a manager gate and an account ownership check.
for pattern, method, view in [
    ("state","GET",v.state),("sync","POST",v.sync),("files","GET",v.files),
    ("inbox","GET",v.inbox),("folders","POST",v.folder),("upload","POST",v.upload),
    ("disconnect","POST",v.disconnect),("items/<str:gid>/download","GET",v.attachment),
    ("items/<str:gid>/preview","GET",v.preview),("items/<str:gid>/<str:verb>","POST",v.action),
]:
    urlpatterns.append(path("api/"+pattern,o.api(method,admin=True)(view)))
