"""Shared test setup.

Every test run uses a throwaway database and a pinned "today" so results
do not change as real time passes.

Run the tests from the project folder with:   python -m pytest
"""

import os
import re
import sys
import tempfile
from datetime import date

import pytest

# Point the app at a temporary database BEFORE importing it.
TEMP_DIR = tempfile.mkdtemp()
os.environ["AETHERSTAR_DB"] = os.path.join(TEMP_DIR, "test.db")
os.environ["AETHERSTAR_SECRET"] = "test-secret"
os.environ.pop("ANTHROPIC_API_KEY", None)  # tests never call the real API

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

import app as app_module  # noqa: E402  (must come after the lines above)

app_module.app.config.update(TESTING=True, TODAY=date(2026, 12, 2))


@pytest.fixture
def app():
    return app_module.app


@pytest.fixture
def client():
    """A fresh browser: its own cookies, so its own login."""
    return app_module.app.test_client()


def get_token(client):
    """Read the CSRF token the way a real page's form would carry it."""
    page = client.get("/login").get_data(as_text=True)
    return re.search(r'name="csrf-token" content="([^"]+)"', page).group(1)


def post(client, url, data=None, **kwargs):
    """POST a form with a valid CSRF token attached."""
    data = dict(data or {})
    data["csrf_token"] = get_token(client)
    return client.post(url, data=data, **kwargs)


def register(client, username, password="correct-horse-1"):
    """Create an account and leave the client logged in."""
    return post(client, "/register", {
        "username": username, "password": password,
        "confirmation": password, "grade": "10", "state": "NJ"})


def make_admin(username):
    with app_module.app.app_context():
        app_module.db.execute(
            "UPDATE users SET is_admin = 1 WHERE username = ?", username)


def opportunity_id(name):
    """Look up an opportunity id by (part of) its name."""
    with app_module.app.app_context():
        rows = app_module.db.execute(
            "SELECT id FROM opportunities WHERE name LIKE ?", f"%{name}%")
    return rows[0]["id"]
