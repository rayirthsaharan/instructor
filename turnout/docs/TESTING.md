# Testing

How Turnout is tested, how to run it, and what each group of tests proves. Counts are from a real run (see the date and commands at the bottom of each section).

## Run it

The team's one command runs lint, types and tests:

```
scripts/check.sh          # Windows: scripts\check.bat
scripts/check.sh --all    # the same, plus the slow screen tests
```

By hand, from the `turnout` folder with the virtual environment active:

```
pip install -r requirements-dev.txt
ruff check . && ruff format --check . && mypy turnout
pytest -q --ignore=tests/ui                     # logic tests: about 20 seconds
QT_QPA_PLATFORM=offscreen pytest -q tests/ui    # screen tests: several minutes
python -m turnout --self-check                  # opens the sample, builds every page, signs in twice
```

The checks are split because the logic tests need no screen and finish in seconds, while the screen tests start Qt and build the sample for many tests. Run the logic tests after every change and the screen tests before you share one.

No test calls the network or any paid service. Every test uses a temporary folder and a pinned clock (Monday, April 12, 2027, 9:00 am), so results do not depend on the day you run them.

## Logic tests (no screen needed)

823 tests in 26 files, all passing at the last run (20 seconds).

| File | Tests | What it proves |
|---|---:|---|
| `test_formatting.py` | 22 | Dates, times (`8:00 to 11:00 am`), hours and durations, plurals, lists of words. |
| `test_validation.py` | 11 | Every field rule: syntax, meaning, the duplicate email (with the existing person's id), warnings. |
| `test_shift_rules.py` | 11 | Overlap, rest, capacity, over-length shifts, repeating shifts, cancel and undo rules. |
| `test_matching.py` | 15 | The five score factors, exact points, ties, who is left out and why, unknown free times. |
| `test_kuhn.py` | 6 | Best assignment of people to roles against brute force on small cases. |
| `test_report_math.py` | 8 | Grouping, totals, comparison, rounding. |
| `test_review_fixes.py` | 11 | Month comparisons, labels, past-shift realism, at-risk text, Who to ask text. |
| `test_hardening_rules.py` | 29 | One running copy, private files, sample backups, lockout (also across a restart), same-name sign-in, restore checks, date and text limits, CSV overflow, correcting a closed shift, "You're booked" messages. |
| `test_storage.py` | 9 | The schema, foreign keys, transactions, backup and restore. |
| `test_services_core.py` | 26 | Booking, check-in, people, programs, coverage, with undo. |
| `test_services_more.py` | 32 | Reports, recruiting, volunteers, settings, import and export. |
| `test_demo_story.py` | 13 | The sample organization tells its story: 28 of 38 places, Daniel 91, Priya 85, Luis 77, hours 700 to 820, attendance 80 to 97 percent. |
| `test_questions.py`, `test_ask_headlines.py`, `test_ask_reading_table.py`, `test_ask_facts.py`, `test_ask_everyday.py` | 41, 14, 374, 24, 26 | Ask: every accepted and declined sample question read exactly, headlines for none, one and many results, and the facts in each answer. |
| `test_qa_ask_and_rules.py`, `test_qa_numbers.py`, `test_qa_recheck.py` | 27, 5, 11 | QA's independent checks: hand-calculated numbers, Ask edge cases, and the recheck of earlier fixes. |
| `test_properties.py` | 1 | A Hypothesis property test: random bookings never break the capacity or overlap rules. |
| `test_layers.py` | 6 | The layer rules (domain imports no one, only storage has SQL, UI calls services only, no file over 450 lines, no `datetime.now()` outside the clock). |
| `test_security.py` | 4 | Parameterized SQL only, PIN hashing, no secrets in the repository, text from files is data. |
| `test_speed.py` | 5 | 500 people and 2,000 shifts: each screen's data in well under a second; the sample builds in about 3 seconds. |
| `test_packaging.py` | 4 | Pinned requirements, run scripts, icons, the `--self-check` run leaves no files behind. |

## Screen tests (`tests/ui`)

313 tests in 18 files. They drive the real windows with pytest-qt in Qt's offscreen mode: the theme and widgets, every page, the flows (sign in, book, check in, add a person, import, undo), keyboard and accessibility checks, the PDF and error paths, and a gallery that builds every component.

| File | Tests |
|---|---:|
| `test_access.py` | 60 |
| `test_ui_widgets.py` | 41 |
| `test_app_flows.py` | 35 |
| `test_ui_shell.py` | 22 |
| `test_ui_gallery.py` | 18 |
| `test_people.py`, `test_settings.py` | 17, 17 |
| `test_reports.py` | 16 |
| `test_help.py` | 15 |
| `test_app_screens.py`, `test_ui_theme.py` | 13, 13 |
| `test_app_more.py` | 10 |
| `test_programs.py`, `test_qa_judge.py`, `test_volunteer_screens.py` | 8, 8, 8 |
| `test_ui_pdf_errors.py` | 6 |
| `test_reports_pdf.py` | 5 |
| `test_ask_report_link.py` | 1 |

The screen suite is the slow one (about 5 seconds of setup for each test that builds the sample). Its result is whatever `scripts/check.sh --all` prints on your computer.

## Why these groups

* **Rules live in `domain`**, so the strictest tests are fast and pure: no database, no screen.
* **Services tests** go through the same calls the screens use, so a passing service test means the screen has what it needs.
* **The story test** is the guard for the demonstration: if a change moves the sample away from the story the README tells, it fails.
* **The layers test** keeps the code explainable: you can say "the screen never touches SQL" and the build proves it.
* **The speed test** keeps the promise that a big organization stays fast.

## What is not tested

* The Windows and Mac builds of the packaged app were not run (only Linux).
* Screen readers were not tested; focus order and labels are checked in code only.
* Printing to a real printer; the PDF is generated and its text checked.
