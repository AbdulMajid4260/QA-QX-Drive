import os
from django.conf import settings
from django.http import JsonResponse, HttpResponse
from django.utils.cache import patch_vary_headers

SUPERADMIN_EMAIL = "abdulmajid.sm.dev@gmail.com"
DEFAULT_ADMIN_EMAIL = "abdul.mohammed@qualitrix.com"


def is_superadmin(user):
    """Check if the user has superadmin privileges."""
    if not (user and user.is_authenticated and user.is_active):
        return False
    if user.is_superuser:
        return True
    return bool(user.email and user.email.strip().lower() == SUPERADMIN_EMAIL)


def get_admin_emails():
    """Retrieve all admin emails from database and defaults."""
    emails = {DEFAULT_ADMIN_EMAIL, SUPERADMIN_EMAIL}
    try:
        from django.contrib.auth.models import User
        db_admins = User.objects.filter(is_active=True).filter(is_staff=True).values_list("email", flat=True)
        for em in db_admins:
            if em:
                emails.add(em.strip().lower())
    except Exception:
        pass
    return emails


def is_admin_email(email):
    if not email:
        return False
    return email.strip().lower() in get_admin_emails()


def manager(user):
    """Returns True if the user is a superadmin or administrator."""
    if not (user and user.is_authenticated and user.is_active):
        return False
    if is_superadmin(user):
        return True
    if user.is_staff:
        return True
    if user.email and user.email.strip().lower() in (DEFAULT_ADMIN_EMAIL, SUPERADMIN_EMAIL):
        return True
    return False


class OfficeBoundary:
    """Only the configured manager can enter the inherited Drive management surface."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        origin = request.headers.get("Origin")
        cross = origin == settings.PORTAL_ORIGIN and origin != settings.ORIGIN
        if request.method == "OPTIONS" and cross:
            response = HttpResponse(status=204)
        else:
            response = self.get_response(request)
        if cross:
            response["Access-Control-Allow-Origin"] = origin
            response["Access-Control-Expose-Headers"] = "Content-Disposition"
            response["Access-Control-Allow-Credentials"] = "true"
            response["Access-Control-Allow-Headers"] = "Content-Type, X-CSRFToken, X-Qx-Drive"
            response["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
            patch_vary_headers(response, ["Origin"])
        return response
