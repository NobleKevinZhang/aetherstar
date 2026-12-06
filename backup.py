"""Backing up and restoring the whole database.

The CSV export only holds opportunities. The database file also holds
accounts, applications, saved items and reviews, so this module copies the
whole thing. A backup is a normal SQLite file: any host that can run the
site can use it, which is what makes moving to a new host easy.

SQLite has a built-in "backup" feature that copies a database safely even
while the site is running, so we use it instead of copying the file by hand.
"""

import os
import sqlite3
import tempfile

# A file is only accepted as a backup if it contains all of these tables.
REQUIRED_TABLES = {"users", "opportunities", "subjects", "types",
                   "opportunity_subjects", "applications", "prompts"}


def make_backup(database_path):
    """Return a snapshot of the database at ``database_path`` as bytes."""
    handle, snapshot_path = tempfile.mkstemp(suffix=".db")
    os.close(handle)
    try:
        source = sqlite3.connect(database_path)
        snapshot = sqlite3.connect(snapshot_path)
        try:
            source.backup(snapshot)
        finally:
            snapshot.close()
            source.close()
        with open(snapshot_path, "rb") as file:
            return file.read()
    finally:
        os.remove(snapshot_path)


def check_backup(path):
    """Return None if ``path`` is a usable Aetherstar backup, else a message.

    The file is opened read-only, so checking can never change it.
    """
    try:
        uri = "file:" + path.replace("\\", "/") + "?mode=ro"
        connection = sqlite3.connect(uri, uri=True)
        try:
            if connection.execute("PRAGMA integrity_check").fetchone()[0] \
                    != "ok":
                return "That file is damaged (it failed the integrity check)."
            tables = {row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'")}
        finally:
            connection.close()
    except sqlite3.DatabaseError:
        return "That is not a database file."

    missing = REQUIRED_TABLES - tables
    if missing:
        return ("That does not look like an Aetherstar backup (missing: "
                + ", ".join(sorted(missing)) + ").")
    return None


def restore_backup(backup_path, database_path):
    """Replace everything in the live database with the backup's contents.

    The backup is copied page by page into the live file with SQLite's own
    backup feature, so the site never sees a half-written database.
    """
    source = sqlite3.connect(backup_path)
    target = sqlite3.connect(database_path)
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()
