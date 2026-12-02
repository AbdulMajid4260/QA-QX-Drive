import os
from unittest import skipUnless
from unittest.mock import patch
from django.test import LiveServerTestCase, override_settings
from drive.models import Account, Profile
from drive.sync import sync_page
from tests.fake_drive import DemoDrive
from tests.test_office import ADMIN,CODE,PW


@skipUnless(os.environ.get("Qx_BROWSER_TEST")=="1","Set Qx_BROWSER_TEST=1 to run Chromium.")
@override_settings(OFFICE_ADMIN=ADMIN,SETUP_CODE=CODE)
class PortalBrowserTests(LiveServerTestCase):
    def test_manager_publishes_and_employee_reads(self):
        from playwright.sync_api import sync_playwright,expect
        self.enterContext(patch("drive.providers.GoogleDrive",DemoDrive))
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.environ.get("Qx_BROWSER_BIN") or None,args=["--no-sandbox"])
            try:
                mgr=browser.new_page()
                def register(pg,email,code):
                    pg.goto(self.live_server_url)
                    pg.get_by_role("button",name="Have an invitation? Register").click()
                    pg.get_by_label("Email address").fill(email)
                    pg.get_by_label("Qx-Drive password").fill(PW)
                    pg.get_by_label("Invitation or manager setup code").fill(code)
                    pg.locator('form button.primary').click()
                    pg.get_by_role("button",name="Skip tour").click()
                register(mgr,ADMIN,CODE)
                from concurrent.futures import ThreadPoolExecutor
                from django.db import connections
                def seed_admin_drive():
                    try:
                        admin=Profile.objects.select_related("user").get().user
                        account=Account.objects.create(owner=admin,subject="google:browser",name="Office",email=ADMIN)
                        drive=DemoDrive(account)
                        drive.seed()
                        while sync_page(account,drive):
                            pass
                    finally:
                        connections.close_all()
                with ThreadPoolExecutor(max_workers=1) as pool:
                    pool.submit(seed_admin_drive).result()
                mgr.reload()
                mgr.get_by_role("link",name="People").click()
                mgr.get_by_label("Invite an employee").fill("browser@user.test")
                mgr.get_by_role("button",name="Create invitation").click()
                expect(mgr.locator("code")).to_be_visible()
                emp=browser.new_page()
                register(emp,"browser@user.test",mgr.locator("code").inner_text())
                expect(emp.get_by_role("link",name="Drive sources")).to_have_count(0)
                mgr.get_by_role("link",name="Drive sources").click()
                row=mgr.locator(".row").filter(has_text="Project brief.pdf")
                row.get_by_role("button",name="Manage").click()
                mgr.locator("fieldset select").select_option("selected")
                mgr.get_by_label("browser@user.test").check()
                mgr.get_by_role("button",name="Apply library access").click()
                expect(mgr.locator("fieldset")).to_have_count(0)
                emp.reload()
                emp.get_by_role("link",name="Project brief.pdf",exact=False).click()
                expect(emp.locator("canvas")).to_be_visible()
                expect(emp.get_by_text("Page 1 of 1")).to_be_visible()
                emp.get_by_role("link",name="Back to library").click()
                expect(emp.get_by_text("● Previously viewed")).to_be_visible()
                emp.get_by_role("link",name="Support tickets").click()
                emp.get_by_label("Describe your question or issue").fill("Where is the recording?")
                emp.get_by_role("button",name="Raise ticket").click()
                expect(emp.get_by_role("heading",name="Where is the recording?")).to_be_visible()
            finally:
                browser.close()
