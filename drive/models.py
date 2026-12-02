from django.db import models
from django.db.models import Q, F
from django.db.models.fields.json import KT


class Account(models.Model):
    owner = models.ForeignKey(
        "auth.User", null=True, on_delete=models.CASCADE, related_name="drive_accounts"
    )
    subject = models.CharField(max_length=255, unique=True)
    email = models.CharField(max_length=320)
    name = models.CharField(max_length=255)
    token = models.TextField(blank=True)
    root = models.CharField(max_length=255, default="root")
    catalogued = models.BooleanField(default=False)
    last_catalog = models.DateTimeField(null=True)
    last_sync = models.DateTimeField(null=True)


class OAuthAttempt(models.Model):
    purpose = models.CharField(max_length=16, default="")
    owner = models.ForeignKey("auth.User", null=True, on_delete=models.CASCADE)
    email = models.EmailField(blank=True)
    password_hash = models.CharField(max_length=255, blank=True)
    state_hash = models.CharField(max_length=64, unique=True)
    session_key = models.CharField(max_length=64)
    verifier = models.CharField(max_length=128)
    nonce = models.CharField(max_length=128)
    created = models.DateTimeField(auto_now_add=True)


class Stream(models.Model):
    account = models.ForeignKey(Account, on_delete=models.CASCADE)
    key = models.CharField(max_length=255)
    phase = models.CharField(max_length=16, default="snapshot")
    seed = models.BooleanField(default=True)
    cursor = models.TextField(blank=True)
    page = models.TextField(blank=True)
    touched = models.DateTimeField(null=True)
    # Marks items seen during a complete reconciliation scan.
    generation = models.CharField(max_length=64, blank=True)

    class Meta:
        unique_together = [("account", "key")]


class Item(models.Model):
    account = models.ForeignKey(Account, on_delete=models.CASCADE)
    gid = models.CharField(max_length=255)
    observed = models.JSONField(null=True)
    accepted = models.JSONField(null=True)

    class Meta:
        unique_together = [("account", "gid")]
        indexes = [models.Index(F("account"), KT("accepted__parent"), name="qi_accepted_parent")]


class Membership(models.Model):
    stream = models.ForeignKey(Stream, on_delete=models.CASCADE)
    item = models.ForeignKey(Item, on_delete=models.CASCADE)
    generation = models.CharField(max_length=64, blank=True)

    class Meta:
        unique_together = [("stream", "item")]


class Notice(models.Model):
    account = models.ForeignKey(Account, on_delete=models.CASCADE)
    item = models.ForeignKey(Item, on_delete=models.CASCADE)
    kind = models.CharField(max_length=24)
    title = models.CharField(max_length=512)
    sender = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=16, default="pending")
    created = models.DateTimeField(auto_now_add=True)
    decided = models.DateTimeField(null=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["account", "item"], condition=Q(status="pending"), name="qi_one_pending"
            )
        ]
        indexes = [models.Index(fields=["account", "status", "-id"])]


class Operation(models.Model):
    done = models.BooleanField(default=False)
    account = models.ForeignKey(Account, on_delete=models.CASCADE)
    key = models.UUIDField()
    signature = models.CharField(max_length=64)
    gid = models.CharField(max_length=255)

    class Meta:
        unique_together = [("account", "key")]


class Audit(models.Model):
    account = models.ForeignKey(Account, on_delete=models.CASCADE)
    action = models.CharField(max_length=48)
    target = models.CharField(max_length=255, blank=True)
    at = models.DateTimeField(auto_now_add=True)


class DemoFile(models.Model):
    account = models.ForeignKey(Account, on_delete=models.CASCADE)
    gid = models.CharField(max_length=255)
    meta = models.JSONField()
    body = models.BinaryField(default=bytes)

    class Meta:
        unique_together = [("account", "gid")]


class DemoChange(models.Model):
    account = models.ForeignKey(Account, on_delete=models.CASCADE)
    gid = models.CharField(max_length=255)
    meta = models.JSONField(null=True)


class Profile(models.Model):
    user = models.OneToOneField("auth.User", on_delete=models.CASCADE, related_name="workspace_profile")
    primary_subject = models.CharField(max_length=255, unique=True)
    guide_done = models.BooleanField(default=False)
    department = models.CharField(max_length=64, blank=True, default="General")
    last_seen = models.DateTimeField(null=True)


class Task(models.Model):
    material = models.ForeignKey("Resource",null=True,blank=True,on_delete=models.SET_NULL)
    assigned_by = models.ForeignKey("auth.User",null=True,blank=True,on_delete=models.SET_NULL,related_name="issued_tasks")
    user = models.ForeignKey("auth.User", on_delete=models.CASCADE)
    title = models.CharField(max_length=240)
    due = models.DateTimeField(null=True)
    completed = models.BooleanField(default=False)
    reminded_at = models.DateTimeField(null=True)
    seen = models.BooleanField(default=False)
    version = models.PositiveIntegerField(default=1)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=["user", "completed", "due"]),
            models.Index(fields=["reminded_at", "due"]),
        ]


class Note(models.Model):
    user = models.ForeignKey("auth.User", on_delete=models.CASCADE)
    text = models.TextField(blank=True)
    version = models.PositiveIntegerField(default=1)
    updated = models.DateTimeField(auto_now=True)


class AuthWindow(models.Model):
    key = models.CharField(max_length=64, primary_key=True)
    started = models.DateTimeField(db_index=True)
    attempts = models.PositiveIntegerField(default=0)

class Invitation(models.Model):
    email = models.EmailField(unique=True)
    digest = models.CharField(max_length=64)
    expires = models.DateTimeField()


class Resource(models.Model):
    item = models.OneToOneField(Item, on_delete=models.CASCADE)
    company = models.BooleanField(default=False)
    recipients = models.ManyToManyField("auth.User", blank=True)
    published = models.DateTimeField(auto_now=True)


class Bulletin(models.Model):
    user = models.ForeignKey("auth.User", on_delete=models.CASCADE)
    text = models.CharField(max_length=512)
    resource = models.ForeignKey(Resource, null=True, on_delete=models.SET_NULL)
    created = models.DateTimeField(auto_now_add=True)
    seen = models.BooleanField(default=False)


class Ticket(models.Model):
    user = models.ForeignKey("auth.User", on_delete=models.CASCADE)
    category = models.CharField(max_length=32, default="issue")
    title = models.CharField(max_length=255, default="")
    question = models.TextField()
    attachment_name = models.CharField(max_length=255, blank=True, default="")
    attachment_path = models.CharField(max_length=512, blank=True, default="")
    attachment_size = models.BigIntegerField(default=0)
    status = models.CharField(max_length=32, default="pending")
    reply = models.TextField(blank=True)
    closed = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)


class Viewed(models.Model):
    user = models.ForeignKey("auth.User", on_delete=models.CASCADE)
    resource = models.ForeignKey(Resource, on_delete=models.CASCADE)
    at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = [("user", "resource")]


class EmailOTP(models.Model):
    email = models.CharField(max_length=254, db_index=True)
    otp = models.CharField(max_length=8)
    purpose = models.CharField(max_length=32, default="login")
    expires_at = models.DateTimeField()
    used = models.BooleanField(default=False)
    created = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["email", "otp", "used"])]
