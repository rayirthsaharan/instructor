-- Turnout database. The only place with table definitions; version is kept in PRAGMA user_version.
-- Dates are ISO text (2027-04-17), datetimes are naive local ISO text (2027-04-17T08:00:00).

CREATE TABLE account (
    id            INTEGER PRIMARY KEY,
    name          TEXT NOT NULL UNIQUE COLLATE NOCASE,
    role          TEXT NOT NULL CHECK (role IN ('coordinator', 'volunteer')),
    password_hash TEXT NOT NULL
);

CREATE TABLE volunteer (
    id              INTEGER PRIMARY KEY,
    name            TEXT NOT NULL CHECK (length(name) BETWEEN 1 AND 80),
    email           TEXT UNIQUE COLLATE NOCASE,
    phone           TEXT NOT NULL DEFAULT '',
    birth_date      TEXT NOT NULL,
    area            TEXT NOT NULL DEFAULT '',
    emergency_name  TEXT NOT NULL DEFAULT '',
    emergency_phone TEXT NOT NULL DEFAULT '',
    pin_hash        TEXT,
    status          TEXT NOT NULL CHECK (status IN ('applicant', 'active', 'inactive', 'archived')),
    stage           TEXT CHECK (stage IS NULL OR stage IN ('applied', 'screening', 'active')),
    archived_at     TEXT,
    goal_hours      REAL CHECK (goal_hours IS NULL OR goal_hours > 0),
    created_on      TEXT NOT NULL
);

CREATE TABLE skill (
    id   INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE
);
CREATE TABLE volunteer_skill (
    volunteer_id INTEGER NOT NULL REFERENCES volunteer(id) ON DELETE CASCADE,
    skill_id     INTEGER NOT NULL REFERENCES skill(id),
    PRIMARY KEY (volunteer_id, skill_id)
);

CREATE TABLE certificate (
    id           INTEGER PRIMARY KEY,
    volunteer_id INTEGER NOT NULL REFERENCES volunteer(id) ON DELETE CASCADE,
    type         TEXT NOT NULL COLLATE NOCASE,
    issued_on    TEXT NOT NULL,
    expires_on   TEXT NOT NULL,
    CHECK (expires_on > issued_on)
);

CREATE TABLE availability (
    id           INTEGER PRIMARY KEY,
    volunteer_id INTEGER NOT NULL REFERENCES volunteer(id) ON DELETE CASCADE,
    weekday      INTEGER NOT NULL CHECK (weekday BETWEEN 0 AND 6),
    start        TEXT NOT NULL,
    "end"        TEXT NOT NULL,
    CHECK ("end" > start)
);

CREATE TABLE cause (
    id   INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE COLLATE NOCASE
);
CREATE TABLE volunteer_interest (
    volunteer_id INTEGER NOT NULL REFERENCES volunteer(id) ON DELETE CASCADE,
    cause_id     INTEGER NOT NULL REFERENCES cause(id),
    PRIMARY KEY (volunteer_id, cause_id)
);

CREATE TABLE program (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL UNIQUE COLLATE NOCASE,
    area        TEXT NOT NULL DEFAULT '',
    archived_at TEXT
);
CREATE TABLE program_cause (
    program_id INTEGER NOT NULL REFERENCES program(id) ON DELETE CASCADE,
    cause_id   INTEGER NOT NULL REFERENCES cause(id),
    PRIMARY KEY (program_id, cause_id)
);

CREATE TABLE neighbor_area (
    area_a TEXT NOT NULL COLLATE NOCASE,
    area_b TEXT NOT NULL COLLATE NOCASE,
    CHECK (area_a < area_b),
    PRIMARY KEY (area_a, area_b)
);

CREATE TABLE shift (
    id         INTEGER PRIMARY KEY,
    program_id INTEGER NOT NULL REFERENCES program(id),
    title      TEXT NOT NULL,
    place      TEXT NOT NULL,
    starts_at  TEXT NOT NULL,
    ends_at    TEXT NOT NULL,
    status     TEXT NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed', 'cancelled')),
    series_id  INTEGER,
    CHECK (ends_at > starts_at)
);
CREATE INDEX shift_start ON shift(starts_at);

CREATE TABLE shift_role (
    id               INTEGER PRIMARY KEY,
    shift_id         INTEGER NOT NULL REFERENCES shift(id) ON DELETE CASCADE,
    name             TEXT NOT NULL,
    needed           INTEGER NOT NULL CHECK (needed >= 1),
    min_age          INTEGER NOT NULL DEFAULT 0 CHECK (min_age >= 0),
    certificate_type TEXT NOT NULL DEFAULT '' COLLATE NOCASE,
    UNIQUE (shift_id, name)
);
CREATE TABLE role_skill (
    role_id  INTEGER NOT NULL REFERENCES shift_role(id) ON DELETE CASCADE,
    skill_id INTEGER NOT NULL REFERENCES skill(id),
    kind     TEXT NOT NULL CHECK (kind IN ('required', 'preferred')),
    PRIMARY KEY (role_id, skill_id)
);

CREATE TABLE booking (
    id             INTEGER PRIMARY KEY,
    role_id        INTEGER NOT NULL REFERENCES shift_role(id) ON DELETE CASCADE,
    volunteer_id   INTEGER NOT NULL REFERENCES volunteer(id),
    status         TEXT NOT NULL CHECK (
        status IN ('booked', 'checked_in', 'attended', 'no_show', 'excused', 'cancelled')
    ),
    checked_in_at  TEXT,
    minutes        INTEGER CHECK (minutes IS NULL OR minutes BETWEEN 0 AND 1440),
    note           TEXT NOT NULL DEFAULT '',
    UNIQUE (role_id, volunteer_id)
);
CREATE INDEX booking_volunteer ON booking(volunteer_id);

CREATE TABLE applicant_step (
    volunteer_id INTEGER NOT NULL REFERENCES volunteer(id) ON DELETE CASCADE,
    step         TEXT NOT NULL CHECK (step IN ('application', 'interview', 'orientation', 'background')),
    done_on      TEXT NOT NULL,
    PRIMARY KEY (volunteer_id, step)
);

CREATE TABLE saved_report (
    id       INTEGER PRIMARY KEY,
    name     TEXT NOT NULL UNIQUE COLLATE NOCASE,
    settings TEXT NOT NULL
);

CREATE TABLE settings (
    key   TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE change_log (
    id        INTEGER PRIMARY KEY,
    at        TEXT NOT NULL,
    actor     TEXT NOT NULL,
    record    TEXT NOT NULL,
    record_id INTEGER NOT NULL,
    summary   TEXT NOT NULL,
    before    TEXT NOT NULL DEFAULT '',
    after     TEXT NOT NULL DEFAULT ''
);
CREATE INDEX change_record ON change_log(record, record_id);

-- Rows of the change log are only ever added.
CREATE TRIGGER change_log_no_update BEFORE UPDATE ON change_log
BEGIN SELECT RAISE(ABORT, 'change_log rows cannot be changed'); END;
CREATE TRIGGER change_log_no_delete BEFORE DELETE ON change_log
BEGIN SELECT RAISE(ABORT, 'change_log rows cannot be deleted'); END;

-- Wrong sign-in tries and when a pause began (wall-clock seconds), kept across restarts.
CREATE TABLE sign_in_try (
    key       TEXT PRIMARY KEY,
    wrong     INTEGER NOT NULL,
    locked_at REAL
);
