# Testing

How Turnout is tested, how to run it, and what each group of tests proves. Counts are from a real run (see the date and commands at the bottom of each section).

## Run it

```
. .venv/bin/activate            # or use the venv from run.command / run.bat
pip install -r requirements-dev.txt
ruff check . && ruff format --check . && mypy turnout
pytest -q --ignore=tests/ui     # logic tests: about 20 seconds
QT_QPA_PLATFORM=offscreen pytest -q tests/ui   # screen tests: several minutes
python -m turnout --self-check  # opens the sample, builds every page, signs in twice
```

No test calls the network or any paid service. Every test uses a temporary folder and a pinned clock (Monday, April 12, 2027, 9:00 am), so results do not depend on the day you run them.

## Logic tests (no screen needed)

427 tests collected in 21 files. Last full run (13 seconds): 393 passed, 11 expected failures marked xfail, and 23 failed. The 23 failures are all in the Ask tests and `test_layers.py` (the question reader was being rewritten at the time) plus the packaged self-check that depends on it; none touch the rules below. Run it again before you rely on it.

| File | Tests | What it proves |
|---|---:|---|
| `test_formatting.py` | 22 | Dates, times (`8:00 to 11:00 am`), hours (`1 hour`), plurals, lists of words. |
| `test_validation.py` | 11 | Every field rule: syntax errors, meaning errors, the duplicate email (with the existing person's id), warnings. |
| `test_shift_rules.py` | 11 | Overlap, rest, capacity, over-length shifts, repeating shifts, the cancel and undo rules. |
| `test_matching.py` | 15 | The 5 score factors, exact points, ties, who is left out and why. |
| `test_kuhn.py` | 6 | Best assignment of people to roles (Kuhn's algorithm) against brute force on small cases. |
| `test_report_math.py` | 8 | Grouping, totals, comparison, rounding. |
| `test_questions.py` | 41 | Ask reads 19 kinds of question, typos, dates, names; about 40 sentences. |
| `test_ask_headlines.py` | 14 | Every Ask headline for none, one and many results. |
| `test_storage.py` | 9 | The schema, foreign keys, transactions, backup and restore. |
| `test_services_core.py` | 26 | Booking, check-in, people, programs, coverage, with undo. |
| `test_services_more.py` | 32 | Reports, recruiting, volunteers, settings, import and export. |
| `test_hardening_rules.py` | 22 | Unknown free times, correcting a closed shift, one running copy, private files, sample backups, lockout, same-name sign-in, restore shape check, date and text limits, CSV overflow, "You're booked" messages. |
| `test_ask_reading_table.py` | 134 | Every accepted and declined sample question, read exactly. |
| `test_qa_ask_and_rules.py`, `test_qa_numbers.py` | 27, 5 | QA's independent checks: hand-calculated numbers and the open Ask defects. |
| `test_review_fixes.py` | 11 | Month comparisons, labels, past-shift realism, at-risk text, Who to ask text. |
| `test_demo_story.py` | 13 | The sample organization tells its story: 28 of 38 places, Daniel 91, Priya 85, Luis 77, hours 700 to 820, attendance 80 to 97 percent. |
| `test_properties.py` | 1 | A Hypothesis property test: random bookings never break the capacity or overlap rules. |
| `test_layers.py` | 6 | The layer rules (domain imports no one, only storage has SQL, UI calls services only, no file over 450 lines, no `datetime.now()` outside the clock). |
| `test_security.py` | 4 | Parameterized SQL only, PIN hashing, no secrets in the repository, text from files is data. |
| `test_speed.py` | 5 | 500 people and 2,000 shifts: each screen's data in well under a second; the sample builds in about 3 seconds. |
| `test_packaging.py` | 4 | Pinned requirements, run scripts, icons, the `--self-check` run leaves no files behind. |

## Screen tests (`tests/ui`)

They drive the real windows with pytest-qt in Qt's offscreen mode. They cover the theme and widgets, every page, the flows (sign in, book, check in, add a person, import, undo), the PDF and error paths, and a gallery that builds every component. They are slower because Qt is started and the sample is built for many of them.

Collected: 217 tests in 13 files (`test_app_flows` 34, `test_ui_widgets` 41, `test_ui_shell` 22, `test_ui_gallery` 18, `test_people` 17, `test_reports` 16, `test_help` 15, `test_settings` 14, `test_ui_theme` 13, `test_programs` 8, `test_volunteer_screens` 8, `test_ui_pdf_errors` 6, `test_reports_pdf` 5).

Last run: the screen suite is slow (about 5 seconds of setup for each test that builds the sample, so the whole suite takes well over 20 minutes on a small machine) and was **not run to the end** while the screens were still being finished. In the part that did run, the sample-controls test in `test_app_flows.py` failed because the label under test showed "Sample data" without the day. Run the suite yourself before you rely on it, and replace this paragraph with the result.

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
