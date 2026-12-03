# JASID

JASID is a personal job application tracker and job-ad archive. Save the company,
role, and original listing so you can bring up the responsibilities,
qualifications, pay, and benefits when a recruiter contacts you.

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
.venv/bin/python -m uvicorn jasid.web.app:app --host 127.0.0.1 --port 8000
```

On Windows, use `py -3 -m venv .venv` and replace `.venv/bin/python` with
`.venv\Scripts\python.exe`.

Open [JASID](http://127.0.0.1:8000), select **Add application**, and paste the
original listing into **Original job ad**. Search by company or role to reopen
it later. Use **Edit application** to update the status, your notes, or the ad.
You can save an application even if you no longer have the listing.

JASID saves records to `~/.jasid/applications.sqlite3` by default. Set
`JASID_DB_PATH` to use a different database file. Keep the server bound to
loopback: it is a single-user local app, not a hosted service. The manual
tracker works offline after installation and does not connect to Gmail.

## Develop the interface

Keep FastAPI running on port 8000. In a second terminal, run
`npm --prefix frontend run dev` and open [the Vite server](http://127.0.0.1:5173).
Vite forwards `/api` to FastAPI. For normal use, build the interface and use
the FastAPI address so only one server needs to run. If FastAPI was started
before the React build existed, restart it to switch from the HTML fallback.

## Tests

```bash
.venv/bin/python -m pip install -e '.[test]'
.venv/bin/python -m unittest discover -s tests -v
npm --prefix frontend run typecheck
```
