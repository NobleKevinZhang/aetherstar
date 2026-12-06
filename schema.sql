-- Aetherstar database schema (SQLite).
--
-- Read this file top to bottom: it is the best map of how the site's data
-- fits together.
--
--   users ──< saved >── opportunities ──< opportunity_subjects >── subjects
--     │                      │  ├─────────< opportunity_levels >── levels
--     │                      │  └─────────< opportunity_prompts
--     │                      └─ types
--     ├──< applications ──< prompts
--     └──< experiences >── opportunities

-- Every statement says IF NOT EXISTS, so this file is safe to run again on an
-- existing database. seed.upgrade_database() relies on that: when a new
-- table is added here, older databases pick it up automatically.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    hash TEXT NOT NULL,
    is_admin INTEGER NOT NULL DEFAULT 0,
    grade INTEGER CHECK (grade BETWEEN 9 AND 12),
    state TEXT,
    -- Secret token in the user's private calendar-feed URL
    calendar_token TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

-- Lookup table: general categories such as Biology or Mathematics
CREATE TABLE IF NOT EXISTS subjects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL
);

-- Lookup table: what kind of opportunity it is (competition, job, ...)
CREATE TABLE IF NOT EXISTS types (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL
);

-- Lookup table: who it is for (middle school, high school, college)
CREATE TABLE IF NOT EXISTS levels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    slug TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS opportunities (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    organization TEXT NOT NULL,
    description TEXT NOT NULL,
    url TEXT NOT NULL,
    type_id INTEGER NOT NULL REFERENCES types(id),
    -- Grades only describe high school (9-12). Use `levels` for middle
    -- school and college; the grade columns are ignored for those.
    min_grade INTEGER NOT NULL DEFAULT 9 CHECK (min_grade BETWEEN 9 AND 12),
    max_grade INTEGER NOT NULL DEFAULT 12 CHECK (max_grade BETWEEN 9 AND 12),
    -- 1 = foundational, 2 = intermediate, 3 = selective
    difficulty INTEGER NOT NULL DEFAULT 2 CHECK (difficulty BETWEEN 1 AND 3),
    mode TEXT NOT NULL DEFAULT 'online'
        CHECK (mode IN ('online', 'in-person', 'hybrid')),
    city TEXT,
    state TEXT,
    latitude REAL,
    longitude REAL,
    cost TEXT,
    is_free INTEGER NOT NULL DEFAULT 0,
    -- ISO date (YYYY-MM-DD). NULL means "rolling" or "see website".
    deadline TEXT,
    deadline_note TEXT,
    -- 1 when the date is a best guess based on previous years
    deadline_estimated INTEGER NOT NULL DEFAULT 1,
    -- Student submissions wait as 'pending' until an admin approves them
    status TEXT NOT NULL DEFAULT 'approved'
        CHECK (status IN ('approved', 'pending')),
    submitted_by INTEGER REFERENCES users(id) ON DELETE SET NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CHECK (min_grade <= max_grade)
);

CREATE INDEX IF NOT EXISTS opportunities_deadline ON opportunities (deadline);
CREATE INDEX IF NOT EXISTS opportunities_status ON opportunities (status);

-- Many-to-many: one opportunity can belong to several subjects
CREATE TABLE IF NOT EXISTS opportunity_subjects (
    opportunity_id INTEGER NOT NULL
        REFERENCES opportunities(id) ON DELETE CASCADE,
    subject_id INTEGER NOT NULL REFERENCES subjects(id),
    PRIMARY KEY (opportunity_id, subject_id)
);

-- Many-to-many: one opportunity can serve several levels (say middle AND
-- high school)
CREATE TABLE IF NOT EXISTS opportunity_levels (
    opportunity_id INTEGER NOT NULL
        REFERENCES opportunities(id) ON DELETE CASCADE,
    level_id INTEGER NOT NULL REFERENCES levels(id),
    PRIMARY KEY (opportunity_id, level_id)
);

-- Essay prompts that load automatically when a student starts an application
CREATE TABLE IF NOT EXISTS opportunity_prompts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    opportunity_id INTEGER NOT NULL
        REFERENCES opportunities(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    prompt_text TEXT NOT NULL,
    word_limit INTEGER
);

-- A student's bookmarked opportunities
CREATE TABLE IF NOT EXISTS saved (
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    opportunity_id INTEGER NOT NULL
        REFERENCES opportunities(id) ON DELETE CASCADE,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (user_id, opportunity_id)
);

-- One row per application a student is working on.
-- opportunity_id is NULL for custom applications the student typed in.
CREATE TABLE IF NOT EXISTS applications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    opportunity_id INTEGER REFERENCES opportunities(id) ON DELETE SET NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'planning'
        CHECK (status IN
               ('planning', 'in-progress', 'submitted', 'accepted',
                'declined')),
    deadline TEXT,
    notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS applications_user ON applications (user_id);

-- Each question in an application, with the student's draft answer
CREATE TABLE IF NOT EXISTS prompts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id INTEGER NOT NULL
        REFERENCES applications(id) ON DELETE CASCADE,
    position INTEGER NOT NULL,
    prompt_text TEXT NOT NULL,
    response TEXT NOT NULL DEFAULT '',
    word_limit INTEGER,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS prompts_application ON prompts (application_id);

-- Students sharing how an opportunity went. One per student per opportunity.
CREATE TABLE IF NOT EXISTS experiences (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    opportunity_id INTEGER NOT NULL
        REFERENCES opportunities(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    year INTEGER,
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    body TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (opportunity_id, user_id)
);
