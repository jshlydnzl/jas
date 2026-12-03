# JASID

JASID is a personal job application tracker and job-ad archive. Save the company,
role, and original listing so you can bring up the responsibilities,
qualifications, pay, and benefits when a recruiter contacts you.

## Run locally

With Python 3.11 or newer, run from the repository directory:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -e .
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

## Tests

```bash
.venv/bin/python -m pip install -e '.[test]'
.venv/bin/python -m unittest discover -s tests -v
```
