# Turnout

Turnout helps a small nonprofit recruit, organize and schedule its volunteers, keep their records,
and report on their hours. It runs on one computer, saves to one file, and needs no internet and
no account anywhere.

> Entry for FBLA Coding & Programming 2026-27 (nonprofit volunteer management).
> Team: ______________________  School: ______________________  Author(s): ______________________
> Adviser: ______________________

**Made with AI.** The plan, design, code, tests and documents were generated with Claude (Anthropic)
through Claude Code, at the team's direction. See [AI_USE.md](AI_USE.md). Libraries, the font and
the sources of facts are in [CREDITS.md](CREDITS.md).

## Who it is for

- **A volunteer coordinator** at a food pantry, library program, park group or similar. They see
  who is needed this week, who to ask, who showed up, and what to tell the board.
- **A volunteer**, such as a student, who signs in with a name and 4-digit PIN to find shifts that
  suit them, see their schedule and print a service record.

## Start it

You need Python 3.11 or newer (<https://www.python.org/downloads/>; on Windows tick "Add python.exe
to PATH"). The first start needs the internet once, to install the Qt library. After that it works
offline.

| Computer | Do this |
| --- | --- |
| Windows | Double-click `run.bat` |
| Mac | Double-click `run.command`. If macOS says it cannot open it, right-click the file, choose Open, then Open again (needed once) |
| Any, from a terminal | `python -m venv .venv`, activate it, `pip install -r requirements.txt`, then `python -m turnout` |

Both scripts work from a folder with spaces in its name. They make a private `.venv` folder next to
the scripts and do not change anything else on the computer. If Python is missing or too old, the
window says so and says what to install.

**Packaged app (no Python needed).** `packaging/build.bat` (Windows) or `packaging/build.command`
(Mac) builds a folder called `Turnout` in `packaging/dist`. Copy that folder to any computer of the
same kind and start `Turnout.exe` (Windows) or `Turnout.app` (Mac). The build runs the app's own
`--self-check` at the end and fails if the app cannot open the sample data and build every screen.
A build made on Linux was checked here; builds for Windows and Mac have to be made on those systems,
and have not been run by the author of this file.

Your data lives in a folder called `Turnout` in your home folder (`TURNOUT_HOME` changes it).

## Sign in with the sample data

On the first screen choose **Explore with sample data**. It is an invented organization,
Riverbend Community Services, and the date is fixed at Monday, April 12, 2027, so it looks the same
every time. A "Sample data" line in the menu lets you move to another day (try Saturday, April 17,
to show check-in) and reset the sample. Sample data and your own data are separate files.

| Who | Name | Password or PIN |
| --- | --- | --- |
| Coordinator | Rosa Delgado | `riverbend` |
| Volunteer | Maya Chen (age 16) | PIN `2468` |

## A two-minute tour

1. Sign in as Rosa. **Coverage** shows this week: 28 of 38 places are filled, 10 are open.
2. Choose Saturday distribution, then the open Driver place. **Who to ask** ranks three people
   (Daniel Okafor 91, Priya Raman 85, Luis Ortega 77), with the points behind each score and a note
   that 50 other people are not shown and why.
3. Book Daniel. An **Undo** bar appears. Then choose **Fill this shift**: it plans every open
   place at once and may move a person to a place where they are needed more.
4. Open **People**. Search by a skill, open the applicant board, and look at the at-risk list
   (regulars who have gone quiet).
5. Open **Reports**, choose Hours by program for January to March 2027, and export a PDF or CSV.
6. Press **Ctrl+K** and type "Who can drive on Saturday morning?". Ask shows how it read your
   question, and you can remove any part of that reading.
7. Sign out, then sign in as Maya (PIN 2468). **Find a shift** suggests three shifts with the
   reason for each, and says why one more is hidden (drivers must be 18).

## How each phrase of the FBLA prompt maps to a screen

The same table is in the app, on the Help screen, with a button for each row.

| Prompt phrase | Where in Turnout |
| --- | --- |
| Recruit volunteers | People: applicant board (applied, screening, active); Programs: skills gap list |
| Organize volunteers | People: profiles with skills, certificates and expiry dates, free times, interests; search and filters |
| Manage volunteers | People: add, edit, archive, restore, CSV import with preview, change history, at-risk list |
| Coordinate volunteers | Coverage: every shift and open place; Who to ask; Fill this shift |
| Manage service opportunities | Programs: programs, shifts, roles, weekly repeats, "Before you create it" check |
| Maintain records | Change log on every person; hours are never deleted; Settings: backup and restore |
| Monitor participation | Check-in screen, close shift, attendance and hours in Reports |
| Needs of volunteers | Find a shift, My schedule, My hours, service record PDF |
| Needs of organization leaders | Reports: builder, five ready-made reports, saved reports, PDF and CSV |

## Where things are

```text
run.bat, run.command     double-click starters
requirements*.txt        pinned library versions
turnout/
  domain/    the rules: validation, matching, Kuhn's algorithm, question reading, report math
  storage/   the only code that contains SQL (SQLite), plus schema.sql
  services/  one function per thing a person can do; returns ready-to-show records
  ui/        the screens (PySide6); calls services only
  help/      help articles and the prompt-to-screen page
  demo/      the invented sample organization
  assets/    the font
tests/       automated tests (tests/ui drives the screens)
packaging/   icon, PyInstaller recipe and build scripts
docs/        PLAN.md, SPEC.md, SERVICES.md, CODE_TOUR.md, TESTING.md
```

New to the code? Start with [docs/CODE_TOUR.md](docs/CODE_TOUR.md). The layer rule (screens call
services, services call rules and storage, rules call nothing else) is enforced by a test.

## Run the checks

```text
pip install -r requirements-dev.txt
ruff check . && ruff format --check . && mypy turnout && pytest -q
```

On a computer with no display, set `QT_QPA_PLATFORM=offscreen` before `pytest`. What each test
group covers, with counts, is in [docs/TESTING.md](docs/TESTING.md).

## Known limits

- **One computer.** All data is one SQLite file. Two people cannot edit from two computers at once,
  and there is no sync. Use Settings to make a backup and copy it elsewhere.
- **No online sign-up and no email or text sending.** Volunteers are added by the coordinator, or by
  CSV import. "Copy a message" puts text on the clipboard; you paste it into your own email or phone.
- **Ask answers plain questions about your people, shifts and hours**, by rules, not by an AI model. When it does not
  understand it says so and offers three questions it can answer.
- **Sign-in is for a shared desk computer.** The coordinator password and volunteer PINs are
  hashed, and five wrong tries pause that name for 30 seconds, but there is no account recovery:
  a lost coordinator password means restoring from a backup or starting over.
- **Windows and Mac builds** were not produced or run in the place this was written (Linux). The
  start scripts and build scripts are written for both and were exercised here on Linux only.
- English only. Dates and times use US style.
