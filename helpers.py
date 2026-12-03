"""Small helper functions used across the site.

Nothing in here talks to the database. Keeping these functions separate
makes them easy to read and easy to test.
"""

import re
import secrets
from datetime import date, datetime, timedelta, timezone
from functools import wraps
from urllib.parse import urlencode

from flask import current_app, g, redirect, render_template, request, session


# ---------------------------------------------------------------------------
# Dates
# ---------------------------------------------------------------------------

def today():
    """Today's date. Tests can pin it with app.config["TODAY"]."""
    return current_app.config.get("TODAY") or date.today()


def parse_date(text):
    """Turn "2027-02-15" into a date, or return None if it is blank/bad."""
    try:
        return date.fromisoformat((text or "").strip())
    except ValueError:
        return None


def pretty_date(day):
    """Format a date like "Feb 15, 2027" (works on every operating system)."""
    return f"{day.strftime('%b')} {day.day}, {day.year}"


def deadline_info(opportunity):
    """Describe an opportunity's deadline for display.

    Returns a dict with:
        state: "closed", "soon" (within 14 days), "open", or "rolling"
        label: the date as text, e.g. "Feb 15, 2027 (est.)"
        relative: e.g. "in 19 days", "today", "closed"
    """
    deadline = parse_date(opportunity.get("deadline"))

    if deadline is None:
        label = opportunity.get("deadline_note") or "See website"
        return {"state": "rolling", "label": label, "relative": "",
                "days": None}

    days = (deadline - today()).days
    label = pretty_date(deadline)
    if opportunity.get("deadline_estimated"):
        label += " (est.)"

    if days < 0:
        state, relative = "closed", "closed"
    elif days == 0:
        state, relative = "soon", "today"
    elif days == 1:
        state, relative = "soon", "tomorrow"
    elif days <= 14:
        state, relative = "soon", f"in {days} days"
    else:
        state, relative = "open", f"in {days} days"

    return {"state": state, "label": label, "relative": relative,
            "days": days}


# ---------------------------------------------------------------------------
# Words
# ---------------------------------------------------------------------------

def word_count(text):
    """Count words the same way static/wordcount.js does: split on spaces."""
    return len((text or "").split())


def parse_prompt_lines(text):
    """Turn pasted text into a list of (prompt_text, word_limit) pairs.

    One prompt per line. A word limit is picked up from either style:
        Describe a time you led a team. | 250
        Describe a time you led a team. (250 words)
    """
    prompts = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line:
            continue

        limit = None
        match = re.search(r"\|\s*(\d{1,4})\s*$", line)
        if match is None:
            match = re.search(r"\(?\b(\d{2,4})\s*words?\b\)?\s*$", line,
                              re.IGNORECASE)
            # Here we keep the words in the prompt text; only the limit
            # is extracted.
            if match:
                limit = int(match.group(1))
        else:
            limit = int(match.group(1))
            line = line[:match.start()].strip()

        if line:
            prompts.append((line[:2000], limit))
    return prompts


def format_prompts(prompts):
    """The reverse of parse_prompt_lines, for filling a text box."""
    lines = []
    for prompt in prompts:
        if prompt["word_limit"]:
            lines.append(f"{prompt['prompt_text']} | {prompt['word_limit']}")
        else:
            lines.append(prompt["prompt_text"])
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Login and security
# ---------------------------------------------------------------------------

def apology(message, code=400):
    """Show an error page, like the CS50 Finance helper of the same name."""
    return render_template("apology.html", top=code, bottom=message), code


def login_required(view):
    """Redirect to the login page if nobody is logged in."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if g.user is None:
            return redirect("/login?next=" + request.path)
        return view(*args, **kwargs)
    return wrapper


def admin_required(view):
    """Only let administrators through."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if g.user is None:
            return redirect("/login?next=" + request.path)
        if not g.user["is_admin"]:
            return apology("Administrators only", 403)
        return view(*args, **kwargs)
    return wrapper


def safe_next(target, fallback="/"):
    """Only follow redirects that stay on this site (blocks open redirects)."""
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return fallback


def csrf_token():
    """A secret per-session value that every form must send back.

    It stops other websites from submitting forms on a logged-in student's
    behalf (a "cross-site request forgery").
    """
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_hex(16)
    return session["csrf_token"]


def csrf_ok():
    """True if the request carries the right token (form field or header)."""
    sent = (request.form.get("csrf_token")
            or request.headers.get("X-CSRF-Token", ""))
    expected = session.get("csrf_token", "")
    # An empty expected token means the visitor never loaded a page first.
    # Without this check, "" would match "" and let the request through.
    return bool(expected) and secrets.compare_digest(sent, expected)


# ---------------------------------------------------------------------------
# Calendar files (.ics)
# ---------------------------------------------------------------------------

def ics_escape(text):
    """Escape characters that have special meaning in .ics files."""
    return (str(text).replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\r\n", "\\n").replace("\n", "\\n"))


def fold_line(line):
    """Wrap long lines at 75 bytes, as the .ics format requires."""
    raw = line.encode("utf-8")
    if len(raw) <= 75:
        return line

    pieces = []
    while raw:
        size = 75 if not pieces else 74  # continuation lines start with " "
        chunk = raw[:size]
        # Do not cut a multi-byte character in half.
        while True:
            try:
                text = chunk.decode("utf-8")
                break
            except UnicodeDecodeError:
                chunk = chunk[:-1]
        pieces.append(text)
        raw = raw[len(chunk):]
    return "\r\n ".join(pieces)


def make_event(uid, title, day, description="", url=""):
    """Build one all-day calendar event with two reminders.

    Reminders fire 7 days and 1 day before the deadline.
    """
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    next_day = day + timedelta(days=1)  # all-day events end the next day
    lines = [
        "BEGIN:VEVENT",
        f"UID:{uid}@aetherstar",
        f"DTSTAMP:{stamp}",
        f"DTSTART;VALUE=DATE:{day:%Y%m%d}",
        f"DTEND;VALUE=DATE:{next_day:%Y%m%d}",
        f"SUMMARY:{ics_escape(title)}",
    ]
    if description:
        lines.append(f"DESCRIPTION:{ics_escape(description)}")
    if url:
        lines.append(f"URL:{url}")
    for trigger, text in (("-P7D", "One week left"), ("-P1D", "Due tomorrow")):
        lines += [
            "BEGIN:VALARM",
            "ACTION:DISPLAY",
            f"DESCRIPTION:{ics_escape(text)}",
            f"TRIGGER:{trigger}",
            "END:VALARM",
        ]
    lines.append("END:VEVENT")
    return lines


def make_calendar(events, name="Aetherstar deadlines"):
    """Wrap events (lists of lines from make_event) into a full .ics file."""
    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Aetherstar//Deadlines//EN",
        "CALSCALE:GREGORIAN",
        f"X-WR-CALNAME:{ics_escape(name)}",
    ]
    for event in events:
        lines += event
    lines.append("END:VCALENDAR")
    return "\r\n".join(fold_line(line) for line in lines) + "\r\n"


def google_calendar_url(title, day, details=""):
    """A link that opens Google Calendar with the event filled in."""
    dates = f"{day:%Y%m%d}/{day + timedelta(days=1):%Y%m%d}"
    query = urlencode({"action": "TEMPLATE", "text": title, "dates": dates,
                       "details": details})
    return "https://calendar.google.com/calendar/render?" + query


# ---------------------------------------------------------------------------
# Decoration
# ---------------------------------------------------------------------------

DIFFICULTY_NAMES = {1: "Foundational", 2: "Intermediate", 3: "Selective"}

# Each subject gets a small constellation on its tile. Points sit on a
# 100 x 100 grid; each pair in "lines" joins two points by position.
CONSTELLATIONS = {
    "mathematics": {
        "points": [(10, 72), (30, 42), (52, 58), (76, 22), (90, 46)],
        "lines": [(0, 1), (1, 2), (2, 3), (3, 4)]},
    "physics": {
        "points": [(18, 32), (50, 14), (82, 34), (68, 72), (30, 78)],
        "lines": [(0, 1), (1, 2), (2, 3), (3, 4), (4, 0)]},
    "chemistry": {
        "points": [(26, 24), (62, 20), (86, 50), (62, 80), (26, 76), (10, 50)],
        "lines": [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 0)]},
    "biology": {
        "points": [(16, 18), (44, 34), (16, 50), (44, 66), (16, 84), (80, 50)],
        "lines": [(0, 1), (1, 2), (2, 3), (3, 4), (3, 5)]},
    "computer-science": {
        "points": [(14, 20), (50, 20), (86, 20), (50, 56), (14, 86), (86, 86)],
        "lines": [(0, 1), (1, 2), (1, 3), (3, 4), (3, 5)]},
    "economics": {
        "points": [(10, 82), (32, 60), (52, 66), (72, 36), (90, 14)],
        "lines": [(0, 1), (1, 2), (2, 3), (3, 4)]},
    "writing-language": {
        "points": [(14, 76), (34, 40), (56, 62), (80, 24), (88, 72)],
        "lines": [(0, 1), (1, 2), (2, 3), (2, 4)]},
    "interdisciplinary": {
        "points": [(50, 8), (60, 38), (92, 44), (66, 62), (76, 92), (50, 74),
                   (24, 92), (34, 62), (8, 44), (40, 38)],
        "lines": [(i, (i + 1) % 10) for i in range(10)]},
}
