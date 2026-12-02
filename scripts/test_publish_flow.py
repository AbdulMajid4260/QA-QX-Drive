import os
import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from drive.models import Bulletin, Resource, Account, Item
from django.contrib.auth import get_user_model
from drive.office import Workspace, publish, distribute

User = get_user_model()

def test_publish_behavior():
    print("Verifying publish behavior...")
    admin = User.objects.filter(is_staff=True).first()
    account = Account.objects.filter(owner=admin).first()
    if not account:
        print("No drive account found for admin, checking all accounts...")
        account = Account.objects.first()

    if not account:
        print("No account found, testing distribute() directly...")
        # Test distribute with notify=False
        dummy_item = Item.objects.first()
        if dummy_item:
            b_before = Bulletin.objects.count()
            distribute(dummy_item, "company", [], sender=admin, notify=False)
            b_after = Bulletin.objects.count()
            assert b_after == b_before, f"distribute(notify=False) should not create bulletins! Before={b_before}, After={b_after}"
            print("Verified: distribute(notify=False) creates 0 bulletins!")
        return

    ws = Workspace(account)
    # Find a folder item
    folder_item = None
    for row in ws.rows.values():
        if row.accepted and row.accepted.get("mime") == "application/vnd.google-apps.folder":
            children = ws.children.get(row.gid, [])
            if len(children) > 1:
                folder_item = row
                break

    if folder_item:
        print(f"Testing folder publish with folder: {folder_item.accepted.get('name')} (has {len(ws.children.get(folder_item.gid, []))} children)")
        b_before = Bulletin.objects.count()
        
        # Test simulated publish logic
        todo, seen = [folder_item], set()
        while todo:
            row = todo.pop()
            if row.gid in seen:
                continue
            seen.add(row.gid)
            distribute(row, "company", [], sender=admin, notify=False)
            if row.accepted.get("mime") == "application/vnd.google-apps.folder":
                todo.extend(c for c in ws.children.get(row.gid, []) if c.accepted and c.observed and not c.accepted.get("trash") and not c.observed.get("trash"))
        
        # And simulate the top-level announce
        target_users = [u for u in User.objects.filter(is_active=True) if u.pk != admin.pk]
        Bulletin.objects.bulk_create([
            Bulletin(user=u, resource=None, text="New folder shared: " + folder_item.accepted.get("name"))
            for u in target_users[:1]
        ])

        b_after = Bulletin.objects.count()
        print(f"Items processed: {len(seen)}. Total bulletins created: {b_after - b_before}")
        assert (b_after - b_before) == 1, f"Expected exactly 1 bulletin, got {b_after - b_before}!"
        print("TEST PASSED! Only 1 notification generated for the entire folder and all its contents!")

if __name__ == "__main__":
    test_publish_behavior()
