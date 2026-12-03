"""Fill a brand-new database with the subjects, types and starter content.

Run automatically the first time the app starts. You can also reset
everything by hand with:

    flask --app app reset-db
"""

import db
from opportunities import clean_opportunity, save_opportunity
from seed_data import OPPORTUNITIES, SUBJECTS, TYPES


def load_lookups():
    """Insert the fixed subject and type lists."""
    for slug, name in SUBJECTS:
        db.execute("INSERT INTO subjects (slug, name) VALUES (?, ?)",
                   slug, name)
    for slug, name in TYPES:
        db.execute("INSERT INTO types (slug, name) VALUES (?, ?)",
                   slug, name)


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


def ensure_database():
    """Create and fill the database if this is the first run."""
    if db.table_exists("users"):
        return
    db.init_db()
    load_lookups()
    load_opportunities()
