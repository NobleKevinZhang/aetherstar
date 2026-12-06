"""Searching and filtering opportunities.

The database does most of the filtering in SQL. Distance is the one filter
we do in Python, because SQLite has no built-in trigonometry.
"""

import re
from datetime import timedelta

import db
from geo import distance_miles, state_center
from helpers import today

SORTS = ("deadline", "name")


def filters_from_args(args):
    """Read the filter settings out of a URL query string (request.args).

    Anything missing or invalid is quietly ignored, so a hand-edited URL
    never crashes the page.
    """
    def number(name, low, high):
        try:
            value = int(args.get(name, ""))
        except ValueError:
            return None
        return value if low <= value <= high else None

    return {
        "q": args.get("q", "").strip()[:100],
        "subject": args.get("subject", ""),
        "type_slug": args.get("type", ""),
        "level": args.get("level", ""),
        "grade": number("grade", 9, 12),
        "difficulty": number("difficulty", 1, 3),
        "mode": args.get("mode", ""),
        "state": args.get("state", "").upper(),
        "miles": number("miles", 10, 5000),
        "within_days": number("within", 1, 730),
        "free_only": args.get("free") == "1",
        "show_closed": args.get("closed") == "1",
    }


def search_opportunities(q="", subject="", type_slug="", level="", grade=None,
                         difficulty=None, mode="", state="", miles=None,
                         within_days=None, free_only=False,
                         show_closed=False, saved_by=None,
                         date_from=None, date_to=None, any_word=False,
                         status="approved", limit=None, sort="deadline"):
    """Return matching opportunities (a list of dicts), soonest deadline first.

    Each result also carries "type_name", "type_slug", a "subjects" list
    a "levels" list and, when we could measure it, "distance" in miles.

    Parameters worth explaining:
        level       "middle-school", "high-school" or "college"
        grade       9-12; only applies to high school opportunities, since
                    middle school and college have no grade 9-12
        saved_by    only opportunities this user id has bookmarked
        date_from/date_to   only deadlines inside this range (date objects)
        any_word    match ANY search word instead of ALL of them
        miles+state keep only places within ``miles`` of that state's center
    """
    sql = ("SELECT o.*, t.name AS type_name, t.slug AS type_slug "
           "FROM opportunities o JOIN types t ON t.id = o.type_id "
           "WHERE o.status = ?")
    params = [status]

    # Free-text search: every word must appear in the name, organization or
    # description (or any word, for the chat assistant).
    words = [re.sub(r"[%_]", "", word) for word in q.split()]
    words = [word for word in words if word]
    if words:
        pieces = []
        for word in words:
            pieces.append("(o.name LIKE ? OR o.organization LIKE ? "
                          "OR o.description LIKE ?)")
            params += [f"%{word}%"] * 3
        sql += " AND (" + (" OR " if any_word else " AND ").join(pieces) + ")"

    if subject:
        sql += (" AND o.id IN (SELECT os.opportunity_id "
                "FROM opportunity_subjects os "
                "JOIN subjects s ON s.id = os.subject_id WHERE s.slug = ?)")
        params.append(subject)
    if type_slug:
        sql += " AND t.slug = ?"
        params.append(type_slug)
    if level:
        sql += (" AND o.id IN (SELECT ol.opportunity_id "
                "FROM opportunity_levels ol "
                "JOIN levels l ON l.id = ol.level_id WHERE l.slug = ?)")
        params.append(level)
    if grade:
        # Grades 9-12 only mean something for high school opportunities.
        sql += (" AND o.min_grade <= ? AND o.max_grade >= ?"
                " AND o.id IN (SELECT ol.opportunity_id "
                "FROM opportunity_levels ol "
                "JOIN levels l ON l.id = ol.level_id "
                "WHERE l.slug = 'high-school')")
        params += [grade, grade]
    if difficulty:
        sql += " AND o.difficulty = ?"
        params.append(difficulty)
    if mode in ("online", "in-person", "hybrid"):
        sql += " AND o.mode = ?"
        params.append(mode)
    if free_only:
        sql += " AND o.is_free = 1"
    if saved_by:
        sql += (" AND o.id IN (SELECT opportunity_id FROM saved "
                "WHERE user_id = ?)")
        params.append(saved_by)

    # Deadline filters. Rolling opportunities (no deadline) pass the
    # "hide closed" test but not an explicit date-range test.
    if not show_closed and date_from is None:
        sql += " AND (o.deadline IS NULL OR o.deadline >= ?)"
        params.append(today().isoformat())
    if within_days:
        sql += " AND o.deadline IS NOT NULL AND o.deadline <= ?"
        params.append((today() + timedelta(days=within_days)).isoformat())
    if date_from is not None:
        sql += " AND o.deadline IS NOT NULL AND o.deadline >= ?"
        params.append(date_from.isoformat())
    if date_to is not None:
        sql += " AND o.deadline IS NOT NULL AND o.deadline <= ?"
        params.append(date_to.isoformat())

    if sort == "name":
        sql += " ORDER BY o.name"
    else:
        # "IS NULL" sorts rolling opportunities after dated ones.
        sql += " ORDER BY o.deadline IS NULL, o.deadline, o.name"

    rows = db.execute(sql, *params)
    attach_subjects(rows)
    attach_levels(rows)
    rows = filter_by_distance(rows, state, miles)

    if limit:
        rows = rows[:limit]
    return rows


def _attach_labels(rows, key, table, link_table, link_column, order):
    """Add a list of {"slug", "name"} labels to each row under ``key``.

    Used for both subjects and levels. Rows are looked up in batches so a
    page with 1000 opportunities cannot exceed SQLite's limit on the number
    of ? placeholders in one query. ``order`` is the SQL ORDER BY column.
    """
    for row in rows:
        row[key] = []
    by_id = {row["id"]: row for row in rows}
    ids = list(by_id)

    for start in range(0, len(ids), 500):
        batch = ids[start:start + 500]
        marks = ", ".join("?" for _ in batch)
        links = db.execute(
            f"SELECT k.opportunity_id, t.slug, t.name FROM {link_table} k "
            f"JOIN {table} t ON t.id = k.{link_column} "
            f"WHERE k.opportunity_id IN ({marks}) ORDER BY {order}", *batch)
        for link in links:
            by_id[link["opportunity_id"]][key].append(
                {"slug": link["slug"], "name": link["name"]})
    return rows


def attach_subjects(rows):
    """Add a "subjects" list to each row."""
    return _attach_labels(rows, "subjects", "subjects",
                          "opportunity_subjects", "subject_id", "t.name")


def attach_levels(rows):
    """Add a "levels" list to each row (middle school, high school, ...)."""
    return _attach_labels(rows, "levels", "levels",
                          "opportunity_levels", "level_id", "t.id")


def filter_by_distance(rows, state, miles):
    """Keep opportunities within ``miles`` of ``state``'s center.

    Online programs and programs with no fixed location always stay in the
    list; their "distance" is None.
    """
    center = state_center(state)
    if center is None:
        return rows

    kept = []
    for row in rows:
        if row["latitude"] is None or row["longitude"] is None:
            row["distance"] = None
            kept.append(row)
            continue
        row["distance"] = round(distance_miles(
            center[0], center[1], row["latitude"], row["longitude"]))
        if miles is None or row["distance"] <= miles:
            kept.append(row)
    return kept
