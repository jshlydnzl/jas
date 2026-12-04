"""SQLite storage for JAS's local application notebook."""

import json
import sqlite3
from contextlib import closing
from hashlib import sha256
from pathlib import Path


def revision(row: sqlite3.Row) -> str:
    return '"' + sha256(json.dumps(tuple(row)).encode()).hexdigest() + '"'


class ApplicationStore:
    def __init__(self, path: Path):
        self.path = path

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        db.create_function("casefold", 1, str.casefold, deterministic=True)
        return db

    def initialize(self) -> None:
        self.path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with closing(self._connect()) as db, db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS applications (
                    id INTEGER PRIMARY KEY,
                    company TEXT NOT NULL,
                    role TEXT NOT NULL,
                    applied_on TEXT NOT NULL,
                    status TEXT NOT NULL,
                    posting_url TEXT NOT NULL,
                    job_ad TEXT NOT NULL,
                    notes TEXT NOT NULL
                )
            """)

    def search(self, query: str) -> list[sqlite3.Row]:
        with closing(self._connect()) as db:
            return db.execute("""
                SELECT id, company, role, applied_on, status FROM applications
                WHERE instr(casefold(company), :query) > 0
                   OR instr(casefold(role), :query) > 0
                ORDER BY applied_on DESC, id DESC
            """, {"query": query.casefold()}).fetchall()

    def get(self, application_id: int) -> sqlite3.Row | None:
        with closing(self._connect()) as db:
            return db.execute(
                "SELECT * FROM applications WHERE id = ?", (application_id,)
            ).fetchone()

    def add(self, values: dict[str, str]) -> int:
        with closing(self._connect()) as db, db:
            cursor = db.execute("""
                INSERT INTO applications
                    (company, role, applied_on, status, posting_url, job_ad, notes)
                VALUES (:company, :role, :applied_on, :status, :posting_url, :job_ad, :notes)
            """, values)
            assert cursor.lastrowid is not None
            return cursor.lastrowid

    def update(self, application_id: int, values: dict[str, str]) -> bool:
        with closing(self._connect()) as db, db:
            return db.execute("""
                UPDATE applications
                SET company = :company, role = :role, applied_on = :applied_on,
                    status = :status, posting_url = :posting_url, job_ad = :job_ad, notes = :notes
                WHERE id = :id
            """, {**values, "id": application_id}).rowcount == 1

    def delete(self, application_id: int, expected_revision: str) -> bool | None:
        with closing(self._connect()) as db, db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute(
                "SELECT * FROM applications WHERE id = ?", (application_id,)
            ).fetchone()
            if row is None:
                return None
            if revision(row) != expected_revision:
                return False
            db.execute("DELETE FROM applications WHERE id = ?", (application_id,))
            return True
