# Turnout build spec

Turnout is a **separate product** from Instructor, kept in `turnout/`. Ignore Instructor's PRD, ARCHITECTURE, DESIGN_SYSTEM, USER_FLOWS and "source manual" rules. Read this file, then the parts of `PLAN.md` it points to. Where they differ, **this file wins**.

Purpose: an entry for FBLA Coding & Programming 2026-27 (nonprofit volunteer management). High-school students must be able to explain every line to judges. Prefer clear, plain code over clever code.

## 1. Settled decisions
- Python 3.11+ (dev on 3.13), PySide6 widgets, stdlib `sqlite3`. **No other runtime dependency.** No Matplotlib: charts are painted with QPainter and used both on screen and in the PDF (QPdfWriter). No Qt Charts. No network code.
- Build everything in PLAN "Features": every must-have AND every add-on (Fill this shift, At-risk list, Copy a message, Backup and restore).
- Package `turnout/` with `domain/ services/ storage/ ui/ help/ demo/ assets/`; tests in `tests/`. Entry point `python -m turnout`.
- Layer rule: `domain` imports only the stdlib and itself (no Qt, no sqlite3). `storage` is the only place with SQL. `services` uses domain + storage, no Qt. `ui` calls services only, never storage. A test enforces this by reading imports.
- **Clock is injected.** `services.clock.Clock.now()`/`today()`. Nothing else calls `datetime.now()`/`date.today()`. Real mode uses the system clock. Sample mode has a pinned "sample day" stored in settings, so the demo is identical every time. Datetimes are naive local time stored as ISO text.
- Data folder: `~/Turnout/` (override with env `TURNOUT_HOME`; tests always use a temp dir). Sample data and real data are two separate files (`sample.db`, `turnout.db`); resetting the sample can never touch real data.
- US English, plain words, sentence case, no exclamation marks, no spelling errors. Times shown as `8:00 am`, dates as `Sat, April 17`. Never write "Are you sure?"; offer Undo.

## 2. Code standard (rating sheet: comments, naming, modularity)
- Every module opens with a docstring of one or two sentences on its job. Every public function/class has a docstring that says *why* or what a caller must know. Comments explain why, not what. See PLAN "Comments and naming".
- Full type hints; `ruff check`, `ruff format --check`, `mypy turnout` (strict on domain/services/storage) clean.
- Dataclasses (frozen where sensible), Enums, lists, dicts, sets, tuples used as in PLAN "Data structures in memory". No globals that change. Constants in `domain/constants.py`.
- Functions short, files under about 400 lines. No dead code, no TODOs.

## 3. Domain rules
- Database: PLAN "Database", plus `shift.title` and `shift.place`; `program.area`; `settings(key,value)`; a `neighbor_area` pair table. Foreign keys on. CHECK/UNIQUE constraints as listed. Schema version in `PRAGMA user_version`.
- Statuses. Volunteer: applicant, active, inactive, archived. Applicant stages: applied, screening, active; required steps: application reviewed, interview, orientation, background check. Becoming active requires every required step. Booking: booked, checked_in, attended, no_show, excused, cancelled. Shift: open, closed, cancelled.
- Validation returns a list of `Issue(field, level, message, code)`, level ERROR or WARNING, level kind SYNTAX or SEMANTIC. It never raises for bad input. Cover every row of PLAN "Input validation" with those messages, plus: names 1-80 chars after trimming; ages computed on the shift date; shift at most 12 hours, may cross midnight only if an explicit end date is later; phone stored as 10 digits, shown `(555) 555-0142`; warning when two shifts at different places are under 30 minutes apart; needed between 1 and 200.
- Matching: PLAN "The intelligent features", exact weights and formulas. `score = 35*skill_share + 25*(attended+4)/(attended+no_shows+5) + 15*interest_share + 15*min(days_since_last,28)/28 + area`. Never served = 28 days. No skills asked = share 1. No causes = share 1. Weights are adjustable in settings and must total 100. Result carries per-factor points, plain reasons, and a count of excluded people by reason (each person counted once under the first failing reason in this order: status is not counted at all, already on this shift not counted, missing certificate, too young, not free, booked elsewhere). A missing *preferred* skill only lowers the score; a missing *required* skill excludes ("missing a skill").
- Fill this shift: Kuhn's algorithm over all open places in a shift; places visited hardest-first, candidates in score order; returns a draft the coordinator approves. Property-test against brute force.
- Bookings: one transaction (`BEGIN IMMEDIATE`): place open, still eligible, no overlap (`a.start < b.end and b.start < a.end`), then save. Undo returns the previous state.
- Closing a shift: everyone booked must become attended / no_show / excused; attended minutes default to shift length and can be edited (quarter hours, a reason is needed above the shift length). Attended minutes are the only source of hours anywhere.
- At-risk: an active volunteer with at least 4 attended shifts whose days since the last one exceed twice their own median gap (minimum 21 days) and who has nothing booked.
- Skills gap: for open places in the next 30 days, by certificate/skill: open places vs. eligible active people; list where people are fewest per place.
- Reports: measure (hours, people, attendance rate, places filled, estimated value), group by (program, month, volunteer, skill, age band), date range, program filter, compare with (nothing, previous period, same period last year). Result = headline sentence generated from the numbers, totals, rows, chart series, footnotes. Five ready-made reports as in PLAN. Export PDF and CSV (UTF-8 with BOM; cells starting with = + - @ are prefixed with ' to stop spreadsheet formula injection). Hourly value default 36.14, source "Independent Sector, 2025", editable. Distinct people are never double counted in totals.
- Ask: PLAN "Ask" steps. `domain/questions.py` turns text into `Reading(intent, entities, confidence)`; `services/ask.py` runs it. At least 15 intents (people by skill/certificate/free time, short shifts, a person's hours in a period, a person's next shift, who is on a shift, who missed shifts, top volunteers, total hours, volunteer count, applicants waiting, expiring certificates, at-risk, coverage rate by program, my hours / my next shift for volunteers, help articles). Understands today, tomorrow, weekdays, "this/next week", "this weekend", month names, "last month", morning/afternoon/evening, fuzzy names and skills (`difflib`). Returns answer headline, rows, removable reading tags, and a target screen. Unknown → says so and offers the 3 closest questions. Volunteers can only ask about themselves, open shifts and help.
- Security: scrypt hashes with per-account salts, `hmac.compare_digest`; volunteer PIN 4 digits; 5 wrong tries = 30 second pause. Parameterized SQL only. Change log on every write to people, shifts, bookings, hours. Volunteer-facing services take the signed-in volunteer and cannot return another person's private fields.
- Backups: daily copy on start using the SQLite backup API, keep 7; restore checks integrity and schema version first and backs up the current file.
- CSV import of volunteers: preview with each row's issues, import only ready rows, handles BOM, `;` or `,`, extra columns, duplicate emails inside the file.

## 4. The sample story (must be exact; `tests/test_demo_story.py` proves it)
Organization "Riverbend Community Services"; sample day **Monday April 12, 2027, 9:00 am**. Fixed random seed. Every person invented. Coordinator Rosa Delgado, password `riverbend`. Volunteer Maya Chen, 16, PIN `2468`. Exactly 61 active volunteers, about 8 applicants, several archived. Programs: Food pantry, Tutoring, Park care, Senior visits. History: 12 months of closed shifts; future: 6 weeks.
- Week April 12-18, in order: Mon 4:00-6:00 Shelf restock, Riverbend Pantry, Stocker 4/4 · Wed 3:30-6:00 Homework help, Eastside Library, Tutor 3/4 · Thu 5:00-7:00 Food sorting, Riverbend Pantry, Packer 8/8 · Sat 8:00-11:00 Saturday distribution, Riverbend Pantry, Driver 1/2, Packer 6/6, Greeter 1/2 · Sat 1:00-3:00 Park cleanup, Mill Creek Park, Crew 5/12. So 28 of 38 covered, 10 open, 5 shifts and no others that week.
- Who to ask for the Saturday Driver: exactly Daniel Okafor 91 (35, 22, 15, 9, 10; attended 11 of 12; driver certificate to Nov 2027; last served 17 days ago), Priya Raman 85 (new), Luis Ortega 77 (attended 19 of 20; lacks preferred lifting training; last served 21 days ago). 50 not shown: 38 missing certificate, 12 not free. ("Booked elsewhere" stays a reason in the code, covered by a unit test, but the sample has no one in that state: a booking nobody can see on Coverage would be wrong.) Driver minimum age is 18.
- Booked on Saturday distribution: Ana Flores, Ben Whitaker, Chloe Nguyen, Jordan Reyes, Leila Haddad, Omar Aziz (Packer), Isaac Cole (Greeter), Sam Porter (Driver).
- Maya: 26.5 hours toward a goal of 40; next shift Thu Food sorting; Find a shift suggests exactly Homework help Tutor (tutors math, free Wednesdays), Saturday distribution Greeter (speaks Spanish, which it asked for), Park cleanup Crew (interest: environment); 1 more hidden because drivers must be 18.
- Fill this shift on Saturday distribution must show Kuhn moving someone (arrange people so first-come would fail).
- January-March 2027 hours by program: Food pantry is over half; others Tutoring > Park care > Senior visits; total 700-820 hours; 50-61 people; attendance rates 80-97%.
- At least 2 at-risk volunteers, 3 certificates expiring within 30 days, 1 clear skills gap (drivers).

## 5. Interface
Match `docs/mockups/*.png` closely (1024x680 at 1x; the PNGs are 2x). `docs/mockups/mockups.html` holds exact CSS sizes and colors. Also follow PLAN "Navigation", "Screens", "Visual system", "Accessibility", "Instructions and help".
- Tokens in `ui/theme.py`; no hex or pixel literals elsewhere. Themes: standard, high contrast. Text size 100/125/150% scales fonts and control heights with no clipped words (screens scroll). Reduced motion setting.
- Signature: `PlaceStrip` - filled places solid ink, open places high-vis with ink outline. High-vis is used only for open places.
- Screens. Start (first run: explore sample data / start with my own → create organization and coordinator password), Sign in. Coordinator: Coverage (+ Who to ask, Fill this shift, close shift, week arrows, add/edit shift), People (list, person page, add/edit, applicants board, CSV import, at-risk, archived), Programs (programs, skills gap, new shift with live "Before you create it" panel), Reports, Help, Settings (reached from the name at the bottom of the menu). Volunteer: Find a shift, My schedule, My hours (service record PDF), Help. Check-in screen (coordinator password to leave). Ask on every screen (Ctrl+K).
- Selected-shift detail for a covered shift lists who is booked, with remove (undo), copy message, and open check-in.
- Sample mode shows a quiet line in the menu: "Sample data" and the sample day, which can be moved to another day (so check-in can be demonstrated on Saturday) and **Reset sample data**.
- Every form shows errors under fields, moves focus to the first one, and keeps what was typed. Errors block; warnings ask once inline.
- Undo bar after booking, removing, archiving, closing. Empty states as in PLAN. Every screen has "How this works".
- Keyboard: full tab order, 3px focus ring, Ctrl+K Ask, F1 help, Ctrl+1..5 menu, Esc closes panels, Alt+Left back. Accessible names on every control; custom-painted widgets expose text (for example "Driver, 1 of 2 places filled").
- One `sys.excepthook`: log to file, plain message, app stays open.
- Help: searchable articles, a page mapping each phrase of the FBLA prompt to a screen with a button that opens it, keyboard shortcuts, credits.

## 6. Checks
Venv: `/home/user/turnout-venv` (`. /home/user/turnout-venv/bin/activate`). Run from `turnout/`. UI runs headless with `QT_QPA_PLATFORM=offscreen`. Checks: `ruff check . && ruff format --check . && mypy turnout && pytest -q`.
Do not touch anything outside `turnout/` (no Instructor logs or docs). Do not commit.
