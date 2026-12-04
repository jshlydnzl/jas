# JAS — Job Application Stash

JAS is a personal job application tracker and job-ad archive. Save the company,
role, and original listing so you can bring up the responsibilities,
qualifications, pay, and benefits when a recruiter contacts you.
Applications are entered manually; JAS does not sync with email or job boards.

The interface uses React and TypeScript, built with Vite. The backend is
Python with FastAPI, and records are stored locally in SQLite.

## Run locally

Install Python 3.11+ and Node.js 20.19+ (20.x) or 22.12+. From the repository
directory:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e .
npm --prefix frontend ci
npm --prefix frontend run build
.venv/bin/python -m uvicorn jas.web.app:app --host 127.0.0.1 --port 8000 --no-access-log
```

On Windows, use `py -3 -m venv .venv` and replace `.venv/bin/python` with
`.venv\Scripts\python.exe`.

Open [JAS](http://127.0.0.1:8000) and sign in with the configured Google
account. Select **Add application** and paste the original listing into
**Original job ad**. Search by company or role to reopen it later. Use
**Edit application** to update the status, your notes, or the ad. You can
save an application even if you no longer have the listing.

JAS saves records to `~/.jas/applications.sqlite3` by default. Set
`JAS_DB_PATH` to use a different database file. Keep the server bound to
loopback: it is a single-user local app, not a hosted service. Google
sign-in requires internet access; tracking works offline during the local
session. A server restart or session expiry requires signing in again.

If you used the previous name, you can stop the server and move the entire
`~/.jasid` directory to `~/.jas`. JAS can still find an existing database in
the old location, and existing `JASID_*` environment settings still work.

## Set up Google sign-in

1. Create a project in [Google Cloud Console](https://console.cloud.google.com/)
   and configure **Google Auth Platform**. If the app is External and in
   Testing, add the workspace owner as a test user.
2. Create a **Web application** OAuth client and add the exact authorized
   redirect URI `http://127.0.0.1:8000/api/auth/callback`.
3. Save the downloaded client JSON as `~/.jas/google-oauth.json`. Put
   your Gmail or Google Workspace address on one line in
   `~/.jas/owner-email.txt`. If using `JAS_DB_PATH`, keep both files
   next to the database instead. On Linux and macOS use `chmod 600` on
   the client JSON. Keep both files out of git.
4. Restart FastAPI and select **Continue with Google** on the login page.
   Use the address from the owner file when Google asks you to choose an
   account.

Google is used only to verify your identity. JAS does not request Gmail
access, read your email, or keep Google tokens. Only the configured owner
can open the local workspace. Keep backend access logging off so the
short-lived authorization code in the callback URL isn't logged.

## Develop the interface

Keep FastAPI running on port 8000. In a second terminal, run
`npm --prefix frontend run dev` and open [the Vite server](http://127.0.0.1:5173).
Vite forwards `/api` to FastAPI. For normal use, build the interface and use
the FastAPI address so only one server needs to run. The default Google
callback returns to the built interface on port 8000. To stay on the Vite
address, also register `http://127.0.0.1:5173/api/auth/callback` and set
`JAS_GOOGLE_REDIRECT_URI` to that URL before starting FastAPI.

## Tests

```bash
.venv/bin/python -m pip install -e .
.venv/bin/python -m unittest discover -s tests -v
npm --prefix frontend run typecheck
```
