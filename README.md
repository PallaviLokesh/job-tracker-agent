# Job Tracker Agent

A small personal agent for tracking a job search: which jobs were applied
for, what stage each one is at, who called and what they said, and which
follow-ups are due.

You can use it two ways:

1. **Talk to the agent** in plain English:
   - `applied to Acme Corp for Test Automation Engineer`
   - `recruiter Sarah from Acme Corp called about an interview`
   - `follow up with Acme Corp tomorrow`
   - `move Acme Corp to interview`
2. **Use the forms** — Add application / Log a call — and move jobs through
   the pipeline: **Saved → Applied → In Process → Interview → Offer / Rejected**.

It runs entirely on your own computer. No account, no cloud, no pip installs:
it uses only the Python 3 standard library.

## Architecture

```
  Browser (static/index.html + app.js)
      |  fetch() calls with JSON
      v
  Python web server  (job_tracker/server.py, http.server)
      |                         |
      v                         v
  Agent module              Database layer
  (job_tracker/agent.py)    (job_tracker/db.py)
  plain English -> action   all SQL lives here
      |                         |
      +------------+------------+
                   v
          SQLite database file
             (job_tracker.db)
```

- The **browser** is plain HTML/CSS/vanilla JavaScript — no framework.
- The **server** serves that page and a small JSON API (`/api/data`,
  `/api/applications`, `/api/calls`, `/api/follow-ups`, `/api/agent`).
- The **agent** parses a sentence into a structured intent
  (`{"intent": "applied", "company": ..., "role": ...}`) and then executes it.
- The **database layer** is the only code that writes SQL.

## Tech choices and why

| Choice | Why |
|---|---|
| Python 3, standard library only | Nothing to install; runs anywhere Python does; easy to read and explain. |
| `http.server` instead of Flask/Django | A single-user local tool doesn't need a framework. Fewer moving parts. |
| SQLite (via `sqlite3`) | Built into Python; the whole database is one file that's easy to back up or delete. |
| Vanilla HTML/CSS/JS | No build step, no npm; open the page and it works. |
| Rule-based (regex) command parser | Predictable, free, offline, and unit-testable. The parser is a clean seam: an LLM could replace it later and return the same intent dictionary, with no other code changing. |
| `unittest` | Also standard library; as a test automation engineer, the tests are part of the point. |

Trade-offs, honestly: the parser only understands the sentence shapes it was
taught (it says so when it doesn't understand, rather than guessing), and
`http.server` is not meant for public internet hosting — this is a local tool.

## How to run it locally

You need Python 3.9 or newer. Check with:

```bash
python3 --version
```

Then, from this project folder:

```bash
cd job-tracker-agent

# (optional) run the tests first — 30 tests, should all pass
python3 -m unittest discover -s tests -v

# start the app (add --demo the first time for fake example data)
python3 app.py --demo
```

Open **http://127.0.0.1:8000** in your browser.

- Stop the server with `Ctrl+C` in the terminal.
- Your data is stored in `job_tracker.db` in this folder. Delete that file to
  start again from empty. (It's in `.gitignore`, so it never gets committed.)
- Other options: `python3 app.py --port 8080`, `python3 app.py --db my_jobs.db`.

> On Windows, use `python` instead of `python3` if `python3` isn't recognised.

## Project structure

```
job-tracker-agent/
├── app.py                  Entry point: parses --port/--db/--demo, starts server
├── job_tracker/
│   ├── __init__.py         Marks job_tracker as a Python package
│   ├── db.py               SQLite layer: applications, calls, follow-ups (all SQL)
│   ├── agent.py            Plain-English parser (parse_command) + executor (JobAgent)
│   └── server.py           http.server web server + JSON API routes
├── static/
│   ├── index.html          The page: agent box, pipeline, forms, call log
│   ├── styles.css          Plain CSS styling
│   └── app.js              Vanilla JS: fetch() the API, render the pipeline
├── tests/
│   ├── test_agent.py       Parser + agent behaviour tests
│   └── test_db.py          Database layer tests (in-memory SQLite)
├── README.md               This file
├── INTERVIEW_GUIDE.md      How to explain this project in an interview
└── .gitignore              Keeps the database file and caches out of git
```

## Private GitHub repository

This project is stored in the private GitHub repository
[`PallaviLokesh/job-tracker-agent`](https://github.com/PallaviLokesh/job-tracker-agent).

To clone it on another computer:

```bash
git clone https://github.com/PallaviLokesh/job-tracker-agent.git
cd job-tracker-agent
python3 -m unittest discover -s tests -v
python3 app.py --demo
```

After making changes, publish them with:

```bash
git add .
git commit -m "Describe what changed"
git push
```

Your `job_tracker.db` file is gitignored, so your real applications and call
notes stay on your machine and are never pushed.

## Ideas for extending it

- Replace the regex parser with an LLM call that returns the same intent JSON.
- Email/calendar integration: auto-log recruiter emails, create follow-up reminders.
- A weekly summary: applications sent, response rate, stages reached.
- Export to CSV for sharing progress.
