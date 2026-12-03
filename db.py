"""Database helpers.

A small stand-in for the CS50 library's ``SQL`` class, built on Python's
standard ``sqlite3`` module so the project needs no extra install.

Usage mirrors CS50:

    rows = db.execute("SELECT * FROM users WHERE id = ?", user_id)
    new_id = db.execute("INSERT INTO subjects (slug, name) VALUES (?, ?)",
                        "math", "Mathematics")

Always pass values as separate arguments (the ``?`` placeholders), never by
pasting them into the SQL string. That is what protects us from SQL
injection attacks.
"""

import os
import sqlite3
from contextlib import contextmanager

from flask import current_app, g


def get_connection():
    """Return this request's database connection, opening it if needed."""
    if "db" not in g:
        connection = sqlite3.connect(current_app.config["DATABASE"])
        connection.row_factory = sqlite3.Row
        # SQLite ignores foreign keys unless we ask for them each time.
        connection.execute("PRAGMA foreign_keys = ON")
        g.db = connection
    return g.db


def close_connection(error=None):
    """Close the connection when the request ends (registered in app.py)."""
    connection = g.pop("db", None)
    if connection is not None:
        connection.close()


def execute(sql, *params):
    """Run one SQL statement.

    Returns:
        SELECT      -> a list of dicts, one per row
        INSERT      -> the id of the new row
        UPDATE/DELETE -> the number of rows changed

    Changes are saved immediately unless we are inside ``transaction()``.
    """
    connection = get_connection()
    cursor = connection.execute(sql, params)

    if cursor.description is not None:
        return [dict(row) for row in cursor.fetchall()]

    if not g.get("in_transaction", False):
        connection.commit()

    if sql.lstrip().upper().startswith("INSERT"):
        return cursor.lastrowid
    return cursor.rowcount


@contextmanager
def transaction():
    """Group several statements so they all succeed or all fail.

        with db.transaction():
            db.execute(...)
            db.execute(...)
    """
    connection = get_connection()
    g.in_transaction = True
    try:
        yield
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        g.in_transaction = False


def init_db():
    """Create all tables from schema.sql (used on first run)."""
    schema_path = os.path.join(os.path.dirname(__file__), "schema.sql")
    with open(schema_path, encoding="utf-8") as file:
        get_connection().executescript(file.read())


def table_exists(name):
    """Return True if the database already has a table called ``name``."""
    rows = execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
        name)
    return len(rows) > 0
