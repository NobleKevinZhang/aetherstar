"""Fill a brand-new database with the subjects, types and starter content.

Run automatically the first time the app starts. You can also reset
everything by hand with:

    flask --app app reset-db
"""

import db
from opportunities import clean_opportunity, save_opportunity
from seed_data import LEVELS, OPPORTUNITIES, SUBJECTS, TYPES


def load_lookups():
    """Insert the fixed subject, type and level lists.

    "INSERT OR IGNORE" skips any slug that is already there, so running
    this twice is harmless. upgrade_database() relies on that.
    """
    for table, rows in (("subjects", SUBJECTS), ("types", TYPES),
                        ("levels", LEVELS)):
        for slug, name in rows:
            db.execute(f"INSERT OR IGNORE INTO {table} (slug, name) "
                       "VALUES (?, ?)", slug, name)


def load_opportunities():
    """Insert the starter opportunities; raise if one is invalid.

    Raising (instead of skipping) means a typo in seed_data.py is caught
    immediately rather than silently losing a row.
    """
    for entry in OPPORTUNITIES:
        data, errors = clean_opportunity(entry)
        if errors:
            raise ValueError(f"{entry['name']}: {' '.join(errors)}")
        save_opportunity(data)


def upgrade_database():
    """Bring an older database up to date without losing anything.

    Safe to run on every start. It:
      1. creates any tables added since the database was made (schema.sql
         only uses IF NOT EXISTS),
      2. adds any new subjects, types or levels, and
      3. gives opportunities that predate "levels" the High School label,
         because every opportunity before then was for high schoolers.
    """
    db.init_db()
    load_lookups()
    db.execute(
        "INSERT INTO opportunity_levels (opportunity_id, level_id) "
        "SELECT o.id, (SELECT id FROM levels WHERE slug = 'high-school') "
        "FROM opportunities o WHERE NOT EXISTS ("
        "SELECT 1 FROM opportunity_levels ol WHERE ol.opportunity_id = o.id)")


def ensure_database():
    """Create and fill the database on the first run; upgrade it after."""
    if db.table_exists("users"):
        upgrade_database()
        return
    db.init_db()
    load_lookups()
    load_opportunities()
