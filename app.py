#!/usr/bin/env python3
"""
Job Tracker Agent — entry point.

Run it with:

    python3 app.py

Then open http://127.0.0.1:8000 in your browser.

Options:
    python3 app.py --port 8080            use a different port
    python3 app.py --db my_jobs.db        use a different database file
    python3 app.py --demo                 add clearly-fake example data
                                          (only if the database is empty)
"""

import argparse

from job_tracker.db import JobTrackerDB
from job_tracker.server import serve


def add_demo_data(db):
    """Fake example companies only — never real applications or people."""
    if db.list_applications():
        print("Database already has applications; skipping demo data.")
        return
    db.create_application("Acme Corp", role="Test Automation Engineer",
                          status="Applied")
    db.create_application("Globex", role="QA Engineer", status="Saved")
    db.create_application("Initech", role="SDET", status="Interview")
    db.log_call("Acme Corp", caller="Example Recruiter",
                notes="screening call, awaiting feedback")
    db.create_follow_up("Acme Corp", task="Chase screening feedback")
    print("Added fake demo data (Acme Corp, Globex, Initech).")


def main():
    parser = argparse.ArgumentParser(description="Job Tracker Agent")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--db", default="job_tracker.db",
                        help="SQLite database file (created if missing)")
    parser.add_argument("--demo", action="store_true",
                        help="seed fake example data if the database is empty")
    args = parser.parse_args()

    db = JobTrackerDB(args.db)
    if args.demo:
        add_demo_data(db)
    serve(db, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
