import uuid
from django.contrib.auth.models import User
from drive.identity import username
from drive.models import Account, Profile
from drive.sync import sync_page
from tests.fake_drive import DemoDrive


def member(client, email=None, seed=True):
    email = email or uuid.uuid4().hex + "@example.test"
    user = User.objects.create(username=username(email), email=email)
    a = Account.objects.create(
        subject="google:" + uuid.uuid4().hex, owner=user, name="Workspace user", email=email
    )
    Profile.objects.create(user=user, primary_subject=a.subject)
    client.force_login(user)
    client.defaults["HTTP_X_Qx_DRIVE"] = str(a.pk)
    if seed:
        drive = DemoDrive(a)
        drive.seed()
        while sync_page(a, drive):
            pass
        drive.example("shares")
        drive.example("folder")
        sync_page(a, drive, force=True)
    return user, a
