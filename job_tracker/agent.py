"""
The "agent" module: turns plain-English commands into tracker actions.

How it works
------------
1. `parse_command(text)` looks at the sentence and returns a structured
   dictionary, e.g.:

       "applied to Acme Corp for Test Automation Engineer"
       -> {"intent": "applied", "company": "Acme Corp",
           "role": "Test Automation Engineer"}

2. `JobAgent.handle(text)` takes that dictionary and performs the action
   on the database (create the application, log the call, ...), then
   returns a short human-readable confirmation.

The parser is deliberately rule-based (regular expressions). That makes it
predictable, free to run, and easy to unit-test — good properties for a
personal tool. The design point to mention in an interview: `parse_command`
is a clean seam. A large language model (LLM) could later replace the
regexes and return the same dictionary shape, and nothing else in the
project would need to change.

Supported commands (examples)
-----------------------------
- "applied to Acme Corp for Test Automation Engineer"
- "save Globex for QA Engineer"            (adds it as Saved)
- "recruiter Sarah from Acme Corp called about an interview"
- "Sarah from Acme Corp called about the next steps"
- "follow up with Acme Corp tomorrow"
- "follow up with Acme Corp in 3 days"
- "follow up with Acme Corp on 2026-12-20"
- "move Acme Corp to interview"
- "interview with Acme Corp"
- "offer from Acme Corp"
- "rejected by Acme Corp"
- "list applications" / "what is due?"
"""

import re
from datetime import date, timedelta

# Map words a person might type to the canonical pipeline status.
STATUS_WORDS = {
    "saved": "Saved",
    "applied": "Applied",
    "in process": "In Process",
    "in progress": "In Process",
    "processing": "In Process",
    "screening": "In Process",
    "interview": "Interview",
    "interviewing": "Interview",
    "offer": "Offer",
    "rejected": "Rejected",
    "rejection": "Rejected",
}


def _clean(text):
    """Trim punctuation/extra spaces from a captured phrase."""
    return re.sub(r"\s+", " ", (text or "").strip(" .,!")).strip()


def _title_company(text):
    """Keep the user's capitalisation, just cleaned up."""
    return _clean(text)


def _parse_due_date(text, today):
    """Find a due date in the text: today / tomorrow / in N days / YYYY-MM-DD."""
    text = text.lower()
    m = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text)
    if m:
        return m.group(1)
    m = re.search(r"\bin (\d+) days?\b", text)
    if m:
        return (today + timedelta(days=int(m.group(1)))).isoformat()
    if "tomorrow" in text:
        return (today + timedelta(days=1)).isoformat()
    if "next week" in text:
        return (today + timedelta(days=7)).isoformat()
    return today.isoformat()  # default: today


def parse_command(text, today=None):
    """
    Parse one plain-English command into a structured dict.

    Returns {"intent": "unknown", "raw": text} if nothing matches, so the
    caller can ask the user to rephrase instead of guessing.
    """
    if today is None:
        today = date.today()
    raw = (text or "").strip()
    low = raw.lower().strip(" .!")

    if not low:
        return {"intent": "unknown", "raw": raw}

    # --- questions -----------------------------------------------------
    if low in ("list applications", "show applications", "list jobs",
               "show jobs", "what have i applied for"):
        return {"intent": "list_applications", "raw": raw}
    if low in ("what is due", "what's due", "follow ups", "follow-ups",
               "what do i need to follow up"):
        return {"intent": "list_due", "raw": raw}

    # --- follow up with X [when] ---------------------------------------
    m = re.match(r"follow[ -]?up with (.+?)(?:\s+(?:today|tomorrow|next week|"
                 r"in \d+ days?|on \d{4}-\d{2}-\d{2}))?$", low)
    if m:
        # Recover the company's original capitalisation from the raw text.
        company = _title_company(raw[m.start(1):m.end(1)])
        return {"intent": "follow_up", "company": company,
                "due_date": _parse_due_date(low, today), "raw": raw}

    # --- recruiter / person called --------------------------------------
    # "recruiter Sarah from Acme Corp called about an interview"
    m = re.match(r"(?:recruiter\s+)?([a-z][a-z' -]*?)\s+from\s+(.+?)\s+called"
                 r"(?:\s+about\s+(.+))?$", low)
    if m and m.group(1) not in ("i", "we", "someone"):
        return {"intent": "log_call",
                "caller": _clean(raw[m.start(1):m.end(1)]).title(),
                "company": _title_company(raw[m.start(2):m.end(2)]),
                "notes": _clean(m.group(3) or ""), "raw": raw}
    # "call from Sarah at Acme Corp about next steps"
    m = re.match(r"call from\s+([a-z][a-z' -]*?)\s+(?:at|from)\s+(.+?)"
                 r"(?:\s+about\s+(.+))?$", low)
    if m:
        return {"intent": "log_call",
                "caller": _clean(raw[m.start(1):m.end(1)]).title(),
                "company": _title_company(raw[m.start(2):m.end(2)]),
                "notes": _clean(m.group(3) or ""), "raw": raw}
    # "Acme Corp called about an interview" (no named caller)
    m = re.match(r"(.+?)\s+called(?:\s+about\s+(.+))?$", low)
    if m and m.group(1) not in ("i", "we", "someone", "they"):
        return {"intent": "log_call", "caller": "",
                "company": _title_company(raw[m.start(1):m.end(1)]),
                "notes": _clean(m.group(2) or ""), "raw": raw}

    # --- applied / save --------------------------------------------------
    m = re.match(r"(?:i\s+)?applied\s+(?:to|for|at)\s+(.+?)(?:\s+for\s+(.+))?$", low)
    if m:
        return {"intent": "applied",
                "company": _title_company(raw[m.start(1):m.end(1)]),
                "role": _clean(raw[m.start(2):m.end(2)]) if m.group(2) else "",
                "raw": raw}
    m = re.match(r"(?:save|add)(?:\s+application)?\s+(.+?)(?:\s+for\s+(.+))?$", low)
    if m:
        return {"intent": "save",
                "company": _title_company(raw[m.start(1):m.end(1)]),
                "role": _clean(raw[m.start(2):m.end(2)]) if m.group(2) else "",
                "raw": raw}

    # --- status changes --------------------------------------------------
    m = re.match(r"move\s+(.+?)\s+to\s+(.+)$", low)
    if m and _clean(m.group(2)) in STATUS_WORDS:
        return {"intent": "set_status",
                "company": _title_company(raw[m.start(1):m.end(1)]),
                "status": STATUS_WORDS[_clean(m.group(2))], "raw": raw}
    m = re.match(r"interview\s+(?:with|at)\s+(.+)$", low)
    if m:
        return {"intent": "set_status",
                "company": _title_company(raw[m.start(1):m.end(1)]),
                "status": "Interview", "raw": raw}
    m = re.match(r"(?:got\s+an?\s+)?offer\s+from\s+(.+)$", low)
    if m:
        return {"intent": "set_status",
                "company": _title_company(raw[m.start(1):m.end(1)]),
                "status": "Offer", "raw": raw}
    m = re.match(r"rejected\s+by\s+(.+)$", low)
    if m:
        return {"intent": "set_status",
                "company": _title_company(raw[m.start(1):m.end(1)]),
                "status": "Rejected", "raw": raw}

    return {"intent": "unknown", "raw": raw}


class JobAgent:
    """Executes parsed commands against a JobTrackerDB."""

    def __init__(self, db):
        self.db = db

    def handle(self, text, today=None):
        """Run one command; always returns {"ok": bool, "message": str, ...}."""
        parsed = parse_command(text, today=today)
        intent = parsed["intent"]

        if intent in ("applied", "save"):
            status = "Applied" if intent == "applied" else "Saved"
            existing = self.db.find_application_by_company(parsed["company"])
            if existing:
                app = self.db.update_application_status(existing["id"], status)
                verb = "Updated"
            else:
                app = self.db.create_application(
                    parsed["company"], role=parsed.get("role", ""), status=status)
                verb = "Added"
            role = f" for {app['role']}" if app["role"] else ""
            return {"ok": True, "parsed": parsed, "application": app,
                    "message": f"{verb} {app['company']}{role} — status: {status}."}

        if intent == "log_call":
            call = self.db.log_call(parsed["company"], caller=parsed["caller"],
                                    notes=parsed["notes"])
            who = parsed["caller"] or "Someone"
            about = f" about {parsed['notes']}" if parsed["notes"] else ""
            # A call usually means the application is moving, so nudge a
            # Saved/Applied application into "In Process".
            app = self.db.find_application_by_company(parsed["company"])
            if app and app["status"] in ("Saved", "Applied"):
                self.db.update_application_status(app["id"], "In Process")
            return {"ok": True, "parsed": parsed, "call": call,
                    "message": f"Logged call: {who} from {parsed['company']}{about}."}

        if intent == "follow_up":
            fu = self.db.create_follow_up(parsed["company"],
                                          due_date=parsed["due_date"])
            return {"ok": True, "parsed": parsed, "follow_up": fu,
                    "message": f"Follow-up with {parsed['company']} "
                               f"due {parsed['due_date']}."}

        if intent == "set_status":
            app = self.db.find_application_by_company(parsed["company"])
            if not app:
                # Be helpful rather than failing: create it at that status.
                app = self.db.create_application(parsed["company"],
                                                 status=parsed["status"])
            else:
                app = self.db.update_application_status(app["id"],
                                                        parsed["status"])
            return {"ok": True, "parsed": parsed, "application": app,
                    "message": f"{app['company']} is now: {parsed['status']}."}

        if intent == "list_applications":
            apps = self.db.list_applications()
            if not apps:
                msg = "No applications tracked yet."
            else:
                msg = "; ".join(f"{a['company']} ({a['status']})" for a in apps)
            return {"ok": True, "parsed": parsed, "applications": apps,
                    "message": msg}

        if intent == "list_due":
            due = self.db.follow_ups_due()
            if not due:
                msg = "Nothing due today. "
            else:
                msg = "Due: " + "; ".join(
                    f"{f['company']} ({f['due_date']})" for f in due)
            return {"ok": True, "parsed": parsed, "due_follow_ups": due,
                    "message": msg.strip()}

        return {"ok": False, "parsed": parsed,
                "message": "Sorry, I didn't understand that. Try: "
                           "'applied to Acme Corp for QA Engineer', "
                           "'recruiter Sarah from Acme Corp called about an "
                           "interview', or 'follow up with Acme Corp tomorrow'."}
