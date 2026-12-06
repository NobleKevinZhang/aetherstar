"""Aetherstar: one place to discover extracurricular opportunities.

This file holds the web routes (what each URL does). The heavier lifting
lives in small modules:

    db.py             talking to SQLite
    search.py         filtering opportunities
    opportunities.py  validating and saving opportunities
    assistant.py      the "Ask Aetherstar" chat
    helpers.py        dates, word counts, calendar files, login checks
    geo.py            states and distances

Run it with:   flask --app app run --debug
"""

import calendar as calendar_module
import os
import re
import secrets
import tempfile
from datetime import date, timedelta

from flask import (Flask, Response, flash, g, jsonify, redirect,
                   render_template, request, session, url_for)
from werkzeug.middleware.proxy_fix import ProxyFix
from werkzeug.security import check_password_hash, generate_password_hash

import assistant
import backup
import db
import opportunities as opps
from geo import STATES
from helpers import (CONSTELLATIONS, DIFFICULTY_NAMES, admin_required,
                     apology, csrf_ok, csrf_token, deadline_info,
                     google_calendar_url, login_required, make_calendar,
                     make_event, parse_date, parse_prompt_lines, pretty_date,
                     safe_next, today, word_count)
from search import filters_from_args, search_opportunities
from seed import ensure_database, upgrade_database

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

app = Flask(__name__)
os.makedirs(app.instance_path, exist_ok=True)

app.config["DATABASE"] = os.environ.get(
    "AETHERSTAR_DB", os.path.join(app.instance_path, "aetherstar.db"))
# Uploads up to 25 MB. CSV files and prompt files are tiny; the limit is this
# high so an admin can restore a database backup (see admin_restore).
app.config["MAX_CONTENT_LENGTH"] = 25 * 1024 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

# On a real server, set AETHERSTAR_PRODUCTION=1. Then login cookies are only
# sent over HTTPS, and Flask trusts the hosting proxy's headers so that
# generated links (like the calendar feed) use https:// and the real domain.
# Leave it unset on your own computer, where the site runs over plain http.
if os.environ.get("AETHERSTAR_PRODUCTION") == "1":
    app.config["SESSION_COOKIE_SECURE"] = True
    app.wsgi_app = ProxyFix(app.wsgi_app, x_proto=1, x_host=1)


def load_secret_key():
    """Find the key that signs login cookies, creating one on first run.

    Set AETHERSTAR_SECRET in production; otherwise we keep a random key in
    instance/secret_key so logins survive restarts.
    """
    if os.environ.get("AETHERSTAR_SECRET"):
        return os.environ["AETHERSTAR_SECRET"]
    path = os.path.join(app.instance_path, "secret_key")
    if not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as file:
            file.write(secrets.token_hex(32))
    with open(path, encoding="utf-8") as file:
        return file.read().strip()


app.config["SECRET_KEY"] = load_secret_key()
app.teardown_appcontext(db.close_connection)

with app.app_context():
    ensure_database()

APPLICATION_STATUSES = [
    ("planning", "Planning"), ("in-progress", "In progress"),
    ("submitted", "Submitted"), ("accepted", "Accepted"),
    ("declined", "Declined"),
]
MAX_RESPONSE_CHARS = 50000
RESULTS_PER_PAGE = 24


# ---------------------------------------------------------------------------
# Things every page needs
# ---------------------------------------------------------------------------

@app.before_request
def load_user_and_check_csrf():
    """Find the logged-in user, and reject forms without a valid token."""
    g.user = None
    user_id = session.get("user_id")
    if user_id:
        rows = db.execute("SELECT * FROM users WHERE id = ?", user_id)
        if rows:
            g.user = rows[0]
        else:
            session.clear()

    if request.method == "POST" and not csrf_ok():
        return apology("Your session expired. Go back, refresh, and try "
                       "again.", 400)


@app.after_request
def add_security_headers(response):
    """Basic hardening headers; also stop browsers caching private pages."""
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "same-origin"
    if g.get("user"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.context_processor
def inject_globals():
    """Variables available in every template."""
    return {
        "current_user": g.get("user"),
        "all_subjects": db.execute("SELECT * FROM subjects ORDER BY name"),
        "all_types": db.execute("SELECT * FROM types ORDER BY id"),
        "all_levels": db.execute("SELECT * FROM levels ORDER BY id"),
        "states": STATES,
        "difficulty_names": DIFFICULTY_NAMES,
        "constellations": CONSTELLATIONS,
        "application_statuses": APPLICATION_STATUSES,
        "csrf_token": csrf_token,
        "deadline_info": deadline_info,
        "today": today(),
    }


@app.template_global()
def with_params(**changes):
    """Rebuild the current URL with some query parameters changed.

    with_params(subject="biology") keeps every other filter in place.
    A value of None or "" removes that parameter. Changing any filter also
    drops "page", so a new search starts on page 1 (pass page= to keep it).
    """
    args = request.args.to_dict()
    if "page" not in changes:
        args.pop("page", None)
    for key, value in changes.items():
        if value in (None, ""):
            args.pop(key, None)
        else:
            args[key] = value
    return url_for(request.endpoint, **args)


def saved_ids():
    """The set of opportunity ids the logged-in user has bookmarked."""
    if g.user is None:
        return set()
    rows = db.execute("SELECT opportunity_id FROM saved WHERE user_id = ?",
                      g.user["id"])
    return {row["opportunity_id"] for row in rows}


def get_opportunity(opportunity_id):
    """Fetch one opportunity the current user is allowed to see."""
    rows = db.execute(
        "SELECT o.*, t.name AS type_name, t.slug AS type_slug "
        "FROM opportunities o JOIN types t ON t.id = o.type_id "
        "WHERE o.id = ?", opportunity_id)
    if not rows:
        return None
    opportunity = rows[0]
    if opportunity["status"] == "pending":
        mine = g.user and opportunity["submitted_by"] == g.user["id"]
        admin = g.user and g.user["is_admin"]
        if not (mine or admin):
            return None
    opportunity["subjects"] = db.execute(
        "SELECT s.slug, s.name FROM subjects s "
        "JOIN opportunity_subjects os ON os.subject_id = s.id "
        "WHERE os.opportunity_id = ? ORDER BY s.name", opportunity_id)
    opportunity["levels"] = db.execute(
        "SELECT l.slug, l.name FROM levels l "
        "JOIN opportunity_levels ol ON ol.level_id = l.id "
        "WHERE ol.opportunity_id = ? ORDER BY l.id", opportunity_id)
    return opportunity


def opportunity_event(opportunity):
    """Build a calendar event for an opportunity's deadline."""
    day = parse_date(opportunity["deadline"])
    description = f"{opportunity['organization']}\nApply: {opportunity['url']}"
    if opportunity["deadline_estimated"]:
        description += ("\nThis date is an estimate. Confirm it on the "
                        "program's website.")
    return make_event(f"opp-{opportunity['id']}",
                      f"Deadline: {opportunity['name']}", day, description,
                      opportunity["url"])


def ics_response(text, filename):
    """Send calendar text as a downloadable .ics file."""
    return Response(text, mimetype="text/calendar", headers={
        "Content-Disposition": f'inline; filename="{filename}"'})


# ---------------------------------------------------------------------------
# Discover (home page), search and filters
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    """Browse and search. Every control is a plain GET parameter."""
    filters = filters_from_args(request.args)
    everything = search_opportunities(**filters)

    # Show one page at a time. Out-of-range or invalid ?page= values are
    # nudged to the nearest real page instead of causing an error.
    pages = max(1, -(-len(everything) // RESULTS_PER_PAGE))
    try:
        page = int(request.args.get("page", 1))
    except ValueError:
        page = 1
    page = min(max(page, 1), pages)
    first = (page - 1) * RESULTS_PER_PAGE
    results = everything[first:first + RESULTS_PER_PAGE]
    paging = {"page": page, "pages": pages, "total": len(everything),
              "start": first + 1 if results else 0, "end": first + len(results)}

    # The counts on the subject tiles follow the chosen level, so "College"
    # shows how many college opportunities each subject has.
    count_sql = ("SELECT s.slug, COUNT(*) AS n FROM opportunity_subjects os "
                 "JOIN subjects s ON s.id = os.subject_id "
                 "JOIN opportunities o ON o.id = os.opportunity_id "
                 "WHERE o.status = 'approved'")
    count_params = []
    if filters["level"]:
        count_sql += (" AND o.id IN (SELECT ol.opportunity_id "
                      "FROM opportunity_levels ol JOIN levels l "
                      "ON l.id = ol.level_id WHERE l.slug = ?)")
        count_params.append(filters["level"])
    subject_counts = {row["slug"]: row["n"] for row in db.execute(
        count_sql + " GROUP BY s.slug", *count_params)}

    return render_template("index.html", results=results, filters=filters,
                           paging=paging, subject_counts=subject_counts,
                           saved=saved_ids(),
                           filtering=any(key != "page"
                                         for key in request.args))


@app.route("/opportunity/<int:opportunity_id>")
def opportunity(opportunity_id):
    """One opportunity in detail, with shared student experiences."""
    item = get_opportunity(opportunity_id)
    if item is None:
        return apology("Opportunity not found", 404)

    experiences = db.execute(
        "SELECT e.*, u.username FROM experiences e "
        "JOIN users u ON u.id = e.user_id WHERE e.opportunity_id = ? "
        "ORDER BY e.created_at DESC", opportunity_id)
    average = db.execute(
        "SELECT AVG(rating) AS average FROM experiences "
        "WHERE opportunity_id = ?", opportunity_id)[0]["average"]

    prompts = db.execute(
        "SELECT * FROM opportunity_prompts WHERE opportunity_id = ? "
        "ORDER BY position", opportunity_id)

    my_experience = None
    my_application = None
    if g.user:
        for experience in experiences:
            if experience["user_id"] == g.user["id"]:
                my_experience = experience
        rows = db.execute(
            "SELECT id FROM applications "
            "WHERE user_id = ? AND opportunity_id = ?",
            g.user["id"], opportunity_id)
        my_application = rows[0]["id"] if rows else None

    google_url = None
    deadline = parse_date(item["deadline"])
    if deadline:
        google_url = google_calendar_url(
            f"Deadline: {item['name']}", deadline,
            f"{item['organization']}\n{item['url']}")

    return render_template(
        "opportunity.html", item=item, experiences=experiences,
        average=average, prompts=prompts, my_experience=my_experience,
        my_application=my_application, google_url=google_url,
        saved=saved_ids())


@app.route("/opportunity/<int:opportunity_id>/save", methods=["POST"])
@login_required
def toggle_save(opportunity_id):
    """Bookmark or un-bookmark an opportunity."""
    if get_opportunity(opportunity_id) is None:
        return apology("Opportunity not found", 404)

    removed = db.execute(
        "DELETE FROM saved WHERE user_id = ? AND opportunity_id = ?",
        g.user["id"], opportunity_id)
    if not removed:
        db.execute("INSERT INTO saved (user_id, opportunity_id) "
                   "VALUES (?, ?)", g.user["id"], opportunity_id)
    return redirect(safe_next(request.form.get("next"),
                              url_for("opportunity",
                                      opportunity_id=opportunity_id)))


@app.route("/saved")
@login_required
def saved():
    """The opportunities this student bookmarked."""
    results = search_opportunities(saved_by=g.user["id"], show_closed=True)
    return render_template("saved.html", results=results, saved=saved_ids())


# ---------------------------------------------------------------------------
# Student experiences
# ---------------------------------------------------------------------------

@app.route("/opportunity/<int:opportunity_id>/experience", methods=["POST"])
@login_required
def share_experience(opportunity_id):
    """Add or update this student's review of an opportunity."""
    if get_opportunity(opportunity_id) is None:
        return apology("Opportunity not found", 404)

    try:
        rating = int(request.form.get("rating", ""))
    except ValueError:
        rating = 0
    body = request.form.get("body", "").strip()
    year_text = request.form.get("year", "").strip()
    year = int(year_text) if year_text.isdigit() else None

    if not 1 <= rating <= 5:
        return apology("Choose a rating from 1 to 5")
    if len(body) < 10 or len(body) > 3000:
        return apology("Write between 10 and 3000 characters")
    if year is not None and not 2000 <= year <= today().year + 1:
        return apology("That year does not look right")

    existing = db.execute(
        "SELECT id FROM experiences WHERE opportunity_id = ? AND user_id = ?",
        opportunity_id, g.user["id"])
    if existing:
        db.execute("UPDATE experiences SET rating = ?, year = ?, body = ? "
                   "WHERE id = ?", rating, year, body, existing[0]["id"])
    else:
        db.execute("INSERT INTO experiences "
                   "(opportunity_id, user_id, year, rating, body) "
                   "VALUES (?, ?, ?, ?, ?)",
                   opportunity_id, g.user["id"], year, rating, body)
    flash("Thanks for sharing your experience!", "success")
    return redirect(url_for("opportunity", opportunity_id=opportunity_id))


@app.route("/experience/<int:experience_id>/delete", methods=["POST"])
@login_required
def delete_experience(experience_id):
    """Delete an experience (its author or an admin only)."""
    rows = db.execute("SELECT * FROM experiences WHERE id = ?",
                      experience_id)
    if not rows:
        return apology("Not found", 404)
    if rows[0]["user_id"] != g.user["id"] and not g.user["is_admin"]:
        return apology("You can only delete your own experience", 403)
    db.execute("DELETE FROM experiences WHERE id = ?", experience_id)
    flash("Experience removed.", "success")
    return redirect(url_for("opportunity",
                            opportunity_id=rows[0]["opportunity_id"]))


# ---------------------------------------------------------------------------
# Calendar
# ---------------------------------------------------------------------------

@app.route("/calendar")
def calendar_view():
    """A month grid of deadlines, plus subscribe links."""
    try:
        year = int(request.args.get("year", today().year))
        month = int(request.args.get("month", today().month))
    except ValueError:
        year, month = today().year, today().month
    if not (1 <= month <= 12 and 2000 <= year <= 2100):
        year, month = today().year, today().month

    only_saved = request.args.get("saved") == "1" and g.user is not None
    first = date(year, month, 1)
    last = date(year, month, calendar_module.monthrange(year, month)[1])

    rows = search_opportunities(
        date_from=first, date_to=last, show_closed=True,
        saved_by=g.user["id"] if only_saved else None)
    by_day = {}
    for row in rows:
        by_day.setdefault(parse_date(row["deadline"]).day, []).append(row)

    # The student's own application deadlines show up too.
    my_by_day = {}
    if g.user:
        for row in db.execute(
                "SELECT id, title, deadline FROM applications "
                "WHERE user_id = ? AND deadline BETWEEN ? AND ?",
                g.user["id"], first.isoformat(), last.isoformat()):
            my_by_day.setdefault(parse_date(row["deadline"]).day,
                                 []).append(row)

    previous_month = first - timedelta(days=1)
    next_month = last + timedelta(days=1)
    weeks = calendar_module.Calendar(firstweekday=6).monthdayscalendar(
        year, month)

    upcoming = search_opportunities(
        date_from=today(), limit=8,
        saved_by=g.user["id"] if only_saved else None)

    feed_url = None
    if g.user:
        feed_url = url_for("feed", token=g.user["calendar_token"],
                           _external=True)

    return render_template(
        "calendar.html", weeks=weeks, by_day=by_day, my_by_day=my_by_day,
        year=year, month=month, month_name=first.strftime("%B"),
        previous_month=previous_month, next_month=next_month,
        only_saved=only_saved, upcoming=upcoming, feed_url=feed_url,
        webcal_url=(feed_url or "").replace("https://", "webcal://")
                                   .replace("http://", "webcal://"),
        is_this_month=(year == today().year and month == today().month))


@app.route("/calendar.ics")
def calendar_ics():
    """Download upcoming deadlines (honours the same filters as Discover)."""
    filters = filters_from_args(request.args)
    filters.pop("show_closed")
    saved_by = None
    if request.args.get("saved") == "1":
        if g.user is None:
            return redirect("/login?next=" + request.full_path)
        saved_by = g.user["id"]

    rows = search_opportunities(date_from=today(), saved_by=saved_by,
                                **filters)
    events = [opportunity_event(row) for row in rows]
    return ics_response(make_calendar(events), "aetherstar-deadlines.ics")


@app.route("/opportunity/<int:opportunity_id>.ics")
def opportunity_ics(opportunity_id):
    """Download one opportunity's deadline as a calendar event."""
    item = get_opportunity(opportunity_id)
    if item is None or not item["deadline"]:
        return apology("No deadline to add to a calendar", 404)
    return ics_response(make_calendar([opportunity_event(item)]),
                        f"aetherstar-{opportunity_id}.ics")


@app.route("/feed/<token>.ics")
def feed(token):
    """A private, always-current calendar a student can subscribe to.

    Calendar apps re-download this URL every few hours, so deadlines they
    save or edit here appear on their phone automatically.
    """
    rows = db.execute("SELECT * FROM users WHERE calendar_token = ?", token)
    if not rows:
        return apology("Calendar not found", 404)
    user = rows[0]

    cutoff = today() - timedelta(days=30)
    events = []
    for row in search_opportunities(saved_by=user["id"], date_from=cutoff):
        events.append(opportunity_event(row))
    for row in db.execute(
            "SELECT id, title, deadline FROM applications "
            "WHERE user_id = ? AND deadline >= ?",
            user["id"], cutoff.isoformat()):
        events.append(make_event(
            f"app-{row['id']}", f"Application due: {row['title']}",
            parse_date(row["deadline"]), "Your Aetherstar application"))
    name = f"{user['username']}'s Aetherstar deadlines"
    return ics_response(make_calendar(events, name), "aetherstar-feed.ics")


# ---------------------------------------------------------------------------
# Ask Aetherstar (chat assistant)
# ---------------------------------------------------------------------------

@app.route("/ask")
def ask():
    """The chat page. The conversation itself runs in static/ask.js."""
    return render_template("ask.html")


@app.route("/api/ask", methods=["POST"])
def api_ask():
    """Answer one chat message with JSON."""
    data = request.get_json(silent=True) or {}
    message = str(data.get("message", "")).strip()
    if not message or len(message) > 500:
        return jsonify({"error": "Ask a question up to 500 characters."}), 400

    # Keep only well-formed recent turns from the browser.
    history = []
    for turn in (data.get("history") or [])[-6:]:
        if (isinstance(turn, dict) and turn.get("role") in ("user",
                                                            "assistant")
                and isinstance(turn.get("content"), str)):
            history.append({"role": turn["role"],
                            "content": turn["content"][:1000]})

    grade = g.user["grade"] if g.user else None
    answer = assistant.respond(message, history, grade)

    results = []
    for row in answer["results"]:
        info = deadline_info(row)
        results.append({
            "id": row["id"], "name": row["name"],
            "organization": row["organization"], "type": row["type_name"],
            "deadline": info["label"],
            "url": url_for("opportunity", opportunity_id=row["id"]),
        })
    return jsonify({"reply": answer["reply"], "results": results,
                    "mode": answer["mode"]})


# ---------------------------------------------------------------------------
# Applications and the word counter
# ---------------------------------------------------------------------------

def get_application(application_id):
    """Fetch an application that belongs to the current user, else None."""
    rows = db.execute("SELECT * FROM applications "
                      "WHERE id = ? AND user_id = ?",
                      application_id, g.user["id"])
    return rows[0] if rows else None


@app.route("/applications")
@login_required
def applications():
    """All of this student's applications, with progress."""
    rows = db.execute(
        "SELECT a.*, o.name AS opportunity_name FROM applications a "
        "LEFT JOIN opportunities o ON o.id = a.opportunity_id "
        "WHERE a.user_id = ? "
        "ORDER BY a.deadline IS NULL, a.deadline, a.title", g.user["id"])

    for row in rows:
        prompts = db.execute("SELECT response FROM prompts "
                             "WHERE application_id = ?", row["id"])
        row["prompt_count"] = len(prompts)
        row["written"] = sum(1 for p in prompts if p["response"].strip())
        row["words"] = sum(word_count(p["response"]) for p in prompts)
        row["deadline_info"] = deadline_info(
            {"deadline": row["deadline"], "deadline_estimated": 0})

    choices = db.execute(
        "SELECT id, name FROM opportunities WHERE status = 'approved' "
        "ORDER BY name")
    return render_template("applications.html", applications=rows,
                           choices=choices)


@app.route("/applications/new", methods=["POST"])
@login_required
def new_application():
    """Start an application, loading the program's prompts automatically."""
    opportunity_id = request.form.get("opportunity_id", "")
    title = request.form.get("title", "").strip()[:150]
    deadline = parse_date(request.form.get("deadline", ""))

    prompts = []
    if opportunity_id:
        item = get_opportunity(int(opportunity_id)) \
            if opportunity_id.isdigit() else None
        if item is None:
            return apology("Opportunity not found", 404)

        existing = db.execute(
            "SELECT id FROM applications "
            "WHERE user_id = ? AND opportunity_id = ?",
            g.user["id"], item["id"])
        if existing:
            flash("You already have an application for this one.", "info")
            return redirect(url_for("application",
                                    application_id=existing[0]["id"]))

        title = title or f"{item['name']} application"
        deadline = deadline or parse_date(item["deadline"])
        prompts = [(row["prompt_text"], row["word_limit"])
                   for row in db.execute(
                       "SELECT prompt_text, word_limit "
                       "FROM opportunity_prompts WHERE opportunity_id = ? "
                       "ORDER BY position", item["id"])]
        opportunity_id = item["id"]
    else:
        if not title:
            return apology("Give your application a title")
        opportunity_id = None

    with db.transaction():
        application_id = db.execute(
            "INSERT INTO applications "
            "(user_id, opportunity_id, title, deadline) VALUES (?, ?, ?, ?)",
            g.user["id"], opportunity_id, title,
            deadline.isoformat() if deadline else None)
        for position, (text, limit) in enumerate(prompts, start=1):
            db.execute("INSERT INTO prompts "
                       "(application_id, position, prompt_text, word_limit) "
                       "VALUES (?, ?, ?, ?)",
                       application_id, position, text, limit)

    if prompts:
        flash(f"Loaded {len(prompts)} sample prompt"
              f"{'s' if len(prompts) != 1 else ''}. Compare them with the "
              "official application and edit as needed.", "info")
    return redirect(url_for("application", application_id=application_id))


@app.route("/applications/<int:application_id>")
@login_required
def application(application_id):
    """The editor for one application: details plus every prompt."""
    item = get_application(application_id)
    if item is None:
        return apology("Application not found", 404)

    prompts = db.execute("SELECT * FROM prompts WHERE application_id = ? "
                         "ORDER BY position", application_id)
    for prompt in prompts:
        prompt["words"] = word_count(prompt["response"])

    linked = None
    if item["opportunity_id"]:
        linked = get_opportunity(item["opportunity_id"])
    return render_template("application.html", item=item, prompts=prompts,
                           linked=linked)


@app.route("/applications/<int:application_id>/update", methods=["POST"])
@login_required
def update_application(application_id):
    """Save the title, status, deadline and notes."""
    if get_application(application_id) is None:
        return apology("Application not found", 404)

    title = request.form.get("title", "").strip()[:150]
    status = request.form.get("status", "")
    deadline = parse_date(request.form.get("deadline", ""))
    if not title:
        return apology("Title cannot be empty")
    if status not in dict(APPLICATION_STATUSES):
        return apology("Choose a valid status")

    db.execute("UPDATE applications SET title = ?, status = ?, "
               "deadline = ?, notes = ?, updated_at = CURRENT_TIMESTAMP "
               "WHERE id = ?", title, status,
               deadline.isoformat() if deadline else None,
               request.form.get("notes", "")[:5000], application_id)
    flash("Saved.", "success")
    return redirect(url_for("application", application_id=application_id))


@app.route("/applications/<int:application_id>/delete", methods=["POST"])
@login_required
def delete_application(application_id):
    """Delete an application and all of its drafts."""
    if get_application(application_id) is None:
        return apology("Application not found", 404)
    db.execute("DELETE FROM applications WHERE id = ?", application_id)
    flash("Application deleted.", "success")
    return redirect(url_for("applications"))


def next_position(application_id):
    """The position number for a new prompt at the end of the list."""
    row = db.execute("SELECT MAX(position) AS last FROM prompts "
                     "WHERE application_id = ?", application_id)[0]
    return (row["last"] or 0) + 1


@app.route("/applications/<int:application_id>/prompts", methods=["POST"])
@login_required
def add_prompt(application_id):
    """Add one prompt by hand."""
    if get_application(application_id) is None:
        return apology("Application not found", 404)

    text = request.form.get("prompt_text", "").strip()[:2000]
    limit_text = request.form.get("word_limit", "").strip()
    limit = int(limit_text) if limit_text.isdigit() else None
    if not text:
        return apology("Type the prompt first")
    if limit is not None and not 1 <= limit <= 10000:
        return apology("Word limit must be between 1 and 10000")

    db.execute("INSERT INTO prompts "
               "(application_id, position, prompt_text, word_limit) "
               "VALUES (?, ?, ?, ?)",
               application_id, next_position(application_id), text, limit)
    return redirect(url_for("application", application_id=application_id))


@app.route("/applications/<int:application_id>/import", methods=["POST"])
@login_required
def import_prompts(application_id):
    """Add many prompts at once from pasted text or an uploaded .txt file."""
    if get_application(application_id) is None:
        return apology("Application not found", 404)

    text = request.form.get("bulk_text", "")
    upload = request.files.get("file")
    if upload and upload.filename:
        if not upload.filename.lower().endswith((".txt", ".md")):
            return apology("Upload a .txt or .md file")
        text += "\n" + upload.read().decode("utf-8", errors="replace")

    prompts = parse_prompt_lines(text)[:50]
    if not prompts:
        return apology("No prompts found. Put one prompt on each line.")

    position = next_position(application_id)
    with db.transaction():
        for offset, (prompt, limit) in enumerate(prompts):
            db.execute("INSERT INTO prompts "
                       "(application_id, position, prompt_text, word_limit) "
                       "VALUES (?, ?, ?, ?)",
                       application_id, position + offset, prompt, limit)
    flash(f"Added {len(prompts)} prompt{'s' if len(prompts) != 1 else ''}.",
          "success")
    return redirect(url_for("application", application_id=application_id))


@app.route("/prompts/<int:prompt_id>/delete", methods=["POST"])
@login_required
def delete_prompt(prompt_id):
    """Remove one prompt (and its draft) from an application."""
    rows = db.execute(
        "SELECT p.application_id FROM prompts p "
        "JOIN applications a ON a.id = p.application_id "
        "WHERE p.id = ? AND a.user_id = ?", prompt_id, g.user["id"])
    if not rows:
        return apology("Prompt not found", 404)
    db.execute("DELETE FROM prompts WHERE id = ?", prompt_id)
    return redirect(url_for("application",
                            application_id=rows[0]["application_id"]))


@app.route("/api/prompts/<int:prompt_id>", methods=["POST"])
@login_required
def save_response(prompt_id):
    """Autosave a draft. Called by static/wordcount.js as the student types."""
    rows = db.execute(
        "SELECT p.* FROM prompts p JOIN applications a "
        "ON a.id = p.application_id WHERE p.id = ? AND a.user_id = ?",
        prompt_id, g.user["id"])
    if not rows:
        return jsonify({"error": "Prompt not found"}), 404

    data = request.get_json(silent=True) or {}
    response_text = str(data.get("response", ""))
    if len(response_text) > MAX_RESPONSE_CHARS:
        return jsonify({"error": "That response is too long to save."}), 400

    db.execute("UPDATE prompts SET response = ?, "
               "updated_at = CURRENT_TIMESTAMP WHERE id = ?",
               response_text, prompt_id)
    db.execute("UPDATE applications SET updated_at = CURRENT_TIMESTAMP "
               "WHERE id = ?", rows[0]["application_id"])

    words = word_count(response_text)
    limit = rows[0]["word_limit"]
    return jsonify({"words": words,
                    "over_limit": bool(limit and words > limit)})


# ---------------------------------------------------------------------------
# Sharing an opportunity (students) and managing the catalog (admins)
# ---------------------------------------------------------------------------

@app.route("/submit", methods=["GET", "POST"])
@login_required
def submit():
    """Students suggest an opportunity; an admin reviews it before it shows."""
    if request.method == "GET":
        return render_template("submit.html", form={}, errors=[])

    data, errors = opps.clean_opportunity(request.form)
    if errors:
        return render_template("submit.html", form=request.form,
                               errors=errors), 400

    is_admin = bool(g.user["is_admin"])
    opportunity_id = opps.save_opportunity(
        data, status="approved" if is_admin else "pending",
        submitted_by=g.user["id"])
    if is_admin:
        flash("Published.", "success")
        return redirect(url_for("opportunity", opportunity_id=opportunity_id))
    flash("Thanks! An admin will review your submission soon.", "success")
    return redirect(url_for("index"))


@app.route("/admin")
@admin_required
def admin():
    """The management dashboard: pending submissions and the full catalog."""
    search = request.args.get("q", "").strip()
    pending = db.execute(
        "SELECT o.*, u.username FROM opportunities o "
        "LEFT JOIN users u ON u.id = o.submitted_by "
        "WHERE o.status = 'pending' ORDER BY o.created_at")

    sql = ("SELECT o.id, o.name, o.organization, o.deadline, o.status, "
           "o.deadline_estimated, t.name AS type_name "
           "FROM opportunities o JOIN types t ON t.id = o.type_id ")
    params = []
    if search:
        sql += "WHERE o.name LIKE ? OR o.organization LIKE ? "
        params = [f"%{search}%", f"%{search}%"]
    rows = db.execute(sql + "ORDER BY o.name", *params)

    return render_template("admin.html", pending=pending, rows=rows,
                           search=search)


@app.route("/admin/opportunity/new", methods=["GET", "POST"])
@admin_required
def admin_new():
    """Add an opportunity directly."""
    if request.method == "GET":
        return render_template("opportunity_form.html", form={}, errors=[],
                               heading="Add an opportunity")

    data, errors = opps.clean_opportunity(request.form)
    if errors:
        return render_template("opportunity_form.html", form=request.form,
                               errors=errors,
                               heading="Add an opportunity"), 400
    opportunity_id = opps.save_opportunity(data, submitted_by=g.user["id"])
    flash("Opportunity added.", "success")
    return redirect(url_for("opportunity", opportunity_id=opportunity_id))


@app.route("/admin/opportunity/<int:opportunity_id>", methods=["GET", "POST"])
@admin_required
def admin_edit(opportunity_id):
    """Edit an opportunity."""
    current = opps.form_from_opportunity(opportunity_id)
    if current is None:
        return apology("Opportunity not found", 404)
    heading = f"Edit: {current['name']}"

    if request.method == "GET":
        return render_template("opportunity_form.html", form=current,
                               errors=[], heading=heading,
                               opportunity_id=opportunity_id)

    data, errors = opps.clean_opportunity(request.form)
    if errors:
        return render_template("opportunity_form.html", form=request.form,
                               errors=errors, heading=heading,
                               opportunity_id=opportunity_id), 400
    opps.save_opportunity(data, opportunity_id)
    flash("Changes saved.", "success")
    return redirect(url_for("opportunity", opportunity_id=opportunity_id))


@app.route("/admin/opportunity/<int:opportunity_id>/approve",
           methods=["POST"])
@admin_required
def admin_approve(opportunity_id):
    """Publish a pending student submission."""
    db.execute("UPDATE opportunities SET status = 'approved', "
               "updated_at = CURRENT_TIMESTAMP WHERE id = ?", opportunity_id)
    flash("Approved and published.", "success")
    return redirect(url_for("admin"))


@app.route("/admin/opportunity/<int:opportunity_id>/delete",
           methods=["POST"])
@admin_required
def admin_delete(opportunity_id):
    """Delete an opportunity (or reject a pending submission)."""
    db.execute("DELETE FROM opportunities WHERE id = ?", opportunity_id)
    flash("Deleted.", "success")
    return redirect(url_for("admin"))


@app.route("/admin/import", methods=["POST"])
@admin_required
def admin_import():
    """Bulk add or update opportunities from a CSV file."""
    upload = request.files.get("file")
    if not upload or not upload.filename.lower().endswith(".csv"):
        return apology("Upload a .csv file")

    text = upload.read().decode("utf-8-sig", errors="replace")
    created, updated, problems = opps.import_csv(text)
    flash(f"Import finished: {created} added, {updated} updated, "
          f"{len(problems)} skipped.", "success")
    for problem in problems[:5]:
        flash(problem, "error")
    return redirect(url_for("admin"))


@app.route("/admin/export.csv")
@admin_required
def admin_export():
    """Download the whole catalog as a CSV (a backup and an import template)."""
    return Response(opps.export_csv(), mimetype="text/csv", headers={
        "Content-Disposition": "attachment; filename=aetherstar.csv"})


@app.route("/admin/backup.db")
@admin_required
def admin_backup():
    """Download a full copy of the database, including accounts.

    Keep it private: it contains every student's password hash and drafts.
    """
    data = backup.make_backup(app.config["DATABASE"])
    return Response(data, mimetype="application/octet-stream", headers={
        "Content-Disposition": "attachment; filename="
                               f'"aetherstar-backup-{today().isoformat()}.db"'})


@app.route("/admin/restore", methods=["POST"])
@admin_required
def admin_restore():
    """Replace ALL site data with an uploaded backup file.

    Used to move to a new host, or to undo a mistake. Before anything is
    replaced, the current database is saved next to it as
    "<name>.before-restore".
    """
    if request.form.get("confirm", "").strip() != "RESTORE":
        return apology("Type RESTORE in the box to confirm.")
    upload = request.files.get("file")
    if not upload or not upload.filename:
        return apology("Choose a backup file first.")

    handle, path = tempfile.mkstemp(suffix=".db")
    os.close(handle)
    try:
        upload.save(path)
        problem = backup.check_backup(path)
        if problem:
            return apology(problem)

        database = app.config["DATABASE"]
        with open(database + ".before-restore", "wb") as file:
            file.write(backup.make_backup(database))
        db.close_connection()
        backup.restore_backup(path, database)
        upgrade_database()   # an older backup gains any newer tables
    finally:
        os.remove(path)

    flash("Backup restored.", "success")
    return redirect(url_for("admin"))


# ---------------------------------------------------------------------------
# Accounts
# ---------------------------------------------------------------------------

def parse_profile(form):
    """Read optional grade and state from a form. Returns (grade, state)."""
    grade_text = form.get("grade", "").strip()
    grade = int(grade_text) if grade_text in ("9", "10", "11", "12") else None
    state = form.get("state", "").strip().upper()
    return grade, (state if state in STATES else None)


@app.route("/register", methods=["GET", "POST"])
def register():
    """Create an account."""
    if request.method == "GET":
        return render_template("register.html")

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")
    if not re.fullmatch(r"[A-Za-z0-9_]{3,30}", username):
        return apology("Username: 3 to 30 letters, numbers or underscores")
    if len(password) < 8:
        return apology("Password must be at least 8 characters")
    if password != request.form.get("confirmation", ""):
        return apology("Passwords do not match")
    if db.execute("SELECT id FROM users WHERE lower(username) = lower(?)",
                  username):
        return apology("That username is taken")

    grade, state = parse_profile(request.form)
    user_id = db.execute(
        "INSERT INTO users (username, hash, grade, state, calendar_token) "
        "VALUES (?, ?, ?, ?, ?)", username, generate_password_hash(password),
        grade, state, secrets.token_urlsafe(24))

    session.clear()
    session["user_id"] = user_id
    flash("Welcome to Aetherstar!", "success")
    return redirect("/")


@app.route("/login", methods=["GET", "POST"])
def login():
    """Log in."""
    if request.method == "GET":
        return render_template("login.html",
                               next=request.args.get("next", ""))

    rows = db.execute("SELECT * FROM users WHERE lower(username) = lower(?)",
                      request.form.get("username", "").strip())
    if not rows or not check_password_hash(
            rows[0]["hash"], request.form.get("password", "")):
        return apology("Wrong username or password", 403)

    session.clear()  # also gives the new session a fresh CSRF token
    session["user_id"] = rows[0]["id"]
    return redirect(safe_next(request.form.get("next"), "/"))


@app.route("/logout", methods=["POST"])
def logout():
    """Log out."""
    session.clear()
    return redirect("/")


@app.route("/profile", methods=["GET", "POST"])
@login_required
def profile():
    """Update grade and home state (used by the assistant and filters)."""
    if request.method == "POST":
        grade, state = parse_profile(request.form)
        db.execute("UPDATE users SET grade = ?, state = ? WHERE id = ?",
                   grade, state, g.user["id"])
        flash("Profile saved.", "success")
        return redirect(url_for("profile"))
    return render_template("profile.html")


# ---------------------------------------------------------------------------
# Command-line tools:   flask --app app make-admin USERNAME
# ---------------------------------------------------------------------------

@app.cli.command("make-admin")
def make_admin_command():
    """Give an existing account administrator rights."""
    import click
    username = click.prompt("Username to make an admin")
    changed = db.execute("UPDATE users SET is_admin = 1 "
                         "WHERE lower(username) = lower(?)", username)
    click.echo("Done." if changed else "No such user.")


@app.cli.command("reset-db")
def reset_db_command():
    """Erase everything and reload the starter content."""
    import click
    if not click.confirm("This deletes ALL data. Continue?"):
        return
    path = app.config["DATABASE"]
    db.close_connection()
    if os.path.exists(path):
        os.remove(path)
    ensure_database()
    click.echo("Database reset.")


@app.template_filter("pretty_date")
def pretty_date_filter(value):
    """Jinja filter: "2027-02-15" -> "Feb 15, 2027"."""
    day = parse_date(value)
    return pretty_date(day) if day else ""
