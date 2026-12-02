import os
import sys
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.contrib.auth.models import User
from drive.models import (
    Account, OAuthAttempt, Stream, Item, Membership, Notice, Operation,
    Audit, DemoFile, DemoChange, Profile, Task, Note, AuthWindow,
    Invitation, Resource, Bulletin, Ticket, Viewed
)

def clear():
    print("Clearing all admin and user data...")
    Viewed.objects.all().delete()
    Bulletin.objects.all().delete()
    Ticket.objects.all().delete()
    Task.objects.all().delete()
    Note.objects.all().delete()
    Resource.objects.all().delete()
    Invitation.objects.all().delete()
    Notice.objects.all().delete()
    Membership.objects.all().delete()
    Stream.objects.all().delete()
    Item.objects.all().delete()
    Operation.objects.all().delete()
    Audit.objects.all().delete()
    DemoFile.objects.all().delete()
    DemoChange.objects.all().delete()
    OAuthAttempt.objects.all().delete()
    AuthWindow.objects.all().delete()
    Account.objects.all().delete()
    Profile.objects.all().delete()
    User.objects.all().delete()
    print("All admin and user data cleared successfully.")

if __name__ == "__main__":
    clear()
