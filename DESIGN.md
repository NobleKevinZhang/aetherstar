# Aetherstar: Design

## Overview

Aetherstar is a Flask app backed by SQLite. Pages are rendered on the server using Jinja templates, and JavaScript is used for the word counter in the application part, autosave, and chat box. The Routes live in a centralized file, and features live in other Python modules. 


**Python files:**
- app.py: The breathing center of the program: all routes, configurations, before/after-requests, template context, and Command Line-Interface commands (make-admin, reset-db) live in here. This file also handles the in-app search engine, browsing, saving, reviews, calendar, applications, admin-related tools, and accounts. 
- db.py: A SqLite3-based helper file that handles each database query in the app. It basically does the same purpose as db.execute("SELECT * FROM users WHERE id = ?, id) in SQL. Based on CS50's Finance assignment. 
- schema.sql: Stores all tables. Notably, I used Claude to set every statement to use IF NOT EXISTS so it can be re-run on an old database.
- search.py: The function filters_from_args() reads and cleans URL parameters, and the function search_opportunities() converts it into an SQL query. It also filters by distance in Python.
- opportunities.py: The function clean_opportunity() validates input, the function save_opportunity() writes it, and the function import_csv()/export_csv() handles bulk data.
- assistant.py: This implements the Ask Aetherstar logic (keyword mode, and the Claude connection when I get API credits from the college).
- helpers.py: Helper functions that are not related to the database itself. This includes: dates, deadline_info(), word_count(), parse_prompt_lines(), login_required, admin_required, CSRF helpers, and .ics generation (make_event, make_calendar, fold_line).
- geo.py: A dictoinary of U.S. state centers and the haversine distance function. Implemented using Claude
- seed.py and seed_data.py: Used for first-run setup. The function ensure_database() creates and fills a new database or upgrades an existing one. seed_data.py holds the lookup lists and the generic opportunities 
- backup.py: full-database backup, validation and restore, using SQLite's built-in backup API. Used for exporting all user accounts when I need to transfer systems

**Front-Facing Files**
This was written largely by Claude based on the front-facing code from my original implementation in Wix, plus some of my own mockup designs. 
- templates/: layout.html is the shared frame (navigation, flash messages, the banner heading block). The other pages extend it, and _macros.html and _opportunity_fields.html hold reusable pieces.
- static/app.js: Auto-submits the filter form, copy buttons, and confirm dialogs.
- static/wordcount.js: Live word counter, limit meter, and autosave
- static/ask.js: The chat box
- static/styles.css (layout) and static/brand.css (colors, fonts, the look).
- tests/: conftest.py builds a throwaway database and a pinned date, and test_app.py holds 55 tests. 

**Data Model (schema.sql):**
- Users holds accounts, with a unique calendar_token for their own opportunities
- subjects, types and levels are lookup tables
- opportunities is the core table, linked to subjects and levels through opportunity_subjects and opportunity_levels.
- opportunity_prompts holds sample essay prompts per opportunity.
- saved links users to bookmarked opportunities
- applications belongs to a user, and each has many prompts rows (the student's drafts).
- experiences holds reviews, with UNIQUE (opportunity_id, user_id).

Before any route runs, Aetherstar runs the functions load_user_and_check_csrf, which uses Cookies to determine who you are. If you are logged in, it will store you in g.user. Anyone without a valid CSRF token gets rejected (to prevent malicious actors from tricking your browser to submit a form on your behalf). Inspired by CS50's own cybersecurity lectures. 

## Key Design Decisions
These are a few examples of key design decisions that I made in the implementation of Aetherstar. 

1. I set subjects and levels as lookup tables with join tables. Each opportunity can have several subjects and several levels; storing them as a column or a comma-separated string would make filtering a bit awkward. I made search.py filter with the AI-generated "o.id IN (SELECT ... WHERE s.slug = ?)" to work around this issue. The cost is extra queries to attach the labels to results. _attach_labels(). When I added the different "levels" (middle school, high school, college), I designed seed.upgrade_database() to create the new table, insert the labels, and tag every previously exisiting opportunity from my old dataset "High School," so that existing databases keep their data. 

2. From my original implementation in Wix, I had a .CSV file of all the opportunities in my database. There are four ways Aetherstar's database receives information: an admin fills in the form, a student fills in the "Share" form, an admin uploads a .CSV file, and the default starter list. I designed two functions: clean_opportunity() and save_opportunity() to clean the data, provide any errors, and send clean data to the database. The main tradeoff is that there are different "forms" of data inputs, which means the function clean_opportunity has to handle each one. 

3. One of the biggest things that I wanted to change between my existing implementation in Wix and my new one is the search engine. The old search engine that was in my website felt rather unintuitive and poorly placed. To freshen it up, I primarily placed buttons as easy "filters," and did not make the mutually exclusive (unlike in my Wix version). The function search_opportunities() in search.py has filters (text, subject, type, level, grade, etc.) that can be combined with one another. I opted for a plain SQL "LIKE" due to the relatively smaller catalog size (a few thousand opportunities); however, that means you can't make any typos in your search query. 

## A Challenge I Overcame

The hardest challenge that I had to overcome was actually getting Aetherstar from my local computer environment onto a liver server and at my domain, aetherstar.org. I had to connect my local project to a GitHub repository, choose a hosting software, and connect the domain and certification over. 

After extensive research, I settled on Render because it connects directly with Github, and has starter-friendly pricing. PythonAnywhere was a strong contender, but had poor integration interfaces that would make my implementation a nightmare. 

My first issues began with connecting my local environment and GitHub. This required me to install the "Git" software on my local environment and computer, connect it to a new account (NobleKevinZhang), and authorize the connection on both ends (which was my first time actually going through this procedure). I worked with Claude to solicit resources on how to torubleshoot any missing packages, softwares, and greenlight any connection issues. 

The second problem was the domain name. As the domain name was registered through Wix, I had to connect it to Render and reconfigure the HTTPS certificate. I read through helpages from both Render and Wix, navigating Wix's convoluted layout to redirect CNAME and Hosting IPs to my render.com server, and manually request for new HTTPS certicicates. 

The result is that now it runs at aetherstar.org, on top of its original aetherstar.onrender.com (a much less SEO-friendly name). 

## Looking Back

One of the biggest flaws about the program is that my search engine requires perfect spelling, or the opportunity itself may fail to appear. I mitigated this using the extensive number of filters (more intuitive than only a search bar). Additionally, while the search method using LIKE across all names, organizations, and descriptions works well at a few thousand opportunties, it will run slower when that opportunity balloons to a much larger size (say 100k). While both of these issues are not very critical at the current moment, this is something that I should fix in terms of better long-term architecture. T

With more time, I would add password reset by email (and link accounts to email) and email reminders for deadlines. I would also check the Claude path in assistant.py, and have the Claude-integrated search AI ready for the website. The good news is that this is an existing project that I hope to continue, so I can wait for the College to fork over the API credits that Aetherstar badly needs. 

## AI Disclosure

I used Claude programming to flesh out the general architecture that I had designed for Aetherstar. 

Claude was used for: writing code, debugging coding-related issues, creating the test.py module to check for any local issues when implementing the program, and help reconfigure different sources of CSV information that I previously had or found. 

**EXAMPLE #1**
One of the biggest issues that I wanted was an interface refresh, which I asked Claude to base a new interface from my previous slide decks and the existing website's functionality (attached as HTML files and a PowerPoint presentation). Claude returned a rather unintuitive version, which I rejected and asked it to redesign with the search bar at the top of the page, and then the filters below it. Claude then returned a version, where I then adjusted the filter order to the current version (Subject, "Kind", and then the other filters, instead of its original "equal weighting" type), and also asked it to format the background layout to a deeper blue shade and add the logo as a favicon. 

**EXAMPLE #2**
My original version of Aetherstar did not have a very good Calendar system, and it did not link up to a unique account. To solve this, I asked Claude to implement a Calendar feature into a separate page, where all opportunity deadlines would be explicitly logged into the system. I also asked the system to create a system where it could be downlaoded into a .ics file. However, I later modified that prompt to include Google Calnedar implementation, and linked it up to my account system so that users could have a unique calendar (that is NOT acccessible by anyone else). Claude implemented this setup with very few flaws, and I largely accepted its output. 
