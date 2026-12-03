# JASID

JASID is a personal job application tracker and job-ad archive. Save the company,
role, and original listing so you can bring up the responsibilities,
qualifications, pay, and benefits when a recruiter contacts you.

The first usable version will let you add and search applications manually.
Optional read-only Gmail import is planned to pick up application confirmations
and recruitment updates. Job descriptions come from the listings you save,
not from assumptions about what an email contains.

This repository currently contains only the Python project structure. Nothing
connects to Gmail or stores application records yet.

## Local checks

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```
