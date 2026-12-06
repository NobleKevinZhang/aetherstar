"""Creating, validating, saving, importing and exporting opportunities.

Four different parts of the site add opportunities:

    * the admin form
    * the student "share an opportunity" form
    * the admin CSV import
    * the seed script that fills a brand-new database

They all go through ``clean_opportunity`` (is this input valid?) and
``save_opportunity`` (write it to the database), so the rules live in
exactly one place.
"""

import csv
import io
import re

import db
from geo import STATES, state_center
from helpers import format_prompts, parse_date, parse_prompt_lines

MODES = ("online", "in-person", "hybrid")

# Used when an opportunity does not say who it is for (an older CSV file, or
# a form with no box ticked). Everything on the site began as high school.
DEFAULT_LEVEL = "high-school"

# Shorthand accepted in CSV files and forms, so a spreadsheet can say "HS;MS".
LEVEL_ALIASES = {
    "ms": "middle-school", "middle": "middle-school",
    "hs": "high-school", "high": "high-school",
    "university": "college", "undergraduate": "college",
    "undergrad": "college",
}

# The column order used for CSV export. Import accepts the same names.
CSV_COLUMNS = [
    "name", "organization", "description", "url", "type", "subjects",
    "levels", "min_grade", "max_grade", "difficulty", "mode", "city", "state",
    "latitude", "longitude", "cost", "is_free", "deadline", "deadline_note",
    "deadline_estimated", "prompts",
]

TRUE_WORDS = {"1", "true", "yes", "y", "on", "t"}


def _lookup(table):
    """Map lowercase slug AND name to id, e.g. {"math": 1, "mathematics": 1}."""
    mapping = {}
    for row in db.execute(f"SELECT id, slug, name FROM {table}"):
        mapping[row["slug"].lower()] = row["id"]
        mapping[row["name"].lower()] = row["id"]
    return mapping


def _to_int(value, low, high, label, errors, default):
    """Parse an integer in [low, high]; record an error if it is invalid."""
    text = str(value if value is not None else "").strip()
    if text == "":
        return default
    try:
        number = int(float(text))
    except ValueError:
        errors.append(f"{label} must be a number.")
        return default
    if not low <= number <= high:
        errors.append(f"{label} must be between {low} and {high}.")
        return default
    return number


def _to_float(value, label, errors):
    """Parse an optional decimal number."""
    text = str(value if value is not None else "").strip()
    if text == "":
        return None
    try:
        return float(text)
    except ValueError:
        errors.append(f"{label} must be a number.")
        return None


def clean_opportunity(form):
    """Check and tidy one opportunity.

    ``form`` can be a Flask form (request.form), a CSV row, or a plain dict.

    Returns (data, errors). ``data`` is ready for save_opportunity; if
    ``errors`` is not empty, do not save it.
    """
    errors = []

    def text(key):
        return str(form.get(key) or "").strip()

    # --- required text fields ---
    name, organization = text("name"), text("organization")
    description, url = text("description"), text("url")
    if not name:
        errors.append("Name is required.")
    if not organization:
        errors.append("Organization is required.")
    if not description:
        errors.append("Description is required.")
    if not re.match(r"https?://\S+$", url):
        errors.append("Website must start with http:// or https://")

    # --- type (exactly one) ---
    types = _lookup("types")
    type_id = types.get(text("type").lower())
    if type_id is None:
        errors.append("Choose a type.")

    # --- subjects (one or more) ---
    if hasattr(form, "getlist"):
        raw_subjects = form.getlist("subjects")
    else:
        raw_subjects = form.get("subjects") or []
    if isinstance(raw_subjects, str):
        raw_subjects = re.split(r"[;,]", raw_subjects)
    subjects = _lookup("subjects")
    subject_ids = []
    for raw in raw_subjects:
        raw = str(raw).strip().lower()
        if not raw:
            continue
        if raw not in subjects:
            errors.append(f"Unknown subject: {raw}")
        elif subjects[raw] not in subject_ids:
            subject_ids.append(subjects[raw])
    if not subject_ids:
        errors.append("Choose at least one subject.")

    # --- levels (one or more; blank means high school) ---
    if hasattr(form, "getlist"):
        raw_levels = form.getlist("levels")
    else:
        raw_levels = form.get("levels") or []
    if isinstance(raw_levels, str):
        raw_levels = re.split(r"[;,]", raw_levels)
    levels = _lookup("levels")
    level_ids = []
    for raw in raw_levels:
        raw = str(raw).strip().lower()
        if not raw:
            continue
        raw = LEVEL_ALIASES.get(raw, raw)
        if raw not in levels:
            errors.append(f"Unknown level: {raw}")
        elif levels[raw] not in level_ids:
            level_ids.append(levels[raw])
    if not level_ids:
        level_ids = [levels[DEFAULT_LEVEL]]

    # --- grades, difficulty, mode ---
    min_grade = _to_int(form.get("min_grade"), 9, 12, "Lowest grade",
                        errors, 9)
    max_grade = _to_int(form.get("max_grade"), 9, 12, "Highest grade",
                        errors, 12)
    if min_grade > max_grade:
        errors.append("Lowest grade cannot be higher than highest grade.")
    difficulty = _to_int(form.get("difficulty"), 1, 3, "Difficulty",
                         errors, 2)
    mode = text("mode").lower() or "online"
    if mode not in MODES:
        errors.append("Mode must be online, in-person, or hybrid.")

    # --- location ---
    city, state = text("city"), text("state").upper()
    if state and state not in STATES:
        errors.append("State must be a two-letter code such as NJ.")
    latitude = _to_float(form.get("latitude"), "Latitude", errors)
    longitude = _to_float(form.get("longitude"), "Longitude", errors)
    if (latitude is None) != (longitude is None):
        errors.append("Give both latitude and longitude, or neither.")
    if latitude is None and mode != "online" and state in STATES:
        # Maintenance shortcut: no coordinates? Use the state's center.
        latitude, longitude = state_center(state)

    # --- deadline ---
    deadline_text = text("deadline")
    deadline = parse_date(deadline_text)
    if deadline_text and deadline is None:
        errors.append("Deadline must look like 2027-02-15.")

    data = {
        "name": name,
        "organization": organization,
        "description": description,
        "url": url,
        "type_id": type_id,
        "subject_ids": subject_ids,
        "level_ids": level_ids,
        "min_grade": min_grade,
        "max_grade": max_grade,
        "difficulty": difficulty,
        "mode": mode,
        "city": city or None,
        "state": state or None,
        "latitude": latitude,
        "longitude": longitude,
        "cost": text("cost") or None,
        "is_free": 1 if text("is_free").lower() in TRUE_WORDS else 0,
        "deadline": deadline.isoformat() if deadline else None,
        "deadline_note": text("deadline_note") or None,
        "deadline_estimated":
            1 if text("deadline_estimated").lower() in TRUE_WORDS else 0,
        "prompts": parse_prompt_lines(form.get("prompts") or ""),
    }
    return data, errors


def save_opportunity(data, opportunity_id=None, status=None,
                     submitted_by=None):
    """Insert a new opportunity, or update an existing one.

    ``data`` must come from clean_opportunity. Returns the opportunity id.
    """
    columns = ["name", "organization", "description", "url", "type_id",
               "min_grade", "max_grade", "difficulty", "mode", "city",
               "state", "latitude", "longitude", "cost", "is_free",
               "deadline", "deadline_note", "deadline_estimated"]
    values = [data[column] for column in columns]

    with db.transaction():
        if opportunity_id is None:
            columns += ["status", "submitted_by"]
            values += [status or "approved", submitted_by]
            marks = ", ".join("?" for _ in columns)
            opportunity_id = db.execute(
                f"INSERT INTO opportunities ({', '.join(columns)}) "
                f"VALUES ({marks})", *values)
        else:
            if status:
                columns.append("status")
                values.append(status)
            assignments = ", ".join(f"{column} = ?" for column in columns)
            db.execute(
                f"UPDATE opportunities SET {assignments}, "
                "updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                *values, opportunity_id)
            db.execute("DELETE FROM opportunity_subjects "
                       "WHERE opportunity_id = ?", opportunity_id)
            db.execute("DELETE FROM opportunity_levels "
                       "WHERE opportunity_id = ?", opportunity_id)
            db.execute("DELETE FROM opportunity_prompts "
                       "WHERE opportunity_id = ?", opportunity_id)

        for subject_id in data["subject_ids"]:
            db.execute("INSERT INTO opportunity_subjects "
                       "(opportunity_id, subject_id) VALUES (?, ?)",
                       opportunity_id, subject_id)
        for level_id in data["level_ids"]:
            db.execute("INSERT INTO opportunity_levels "
                       "(opportunity_id, level_id) VALUES (?, ?)",
                       opportunity_id, level_id)
        for position, (prompt, limit) in enumerate(data["prompts"], start=1):
            db.execute("INSERT INTO opportunity_prompts "
                       "(opportunity_id, position, prompt_text, word_limit) "
                       "VALUES (?, ?, ?, ?)",
                       opportunity_id, position, prompt, limit)
    return opportunity_id


def form_from_opportunity(opportunity_id):
    """Load an opportunity into the shape the edit form expects."""
    rows = db.execute(
        "SELECT o.*, t.slug AS type FROM opportunities o "
        "JOIN types t ON t.id = o.type_id WHERE o.id = ?", opportunity_id)
    if not rows:
        return None
    form = rows[0]
    form["subjects"] = [row["slug"] for row in db.execute(
        "SELECT s.slug FROM subjects s JOIN opportunity_subjects os "
        "ON os.subject_id = s.id WHERE os.opportunity_id = ?",
        opportunity_id)]
    form["levels"] = [row["slug"] for row in db.execute(
        "SELECT l.slug FROM levels l JOIN opportunity_levels ol "
        "ON ol.level_id = l.id WHERE ol.opportunity_id = ? ORDER BY l.id",
        opportunity_id)]
    form["prompts"] = format_prompts(db.execute(
        "SELECT prompt_text, word_limit FROM opportunity_prompts "
        "WHERE opportunity_id = ? ORDER BY position", opportunity_id))
    return form


def export_csv():
    """Return every opportunity as CSV text (also a handy import template)."""
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=CSV_COLUMNS)
    writer.writeheader()

    rows = db.execute(
        "SELECT o.*, t.name AS type_name FROM opportunities o "
        "JOIN types t ON t.id = o.type_id ORDER BY o.name")
    for row in rows:
        form = form_from_opportunity(row["id"])
        row["type"] = row["type_name"]
        row["subjects"] = ";".join(form["subjects"])
        row["levels"] = ";".join(form["levels"])
        row["prompts"] = form["prompts"]
        writer.writerow({column: row.get(column) for column in CSV_COLUMNS})
    return output.getvalue()


def import_csv(text):
    """Add or update opportunities from CSV text.

    A row whose name and organization match an existing opportunity updates
    it; any other row creates a new one. Bad rows are skipped and reported.

    Returns (created, updated, problems).
    """
    created = updated = 0
    problems = []
    reader = csv.DictReader(io.StringIO(text))

    for line_number, row in enumerate(reader, start=2):
        data, errors = clean_opportunity(row)
        if errors:
            problems.append(f"Row {line_number}: " + " ".join(errors))
            continue

        existing = db.execute(
            "SELECT id FROM opportunities "
            "WHERE lower(name) = lower(?) AND lower(organization) = lower(?)",
            data["name"], data["organization"])
        if existing:
            save_opportunity(data, existing[0]["id"])
            updated += 1
        else:
            save_opportunity(data)
            created += 1
    return created, updated, problems
