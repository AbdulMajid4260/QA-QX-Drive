import os
from concurrent.futures import ThreadPoolExecutor
from unittest import skipUnless
from unittest.mock import patch

from django.db import connections
from django.test import LiveServerTestCase

from drive.models import Account, EmailOTP, Profile
from drive.sync import sync_page
from tests.fake_drive import DemoDrive
from tests.test_office import ADMIN


def _latest_otp(email):
    def fetch():
        try:
            rec = EmailOTP.objects.filter(email__iexact=email, used=False).order_by("-id").first()
            return rec.otp if rec else ""
        finally:
            connections.close_all()

    with ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(fetch).result()


@skipUnless(os.environ.get("Qx_BROWSER_TEST") == "1", "Set Qx_BROWSER_TEST=1 to run Chromium.")
class PortalBrowserTests(LiveServerTestCase):
    def test_manager_publishes_and_employee_reads(self):
        from playwright.sync_api import expect, sync_playwright

        self.enterContext(patch("drive.providers.GoogleDrive", DemoDrive))
        with sync_playwright() as p:
            browser = p.chromium.launch(
                executable_path=os.environ.get("Qx_BROWSER_BIN") or None,
                args=["--no-sandbox"],
            )
            try:
                def register(pg, email, first_name, last_name):
                    pg.goto(self.live_server_url)
                    pg.get_by_role("button", name="Need an account? Register Now").click()
                    pg.get_by_label("First Name").fill(first_name)
                    pg.get_by_label("Last Name").fill(last_name)
                    pg.get_by_label("Email address").fill(email)
                    pg.get_by_role("button", name="Verify Email / Send OTP").click()
                    otp_input = pg.get_by_label("Enter 6-Digit OTP Code")
                    expect(otp_input).to_be_visible()
                    otp_code = _latest_otp(email)
                    self.assertTrue(otp_code)
                    otp_input.fill(otp_code)
                    pg.get_by_role("button", name="Complete Registration & Sign In").click()
                    pg.get_by_role("button", name="Skip tour").click()

                mgr = browser.new_page()
                register(mgr, ADMIN, "Abdul", "Admin")

                def seed_admin_drive():
                    try:
                        admin = Profile.objects.select_related("user").get(user__email__iexact=ADMIN).user
                        account = Account.objects.create(
                            owner=admin, subject="google:browser", name="Office", email=ADMIN
                        )
                        drive = DemoDrive(account)
                        drive.seed()
                        while sync_page(account, drive):
                            pass
                    finally:
                        connections.close_all()

                with ThreadPoolExecutor(max_workers=1) as pool:
                    pool.submit(seed_admin_drive).result()

                emp = browser.new_page()
                register(emp, "browser@user.test", "Browser", "Employee")
                expect(emp.get_by_role("link", name="Drive & Files")).to_have_count(0)

                # Verify /tools reveals Audience button for manager and publish Project brief.pdf to employee
                mgr.goto(self.live_server_url + "/#/files/tools")
                mgr.reload()
                row = mgr.locator(".item-row").filter(has_text="Project brief.pdf")
                expect(row).to_be_visible()
                row.get_by_role("button", name="Audience").click()
                mgr.get_by_text("Specific Employees Only").click()
                mgr.get_by_label("browser@user.test").check()
                mgr.get_by_role("button", name="Save & Apply Access").click()
                expect(mgr.locator(".modal-content")).to_have_count(0)

                emp.reload()
                emp.locator("a", has_text="Project brief.pdf").first.click()
                expect(emp.locator("canvas")).to_be_visible()
                expect(emp.get_by_text("/ 1")).to_be_visible()
                emp.locator('a[title="Back to Library"]').click()
                emp.reload()
                expect(emp.locator(".status-viewed").first).to_be_visible()

                emp.get_by_role("link", name="Submit Data & Tickets").click()
                emp.get_by_role("button", name="Report an Issue / Bug").click()
                emp.get_by_label("Issue Summary").fill("Where is the recording?")
                emp.get_by_label("Detailed Description of the Issue").fill(
                    "I cannot locate the training recording."
                )
                emp.get_by_role("button", name="Submit Issue Ticket").click()
                expect(emp.get_by_role("heading", name="Where is the recording?")).to_be_visible()
            finally:
                browser.close()
