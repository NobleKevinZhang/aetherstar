# Aetherstar

A website that gathers extracurricular opportunities for high school
students (competitions, summer programs, research, jobs, online courses)
into one searchable place, with a deadline calendar, an AI assistant, and
an application manager with a live word counter.

Built with **Python (Flask), SQLite, Jinja HTML templates, CSS, and
JavaScript**, and organised the way a CS50 project is: readable code,
comments that explain *why*, and plain tools you can learn from.

---

## Quick start

```
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
flask --app app run --debug
```

Open <http://127.0.0.1:5000>. The first run creates the database and loads
about 35 starter opportunities automatically.

**Make yourself an admin** (so you can use the *Manage* page):

1. Sign up on the site.
2. In the terminal: `flask --app app make-admin` and type your username.

**Run the tests:** `python -m pytest`

---

## What it does

| Feature | Where | How it works |
|---|---|---|
| Browse by **subject** and **type** | Home page | Click a subject tile or a type chip. Each is a plain link that adds `?subject=` or `?type=` to the URL. |
| **Search bar** | Home page | Every word must appear in the name, organization, or description. |
| Filters | "More filters" | Grade, difficulty, format, deadline window, free only, and distance from a state. |
| **Calendar sync** | Calendar page | A month grid, `.ics` downloads, "Add to Google Calendar", and a **private subscription link** that keeps a phone calendar up to date (see below). |
| **Ask Aetherstar** | Ask page | Type what you want in plain English. Uses Claude if an API key is set, otherwise a built-in keyword matcher. |
| **Applications** | Applications page | Start an application from any opportunity and its sample prompts load automatically. Add prompts by hand, paste many, or upload a `.txt`. Each answer has a **word counter** and **autosaves**. |
| Share & review | Opportunity page, "Share one" | Students submit opportunities (held for admin review) and post ratings and experiences. |
| **Maintain the data** | Manage page (admins) | Add, edit, delete, approve submissions, **import and export CSV**. No code changes needed. |

### How calendar syncing works

Students get a private URL like `/feed/<long-random-token>.ics`. Calendar
apps (Google, Apple, Outlook) re-download it every few hours, so any
opportunity a student saves, and any application deadline they set, shows
up on their phone automatically with reminders one week and one day
before. The token is the only "password", so the page tells students to
keep the link private.

Google Calendar can only subscribe to a URL that is reachable from the
internet, so the subscription link works once the site is deployed (not
on `127.0.0.1`). Downloaded `.ics` files work anywhere.

### The AI assistant

* **Without an API key** it reads the question with simple rules ("free",
  "online", "sophomore", subject words) and runs the normal search.
* **With a key**: `pip install anthropic`, then set `ANTHROPIC_API_KEY`
  (and optionally `ANTHROPIC_MODEL`) before starting the app. We send
  Claude the question plus up to 25 candidate opportunities **from our own
  database** and ask it to choose and explain. It can only recommend
  items from that list, so it cannot invent programs. If the call fails
  for any reason the site falls back to the basic mode.

The Claude path could not be run in the environment where this project was
written (no API key), so test it once with your own key. The fallback and
everything else is covered by tests.

---

## Project layout

```
app.py              Routes: what each URL does. Start reading here.
helpers.py          Dates, word counts, .ics files, login and CSRF checks
db.py               Small wrapper around sqlite3: db.execute("SELECT ...", value)
schema.sql          All tables, with comments. The map of the data.
backup.py           Download and restore a full copy of the database
opportunities.py    Validate, save, import and export opportunities
search.py           Turns URL filters into one SQL query
assistant.py        The Ask Aetherstar logic
geo.py              U.S. state centers and distance
seed.py             Fills a brand-new database
seed_data.py        The starter opportunities
templates/          Jinja HTML pages (layout.html is the shared frame)
static/styles.css   Layout and components (reads colors from brand.css)
static/brand.css    The Aetherstar look: colors, fonts, dusk sky, banner
static/*.png, *.svg Logo, favicon and the rhombus decorations
static/app.js       Filter auto-submit, copy buttons, confirmations
static/wordcount.js Word counter, limit meter, autosave
static/ask.js       The chat box
tests/              55 automated tests
```

## Levels: middle school, high school, college

Every opportunity has one or more **levels** (Middle School, High School,
College), and the Discover page has a "Who is it for?" row that filters by
level. Levels are a lookup table like subjects, so an opportunity for
several levels is one row that carries several labels. Types now include
Scholarship and Volunteering as well as Competition, Summer Program, Job /
Internship, Research and Online Course.

* **Grades 9 to 12 only describe high school.** The grade filter, and the
  grade tag on cards, apply only to opportunities labelled High School.
* **Adding many at once:** copy `opportunities_template.csv`, fill in one row
  per opportunity, and use *Import CSV* on the Manage page. In the `levels`
  column write one or more of `MS`, `HS`, `College` separated by semicolons
  (`HS;College`). A blank `levels` cell means High School. `type` and
  `subjects` use the names shown on the site, and `subjects` can also be a
  semicolon list. Rows with problems are skipped and reported; re-importing
  a row with the same name and organization updates it instead of
  duplicating it.
* **Upgrading an existing database:** nothing to do. On start,
  `seed.upgrade_database()` adds the new tables, types and levels and labels
  every older opportunity High School, without touching your accounts or
  applications.

## Backups and moving to a new host

The CSV export holds opportunities only. A **backup** (Manage → Backup and
restore → Download backup) is a copy of the whole database: opportunities,
accounts, applications, saved items and reviews. It is a plain SQLite file,
so any host that can run the site can use it.

* **Back up regularly**, and always before a big import or a move. Keep
  backups private: they contain every student's data and password hashes.
* **To move hosts:** download a backup, deploy the code on the new host
  (with a persistent disk and `AETHERSTAR_DB` pointing at it), sign in as an
  admin, and upload the file under *Restore from a backup*. If the new site
  has no admin yet, sign up, run `flask --app app make-admin`, then restore;
  the restored accounts replace the empty ones.
* **Restore replaces everything.** Before it does, the current database is
  saved next to the live file as `<name>.before-restore`. Only the most
  recent safety copy is kept.
* Uploads are limited to 25 MB. A backup with thousands of accounts and
  applications is still far smaller than that.

The Discover page shows 24 opportunities per page (`RESULTS_PER_PAGE` in
`app.py`).

## Look and feel

The visual identity comes from the Aetherstar presentation (dusk gradient,
arrow title banner, rhombus shapes, small-caps display type) shifted to a
blue palette. **Everything about the look lives in `static/brand.css`**:
change the `--dusk-*` colors there to re-tint the whole site, or `--accent`
for buttons and links. Pages put their title in `{% block heading %}`, which
`layout.html` turns into the arrow banner. Dark mode follows the device.
`logo-gold.png` is the original gold logo, kept in case you want it back.

## Design decisions

**Flask + SQLite, no front-end framework.** Every page is rendered on the
server and every filter is a normal link or form. That keeps the code easy
to follow, makes pages shareable (the URL *is* the search), and means the
site still works if JavaScript fails. JavaScript only adds conveniences:
the word counter, autosave, and the chat box.

**One validation path for opportunities.** The admin form, the student
"Share one" form, the CSV import, and the seed script all call
`clean_opportunity()` then `save_opportunity()`. A rule such as "grades
must be 9 to 12" lives in exactly one place.

**Easy to maintain.** Subjects and types are database tables, not code.
Everything about an opportunity can be edited on the Manage page, and
export, edit in a spreadsheet, import round-trips cleanly. For in-person
programs with no coordinates, the state's center is filled in
automatically.

**Student submissions are moderated.** They are saved with status
`pending` and only admins (and the author) can see them until approved.

**Deadlines are honest.** Programs change dates every year. Each
opportunity records whether its date is an estimate
(`deadline_estimated`) and the site shows "(est.)" everywhere it appears,
including in calendar events. Rolling programs have no date and are
labelled instead of being given a fake one.

**Distance is approximate on purpose.** Students pick a state and we
measure from its center with the haversine formula. No street addresses
are collected, which avoids storing location data and needs no outside
geocoding service.

**Word counting is identical in Python and JavaScript.** Both split on
whitespace (`helpers.word_count` and `countWords` in `wordcount.js`), so
the number you see while typing equals the number saved, and a test
checks the Python side.

**Security basics.**
* Passwords are hashed (Werkzeug), never stored as text.
* All SQL uses `?` placeholders, so user text can never become SQL.
* Jinja escapes all output; the chat script builds the page with
  `textContent` rather than HTML strings (a test checks that
  `<script>` in a review is escaped).
* Every POST needs a CSRF token (form field or `X-CSRF-Token` header).
  Writing the tests found a real bug here: an empty token used to match
  an empty session, so the check is now `bool(expected) and compare`.
* Login `next=` redirects must stay on this site.
* Students can only open their own applications (tests check this).

## Things to do before a real launch

* **Verify the starter data.** Dates marked "(est.)" are best guesses for
  the 2026-27 cycle, and the sample application prompts are generic
  starting points, not copies of any official form. Check each program's
  website and correct it on the Manage page.
* Set `AETHERSTAR_SECRET` to a long random value, serve over HTTPS, and
  run with a production server such as gunicorn (not `flask run`).
* Add login rate limiting and password reset by email.
* Back up `instance/aetherstar.db` (or use *Export CSV* regularly; note
  the CSV does not include accounts or applications).

## Credits

Original concept and content from [aetherstar.org](https://www.aetherstar.org).
