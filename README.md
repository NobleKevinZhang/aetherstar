# AETHERSTAR

By Kevin Zhang
CS50 Fall 2026


# Summary

Aetherstar is a centralized website that gathers extracurricular opportunities for middle and high school students (competitions, summer programs, research, jobs, and online courses) into a searchable database, with a deadline calendar, an AI-powered assistant, and an account system to save your opportunities and applications.
Aetherstar is built with Python (Flask), SQLite, Jinja/HTML, CSS, and Javascript.

# GITHUB REPOSITORY 
URL: https://github.com/NobleKevinZhang/aetherstar/
**NOTE** This will go offline ~Jan 2027 for security reasons. 

# Video

URL: https://youtu.be/G5pbtVD5IUs


# Requirements

Python 3.9 or newer (Flask 3.0 or newer)
VSCode/PyCharm/IDE Environment 
Pip Library 
(Optional): pytest (for running system checks), AI packages for AI-powering the search bar


# Setup 

If you would like to access the latest, updated version of Aetherstar, type in <https:Aetherstar.org> into your browser. 
Otherwise, follow the implementation procedures below:

**Terminal-Line Implementation**
This requires the use of the command-line terminal in your IDE of choice.

```
cd aetherstar   # Moves terminal to inner folder
python -m venv venv   # Create a virtual environment 
source venv/bin/activate   # Windows: venv\Scripts\activate  || Activiate environment
pip install -r requirements.txt   # Installs packages listed in requirements.txt
flask --app app run --debug   # Loads Flask app and starts running the server
```

Now, you can open <http://127.0.0.1:5000>. This should load in 35 starter opportunities. In the folder, there is also a .csv file of over 1100 opportunities, the latest iteration of Aetherstar's database. To implement it on your local server, follow these procedures:

**1. Make Yourself an Admin**
This allows you to directly manage opportunities and load them onto your local version. 
If you are on <https:aetherstar.org>, there is nothing you need to do. 

1. Create an account on your local site
2. In the terminal: `flask --app app make-admin`
3. Type in your username

**2. Add the Opportunities**
1. Click "Manage" on the menu bar
2. Click "Choose File" and then select the CSV file
3. Press "Import CSV"

**Testing the Database**
`python -m pytest`

Aetherstar's local servers come with 55 automated tests in the test_app.py file. 
This is used in troubleshooting errors, and do not call on any real services or access any sensitive data (as it is a mockup). 

---

## What it does


| Feature | Location | How it Works |
|---|---|---|
| Browse by **subject** and **type** | Home page | Click a "subject" or "type" tile to limit your hunt. Each one adds  `?subject=` or `?type=` to the URL. |
| **Search bar** | Home page, Ask | Every word in the search query appear in the name, organization, or description. |
| Filters | "More filters" | Grade, difficulty, format, deadline window, free only, and distance from a state. |
| **Calendar sync** | Calendar page | A month grid, `.ics` downloads, "Add to Google Calendar", and a **private subscription link** that keeps a phone calendar up to date (see below). |
| **Ask Aetherstar** | Ask page | Type what you want in plain English. It works the same as a rudimentary search engine; AI implementation contingent on API tokens |
| **Applications** | Applications page | Start an application from any opportunity and sample prompts load automatically. Add prompts by hand or upload a `.txt`. Each answer has a **word counter** and **autosaves**. |
| Share & review | Opportunity page, "Share one" | Students can submit opportunities (held for admin review) and post ratings and experiences. Admin can directly add opportunities. |
| **Maintain the data** | Manage page (admins) | Add, edit, delete, approve submissions, **import and export CSV**. No need for editing the codebase. |


### How calendar syncing works


Each student acount generates a private URL like `/feed/<long-random-token>.ics`. Calendar apps (Google, Apple, Outlook) will re-download it every few hours, so any
opportunity a student saves along with deadlines set will show up on their phones automatically. Reminders are set for one week and ne day before. The token is the only "password", so the page tells students to keep the link private.

**NOTE**
Google Calendar can only subscribe to a URL that is reachable from the
internet, so the subscription link will only work on <Aetherstar.org> 
`.ics` file format work anywhere.


### Ask Aetherstar

* **Without an API key** Functions as a regular search engine, reading the 
question with simple rules ("free", "online", "sophomore", subject words) 
and runs the normal search.

* **With a key**: `pip install anthropic`, then set `ANTHROPIC_API_KEY`
  (and optionally `ANTHROPIC_MODEL`) before starting the app. This sends
  the question to Claude with 25 opportunities from our database, then asks
  Claude to choose and explain. That way, Claude can't hallucinate programs. 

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
College), and the Discover page has a "Who is it for?" row that can implement
this filter. Types now include Scholarship and Volunteering as well as Competition, Summer Program, Job /Internship, Research and Online Course.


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


## Backups Features

The CSV export holds opportunities only. A **backup** (Manage → Backup and
restore → Download backup) makes a copy of the whole database, including opportunities, accounts, applications, saved items, and reviews in SQLite file format. 


* **Back up regularly**, and always before a big import or a move. Keep
  backups private: they contain every student's data and password hashes.
* **To move hosts:** Download a backup, deploy the code on the new host
  (with a persistent disk and `AETHERSTAR_DB` pointing at it), sign in as an
  admin, and upload the file under *Restore from a backup*. If the new site
  has no admin yet, sign up, run `flask --app app make-admin`, then restore;
  the restored accounts replace the empty ones.
* **Restore replaces everything.** Before it does, the current database is
  saved next to the live file as `<name>.before-restore`. Only the most
  recent safety copy is kept.
* Uploads are limited to 25 MB. However, for the current scope of the website, this should be ok.


The Discover page shows 24 opportunities per page (`RESULTS_PER_PAGE` in
`app.py`).
