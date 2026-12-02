# Qx-Drive Office

Qx-Drive Office is a single-company resource portal with two workspaces. The manager owns the connected Google Drives and decides who can see each publication. Employees register with an invitation and a Qx-Drive password. Google Drive supplies the files. PostgreSQL stores accounts, encrypted OAuth tokens, accepted file metadata, audiences, tasks, notifications, view history and support tickets.

## Run on Windows with Docker Desktop

1. Extract the ZIP into a new folder. Open the folder containing `compose.yaml` in VS Code or Antigravity. Keep the older Phase 2 project in its original folder.
2. In Google Cloud, enable the Google Drive API. In **Google Auth Platform → Clients**, edit a **Web application** client and add the exact authorized redirect URI below. You can keep the previous URI alongside it.

   ```text
   http://127.0.0.1:8100/auth/callback
   ```

   For a Google OAuth project in Testing, list each Google account the manager intends to connect under **Audience → Test users**. Employees completing Qx-Drive registration do not use Google OAuth.

3. In the IDE PowerShell terminal run the following commands. Setup asks for the Google web client ID, matching client secret and your official email. It creates a private local `.env` and random database, encryption, session and manager setup secrets. Keep that file local.

   ```powershell
   py -3.12 scripts/setup.py
   docker compose up --build -d
   docker compose ps -a
   (Invoke-RestMethod 'http://127.0.0.1:8100/readyz').status
   ```

   The database should be healthy, migrate should exit with code 0, and web and worker should run. The readiness response should be `ok`. For a startup failure use `docker compose logs --tail=80 migrate web worker`. Redact callback query strings and secrets before sharing logs.

4. Visit **http://127.0.0.1:8100**. Choose **Have an invitation? Register**. Enter your official email and a new Qx-Drive password of at least 12 characters. For the manager setup code use the value of `Qx_ADMIN_SETUP_CODE` in your local `.env`, excluding its surrounding quotes. The setup code is only valid for the configured official email. Step through the manager tour.
5. Open **Drive sources → Connect a Google Drive**. Select your official account and approve the Google Drive permission. After the redirect, open **Drive sources**. The worker indexes the source in pages. Use **Sync now** to advance it immediately. Large Drives can take several cycles. Connect additional accounts here as needed.
6. Open **People**, enter your personal email and click **Create invitation**. Deliver the one-use code privately to that mailbox. The code expires after 48 hours. Issuing a replacement invalidates the previous code.
7. In a **separate browser profile or InPrivate window**, visit the same Qx-Drive address, register with the personal email, invitation code and a separate password, then complete the employee tour. The employee library can initially be empty.
8. Back in the manager window, open **Drive sources → Manage** on a file or a folder. Choose **All employees** or **Selected employees**, tick the personal account if needed, then click **Apply library access**. A folder publication applies to its currently accepted contents. Employees see changes on refresh or the next 30-second poll.
9. In the employee window open the resource. The file opens in a full-page viewer. Return to the library to see its viewed highlight. Open **Notifications** for the publication notice. Use **Copy Qx-Drive link**, Email, WhatsApp or Teams to share the portal link. The recipient must sign in and have access. To send bytes, use **Share file** on a supporting browser or attach the downloaded file manually.

For repeat starts use `docker compose up -d`. Use `docker compose stop` to stop. This project uses the Compose project name `qx-drive`, an independent PostgreSQL volume, its own session cookies and host port 8100. It starts with an empty company library. The old Phase 2 application used a different account model.

## Manager and employee acceptance walkthrough

| Test | Expected result |
| --- | --- |
| Manager opens Sources and creates/uploads a folder | Its contents enter the manager workspace. Publishing selects the employee audience. |
| Manager publishes a course folder to employees 5, 9 and 13 | Each selected employee can browse and download those resources. Other employees receive no course notice. |
| Manager opens Assign tasks | Select recipients, a due time and optional published course material. Each selected employee must already have access to the linked material. Completion appears in the manager's assigned-task list. |
| A source receives an external file or incoming share after initial indexing | Manager sees a pending review. Decline leaves the accepted workspace alone. Accept applies the audience shown on screen. Existing grants can be retained; new items go company-wide when that option is selected. |
| Manager republishes an item as Manager only | Existing employee links and subsequent content requests lose access. A previously downloaded copy remains with its recipient. |
| Employee forwards a targeted Qx-Drive link | A signed-out recipient signs in first. An employee outside the selected audience gets an unavailable resource. |
| Employee opens a PDF, image, notes or recording | The reader uses the manager-authorized server connection. PDF, selected raster image formats, text and JSON render in the portal. Supported audio/video formats stream with HTTP range requests. Google Docs, Sheets, Slides and Drawings request a PDF export. Other types offer download. |
| Employee raises a question in Support tickets | The manager can read it and reply. The author sees the reply. Other employees cannot read that ticket. |
| Users create sticky notes or personal tasks | Each account sees its own entries. The manager's directory shows email, joined date, and recent activity. The application stores salted password hashes. |

**Folder audience behavior.** Publishing an entire folder applies the chosen audience to every currently accepted descendant, including files with earlier individual grants. Reassign a child after publishing the folder if it needs a different audience. A subsequent external addition enters manager review. A folder ZIP includes only the requesting user's authorized children.

**Content behavior.** The index records accepted metadata. Opening a published resource retrieves its current Drive bytes and checks Drive permissions. It does not retain historical file revisions. Large recordings stream without loading the whole file into the React application. Desktop browser codec support determines which recordings play inline. Download and folder archive limits are 128 MiB and 500 entries. Direct preview of non-streamed binary files is capped in the UI at 64 MiB. Text previews display the first 256 KiB.

## Architecture and source map

| Area | Implementation |
| --- | --- |
| React, Vite | `frontend/src/main.jsx` renders role-aware navigation, the catalogue, format filters, tours and viewed highlights. `Sources.jsx`, `Personal.jsx` and `Viewer.jsx` implement manager operations, personal tools and the reader. |
| Session and authorization | `drive/office.py`, `drive/office_access.py`, `config/urls.py`. Employee login uses Django password authentication and database sessions. Only the configured manager with the staff flag can initiate or complete Drive OAuth or call source management APIs. |
| Data source | `drive/identity.py` handles OAuth state, nonce, PKCE, identity validation and encrypted server-side tokens. `drive/providers/google.py` calls the Drive API. `drive/sync.py` records observed and accepted metadata separately. |
| Access and content | `Resource.company` or matching `Resource.recipients` grants access. The server checks it for listings, file bytes, previews, media ranges and folders. Manager source operations also require account ownership. |
| PostgreSQL | Django auth users, sessions, invitations, linked accounts, resources and recipients, tasks, notes, tickets, bulletins, recent views, review decisions and source-operation audit records. Schema changes are recorded under `drive/migrations/`. |
| Worker | `python manage.py desk_worker` updates reminders and polls for source changes. Run one worker per deployment. |
| Integrations | Google Drive API and Google OAuth for source accounts. Messaging links use the recipient's chosen app. The project requires no Groq key or MCP server. |

## Hosting after approval

The ZIP runs the full application locally. The intended public topology is a **Vercel frontend**, a **container host** for the Django web service and persistent worker, and **managed PostgreSQL**. Vercel does not run this Compose stack. Use sibling HTTPS domains you own, for example `office.company.com` and `api.company.com`, so browser session cookies work with SameSite=Lax.

1. On the container host, build the included Dockerfile. Configure the production environment from `.env.example`. Set `Qx_ENV=production`, `Qx_ORIGIN=https://api.company.com`, `Qx_PORTAL_ORIGIN=https://office.company.com`, manager email and setup code, strong application secrets and the managed PostgreSQL connection. Use the database provider's CA and certificate verification settings. Keep encryption and signing keys stable across replicas and restarts.
2. Run `python manage.py migrate --noinput` as a release job. Start the web service with the default image entry point and a separate continuously running process from that image with `python manage.py desk_worker`. Terminate TLS on a trusted ingress. Restrict direct origin access as appropriate.
3. Register the exact HTTPS API callback in Google Cloud. Only an administrator connects to Google. For an external production client using the full Drive scope, check Google's restricted-scope verification and security-assessment requirements before launch. Publishing a consent screen alone does not establish production approval.
4. On Vercel, choose `frontend` as project root, Vite as framework, Node 22.12 or newer, `npm run build` as the build command and `dist` as output. Set the public build variable `VITE_API_ORIGIN=https://api.company.com`. Attach the frontend custom domain. `frontend/vercel.json` maps bundled asset paths. The browser calls the API directly, including for uploads and media. Only the API/worker receive secrets.
5. Before releasing client data, run the acceptance walkthrough with the real hosting domains. Test a forwarded restricted link in another browser, a seek in a real course recording, a revoked grant, a backup restore, and target concurrent viewers. The project includes no measured production traffic capacity.

Google setup and provider references:

- [Google Cloud OAuth clients](https://console.cloud.google.com/auth/clients)
- [Google Drive API library](https://console.cloud.google.com/apis/library/drive.googleapis.com)
- [Drive authorization scopes](https://developers.google.com/workspace/drive/api/guides/api-specific-auth)
- [Drive downloads and exports](https://developers.google.com/workspace/drive/api/guides/manage-downloads)
- [Vite on Vercel](https://vercel.com/docs/frameworks/frontend/vite)
- [Docker deployments and Vercel](https://vercel.com/kb/guide/does-vercel-support-docker-deployments)

## Development and tests

Copy the production source into your organization's private version-control repository. Commit the migrations and dependency locks. The example environment file is safe to commit; local secrets, client JSON, build outputs and node_modules are ignored.

The Docker build compiles React automatically. For non-Docker frontend development, use Node 22.12+ or Node 24 and run `npm ci` and `npm run build` in `frontend`; copy `dist` contents to `drive/static/portal` for a single-origin Django run. Python requires 3.12. Install `requirements.txt` with `--require-hashes`. The optional browser suite also needs `requirements-browser.txt` and a Playwright Chromium installation.

Run tests against a **separate PostgreSQL test instance** with a role allowed to create a temporary test database. Configure the same Qx_DB_* variables there. CI creates an isolated PostgreSQL instance, builds the frontend, installs Chromium and runs `python manage.py test tests` with `Qx_BROWSER_TEST=1`. OAuth and Drive responses in automated tests use local fixtures. Docker's least-privilege application role does not need permission to create databases in production. For a clean installation with real accounts, follow the two-browser walkthrough above.
