# Interview Guide — Explaining the Job Tracker Project

## Honest framing (read this first)

You directed and designed this project with AI assistance: you defined the
problem and the features, reviewed the result, and you can explain the
architecture, the tech choices, and the trade-offs. That is a legitimate and
increasingly normal way to build software — but do **not** claim you
hand-wrote every line unaided. If asked directly, say something like:

> "I built it with an AI coding assistant. I specified what it should do,
> chose the constraints — Python standard library only, SQLite, no
> frameworks — and I reviewed and tested the code. I can walk you through
> how each part works."

Interviewers respect that far more than a claim that falls apart under one
follow-up question. The goal of this guide is that you genuinely understand
the project well enough to answer those follow-ups.

Before an interview, actually run it once (`python3 app.py --demo`), type a
few agent commands, and run the tests
(`python3 -m unittest discover -s tests -v`). Being able to demo it live,
even briefly, is worth more than any script.

---

## The 60-second version

> "I built a small agent called Job Tracker to manage a job search. The
> problem was keeping track of what's been applied for, what stage each
> application is at, who called, and what follow-ups are due — spreadsheets
> get messy fast.
>
> It's a Python application using only the standard library. There's a small
> web UI, a JSON API, and an agent module that understands plain-English
> commands — for example, 'applied to Acme Corp for Test Automation
> Engineer', or 'recruiter Sarah from Acme Corp called about an interview' —
> and turns them into actions. Data is stored in SQLite.
>
> Applications move through a pipeline: Saved, Applied, In Process,
> Interview, Offer or Rejected. Logging a call automatically moves an
> application to In Process, and follow-ups that are due show up in a
> 'Today's focus' list.
>
> As a test automation engineer, I wrote unit tests for the command parser
> and the database layer — 30 tests, all passing — because the parser is
> exactly the kind of thing that breaks silently."

---

## The 3-minute version

**The problem (30 seconds).**
During an active job search you're juggling many applications, recruiter
calls, and follow-ups. If you don't track them, you forget who called, miss
follow-ups, or apply twice to the same role. I wanted something faster than
a spreadsheet — ideally, just tell it what happened in a sentence.

**What it does (60 seconds).**
- Track applications through a pipeline: Saved → Applied → In Process →
  Interview → Offer / Rejected.
- Log recruiter calls: who called, from which company, when, and what was said.
- Follow-ups with due dates; anything due today or overdue appears in a
  "Today's focus" section.
- Two ways to use it: forms in the web UI, or plain-English commands to the
  agent, like "follow up with Acme Corp tomorrow".

**How it's built (60 seconds).**
- **Python 3, standard library only** — no pip installs, so it runs anywhere.
- **Web layer:** Python's built-in `http.server` serves a plain
  HTML/CSS/vanilla-JS page and a small JSON API. The page uses `fetch()`
  to call the API and re-render.
- **Agent layer:** `parse_command()` uses regular expressions to turn a
  sentence into a structured intent — for example
  `{"intent": "log_call", "caller": "Sarah", "company": "Acme Corp"}` — and
  `JobAgent` executes that intent against the database. Keeping parsing and
  execution separate means each can be tested on its own.
- **Data layer:** SQLite via the built-in `sqlite3` module. Three tables —
  applications, calls, follow_ups. All SQL lives in one module (`db.py`);
  nothing else talks to the database directly.
- **Tests:** `unittest` tests for the parser and the database layer,
  using an in-memory SQLite database so they're fast and isolated.

**Decisions and trade-offs (30 seconds).**
- I deliberately chose boring, dependency-free tech: it's a single-user
  local tool, so a framework and a hosted database would be over-engineering.
- The parser is rule-based rather than LLM-based: predictable, free, works
  offline, and easy to test. The limitation is it only understands sentence
  shapes it was taught — and it says so instead of guessing. The design
  leaves a clean seam: an LLM could replace the parser later and return the
  same intent structure, with no other code changing.
- Next steps would be email/calendar integration and a weekly summary of
  response rates.

---

## Likely questions, with honest answers

**"Why not use Flask / React / a real database?"**
Because of the constraints I set: single user, runs locally, zero installs.
`http.server` + vanilla JS + SQLite is enough, and fewer dependencies means
fewer things to break. If it needed multiple users or public hosting, I'd
move to Flask/FastAPI and Postgres — the layering (UI / API / agent / DB)
means only the server and DB modules would change much.

**"How does the agent understand English? Is it an LLM?"**
No — it's a rule-based parser using regular expressions. It matches known
patterns like "applied to X for Y" and "recruiter NAME from X called about Z"
and extracts the pieces into a structured intent. I chose that for
predictability and testability. The interface is designed so an LLM could
replace the parser later: it would just need to return the same intent
dictionary.

**"What happens if it doesn't understand a command?"**
It returns an "unknown" intent and a helpful message with examples, rather
than guessing and corrupting data. That behaviour is covered by a test.

**"How did you test it?"**
Unit tests with `unittest`: parser tests for each command shape and edge
cases (missing role, unknown command, relative dates like "tomorrow" and
"in 3 days" using a fixed injected date so tests are deterministic), and
database tests against in-memory SQLite — create/update/delete, status
validation, follow-ups due logic. 30 tests. I also smoke-tested the running
server's API endpoints with curl.

**"How is the data stored? What if two requests hit it at once?"**
One SQLite file, three tables. The server is threaded
(`ThreadingHTTPServer`) and the DB connection allows cross-thread use. For a
single user that's fine; SQLite serialises writes. At real scale I'd use a
connection pool and a client-server database.

**"What was the hardest / most interesting part?"**
Making the parser forgiving without being wrong: e.g. keeping the user's
capitalisation for company names while matching case-insensitively, handling
"follow up … tomorrow / in 3 days / on 2026-12-20", and making "applied to X"
update an existing saved application instead of creating a duplicate. Also
the small workflow touches, like a logged call automatically moving an
application to "In Process".

**"Did you write this yourself?"**
Honestly: I directed it with an AI assistant. I defined the requirements and
constraints, reviewed the code, ran and extended the tests, and I can explain
every module. *(Then offer to walk through the code — and do it. Pick
`agent.py`'s `parse_command` or `db.py`; you know these from this guide.)*

**"How would you extend it?"**
LLM-based parsing for free-form commands; ingest recruiter emails to auto-log
calls; calendar reminders for follow-ups; analytics (response rate by stage);
authentication and hosting if it became multi-user.

**"Where is the code?"**
In a private GitHub repository; happy to share access or demo it running
locally. *(Only say this once you've actually pushed it — see the README's
GitHub section. Until then: "It's a local git repo; I'm pushing it to a
private GitHub repo.")*

---

## One-page cheat sheet

- **Language:** Python 3, standard library only (no pip installs)
- **Web:** `http.server` + HTML/CSS/vanilla JS, JSON API, `fetch()`
- **Agent:** regex parser → intent dict → executor (`job_tracker/agent.py`)
- **Storage:** SQLite, 3 tables — applications, calls, follow_ups (`db.py`)
- **Pipeline:** Saved → Applied → In Process → Interview → Offer / Rejected
- **Tests:** `unittest`, 30 tests, in-memory DB, deterministic dates
- **Run:** `python3 app.py --demo` → http://127.0.0.1:8000
- **Key design point:** parser is a seam — an LLM could replace it later
- **Honest line:** "I designed and directed it with AI assistance, reviewed
  and tested it, and I can explain how it works."
