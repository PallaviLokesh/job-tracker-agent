"""
Database layer for Job Tracker.

Why SQLite?
- It is built into Python (the `sqlite3` module), so there is nothing to install.
- The whole database is one file (job_tracker.db), which is easy to back up,
  delete, or inspect.
- It is more than fast enough for one person's job search.

This module is the ONLY place that talks to the database. The web server and
the agent both call these methods instead of writing SQL themselves. That
keeps the SQL in one place and makes this layer easy to unit-test.
"""

import sqlite3
from datetime import date, datetime, timezone

# The pipeline stages an application can be in, in order.
STATUSES = ["Saved", "Applied", "In Process", "Interview", "Offer", "Rejected"]


def _now_iso():
    """Current UTC time as an ISO-8601 string, e.g. 2026-12-11T09:30:00+00:00."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class JobTrackerDB:
    """Small wrapper around a SQLite database file (or ':memory:' for tests)."""

    def __init__(self, path="job_tracker.db"):
        self.path = path
        # check_same_thread=False: the web server handles requests in threads,
        # so the connection must be usable from more than one thread.
        self.conn = sqlite3.connect(path, check_same_thread=False)
        # Rows come back as dict-like objects, so we can use row["company"].
        self.conn.row_factory = sqlite3.Row
        self._create_tables()

    def close(self):
        self.conn.close()

    def _create_tables(self):
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS applications (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                company     TEXT NOT NULL,
                role        TEXT NOT NULL DEFAULT '',
                status      TEXT NOT NULL DEFAULT 'Saved',
                notes       TEXT NOT NULL DEFAULT '',
                created_at  TEXT NOT NULL,
                updated_at  TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS calls (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                application_id  INTEGER REFERENCES applications(id),
                company         TEXT NOT NULL,
                caller          TEXT NOT NULL DEFAULT '',
                notes           TEXT NOT NULL DEFAULT '',
                called_at       TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS follow_ups (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                application_id  INTEGER REFERENCES applications(id),
                company         TEXT NOT NULL,
                task            TEXT NOT NULL DEFAULT 'Follow up',
                due_date        TEXT NOT NULL,   -- YYYY-MM-DD
                done            INTEGER NOT NULL DEFAULT 0,
                created_at      TEXT NOT NULL
            );
            """
        )
        self.conn.commit()

    # ------------------------------------------------------------------
    # Applications
    # ------------------------------------------------------------------
    def create_application(self, company, role="", status="Saved", notes=""):
        company = (company or "").strip()
        if not company:
            raise ValueError("company is required")
        if status not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}, got {status!r}")
        now = _now_iso()
        cur = self.conn.execute(
            "INSERT INTO applications (company, role, status, notes, created_at, updated_at)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (company, role.strip(), status, notes.strip(), now, now),
        )
        self.conn.commit()
        return self.get_application(cur.lastrowid)

    def get_application(self, application_id):
        row = self.conn.execute(
            "SELECT * FROM applications WHERE id = ?", (application_id,)
        ).fetchone()
        return dict(row) if row else None

    def list_applications(self):
        rows = self.conn.execute(
            "SELECT * FROM applications ORDER BY updated_at DESC, id DESC"
        ).fetchall()
        return [dict(r) for r in rows]

    def find_application_by_company(self, company):
        """Case-insensitive match on company name; newest match wins."""
        row = self.conn.execute(
            "SELECT * FROM applications WHERE lower(company) = lower(?)"
            " ORDER BY id DESC LIMIT 1",
            ((company or "").strip(),),
        ).fetchone()
        return dict(row) if row else None

    def update_application_status(self, application_id, status):
        if status not in STATUSES:
            raise ValueError(f"status must be one of {STATUSES}, got {status!r}")
        cur = self.conn.execute(
            "UPDATE applications SET status = ?, updated_at = ? WHERE id = ?",
            (status, _now_iso(), application_id),
        )
        self.conn.commit()
        if cur.rowcount == 0:
            return None
        return self.get_application(application_id)

    def delete_application(self, application_id):
        cur = self.conn.execute(
            "DELETE FROM applications WHERE id = ?", (application_id,)
        )
        self.conn.commit()
        return cur.rowcount > 0

    # ------------------------------------------------------------------
    # Calls
    # ------------------------------------------------------------------
    def log_call(self, company, caller="", notes="", application_id=None):
        company = (company or "").strip()
        if not company:
            raise ValueError("company is required")
        if application_id is None:
            match = self.find_application_by_company(company)
            application_id = match["id"] if match else None
        cur = self.conn.execute(
            "INSERT INTO calls (application_id, company, caller, notes, called_at)"
            " VALUES (?, ?, ?, ?, ?)",
            (application_id, company, caller.strip(), notes.strip(), _now_iso()),
        )
        self.conn.commit()
        row = self.conn.execute(
            "SELECT * FROM calls WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        return dict(row)

    def list_calls(self):
        rows = self.conn.execute(
            "SELECT * FROM calls ORDER BY called_at DESC, id DESC"
        ).fetchall()
        return [dict(r) for r in rows]

    # ------------------------------------------------------------------
    # Follow-ups
    # ------------------------------------------------------------------
    def create_follow_up(self, company, task="Follow up", due_date=None,
                         application_id=None):
        company = (company or "").strip()
        if not company:
            raise ValueError("company is required")
        if due_date is None:
            due_date = date.today().isoformat()
        # Validate the date format early so bad data never reaches the DB.
        date.fromisoformat(due_date)  # raises ValueError if not YYYY-MM-DD
        if application_id is None:
            match = self.find_application_by_company(company)
            application_id = match["id"] if match else None
        cur = self.conn.execute(
            "INSERT INTO follow_ups"
            " (application_id, company, task, due_date, done, created_at)"
            " VALUES (?, ?, ?, ?, 0, ?)",
            (application_id, company, task.strip() or "Follow up",
             due_date, _now_iso()),
        )
        self.conn.commit()
        row = self.conn.execute(
            "SELECT * FROM follow_ups WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        return dict(row)

    def list_follow_ups(self, include_done=False):
        sql = "SELECT * FROM follow_ups"
        if not include_done:
            sql += " WHERE done = 0"
        sql += " ORDER BY due_date ASC, id ASC"
        return [dict(r) for r in self.conn.execute(sql).fetchall()]

    def follow_ups_due(self, on_or_before=None):
        """Open follow-ups due today or earlier — the 'Today's Focus' list."""
        if on_or_before is None:
            on_or_before = date.today().isoformat()
        rows = self.conn.execute(
            "SELECT * FROM follow_ups WHERE done = 0 AND due_date <= ?"
            " ORDER BY due_date ASC, id ASC",
            (on_or_before,),
        ).fetchall()
        return [dict(r) for r in rows]

    def complete_follow_up(self, follow_up_id):
        cur = self.conn.execute(
            "UPDATE follow_ups SET done = 1 WHERE id = ?", (follow_up_id,)
        )
        self.conn.commit()
        return cur.rowcount > 0

    # ------------------------------------------------------------------
    def get_all_data(self):
        """Everything the web UI needs, in one call."""
        return {
            "statuses": STATUSES,
            "applications": self.list_applications(),
            "calls": self.list_calls(),
            "follow_ups": self.list_follow_ups(),
            "due_follow_ups": self.follow_ups_due(),
        }
