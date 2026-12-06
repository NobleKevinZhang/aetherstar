"""Tests for Aetherstar.

Each test is a short story: set something up, do one thing, check what
happened. Read the test names to see what the site promises to do.
"""

import io
import os
import re

from conftest import make_admin, opportunity_id, post, register

import assistant
from helpers import fold_line, parse_prompt_lines, word_count


# ------------------------------------------------------------ pure functions

def test_word_count_splits_on_whitespace():
    assert word_count("") == 0
    assert word_count("   ") == 0
    assert word_count("one") == 1
    assert word_count("  two   words\nand\tmore ") == 4


def test_parse_prompt_lines_finds_word_limits():
    text = ("Describe a challenge. | 250\n"
            "Why this program? (300 words)\n"
            "\n"
            "No limit here")
    assert parse_prompt_lines(text) == [
        ("Describe a challenge.", 250),
        ("Why this program? (300 words)", 300),
        ("No limit here", None),
    ]


def test_long_calendar_lines_are_folded():
    folded = fold_line("DESCRIPTION:" + "é" * 100)
    for piece in folded.split("\r\n"):
        assert len(piece.encode("utf-8")) <= 75


# ---------------------------------------------------------------- discovery

def test_home_page_lists_seed_opportunities(client):
    page = client.get("/").get_data(as_text=True)
    assert "Discover your constellation of awesome" in page
    assert "USA Computing Olympiad" in page


def test_filter_by_subject_and_type(client):
    page = client.get("/?subject=biology&type=research").get_data(as_text=True)
    assert "Jackson Laboratory" in page
    assert "USA Computing Olympiad" not in page


def test_search_bar_matches_description(client):
    page = client.get("/?q=cryptography").get_data(as_text=True)
    assert "picoCTF" in page
    assert "PROMYS" not in page


def test_closed_deadlines_are_hidden_until_requested(client):
    assert "Research Science Institute" not in client.get(
        "/").get_data(as_text=True)
    assert "Research Science Institute" in client.get(
        "/?closed=1").get_data(as_text=True)


def test_grade_and_free_filters(client):
    page = client.get("/?grade=9&free=1&type=summer-program").get_data(
        as_text=True)
    assert "Girls Who Code" in page     # grades 9-12 and free
    assert "PROMYS" not in page         # grades 10-11 only, and not free


def test_distance_filter_keeps_nearby_and_online(client):
    page = client.get("/?state=MA&miles=100").get_data(as_text=True)
    assert "PROMYS" in page             # Boston
    assert "HMMT" in page               # Cambridge
    assert "USA Computing Olympiad" in page   # online: always kept
    assert "Stanford Institutes" not in page  # California is far away


def test_bad_filter_values_do_not_crash(client):
    assert client.get("/?grade=abc&miles=-5&within=zzz&state=ZZ").status_code \
        == 200


def test_opportunity_page(client):
    page = client.get(f"/opportunity/{opportunity_id('PROMYS')}")
    assert page.status_code == 200
    assert "Sample application prompts" in page.get_data(as_text=True)
    assert client.get("/opportunity/99999").status_code == 404


# ----------------------------------------------------------------- calendar

def test_single_event_ics(client):
    response = client.get(f"/opportunity/{opportunity_id('PROMYS')}.ics")
    body = response.get_data(as_text=True)
    assert response.mimetype == "text/calendar"
    assert "BEGIN:VEVENT" in body
    assert "DTSTART;VALUE=DATE:20270215" in body
    assert "DTEND;VALUE=DATE:20270216" in body
    assert body.count("BEGIN:VALARM") == 2   # one week and one day before


def test_rolling_opportunity_has_no_calendar_file(client):
    assert client.get(
        f"/opportunity/{opportunity_id('Khan Academy')}.ics"
    ).status_code == 404


def test_calendar_ics_respects_filters(client):
    body = client.get("/calendar.ics?subject=economics").get_data(as_text=True)
    assert "Deadline: National Economics Challenge" in body
    assert "PROMYS" not in body


def test_month_view_shows_deadline(client):
    page = client.get("/calendar?year=2027&month=2").get_data(as_text=True)
    assert "February 2027" in page
    assert "PROMYS" in page
    assert client.get("/calendar?year=abc&month=99").status_code == 200


def test_private_feed_contains_saved_and_application_deadlines(client):
    register(client, "feeduser")
    post(client, f"/opportunity/{opportunity_id('HMMT')}/save")
    post(client, "/applications/new", {
        "title": "My own thing", "deadline": "2027-04-05"})

    calendar_page = client.get("/calendar").get_data(as_text=True)
    token = re.search(r"/feed/([^\"/]+)\.ics", calendar_page).group(1)

    # A calendar app fetches the feed with no login at all.
    feed = client.__class__(client.application).get(f"/feed/{token}.ics")
    body = feed.get_data(as_text=True)
    assert "Deadline: HMMT February" in body
    assert "Application due: My own thing" in body
    assert client.get("/feed/not-a-token.ics").status_code == 404


# ----------------------------------------------------------------- accounts

def test_register_login_logout(client):
    response = register(client, "alice")
    assert response.status_code == 302
    assert "alice" in client.get("/").get_data(as_text=True)

    post(client, "/logout")
    assert "Log in" in client.get("/").get_data(as_text=True)

    assert post(client, "/login", {
        "username": "alice", "password": "wrong"}).status_code == 403
    assert post(client, "/login", {
        "username": "ALICE", "password": "correct-horse-1"}).status_code == 302


def test_registration_rules(client):
    register(client, "bob")
    assert register(client, "bob").status_code == 400          # taken
    assert post(client, "/register", {
        "username": "x", "password": "longenough1",
        "confirmation": "longenough1"}).status_code == 400     # too short
    assert post(client, "/register", {
        "username": "carol", "password": "short",
        "confirmation": "short"}).status_code == 400
    assert post(client, "/register", {
        "username": "dave", "password": "longenough1",
        "confirmation": "different1"}).status_code == 400


def test_post_without_csrf_token_is_rejected(client):
    response = client.post("/login", data={"username": "a", "password": "b"})
    assert response.status_code == 400


def test_pages_that_need_login_redirect(client):
    for path in ("/applications", "/saved", "/submit", "/profile"):
        response = client.get(path)
        assert response.status_code == 302
        assert "/login" in response.headers["Location"]


def test_login_next_cannot_leave_the_site(client):
    register(client, "erin")
    post(client, "/logout")
    response = post(client, "/login", {
        "username": "erin", "password": "correct-horse-1",
        "next": "https://evil.example"})
    assert response.headers["Location"] == "/"


# ------------------------------------------------------------- applications

def test_application_loads_prompts_and_counts_words(client):
    register(client, "frank")
    response = post(client, "/applications/new", {
        "opportunity_id": opportunity_id("Research Science Institute")})
    assert response.status_code == 302
    page_url = response.headers["Location"]

    page = client.get(page_url).get_data(as_text=True)
    assert page.count('class="prompt"') == 3     # prompts auto-loaded
    assert "data-limit=\"250\"" in page

    prompt_id = int(re.search(r'data-id="(\d+)"', page).group(1))
    token = re.search(r'name="csrf-token" content="([^"]+)"', page).group(1)

    ok = client.post(f"/api/prompts/{prompt_id}",
                     json={"response": "one two three"},
                     headers={"X-CSRF-Token": token})
    assert ok.get_json() == {"words": 3, "over_limit": False}

    long_text = "word " * 400
    over = client.post(f"/api/prompts/{prompt_id}",
                       json={"response": long_text},
                       headers={"X-CSRF-Token": token})
    assert over.get_json() == {"words": 400, "over_limit": True}

    # The saved draft is there when the page is reloaded.
    assert "word word word" in client.get(page_url).get_data(as_text=True)


def test_autosave_requires_csrf_header(client):
    register(client, "gina")
    response = post(client, "/applications/new", {"title": "Custom"})
    page = client.get(response.headers["Location"]).get_data(as_text=True)
    post(client, response.headers["Location"] + "/prompts",
         {"prompt_text": "Tell us about you", "word_limit": "100"})
    page = client.get(response.headers["Location"]).get_data(as_text=True)
    prompt_id = int(re.search(r'data-id="(\d+)"', page).group(1))
    assert client.post(f"/api/prompts/{prompt_id}",
                       json={"response": "x"}).status_code == 400


def test_students_cannot_open_each_others_applications(client, app):
    register(client, "hank")
    response = post(client, "/applications/new", {"title": "Private"})
    url = response.headers["Location"]
    prompt_response = post(client, url + "/prompts",
                           {"prompt_text": "Secret prompt"})
    assert prompt_response.status_code == 302

    other = app.test_client()
    register(other, "ivy")
    assert other.get(url).status_code == 404
    assert post(other, url + "/delete").status_code == 404


def test_bulk_import_of_prompts(client):
    register(client, "jack")
    response = post(client, "/applications/new", {"title": "Bulk"})
    url = response.headers["Location"]
    post(client, url + "/import", {
        "bulk_text": "Why us? (200 words)\nTell us a story | 350"})
    page = client.get(url).get_data(as_text=True)
    assert page.count('class="prompt"') == 2
    assert 'data-limit="200"' in page and 'data-limit="350"' in page


# ---------------------------------------------------- experiences & sharing

def test_share_and_update_an_experience(client):
    register(client, "kim")
    oid = opportunity_id("Girls Who Code")
    post(client, f"/opportunity/{oid}/experience", {
        "rating": "5", "year": "2026",
        "body": "Great mentors and a friendly group."})
    page = client.get(f"/opportunity/{oid}").get_data(as_text=True)
    assert "Great mentors" in page and "kim" in page

    post(client, f"/opportunity/{oid}/experience", {
        "rating": "4", "body": "Updated: still great, but fast-paced."})
    page = client.get(f"/opportunity/{oid}").get_data(as_text=True)
    assert "Updated: still great" in page
    assert "Great mentors" not in page          # one per student


def test_experience_text_is_escaped(client):
    register(client, "liam")
    oid = opportunity_id("picoCTF")
    post(client, f"/opportunity/{oid}/experience", {
        "rating": "3", "body": "<script>alert(1)</script> hello there"})
    page = client.get(f"/opportunity/{oid}").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in page
    assert "&lt;script&gt;" in page


SUBMISSION = {
    "name": "Zebra Science Slam", "organization": "Zebra Club",
    "description": "A friendly science communication contest.",
    "url": "https://example.org/zebra", "type": "competition",
    "subjects": ["biology", "writing-language"], "min_grade": "9",
    "max_grade": "12", "difficulty": "1", "mode": "online",
    "deadline": "2027-05-01", "deadline_estimated": "1",
}


def test_student_submission_waits_for_admin_approval(client, app):
    register(client, "mona")
    assert post(client, "/submit", SUBMISSION).status_code == 302
    assert "Zebra Science Slam" not in client.get("/").get_data(as_text=True)

    admin = app.test_client()
    register(admin, "boss")
    make_admin("boss")
    page = admin.get("/admin").get_data(as_text=True)
    assert "Zebra Science Slam" in page

    oid = opportunity_id("Zebra Science Slam")
    post(admin, f"/admin/opportunity/{oid}/approve")
    assert "Zebra Science Slam" in client.get("/").get_data(as_text=True)


def test_submission_validation_reports_every_problem(client):
    register(client, "nina")
    response = post(client, "/submit", {"name": "", "url": "ftp://nope"})
    page = response.get_data(as_text=True)
    assert response.status_code == 400
    assert "Name is required." in page
    assert "Website must start with http" in page
    assert "Choose a type." in page


# -------------------------------------------------------------------- admin

def test_admin_pages_are_admin_only(client):
    assert client.get("/admin").status_code == 302         # not logged in
    register(client, "oscar")
    assert client.get("/admin").status_code == 403         # not an admin
    assert post(client, "/admin/import").status_code == 403


def test_admin_can_edit_and_delete(client):
    register(client, "pam")
    make_admin("pam")
    oid = opportunity_id("Poetry Out Loud")

    edit = client.get(f"/admin/opportunity/{oid}").get_data(as_text=True)
    assert "Poetry Out Loud" in edit

    data = dict(SUBMISSION, name="Poetry Out Loud", organization="NEA",
                deadline="2027-01-31")
    post(client, f"/admin/opportunity/{oid}", data)
    body = client.get(f"/opportunity/{oid}.ics").get_data(as_text=True)
    assert "DTSTART;VALUE=DATE:20270131" in body

    post(client, f"/admin/opportunity/{oid}/delete")
    assert client.get(f"/opportunity/{oid}").status_code == 404


def test_csv_export_then_import_round_trip(client):
    register(client, "quinn")
    make_admin("quinn")

    exported = client.get("/admin/export.csv").get_data(as_text=True)
    assert exported.startswith("name,organization,description,url,type")
    assert "USA Computing Olympiad (USACO)" in exported

    csv_text = (
        "name,organization,description,url,type,subjects,deadline\n"
        "CSV Import Cup,CSV Club,Made from a spreadsheet,"
        "https://example.org/csv,competition,mathematics;economics,2027-06-01\n"
        "Broken Row,Nobody,,not-a-url,competition,,\n")
    from io import BytesIO
    response = post(client, "/admin/import", {
        "file": (BytesIO(csv_text.encode()), "new.csv")},
        content_type="multipart/form-data", follow_redirects=True)
    page = response.get_data(as_text=True)
    assert "1 added" in page and "1 skipped" in page
    assert "CSV Import Cup" in client.get("/?q=Import+Cup").get_data(
        as_text=True)

    # Importing the same name again updates instead of duplicating.
    csv_update = csv_text.replace("2027-06-01", "2027-07-01").split("\n")[:2]
    post(client, "/admin/import", {
        "file": (BytesIO("\n".join(csv_update).encode()), "again.csv")},
        content_type="multipart/form-data")
    assert client.get("/?q=Import+Cup").get_data(as_text=True).count(
        "CSV Import Cup") >= 1
    assert client.get("/admin?q=CSV+Import").get_data(
        as_text=True).count("CSV Import Cup</a>") == 1


def test_in_person_programs_get_state_center_coordinates(client):
    register(client, "rhea")
    make_admin("rhea")
    data = dict(SUBMISSION, name="Texas Tinkerers", mode="in-person",
                state="TX", city="Austin")
    post(client, "/admin/opportunity/new", data)
    page = client.get("/?state=TX&miles=50&q=Tinkerers").get_data(as_text=True)
    assert "Texas Tinkerers" in page     # found via the state-center fallback


# ----------------------------------------------------------------- assistant

def test_assistant_reads_plain_english():
    filters = assistant.interpret("free online coding competitions")
    assert filters["subject"] == "computer-science"
    assert filters["type_slug"] == "competition"
    assert filters["free_only"] is True
    assert filters["mode"] == "online"


def test_assistant_understands_grade_words():
    assert assistant.interpret("research for a sophomore")["grade"] == 10
    assert assistant.interpret("math camps for 11th grade")["grade"] == 11


def test_ask_endpoint_without_api_key_uses_basic_mode(client):
    register(client, "sam")
    token = re.search(r'name="csrf-token" content="([^"]+)"',
                      client.get("/ask").get_data(as_text=True)).group(1)
    response = client.post("/api/ask", json={
        "message": "free online coding competitions"},
        headers={"X-CSRF-Token": token})
    data = response.get_json()
    assert response.status_code == 200
    assert data["mode"] == "basic"
    names = [result["name"] for result in data["results"]]
    assert any("USACO" in name or "picoCTF" in name for name in names)


def test_ask_endpoint_rejects_empty_and_huge_messages(client):
    token = re.search(r'name="csrf-token" content="([^"]+)"',
                      client.get("/ask").get_data(as_text=True)).group(1)
    headers = {"X-CSRF-Token": token}
    assert client.post("/api/ask", json={"message": "  "},
                       headers=headers).status_code == 400
    assert client.post("/api/ask", json={"message": "x" * 501},
                       headers=headers).status_code == 400


# ------------------------------------------------------------------- levels

def _submit_level(admin, name, levels, type_slug="scholarship"):
    """Publish one opportunity through the admin form with these levels."""
    data = dict(SUBMISSION, name=name, type=type_slug, levels=levels)
    assert post(admin, "/admin/opportunity/new", data).status_code == 302


def _admin_client(app, username):
    admin = app.test_client()
    register(admin, username)
    make_admin(username)
    return admin


def test_levels_and_new_types_exist(client):
    page = client.get("/").get_data(as_text=True)
    for label in ("Middle School", "High School", "College",
                  "Scholarship", "Volunteering", "Misc"):
        assert label in page


def test_starter_opportunities_are_high_school(client):
    page = client.get("/?level=high-school").get_data(as_text=True)
    assert "USA Computing Olympiad" in page
    page = client.get("/?level=college").get_data(as_text=True)
    assert "USA Computing Olympiad" not in page


def test_level_filter_and_multiple_levels(client, app):
    admin = _admin_client(app, "levelboss")
    _submit_level(admin, "Aardvark College Grant", ["college"])
    _submit_level(admin, "Badger Middle Contest", ["middle-school"],
                  "competition")
    _submit_level(admin, "Cobra Everyone Prize", ["middle-school",
                                                  "high-school", "college"])

    college = client.get("/?level=college").get_data(as_text=True)
    assert "Aardvark College Grant" in college
    assert "Cobra Everyone Prize" in college
    assert "Badger Middle Contest" not in college

    middle = client.get("/?level=middle-school").get_data(as_text=True)
    assert "Badger Middle Contest" in middle
    assert "Aardvark College Grant" not in middle

    # Levels combine with the other filters.
    page = client.get("/?level=middle-school&type=competition").get_data(
        as_text=True)
    assert "Badger Middle Contest" in page
    assert "Cobra Everyone Prize" not in page


def test_grade_filter_ignores_college_only_opportunities(client, app):
    admin = _admin_client(app, "gradeboss")
    _submit_level(admin, "Dingo College Only Fund", ["college"])
    page = client.get("/?grade=10").get_data(as_text=True)
    assert "Dingo College Only Fund" not in page


def test_blank_level_defaults_to_high_school(client, app):
    admin = _admin_client(app, "defaultboss")
    data = dict(SUBMISSION, name="Emu Default Level Award")
    post(admin, "/admin/opportunity/new", data)
    page = client.get("/?level=high-school").get_data(as_text=True)
    assert "Emu Default Level Award" in page


def test_unknown_level_is_rejected(client, app):
    admin = _admin_client(app, "badlevelboss")
    data = dict(SUBMISSION, name="Fox Bad Level", levels=["graduate"])
    response = post(admin, "/admin/opportunity/new", data)
    assert response.status_code == 400
    assert "Unknown level: graduate" in response.get_data(as_text=True)


def test_csv_accepts_level_shorthand(client, app):
    admin = _admin_client(app, "csvlevelboss")
    csv_text = (
        "name,organization,description,url,type,subjects,levels\n"
        "Gecko Grant,Gecko Org,A grant.,https://example.org/g,scholarship,"
        "biology,HS;College\n"
        "Heron Help,Heron Org,Volunteer work.,https://example.org/h,"
        "volunteering,biology,MS\n")
    response = post(admin, "/admin/import", {
        "file": (io.BytesIO(csv_text.encode()), "levels.csv")},
        content_type="multipart/form-data")
    assert response.status_code == 302

    assert "Gecko Grant" in client.get("/?level=college").get_data(
        as_text=True)
    assert "Heron Help" in client.get("/?level=middle-school").get_data(
        as_text=True)
    assert "Heron Help" not in client.get("/?level=high-school").get_data(
        as_text=True)
    exported = admin.get("/admin/export.csv").get_data(as_text=True)
    assert "high-school;college" in exported


def test_assistant_understands_levels():
    assert assistant.interpret("scholarships for college")["level"] == \
        "college"
    middle = assistant.interpret("math contests for middle school")
    assert middle["level"] == "middle-school"
    assert "grade" not in middle
    assert "level" not in assistant.interpret("research for a sophomore")


def test_old_database_is_upgraded_without_losing_data(tmp_path):
    """A database made before levels existed gains them on the next start."""
    import sqlite3
    import subprocess
    import sys
    old = tmp_path / "old.db"
    connection = sqlite3.connect(old)
    schema = open("schema.sql", encoding="utf-8").read()
    # Rebuild the old layout: no levels tables, no new types.
    schema = schema[:schema.index("-- Lookup table: who it is for")] + \
        schema[schema.index("CREATE TABLE IF NOT EXISTS opportunities"):]
    schema = schema.replace(
        "CREATE TABLE IF NOT EXISTS opportunity_levels (", "CREATE TABLE x (")
    connection.executescript(schema)
    connection.execute("INSERT INTO types (slug, name) VALUES "
                       "('competition', 'Competition')")
    connection.execute("INSERT INTO subjects (slug, name) VALUES "
                       "('biology', 'Biology')")
    connection.execute(
        "INSERT INTO opportunities (name, organization, description, url, "
        "type_id) VALUES ('Old Program', 'Org', 'Desc', 'https://x.org', 1)")
    connection.commit()
    connection.close()

    script = (
        "import app, db\n"
        "with app.app.app_context():\n"
        "    print(db.execute('SELECT l.slug FROM opportunity_levels ol "
        "JOIN levels l ON l.id = ol.level_id')[0]['slug'])\n"
        "    print(len(db.execute(\"SELECT 1 FROM types WHERE slug = "
        "'scholarship'\")))\n"
        "    print(db.execute('SELECT COUNT(*) AS n FROM opportunities')"
        "[0]['n'])\n")
    environment = dict(os.environ, AETHERSTAR_DB=str(old))
    result = subprocess.run([sys.executable, "-c", script],
                            capture_output=True, text=True, env=environment,
                            cwd=os.path.dirname(os.path.dirname(__file__)))
    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["high-school", "1", "1"]


def test_subject_counts_follow_the_level(client, app):
    admin = _admin_client(app, "countboss")
    _submit_level(admin, "Ibis College Grant", ["college"])

    def count(page, subject):
        pattern = rf"{subject}</span>\s*<span class=\"tile-count\">(\d+)"
        return int(re.search(pattern, page).group(1))

    everything = client.get("/").get_data(as_text=True)
    college = client.get("/?level=college").get_data(as_text=True)
    # The grant is filed under Biology, so the college count is at least 1
    # but smaller than the all-levels count. No college item is Chemistry.
    assert 1 <= count(college, "Biology") < count(everything, "Biology")
    assert count(college, "Chemistry") == 0


# ------------------------------------------------------------------- paging

def test_home_page_is_split_into_pages(client):
    first = client.get("/").get_data(as_text=True)
    assert first.count('<article class="card">') == 24
    assert "Page 1 of" in first
    assert "Next →" in first and "← Previous" not in first

    second = client.get("/?page=2").get_data(as_text=True)
    assert "Page 2 of" in second
    assert "← Previous" in second
    assert first.split('<h3><a href="')[1] != second.split('<h3><a href="')[1]


def test_bad_page_numbers_are_corrected(client):
    assert client.get("/?page=abc").status_code == 200
    assert client.get("/?page=-4").status_code == 200
    last = client.get("/?page=9999").get_data(as_text=True)
    assert "Next →" not in last          # clamped to the final page
    assert "← Previous" in last


def test_changing_a_filter_returns_to_page_one(client):
    page = client.get("/?page=2").get_data(as_text=True)
    subject_links = re.findall(r'class="tile[^"]*" href="([^"]+)"', page)
    assert subject_links
    assert all("page=" not in link for link in subject_links)


def test_small_results_have_no_pager(client):
    page = client.get("/?q=olympiad").get_data(as_text=True)
    assert 'class="pager"' not in page


# ------------------------------------------------------------ backup/restore

def _upload_restore(admin, data, confirm="RESTORE", name="backup.db"):
    return post(admin, "/admin/restore", {
        "file": (io.BytesIO(data), name), "confirm": confirm},
        content_type="multipart/form-data")


def test_backup_and_restore_are_admin_only(client, app):
    assert client.get("/admin/backup.db").status_code == 302
    register(client, "plainstudent")
    assert client.get("/admin/backup.db").status_code in (302, 403)
    response = _upload_restore(client, b"x")
    assert response.status_code in (302, 403)


def test_backup_downloads_a_real_database(client, app):
    admin = _admin_client(app, "backupboss")
    response = admin.get("/admin/backup.db")
    assert response.status_code == 200
    assert response.data.startswith(b"SQLite format 3")
    assert "aetherstar-backup-2026-12-02.db" in \
        response.headers["Content-Disposition"]


def test_restore_brings_back_accounts_exactly_as_backed_up(client, app):
    admin = _admin_client(app, "restoreboss")
    register(app.test_client(), "keepme")
    data = admin.get("/admin/backup.db").data

    register(app.test_client(), "lostme")          # created AFTER the backup
    response = _upload_restore(admin, data)
    assert response.status_code == 302

    def can_log_in(username):
        visitor = app.test_client()
        return post(visitor, "/login", {
            "username": username, "password": "correct-horse-1"}
        ).status_code == 302

    assert can_log_in("keepme")
    assert not can_log_in("lostme")
    assert can_log_in("restoreboss")


def test_restore_refuses_bad_input(client, app):
    admin = _admin_client(app, "pickyboss")
    good = admin.get("/admin/backup.db").data

    assert _upload_restore(admin, good, confirm="yes").status_code == 400
    response = _upload_restore(admin, b"this is not a database")
    assert response.status_code == 400
    assert "not a database file" in response.get_data(as_text=True)

    import sqlite3
    import tempfile
    path = os.path.join(tempfile.mkdtemp(), "empty.db")
    sqlite3.connect(path).execute("CREATE TABLE other (x)").connection.close()
    response = _upload_restore(admin, open(path, "rb").read())
    assert response.status_code == 400
    assert "does not look like an Aetherstar backup" in \
        response.get_data(as_text=True)
