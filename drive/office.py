import hashlib
import secrets
import random
import re
import os
import tempfile
import requests
import threading
from datetime import timedelta
from functools import wraps
from django import forms
from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction, IntegrityError
from django.db.models import Q
from django.http import FileResponse, JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import redirect
from django.utils.crypto import salted_hmac
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_GET, require_POST
from . import members, identity
from .domain import FOLDER, Problem
from .models import Account, Audit, Bulletin, Invitation, Item, Notice, Profile, Resource, Task, Ticket, Viewed, EmailOTP
from .office_access import manager, is_superadmin, SUPERADMIN_EMAIL, DEFAULT_ADMIN_EMAIL
from .providers import provider
import json
from .workspace import Workspace, download
from .realtime import notify_clients


def api(method, *, admin=False, public=False):
    def decorate(fn):
        @wraps(fn)
        def handle(r, *args, **kwargs):
            if r.method != method:
                return JsonResponse({"error": "Unsupported method."}, status=405)
            if not public and not r.user.is_authenticated:
                return JsonResponse({"error": "Please sign in."}, status=401)
            if admin and not manager(r.user):
                return JsonResponse({"error": "Manager access required."}, status=403)
            try:
                return fn(r, *args, **kwargs)
            except Problem as e:
                return JsonResponse({"error": e.message}, status=e.status)
            except ValidationError as e:
                return JsonResponse({"error": " ".join(e.messages)}, status=400)
        return handle
    return decorate


def body(r):
    if r.content_type != "application/json":
        raise Problem("Use a JSON request.",415)
    try:
        data = json.loads(r.body or b"{}")
    except (ValueError, UnicodeError):
        raise Problem("Invalid JSON request.")
    if not isinstance(data,dict):
        raise Problem("Expected a JSON object.")
    for field in ("account","id","material"):
        if field in data and type(data[field]) is not int:
            raise Problem("Invalid numeric identifier.")
    return data


def text_field(data, name, limit):
    value = data.get(name)
    if not isinstance(value, str) or not 0 < len(value.strip()) <= limit:
        raise Problem(f"Enter {name} (1–{limit} characters).")
    return value.strip()


def employees():
    return User.objects.filter(is_active=True)


def targets(data):
    raw_ids = data.get("users", [])
    if not isinstance(raw_ids, list):
        raise Problem("Select employees from the directory.")
    clean_ids = []
    for i in raw_ids:
        try:
            if i is not None and str(i).strip():
                clean_ids.append(int(i))
        except (ValueError, TypeError):
            continue
    if not clean_ids:
        raise Problem("Select at least one employee from the directory.")
    users = list(User.objects.filter(is_active=True, pk__in=clean_ids))
    return users


@api("GET", public=True)
def session(r):
    data = {"csrf": get_token(r), "role": "guest"}
    if r.user.is_authenticated:
        is_sup = is_superadmin(r.user)
        is_mgr = manager(r.user)
        if is_sup and not r.user.is_superuser:
            r.user.is_superuser = True
            r.user.is_staff = True
            r.user.save(update_fields=["is_superuser", "is_staff"])
        elif is_mgr and not r.user.is_staff:
            r.user.is_staff = True
            r.user.save(update_fields=["is_staff"])
        prof = getattr(r.user, "workspace_profile", None)
        full_name = f"{r.user.first_name} {r.user.last_name}".strip()
        display_name = full_name or r.user.email.split("@")[0]
        data.update(
            role="superadmin" if is_sup else ("admin" if is_mgr else "employee"),
            email=r.user.email,
            first_name=r.user.first_name,
            last_name=r.user.last_name,
            name=display_name,
            department=getattr(prof, "department", "General") if prof else "General",
            is_superadmin=is_sup,
            guide=prof.guide_done if prof else True
        )
        Profile.objects.filter(user=r.user).update(last_seen=timezone.now())
    return JsonResponse(data)


@api("POST", public=True)
def send_otp(r):
    data = body(r)
    email_raw = data.get("email", "").strip().lower()
    purpose = data.get("purpose", "login").strip().lower()
    if not email_raw:
        return JsonResponse({"error": "Please provide your email address."}, status=400)
    try:
        email = forms.EmailField().clean(email_raw).lower()
    except Exception:
        return JsonResponse({"error": "Please enter a valid email address."}, status=400)

    members.throttle(r, email)

    # Superadmin authorization check
    if purpose == "superadmin":
        if email != SUPERADMIN_EMAIL:
            is_super = User.objects.filter(email__iexact=email, is_superuser=True).exists()
            if not is_super:
                return JsonResponse({"error": "Access Denied: Only the designated Superadmin can access this area.", "forbidden": True}, status=403)

    user_exists = User.objects.filter(email__iexact=email).exists()

    if purpose == "login" and not user_exists:
        return JsonResponse({
            "error": "No account found with this email. Please register.",
            "not_found": True,
            "email": email
        }, status=404)

    if purpose == "register" and user_exists:
        return JsonResponse({
            "error": "This email is already registered. Please sign in.",
            "registered": True,
            "email": email
        }, status=409)

    otp = f"{random.randint(100000, 999999)}"
    EmailOTP.objects.filter(email__iexact=email, used=False).update(used=True)
    EmailOTP.objects.create(
        email=email,
        otp=otp,
        purpose=purpose,
        expires_at=timezone.now() + timedelta(minutes=10)
    )

    # Real Email Delivery via Django send_mail
    subject = f"Your Qx-Drive Verification Code: {otp}"
    message = (
        f"Hello,\n\n"
        f"Your verification code for Qx-Drive ({purpose.title()}) is:\n\n"
        f"    {otp}\n\n"
        f"This single-use code expires in 10 minutes.\n"
        f"If you did not request this code, please ignore this email.\n\n"
        f"Qx-Drive · Qualitrix Office Portal"
    )
    html_message = f"""
    <div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; max-width: 480px; margin: 0 auto; padding: 24px; border: 1px solid #e2e8f0; border-radius: 12px; background: #ffffff;">
      <div style="text-align: center; margin-bottom: 20px;">
        <h2 style="color: #1e1b4b; margin: 0; font-size: 20px;">Qx-Drive Verification</h2>
        <p style="color: #64748b; font-size: 13px; margin: 4px 0 0;">Qualitrix Office Cloud Portal</p>
      </div>
      <p style="color: #334155; font-size: 14px; margin-bottom: 12px;">Your verification code for <strong>{purpose.title()}</strong> is:</p>
      <div style="background: #f1f5f9; border-radius: 8px; padding: 16px; text-align: center; margin: 16px 0; border: 1px dashed #cbd5e1;">
        <span style="font-size: 32px; font-weight: 800; letter-spacing: 6px; color: #4338ca;">{otp}</span>
      </div>
      <p style="color: #64748b; font-size: 12px; line-height: 1.5; margin-bottom: 0;">This OTP code expires in 10 minutes. For your security, do not share this code with anyone.</p>
    </div>
    """
    try:
        from django.core.mail import EmailMultiAlternatives
        from_addr = getattr(settings, "DEFAULT_FROM_EMAIL", "Qx-Drive <no-reply@qualitrix.com>")
        reply_addr = getattr(settings, "EMAIL_HOST_USER", "")
        email_msg = EmailMultiAlternatives(
            subject=subject,
            body=message,
            from_email=from_addr,
            to=[email],
            reply_to=[reply_addr] if reply_addr else None,
            headers={
                "Auto-Submitted": "auto-generated",
                "X-Auto-Response-Suppress": "All",
                "X-Priority": "1 (Highest)",
            },
        )
        email_msg.attach_alternative(html_message, "text/html")
        email_msg.send(fail_silently=False)
        print(f"[OTP-DELIVERY] Code successfully emailed to {email}")
    except Exception as mail_err:
        print(f"[OTP-DELIVERY-CONSOLE] Email dispatch fallback for {email}: {mail_err}. Backup code: {otp}")

    return JsonResponse({
        "ok": True,
        "message": f"Verification code sent to {email}. Please check your email inbox."
    })


@api("POST", public=True)
@transaction.atomic
def verify_otp(r):
    data = body(r)
    email_raw = data.get("email", "").strip().lower()
    otp_code = str(data.get("otp", "")).strip()
    purpose = str(data.get("purpose", "login")).strip().lower()
    first_name = str(data.get("first_name", "")).strip()[:150]
    last_name = str(data.get("last_name", "")).strip()[:150]

    if not email_raw or not otp_code:
        return JsonResponse({"error": "Please provide email and the 6-digit OTP."}, status=400)
    try:
        email = forms.EmailField().clean(email_raw).lower()
    except Exception:
        return JsonResponse({"error": "Please enter a valid email address."}, status=400)

    members.throttle(r, email)

    otp_rec = EmailOTP.objects.filter(
        email__iexact=email,
        otp=otp_code,
        used=False,
        expires_at__gt=timezone.now()
    ).order_by("-id").first()

    if not otp_rec:
        return JsonResponse({"error": "Invalid or expired OTP. Please request a new code."}, status=400)

    otp_rec.used = True
    otp_rec.save(update_fields=["used"])

    is_new = False
    is_sup = email == SUPERADMIN_EMAIL
    is_mgr = is_sup or (email == DEFAULT_ADMIN_EMAIL)

    user = User.objects.filter(email__iexact=email).first()

    if purpose == "register":
        if user:
            if first_name and not user.first_name:
                user.first_name = first_name
            if last_name and not user.last_name:
                user.last_name = last_name
            user.save()
        else:
            user = User.objects.create_user(
                username=identity.username(email),
                email=email,
                password=secrets.token_urlsafe(32),
                first_name=first_name,
                last_name=last_name,
                is_staff=is_mgr,
                is_superuser=is_sup
            )
            Profile.objects.create(user=user, primary_subject="office:" + str(user.pk), guide_done=False)
            is_new = True
    else:
        if not user:
            if is_sup:
                user = User.objects.create_user(
                    username=identity.username(email),
                    email=email,
                    password=secrets.token_urlsafe(32),
                    first_name=first_name or "Super",
                    last_name=last_name or "Admin",
                    is_staff=True,
                    is_superuser=True
                )
                Profile.objects.create(user=user, primary_subject="office:" + str(user.pk), guide_done=False)
                is_new = True
            else:
                return JsonResponse({"error": "No account found for this email. Please register."}, status=404)

        if purpose == "superadmin" and not (is_superadmin(user) or user.email.strip().lower() == SUPERADMIN_EMAIL):
            return JsonResponse({"error": "Access Denied: You do not have Superadmin privileges."}, status=403)

    if is_sup:
        if not user.is_superuser or not user.is_staff:
            user.is_superuser = True
            user.is_staff = True
            user.save(update_fields=["is_superuser", "is_staff"])
    elif is_mgr and not user.is_staff:
        user.is_staff = True
        user.save(update_fields=["is_staff"])

    login(r, user, backend="django.contrib.auth.backends.ModelBackend")
    Profile.objects.get_or_create(user=user, defaults={"primary_subject": "office:" + str(user.pk), "guide_done": False})
    Profile.objects.filter(user=user).update(last_seen=timezone.now())

    full_name = f"{user.first_name} {user.last_name}".strip()
    return JsonResponse({
        "ok": True,
        "is_new": is_new,
        "role": "superadmin" if is_superadmin(user) else ("admin" if manager(user) else "employee"),
        "is_superadmin": is_superadmin(user),
        "email": user.email,
        "first_name": user.first_name,
        "last_name": user.last_name,
        "name": full_name or user.email.split("@")[0]
    })


@api("POST", public=True)
def authenticate_member(r, mode):
    if mode == "logout":
        logout(r)
        return JsonResponse({"ok": True})
    raise Problem("Password logins have been replaced with secure OTP verification.")


@api("GET")
def superadmin_users(r):
    if not (is_superadmin(r.user) or r.user.email.strip().lower() == SUPERADMIN_EMAIL):
        return JsonResponse({"error": "Superadmin authorization required."}, status=403)
    users = []
    for u in User.objects.all().order_by("id"):
        prof = getattr(u, "workspace_profile", None)
        full_name = f"{u.first_name} {u.last_name}".strip()
        users.append({
            "id": u.id,
            "email": u.email,
            "first_name": u.first_name,
            "last_name": u.last_name,
            "name": full_name or u.email.split("@")[0],
            "is_staff": u.is_staff,
            "is_superuser": u.is_superuser,
            "is_active": u.is_active,
            "department": getattr(prof, "department", "General") if prof else "General",
            "date_joined": u.date_joined,
            "last_seen": prof.last_seen if prof else None,
        })
    return JsonResponse({
        "users": users,
        "superadmin": r.user.email,
        "total": len(users),
        "admins_count": sum(1 for u in users if u["is_staff"] or u["is_superuser"])
    })


@api("POST")
@transaction.atomic
def superadmin_role(r):
    if not (is_superadmin(r.user) or r.user.email.strip().lower() == SUPERADMIN_EMAIL):
        return JsonResponse({"error": "Superadmin authorization required."}, status=403)
    data = body(r)
    user_id = data.get("user_id")
    action = data.get("action")
    target = User.objects.filter(pk=user_id).first()
    if not target:
        raise Problem("User not found.", 404)

    is_target_super = target.email.strip().lower() == SUPERADMIN_EMAIL or target.is_superuser
    is_target_default_admin = target.email.strip().lower() == DEFAULT_ADMIN_EMAIL

    if action == "promote_admin":
        target.is_staff = True
        target.save(update_fields=["is_staff"])
    elif action == "demote_employee":
        if is_target_super:
            raise Problem("Cannot demote the primary Superadmin.", 400)
        target.is_staff = False
        target.is_superuser = False
        target.save(update_fields=["is_staff", "is_superuser"])
    elif action == "toggle_active":
        if is_target_super:
            raise Problem("Cannot deactivate the primary Superadmin.", 400)
        target.is_active = not target.is_active
        target.save(update_fields=["is_active"])
    elif action == "set_department":
        dept = str(data.get("department", "General")).strip()[:64]
        prof, _ = Profile.objects.get_or_create(user=target, defaults={"primary_subject": "office:" + str(target.pk)})
        prof.department = dept
        prof.save(update_fields=["department"])
    elif action in ("remove_employee", "remove_user", "delete_user"):
        if is_target_super:
            raise Problem("Cannot remove the primary Superadmin account.", 400)
        if is_target_default_admin:
            raise Problem("Cannot remove the primary Workspace Administrator account.", 400)

        target_email = target.email
        target_name = f"{target.first_name} {target.last_name}".strip() or target.username
        user_pk = target.pk

        # Safeguard: unlink Account ownership so Google Drive sync connection is not dropped
        try:
            target.drive_accounts.update(owner=None)
        except Exception:
            pass

        # Invalidate active browser sessions for this user so they are immediately logged out
        try:
            from django.contrib.sessions.models import Session
            for s in Session.objects.all():
                try:
                    if s.get_decoded().get("_auth_user_id") == str(user_pk):
                        s.delete()
                except Exception:
                    pass
        except Exception:
            pass

        # Clear any pending OTPs for this email so previous codes cannot be reused
        EmailOTP.objects.filter(email__iexact=target_email).delete()

        # Delete user record (cascading Profile, Viewed, Tickets, Tasks, Bulletins)
        target.delete()

        try:
            notify_clients(event="roles_updated")
        except Exception:
            pass

        return JsonResponse({
            "ok": True,
            "removed": True,
            "user_id": user_pk,
            "message": f"Employee {target_name} ({target_email}) has been permanently removed. They must register again to access the workspace."
        })
    else:
        raise Problem("Invalid action.", 400)

    try:
        notify_clients(event="roles_updated")
    except Exception:
        pass

    return JsonResponse({"ok": True, "user_id": target.id, "is_staff": target.is_staff, "is_active": target.is_active})


@api("POST", admin=True)
def invite(r):
    email = forms.EmailField().clean(body(r).get("email")).lower()
    if User.objects.filter(username=identity.username(email)).exists():
        raise Problem("This user already has an account.")
    code = secrets.token_urlsafe(24)
    Invitation.objects.update_or_create(email=email, defaults={"digest": hashlib.sha256(code.encode()).hexdigest(),
                                            "expires":timezone.now()+timedelta(days=2)})
    return JsonResponse({"code": code, "email":email})


def allowed(user):
    qs = Resource.objects.filter(
        item__account__owner__is_active=True,
        item__account__owner__is_staff=True,
        item__accepted__trash=False,
        item__observed__trash=False
    )
    if not manager(user):
        qs = qs.filter(Q(company=True) | Q(recipients=user)).distinct()
    return qs.select_related("item__account")


def visible_resource(user, pk):
    res = allowed(user).filter(pk=pk).first()
    if not res:
        raise Problem("This resource is unavailable for your account.", 404)
    return res


THUMBNAIL_DIR = os.path.join(tempfile.gettempdir(), "Qx_thumbnails")
os.makedirs(THUMBNAIL_DIR, exist_ok=True)


@api("GET")
def thumb(r, pk):
    res = visible_resource(r.user, pk)
    thumb_path = os.path.join(THUMBNAIL_DIR, f"{pk}.png")
    if os.path.exists(thumb_path) and os.path.getsize(thumb_path) > 0:
        return FileResponse(open(thumb_path, "rb"), content_type="image/png")
    raw_url = res.item.accepted.get("thumbnail") or ""
    if raw_url:
        try:
            resp = requests.get(raw_url, timeout=5)
            if resp.status_code == 200:
                with open(thumb_path, "wb") as f:
                    f.write(resp.content)
                return FileResponse(open(thumb_path, "rb"), content_type="image/png")
        except Exception:
            pass
    raise Problem("Thumbnail not available.", 404)


@api("GET")
def catalog(r):
    seen = dict(Viewed.objects.filter(user=r.user).values_list("resource_id", "at"))
    def key(account, gid):
        return salted_hmac("office-navigation", f"{account}:{gid}").hexdigest()
    rows = []
    for res in allowed(r.user).order_by("-published"):
        m = res.item.accepted
        raw_thumb = m.get("thumbnail") or ""
        cached = os.path.exists(os.path.join(THUMBNAIL_DIR, f"{res.pk}.png"))
        thumb = f"/office/resources/{res.pk}/thumb" if cached else ""
        rows.append({
            "id": res.pk,
            "gid": res.item.gid,
            "link": m.get("link") or "",
            "name": m["name"],
            "mime": m["mime"],
            "size": m["size"],
            "folder": m["mime"] == FOLDER,
            "parentKey": key(res.item.account_id, m["parent"]),
            "key": key(res.item.account_id, res.item.gid),
            "lastViewed": seen.get(res.pk),
            "published": res.published,
            "company": res.company,
            "thumbnail": thumb,
        })
    return JsonResponse({"items": rows})


@api("POST")
def view_mark(r, pk):
    res = visible_resource(r.user, pk)
    Viewed.objects.update_or_create(user=r.user, resource=res)
    return JsonResponse({"ok":True})


@api("GET")
def content(r, pk):
    res = visible_resource(r.user, pk)
    account = res.item.account
    ws = Workspace(account)
    root = ws.item(res.item.gid)
    with provider(account) as drive:
        ws.live(drive, root)
        # Build folder archives from authorised children only.
        if root.accepted["mime"] == FOLDER:
            ids = set(allowed(r.user).filter(item__account=account).values_list("item__gid",flat=True))
            for parent, children in ws.children.items():
                ws.children[parent] = [c for c in children if c.gid in ids]
        out, name = download(ws, drive, root)
    return FileResponse(out, as_attachment=True, filename=name, content_type="application/octet-stream")


def announce(users, resource, message):
    Bulletin.objects.bulk_create([Bulletin(user=u, resource=resource, text=message[:512]) for u in users], batch_size=500)
    try:
        notify_clients(event="notice_created", text=message[:128])
    except Exception:
        pass


def get_user_display_name(u):
    """
    Returns a human-readable display name for a user.
    Never returns internal hashes (such as qi_9f9d5d851...).
    """
    if not u:
        return "Administrator"
    full_name = f"{getattr(u, 'first_name', '')} {getattr(u, 'last_name', '')}".strip()
    if full_name:
        return full_name
    try:
        acc = getattr(u, "drive_accounts", None)
        if acc:
            first_acc = acc.first()
            if first_acc and getattr(first_acc, "name", None) and first_acc.name.strip():
                return first_acc.name.strip()
    except Exception:
        pass
    uname = getattr(u, "username", "") or ""
    if uname and not uname.startswith("qi_") and len(uname) < 30:
        return uname
    email = getattr(u, "email", "") or ""
    if email:
        clean = email.split("@")[0].replace(".", " ").replace("_", " ").title()
        if clean:
            return clean
    return "Administrator"


def _send_share_emails_worker(sender_info, recipient_list, item_name, resource_id, is_company):
    """
    Background worker to asynchronously deliver branded, professional email notifications
    when an admin distributes documents, folders, or materials.
    """
    try:
        from django.core.mail import get_connection, EmailMultiAlternatives
        from django.conf import settings

        sender_name = sender_info.get("name") or "Administrator"
        sender_email = sender_info.get("email") or getattr(settings, "DEFAULT_FROM_EMAIL", "no-reply@qualitrix.com")
        from_addr = getattr(settings, "DEFAULT_FROM_EMAIL", "Qx-Drive <no-reply@qualitrix.com>")
        reply_addr = getattr(settings, "EMAIL_HOST_USER", None) or sender_email

        base_url = (getattr(settings, "PORTAL_ORIGIN", "") or getattr(settings, "ORIGIN", "http://127.0.0.1:8100")).rstrip("/")
        if resource_id:
            action_url = f"{base_url}/#/item/{resource_id}"
        else:
            action_url = f"{base_url}/#/library"

        date_str = timezone.now().strftime("%B %d, %Y at %I:%M %p UTC")

        if is_company:
            subject = f"[Qx-Drive] New Company Resource Shared by {sender_name}: {item_name}"
            badge_text = "🏢 Company-Wide Resource"
            badge_bg = "#e0e7ff"
            badge_color = "#3730a3"
            access_desc = "Shared with all company employees"
            intro_lead = f"<strong>{sender_name}</strong> ({sender_email}) has shared a new company resource on <strong>Qx-Drive</strong> for all employees to review."
        else:
            subject = f"[Qx-Drive] {sender_name} shared a resource with you: {item_name}"
            badge_text = "🔒 Direct Assignment"
            badge_bg = "#ecfdf5"
            badge_color = "#065f46"
            access_desc = "Assigned directly to you"
            intro_lead = f"<strong>{sender_name}</strong> ({sender_email}) has shared a document directly with you on <strong>Qx-Drive</strong>. Please review the material below."

        connection = get_connection(fail_silently=True)
        messages = []

        for user_data in recipient_list:
            to_email = user_data.get("email")
            if not to_email:
                continue
            first_name = user_data.get("first_name") or to_email.split("@")[0].replace(".", " ").replace("_", " ").title()

            plain_body = (
                f"Hello {first_name},\n\n"
                f"{sender_name} ({sender_email}) has shared new information with you on Qx-Drive.\n\n"
                f"Resource Details:\n"
                f"  • Name: {item_name}\n"
                f"  • Shared By: {sender_name} ({sender_email})\n"
                f"  • Access: {access_desc}\n"
                f"  • Date: {date_str}\n\n"
                f"You can review this resource directly using the following link:\n"
                f"{action_url}\n\n"
                f"Best regards,\n"
                f"Qx-Drive Corporate Workspace · Qualitrix\n"
            )

            html_body = f"""
            <!DOCTYPE html>
            <html>
            <head>
              <meta charset="utf-8">
              <meta name="viewport" content="width=device-width, initial-scale=1.0">
            </head>
            <body style="margin: 0; padding: 24px; font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; background-color: #f8fafc; color: #1e293b;">
              <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width: 600px; margin: 0 auto; background: #ffffff; border-radius: 12px; border: 1px solid #e2e8f0; overflow: hidden; box-shadow: 0 4px 12px rgba(0,0,0,0.05);">
                <tr>
                  <td style="padding: 24px 32px; background: linear-gradient(135deg, #1e1b4b 0%, #312e81 100%); text-align: left;">
                    <div style="font-size: 20px; font-weight: 700; color: #ffffff; letter-spacing: -0.3px;">
                      ⚡ Qx-Drive
                    </div>
                    <div style="font-size: 13px; color: #cbd5e1; margin-top: 4px;">
                      Qualitrix Corporate Knowledge & Office Workspace
                    </div>
                  </td>
                </tr>
                <tr>
                  <td style="padding: 32px;">
                    <div style="display: inline-block; padding: 4px 12px; border-radius: 20px; font-size: 12px; font-weight: 600; background: {badge_bg}; color: {badge_color}; margin-bottom: 16px;">
                      {badge_text}
                    </div>

                    <h2 style="margin: 0 0 12px 0; font-size: 20px; font-weight: 700; color: #0f172a;">
                      New Resource Shared for Review
                    </h2>

                    <p style="margin: 0 0 16px 0; font-size: 15px; line-height: 1.6; color: #334155;">
                      Hello <strong>{first_name}</strong>,
                    </p>

                    <p style="margin: 0 0 24px 0; font-size: 14px; line-height: 1.6; color: #475569;">
                      {intro_lead}
                    </p>

                    <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; margin-bottom: 28px; padding: 16px;">
                      <tr>
                        <td style="padding: 6px 12px; font-size: 13px; color: #64748b; width: 110px; font-weight: 600;">Resource:</td>
                        <td style="padding: 6px 12px; font-size: 14px; color: #0f172a; font-weight: 700;">{item_name}</td>
                      </tr>
                      <tr>
                        <td style="padding: 6px 12px; font-size: 13px; color: #64748b; font-weight: 600;">Shared By:</td>
                        <td style="padding: 6px 12px; font-size: 13px; color: #334155;">{sender_name} (<a href="mailto:{sender_email}" style="color: #4f46e5; text-decoration: none;">{sender_email}</a>)</td>
                      </tr>
                      <tr>
                        <td style="padding: 6px 12px; font-size: 13px; color: #64748b; font-weight: 600;">Audience:</td>
                        <td style="padding: 6px 12px; font-size: 13px; color: #334155;">{access_desc}</td>
                      </tr>
                      <tr>
                        <td style="padding: 6px 12px; font-size: 13px; color: #64748b; font-weight: 600;">Date:</td>
                        <td style="padding: 6px 12px; font-size: 13px; color: #334155;">{date_str}</td>
                      </tr>
                    </table>

                    <table role="presentation" cellspacing="0" cellpadding="0" style="margin: 0 auto 28px auto;">
                      <tr>
                        <td align="center" style="border-radius: 8px; background: #4f46e5;">
                          <a href="{action_url}" target="_blank" style="font-size: 14px; font-weight: 600; color: #ffffff; text-decoration: none; padding: 12px 28px; border-radius: 8px; display: inline-block;">
                            View Resource on Qx-Drive →
                          </a>
                        </td>
                      </tr>
                    </table>

                    <p style="margin: 0; font-size: 12px; color: #94a3b8; text-align: center; line-height: 1.5;">
                      If the button above does not work, copy and paste this link into your browser:<br>
                      <a href="{action_url}" style="color: #6366f1; word-break: break-all;">{action_url}</a>
                    </p>
                  </td>
                </tr>

                <tr>
                  <td style="padding: 20px 32px; background: #f1f5f9; border-top: 1px solid #e2e8f0; text-align: center;">
                    <p style="margin: 0; font-size: 12px; color: #64748b; line-height: 1.5;">
                      This notification was automatically sent by <strong>Qx-Drive Office Portal</strong>.<br>
                      Qualitrix Corporate Document & Cloud Management.
                    </p>
                  </td>
                </tr>
              </table>
            </body>
            </html>
            """

            msg = EmailMultiAlternatives(
                subject=subject,
                body=plain_body,
                from_email=from_addr,
                to=[to_email],
                reply_to=[reply_addr] if reply_addr else None,
                headers={
                    "Auto-Submitted": "auto-generated",
                    "X-Auto-Response-Suppress": "All",
                },
            )
            msg.attach_alternative(html_body, "text/html")
            messages.append(msg)

        if messages:
            connection.send_messages(messages)
            print(f"[SHARE-EMAIL] Successfully dispatched {len(messages)} notification emails for '{item_name}'.")

    except Exception as e:
        import logging
        logging.getLogger("Qx").error(f"[SHARE-EMAIL-ERROR] Failed to send share emails: {e}", exc_info=True)


def send_share_notification(sender, target_users, item_name, resource=None, is_company=False):
    """
    Initiates asynchronous email delivery to target_users.
    Prevents duplicate emails and excludes the sending admin.
    """
    if not target_users:
        return

    sender_name = get_user_display_name(sender)
    sender_email = getattr(sender, "email", "") or ""

    sender_info = {
        "name": sender_name,
        "email": sender_email,
        "pk": getattr(sender, 'pk', None),
    }

    seen_emails = set()
    if sender_email:
        seen_emails.add(sender_email.lower())

    recipients_data = []
    for u in target_users:
        if not u or not getattr(u, "email", None):
            continue
        email_clean = u.email.strip().lower()
        if not email_clean or email_clean in seen_emails:
            continue
        if sender and getattr(u, "pk", None) == getattr(sender, "pk", None):
            continue
        seen_emails.add(email_clean)

        r_name = (getattr(u, "first_name", "") or "").strip()
        if not r_name or r_name.startswith("qi_"):
            r_name = email_clean.split("@")[0].replace(".", " ").replace("_", " ").title()

        recipients_data.append({
            "email": u.email.strip(),
            "first_name": r_name,
        })

    if not recipients_data:
        return

    res_id = getattr(resource, "pk", None)

    thread = threading.Thread(
        target=_send_share_emails_worker,
        args=(sender_info, recipients_data, item_name, res_id, is_company),
        daemon=True,
    )
    thread.start()


def distribute(item, audience, recipients, sender=None, notify=True):
    if audience not in ("company", "selected", "private") or (audience == "selected" and not recipients):
        raise Problem("Choose an audience for this resource.")
    if not item.accepted or item.accepted.get("trash") or not item.observed or item.observed.get("trash"):
        raise Problem("This item is unavailable.", 409)
    if audience == "private":
        Resource.objects.filter(item=item).delete()
        if notify:
            try:
                notify_clients(event="library_updated", text="File set to private")
            except Exception:
                pass
        return None
    res, _ = Resource.objects.update_or_create(item=item, defaults={"company": audience == "company"})
    res.recipients.set(recipients if audience == "selected" else [])
    
    if notify:
        target_users = list(employees()) if res.company else list(recipients)
        if sender:
            target_users = [u for u in target_users if u.pk != sender.pk]
        
        is_folder = item.accepted.get("mime") == FOLDER
        prefix = "New folder shared: " if is_folder else "New file shared: "
        announce(target_users, res, prefix + item.accepted.get("name", "Document"))
        try:
            notify_clients(event="library_updated", text=prefix + item.accepted.get("name", "Document"))
        except Exception:
            pass
        send_share_notification(sender, target_users, item.accepted.get("name", "Document"), res, res.company)
    return res


@api("POST", admin=True)
@transaction.atomic
def publish(r):
    data = body(r)
    account = Account.objects.select_for_update().filter(owner=r.user, pk=data.get("account")).first()
    if not account and r.user.is_staff:
        account = Account.objects.select_for_update().filter(owner__is_staff=True, pk=data.get("account")).first()
    if not account:
        raise Problem("Select a connected Drive.", 404)
    ws = Workspace(account)
    audience = data.get("audience", "company")

    # Option 1: Publish ALL files in this Drive to company library
    if data.get("all") is True:
        count = 0
        for row in ws.rows.values():
            if row.accepted and not row.accepted.get("trash") and row.observed and not row.observed.get("trash"):
                distribute(row, audience, [], sender=r.user, notify=False)
                count += 1
        Audit.objects.create(account=account, action="library.audience.all")
        if audience != "private":
            target_users = [u for u in employees() if u.pk != r.user.pk]
            announce(target_users, None, "Company workspace library updated with all files")
            send_share_notification(r.user, target_users, "Company workspace library (All files)", None, True)
        try:
            notify_clients(event="library_updated", text="Library updated")
        except Exception:
            pass
        return JsonResponse({"count": count, "all": True})

    # Option 2: Batch publish a list of GIDs
    if "gids" in data and isinstance(data["gids"], list):
        count = 0
        seen = set()
        recipients = targets(data) if audience == "selected" else []
        top_items = []
        for gid in data["gids"]:
            try:
                item = ws.item(gid)
                top_items.append(item)
            except Exception:
                continue
            todo = [item]
            while todo:
                row = todo.pop()
                if row.gid in seen:
                    continue
                seen.add(row.gid)
                distribute(row, audience, recipients, sender=r.user, notify=False)
                if row.accepted.get("mime") == FOLDER:
                    todo.extend(c for c in ws.children.get(row.gid, []) if c.accepted and c.observed and not c.accepted.get("trash") and not c.observed.get("trash"))
                count += 1
        Audit.objects.create(account=account, action="library.audience.batch")
        if audience != "private" and top_items:
            target_users = list(employees()) if audience == "company" else list(recipients)
            target_users = [u for u in target_users if u.pk != r.user.pk]
            if len(top_items) == 1:
                is_f = top_items[0].accepted.get("mime") == FOLDER
                prefix = "New folder shared: " if is_f else "New file shared: "
                msg = prefix + top_items[0].accepted.get("name", "Document")
                item_title = top_items[0].accepted.get("name", "Document")
                res_obj = Resource.objects.filter(item=top_items[0]).first()
            else:
                msg = f"New content shared: {len(top_items)} items added to your library"
                item_title = f"{len(top_items)} items"
                res_obj = None
            announce(target_users, res_obj, msg)
            send_share_notification(r.user, target_users, item_title, res_obj, audience == "company")
        try:
            notify_clients(event="library_updated", text="Library updated")
        except Exception:
            pass
        return JsonResponse({"count": count, "batch": True})

    # Option 3: Single item publish
    item = ws.item(text_field(data, "gid", 255))
    recipients = targets(data) if audience == "selected" else []
    todo, seen = [item], set()
    while todo:
        row = todo.pop()
        if row.gid in seen:
            continue
        seen.add(row.gid)
        distribute(row, audience, recipients, sender=r.user, notify=False)
        if row.accepted.get("mime") == FOLDER:
            todo.extend(c for c in ws.children.get(row.gid, []) if c.accepted and c.observed and not c.accepted.get("trash") and not c.observed.get("trash"))
    Audit.objects.create(account=account, action="library.audience", target=item.gid)
    
    if audience != "private":
        target_users = list(employees()) if audience == "company" else list(recipients)
        target_users = [u for u in target_users if u.pk != r.user.pk]
        is_folder = item.accepted.get("mime") == FOLDER
        prefix = "New folder shared: " if is_folder else "New file shared: "
        res_obj = Resource.objects.filter(item=item).first()
        announce(target_users, res_obj, prefix + item.accepted.get("name", "Document"))
        send_share_notification(r.user, target_users, item.accepted.get("name", "Document"), res_obj, audience == "company")
    try:
        notify_clients(event="library_updated", text="Library updated")
    except Exception:
        pass

    return JsonResponse({"count": len(seen)})


@api("POST", admin=True)
@transaction.atomic
def review(r, pk):
    from .sync import decide
    data = body(r)
    notice = Notice.objects.filter(pk=pk,account__owner=r.user).first()
    if not notice:
        raise Problem("Review item unavailable.",404)
    Account.objects.select_for_update().get(pk=notice.account_id)
    notice.refresh_from_db()
    if notice.status != "pending":
        raise Problem("This item has already been reviewed.",409)
    decide(notice.account,pk,data.get("choice"))
    if data.get("choice")=="accept":
        notice.item.refresh_from_db()
        if notice.item.accepted and not notice.item.accepted["trash"]:
            audience = data.get("audience")
            if audience == "retain":
                existing = Resource.objects.filter(item=notice.item).first()
                audience = "company" if not existing or existing.company else "selected"
                recipients = list(existing.recipients.all()) if existing else []
                if audience == "selected" and not recipients:
                    audience = "private"
            else:
                recipients = targets(data) if audience == "selected" else []
            distribute(notice.item, audience, recipients, sender=r.user)
    return JsonResponse({"ok":True})


@api("GET", admin=True)
def directory(r):
    from .office_access import get_admin_emails
    accounts = list(r.user.drive_accounts.order_by("email").values("id", "email", "last_sync"))
    if not accounts and r.user.is_staff:
        accounts = list(Account.objects.filter(owner__is_staff=True).order_by("email").values("id", "email", "last_sync"))
    return JsonResponse({
        "users": list(employees().order_by("email").values("id", "email", "date_joined", "workspace_profile__last_seen", "is_staff")),
        "admins": sorted(list(get_admin_emails())),
        "accounts": accounts,
        "assigned": list(Task.objects.filter(assigned_by=r.user).order_by("-pk").values("title", "user__email", "completed", "due")),
        "reviews": list(Notice.objects.filter(account__owner=r.user, status="pending").order_by("-pk").values("id", "title", "kind", "sender", "account_id"))
    })


def admins_endpoint(r):
    from .office_access import get_admin_emails
    if not manager(r.user):
        return JsonResponse({"error": "Manager access required."}, status=403)
    if r.method == "GET":
        return JsonResponse({"admins": sorted(list(get_admin_emails()))})
    elif r.method == "POST":
        data = body(r)
        email = forms.EmailField(max_length=254).clean(data.get("email")).lower()
        action = data.get("action", "add")
        if action == "add":
            User.objects.filter(email=email).update(is_staff=True)
        elif action == "remove":
            if email != SUPERADMIN_EMAIL:
                User.objects.filter(email=email).update(is_staff=False)
        return JsonResponse({"admins": sorted(list(get_admin_emails())), "ok": True})
    return JsonResponse({"error": "Unsupported method."}, status=405)


@api("POST", admin=True)
@transaction.atomic
def assign(r):
    data = body(r)
    users = targets(data)
    if not users:
        raise Problem("Choose at least one employee.")
    title = text_field(data,"title",240)
    due = forms.DateTimeField(required=False).clean(data.get("due"))
    material = None
    if data.get("material"):
        material = visible_resource(r.user,data["material"])
        for user in users:
            if not allowed(user).filter(pk=material.pk).exists():
                raise Problem("Publish the course to all selected employees before assigning its task.",409)
    for user in users:
        Task.objects.create(user=user,title=title,due=due,assigned_by=r.user,material=material)
    announce(users,None,"Assigned task · "+title)
    return JsonResponse({"ok":True})


TICKET_UPLOADS = settings.DATA / "ticket_uploads"
TICKET_UPLOADS.mkdir(parents=True, exist_ok=True)


@api("GET")
def activity(r):
    tickets = Ticket.objects.all() if manager(r.user) else Ticket.objects.filter(user=r.user)
    return JsonResponse({
        "notices": list(Bulletin.objects.filter(user=r.user).order_by("-pk")[:100].values("id", "text", "created", "seen", "resource_id")),
        "tickets": list(tickets.order_by("-pk").values(
            "id", "user__email", "category", "title", "question",
            "attachment_name", "attachment_size", "status", "reply", "closed", "created"
        ))
    })


@api("POST")
def read(r):
    Bulletin.objects.filter(user=r.user, seen=False).update(seen=True)
    return JsonResponse({"ok": True})


@require_POST
@transaction.atomic
def ticket(r):
    if not r.user.is_authenticated:
        return JsonResponse({"error": "Please sign in."}, status=401)

    category = "issue"
    title = ""
    question = ""
    uploaded = None

    if r.content_type and "multipart/form-data" in r.content_type:
        category = r.POST.get("category", "issue").strip()[:32]
        title = r.POST.get("title", "").strip()[:255]
        question = r.POST.get("question", "").strip()[:4000]
        uploaded = r.FILES.get("file")
    else:
        try:
            data = json.loads(r.body or b"{}")
        except Exception:
            data = {}
        category = str(data.get("category", "issue")).strip()[:32]
        title = str(data.get("title", "")).strip()[:255]
        question = str(data.get("question", "")).strip()[:4000]

    if not question and not title:
        return JsonResponse({"error": "Please provide a description or message."}, status=400)

    clean_name = ""
    rel_path = ""
    file_size = 0

    if uploaded:
        if uploaded.size > 64 * 1024 * 1024:
            return JsonResponse({"error": "File size exceeds 64 MB limit."}, status=413)
        clean_name = re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f]', "_", uploaded.name)[:150] or "attachment"
        import uuid
        file_id = f"{uuid.uuid4().hex[:12]}_{clean_name}"
        dest = TICKET_UPLOADS / file_id
        with open(dest, "wb") as f:
            for chunk in uploaded.chunks():
                f.write(chunk)
        rel_path = str(dest)
        file_size = uploaded.size

    obj = Ticket.objects.create(
        user=r.user,
        category=category,
        title=title or (clean_name if clean_name else question[:40]),
        question=question,
        attachment_name=clean_name,
        attachment_path=rel_path,
        attachment_size=file_size,
        status="pending",
    )

    admin_targets = employees().filter(is_staff=True)
    kind_text = "Data Contribution" if category == "data" else "Issue Report"
    announce(admin_targets, None, f"New {kind_text} Ticket #{obj.pk} from {r.user.email}: {obj.title}")

    return JsonResponse({"id": obj.pk, "ok": True})


@api("GET")
def ticket_attachment(r, pk):
    t = Ticket.objects.filter(pk=pk).first()
    if not t:
        raise Problem("Ticket not found.", 404)
    if not (manager(r.user) or t.user == r.user):
        raise Problem("Unauthorized.", 403)
    if not t.attachment_path or not os.path.exists(t.attachment_path):
        raise Problem("Attachment file not found on server.", 404)
    return FileResponse(open(t.attachment_path, "rb"), as_attachment=True, filename=t.attachment_name or "attachment")


@api("POST", admin=True)
@transaction.atomic
def ticket_action(r, pk):
    data = body(r)
    t = Ticket.objects.select_for_update().filter(pk=pk).first()
    if not t:
        raise Problem("Ticket unavailable.", 404)
    action = data.get("action", "")
    reply = str(data.get("reply", "")).strip()[:4000]

    if action == "resolve":
        t.status = "resolved"
        t.closed = True
        t.reply = reply or "Marked as resolved by manager."
        t.save()
        announce([t.user], None, f"Your issue ticket #{t.pk} was resolved by manager: {t.reply[:60]}")
        return JsonResponse({"ok": True})

    if action == "reject":
        t.status = "rejected"
        t.closed = True
        t.reply = reply or "Declined by manager."
        t.save()
        announce([t.user], None, f"Your ticket #{t.pk} was declined by manager: {t.reply[:60]}")
        return JsonResponse({"ok": True})

    if action == "draft":
        t.status = "draft"
        t.closed = True
        t.reply = reply or "Saved as draft file in Qx-Drive."
        t.save()
        announce([t.user], None, f"Your submitted data '{t.attachment_name}' has been reviewed and saved as draft.")
        return JsonResponse({"ok": True})

    if action in ("publish_all", "publish_users", "save_drive"):
        if not t.attachment_path or not os.path.exists(t.attachment_path):
            raise Problem("No attachment file exists for this ticket.", 400)
        account = Account.objects.filter(owner=r.user).first() or Account.objects.first()
        if not account:
            t.status = "draft"
            t.closed = True
            t.reply = reply or "Saved as draft (connect Google Drive to upload to Drive)."
            t.save()
            announce([t.user], None, f"Your data '{t.attachment_name}' was saved as draft.")
            return JsonResponse({"ok": True, "notice": "Saved as draft (no Google Drive connected)."})

        from . import actions
        from django.core.files.uploadedfile import SimpleUploadedFile
        import uuid
        with open(t.attachment_path, "rb") as f_data:
            content_bytes = f_data.read()
        uploaded_file = SimpleUploadedFile(t.attachment_name, content_bytes)
        key = uuid.uuid4()
        with provider(account) as drive:
            gid = actions.create(account, drive, account.root, t.attachment_name, key, uploaded_file)

        item = Item.objects.filter(account=account, gid=gid).first()
        if not item:
            raise Problem("Could not find newly created Drive item.", 500)

        if action == "publish_all":
            res, _ = Resource.objects.update_or_create(item=item, defaults={"company": True})
            t.status = "published_all"
            t.closed = True
            t.reply = reply or "Approved and published to all employees."
            t.save()
            announce([t.user], res, f"Your submitted file '{t.attachment_name}' was approved and published company-wide!")
            announce(employees().exclude(pk=t.user.pk), res, f"New company resource: {t.attachment_name}")
            send_share_notification(r.user, list(employees().exclude(pk=r.user.pk)), t.attachment_name, res, True)
            return JsonResponse({"ok": True, "resource_id": res.pk})

        elif action == "publish_users":
            res, _ = Resource.objects.update_or_create(item=item, defaults={"company": False})
            target_ids = data.get("recipients", [])
            target_users = list(User.objects.filter(id__in=target_ids))
            res.recipients.set(target_users)
            t.status = "published_users"
            t.closed = True
            t.reply = reply or f"Approved and published to {len(target_users)} selected employees."
            t.save()
            announce([t.user], res, f"Your submitted file '{t.attachment_name}' was approved and shared with selected users!")
            announce([u for u in target_users if u != t.user], res, f"New shared resource: {t.attachment_name}")
            send_share_notification(r.user, [u for u in target_users if u.pk != r.user.pk], t.attachment_name, res, False)
            return JsonResponse({"ok": True, "resource_id": res.pk})

        elif action == "save_drive":
            t.status = "saved_drive"
            t.closed = True
            t.reply = reply or "Saved directly into Manager's Google Drive."
            t.save()
            announce([t.user], None, f"Your submitted file '{t.attachment_name}' was accepted and stored in Google Drive.")
            return JsonResponse({"ok": True})

    raise Problem("Unsupported action.", 400)

@api("GET", public=True)
def shell(r):
    from django.http import HttpResponse
    page = settings.BASE_DIR / "drive/static/portal/index.html"
    if settings.PORTAL_ORIGIN != settings.ORIGIN:
        return redirect(settings.PORTAL_ORIGIN)
    if not page.is_file():
        raise Problem("Build the React frontend first. See README.md.", 503)
    res = HttpResponse(page.read_bytes(), content_type="text/html")
    res["Cache-Control"] = "no-cache, no-store, must-revalidate"
    res["Pragma"] = "no-cache"
    res["Expires"] = "0"
    return res


@api("POST", admin=True)
def connect(r):
    return redirect(identity.start(r,"link"))


@api("GET", admin=True)
def callback(r):
    user, account = identity.finish(r)
    Audit.objects.create(account=account, action="drive.connected")
    from .sync import sync_page
    from .providers import provider
    import logging
    try:
        with provider(account) as drive:
            more = True
            steps = 0
            while more and steps < 30:
                more = sync_page(account, drive, force=(True if steps == 0 else False))
                steps += 1
    except Exception as e:
        logging.getLogger("Qx").warning(f"Initial sync warning: {e}")
    return redirect(settings.PORTAL_ORIGIN + "/#/files")


@api("GET")
def media(r, pk):
    """
    High-performance media streaming endpoint with intelligent 4MB chunk clamping,
    RFC 7233 byte-range seeking, proper Accept-Ranges header, and low-latency chunk streaming.
    """
    from urllib.parse import quote
    from django.http import StreamingHttpResponse
    from .providers.google import API, ALL, GoogleDrive

    res = visible_resource(r.user, pk)
    account = res.item.account
    meta = res.item.accepted
    mime = meta.get("mime", "")

    valid_mimes = {
        "video/mp4", "video/webm", "video/quicktime", "video/x-matroska",
        "audio/mpeg", "audio/ogg", "audio/mp4", "audio/wav"
    }
    if mime not in valid_mimes and not mime.startswith("video/") and not mime.startswith("audio/"):
        raise Problem("This format is unavailable for streaming.", 415)

    total_size = int(meta.get("size") or 0)
    span = r.headers.get("Range", "").strip()
    MAX_CHUNK = 4 * 1024 * 1024  # 4 MB chunk size

    if span and span.startswith("bytes="):
        range_val = span[6:].strip()
        if range_val.startswith("-"):
            # Suffix range: bytes=-N
            suffix = int(range_val[1:])
            start = max(0, total_size - suffix) if total_size else 0
            end = (total_size - 1) if total_size else ""
        elif "-" in range_val:
            parts = range_val.split("-", 1)
            start = int(parts[0]) if parts[0] else 0
            if parts[1]:
                req_end = int(parts[1])
                end = min(req_end, start + MAX_CHUNK - 1, total_size - 1) if total_size else min(req_end, start + MAX_CHUNK - 1)
            else:
                end = min(start + MAX_CHUNK - 1, total_size - 1) if total_size else (start + MAX_CHUNK - 1)
        else:
            start = 0
            end = min(start + MAX_CHUNK - 1, total_size - 1) if total_size else (start + MAX_CHUNK - 1)
        upstream_range = f"bytes={start}-{end}"
    else:
        # Initial probe or request without Range: deliver initial 4MB chunk so browser gets fast metadata
        if total_size and total_size > MAX_CHUNK:
            start = 0
            end = min(MAX_CHUNK - 1, total_size - 1)
            upstream_range = f"bytes={start}-{end}"
        else:
            upstream_range = ""

    drive = GoogleDrive(account)
    gid = res.item.gid
    url = API + "/files/" + quote(gid, safe="")

    try:
        upstream = drive.request(
            "GET",
            url,
            resource=gid,
            params={**ALL, "alt": "media"},
            headers={"Range": upstream_range} if upstream_range else {},
            stream=True,
            allow=(416,)
        )
    except Exception:
        drive.close()
        raise

    class Stream:
        def __iter__(self):
            try:
                for chunk in upstream.iter_content(131072):
                    if chunk:
                        yield chunk
            finally:
                upstream.close()
                drive.close()

        def close(self):
            upstream.close()
            drive.close()

    filename = meta.get("name", "media.mp4")
    result = StreamingHttpResponse(
        Stream(),
        status=upstream.status_code,
        content_type=mime or "video/mp4"
    )
    result["Accept-Ranges"] = "bytes"
    for header in ("Content-Range", "Content-Length"):
        if header in upstream.headers:
            result[header] = upstream.headers[header]
    result["X-Content-Type-Options"] = "nosniff"
    result["Content-Disposition"] = f'inline; filename="{filename}"'
    result["Cache-Control"] = "private, max-age=3600"
    return result


@api("GET")
def pdf_export(r, pk):
    from tempfile import SpooledTemporaryFile
    from urllib.parse import quote
    from .domain import EXPORTS
    from .providers.google import API
    res = visible_resource(r.user,pk)
    ws = Workspace(res.item.account)
    with provider(res.item.account) as drive:
        meta = ws.live(drive, ws.item(res.item.gid), cap="canDownload")
        if meta["mime"] not in EXPORTS:
            raise Problem("Choose a Google document, sheet, drawing or presentation.",415)
        out = SpooledTemporaryFile(max_size=1024*1024)
        try:
            with drive.request("GET", API+"/files/"+quote(meta["id"],safe="")+"/export",resource=meta["id"],
                               params={"mimeType":"application/pdf"},stream=True) as source:
                for chunk in source.iter_content(131072):
                    if out.tell()+len(chunk)>settings.DOWNLOAD_LIMIT:
                        raise Problem("Export exceeds the preview limit.",413)
                    out.write(chunk)
            out.seek(0)
            return FileResponse(out,as_attachment=True,filename="preview.pdf",content_type="application/octet-stream")
        except BaseException:
            out.close()
            raise

@api("POST",admin=True)
@transaction.atomic
def source_reader(r):
    data = body(r)
    item = Item.objects.select_related("account").filter(account_id=data.get("account"),
        account__owner=r.user,gid=data.get("gid"),accepted__trash=False,observed__trash=False).first()
    if not item:
        raise Problem("Source unavailable.",404)
    res,_ = Resource.objects.get_or_create(item=item)
    Viewed.objects.update_or_create(user=r.user,resource=res)
    return JsonResponse({"id":res.pk})
