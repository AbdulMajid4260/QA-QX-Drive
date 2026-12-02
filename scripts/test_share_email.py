import sys
import os
import types
from pathlib import Path
from unittest.mock import MagicMock, patch
from datetime import datetime

# Load the implementation code from drive/office.py directly to test with bare python
with open(Path(__file__).resolve().parent.parent / "drive" / "office.py", "r", encoding="utf-8") as f:
    office_code = f.read()

# Extract _send_share_emails_worker and send_share_notification definitions
import ast
parsed = ast.parse(office_code)
worker_node = None
sender_node = None

for node in parsed.body:
    if isinstance(node, ast.FunctionDef):
        if node.name == "_send_share_emails_worker":
            worker_node = node
        elif node.name == "send_share_notification":
            sender_node = node

assert worker_node is not None, "Could not find _send_share_emails_worker in drive/office.py"
assert sender_node is not None, "Could not find send_share_notification in drive/office.py"

# Compile and exec just these functions in a clean test scope
module_ast = ast.Module(body=[worker_node, sender_node], type_ignores=[])
compiled_funcs = compile(module_ast, filename="drive/office.py", mode="exec")

test_scope = {
    "timezone": MagicMock(),
    "threading": MagicMock(),
}
mock_timezone = MagicMock()
mock_timezone.now.return_value = datetime(2026, 11, 28, 14, 30)
test_scope["timezone"] = mock_timezone

exec(compiled_funcs, test_scope)
_send_share_emails_worker = test_scope["_send_share_emails_worker"]
send_share_notification = test_scope["send_share_notification"]

def run_tests():
    print("Testing share notification email logic extracted from drive/office.py...")

    mock_settings = MagicMock()
    mock_settings.PORTAL_ORIGIN = "https://drive.qualitrix.com"
    mock_settings.ORIGIN = "https://drive.qualitrix.com"
    mock_settings.DEFAULT_FROM_EMAIL = "Qx-Drive <no-reply@qualitrix.com>"
    mock_settings.EMAIL_HOST_USER = "admin@qualitrix.com"

    mock_connection = MagicMock()
    sent_messages = []
    mock_connection.send_messages.side_effect = lambda msgs: sent_messages.extend(msgs)

    # 1. Test Company-Wide sharing
    admin_info = {"name": "Admin Sarah Connor", "email": "sarah@qualitrix.com", "pk": 1}
    recipients = [
        {"email": "employee1@qualitrix.com", "first_name": "John", "username": "john"},
        {"email": "employee2@qualitrix.com", "first_name": "Alice", "username": "alice"},
    ]

    mock_mail_module = types.ModuleType("django.core.mail")
    mock_mail_module.get_connection = MagicMock(return_value=mock_connection)
    
    created_emails = []
    def mock_email_constructor(**kwargs):
        email_obj = MagicMock()
        email_obj.subject = kwargs.get("subject")
        email_obj.to = kwargs.get("to")
        email_obj.body = kwargs.get("body")
        email_obj.attach_alternative = MagicMock()
        created_emails.append(email_obj)
        return email_obj

    mock_mail_module.EmailMultiAlternatives = mock_email_constructor

    mock_conf_module = types.ModuleType("django.conf")
    mock_conf_module.settings = mock_settings

    sys.modules["django.core.mail"] = mock_mail_module
    sys.modules["django.conf"] = mock_conf_module

    # Test company wide
    _send_share_emails_worker(
        sender_info=admin_info,
        recipient_list=recipients,
        item_name="Quarterly_Security_Policy.pdf",
        resource_id=42,
        is_company=True
    )

    assert len(created_emails) == 2, f"Expected 2 emails, got {len(created_emails)}"
    assert "[Qx-Drive] New Company Resource Shared by Admin Sarah Connor: Quarterly_Security_Policy.pdf" in created_emails[0].subject
    assert "employee1@qualitrix.com" in created_emails[0].to
    assert "https://drive.qualitrix.com/#/item/42" in created_emails[0].body
    assert "Hello John," in created_emails[0].body
    html_content = created_emails[0].attach_alternative.call_args[0][0]
    assert "🏢 Company-Wide Resource" in html_content
    assert "Quarterly_Security_Policy.pdf" in html_content
    assert "Admin Sarah Connor" in html_content
    print("✓ Company-wide email generation verified with professional HTML template!")

    # 2. Test Specific User sharing
    created_emails.clear()
    _send_share_emails_worker(
        sender_info=admin_info,
        recipient_list=[{"email": "employee1@qualitrix.com", "first_name": "John", "username": "john"}],
        item_name="Project_Specification.docx",
        resource_id=99,
        is_company=False
    )

    assert len(created_emails) == 1, f"Expected 1 email, got {len(created_emails)}"
    assert "[Qx-Drive] Admin Sarah Connor shared a resource with you: Project_Specification.docx" in created_emails[0].subject
    assert "employee1@qualitrix.com" in created_emails[0].to
    assert "Hello John," in created_emails[0].body
    html_content = created_emails[0].attach_alternative.call_args[0][0]
    assert "🔒 Direct Assignment" in html_content
    assert "Project_Specification.docx" in html_content
    print("✓ Targeted direct email generation verified with professional HTML template!")

    # 3. Test send_share_notification deduplication and sender exclusion
    mock_sender = MagicMock()
    mock_sender.pk = 1
    mock_sender.first_name = "Sarah"
    mock_sender.last_name = "Connor"
    mock_sender.email = "sarah@qualitrix.com"

    mock_u1 = MagicMock()
    mock_u1.pk = 2
    mock_u1.email = "john@qualitrix.com"
    mock_u1.first_name = "John"

    mock_u2 = MagicMock()
    mock_u2.pk = 1  # Same as sender!
    mock_u2.email = "sarah@qualitrix.com"

    mock_u3 = MagicMock()
    mock_u3.pk = 3
    mock_u3.email = "john@qualitrix.com"  # Duplicate email!

    mock_res = MagicMock()
    mock_res.pk = 123

    mock_thread_cls = MagicMock()
    test_scope["threading"].Thread = mock_thread_cls

    send_share_notification(
        sender=mock_sender,
        target_users=[mock_u1, mock_u2, mock_u3],
        item_name="Confidential_Report.pdf",
        resource=mock_res,
        is_company=False
    )

    assert mock_thread_cls.called, "Background thread was not initiated!"
    call_kwargs = mock_thread_cls.call_args[1]
    args = call_kwargs["args"]
    sender_info, recipients_data, item_name, res_id, is_company = args

    assert len(recipients_data) == 1, f"Expected exactly 1 deduplicated recipient, got {len(recipients_data)}"
    assert recipients_data[0]["email"] == "john@qualitrix.com"
    assert res_id == 123
    assert is_company is False
    print("✓ Sender exclusion and email deduplication verified!")

    print("\nALL SHARE NOTIFICATION EMAIL TESTS PASSED! 🎉")

if __name__ == "__main__":
    run_tests()
