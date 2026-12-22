# Code tour

For the people who will present Turnout but did not type it. Read this once through, then read
the files in the order below with the app open next to you. File and function names are given
without line numbers, because line numbers change and names do not. Use your editor's search
(Ctrl+Shift+F) to jump to any name.

## 1. The shape in one minute

```text
ui/        what you see           calls only services
services/  what a person can do   book, check in, close a shift, run a report, answer a question
domain/    the rules              plain Python: no screen, no database
storage/   the only SQL           one file, SQLite
```

An arrow means "calls": **ui to services to (domain and storage)**. Rules never call screens or
the database, which is why most of the rules can be tested in milliseconds with no app open.
`tests/test_layers.py` reads every import and fails if any layer reaches past its neighbor.

Two more folders: `demo/` builds the invented sample organization through the same storage code the
app uses, and `help/` holds the help articles as Python data.

## 2. Reading order

Read in this order. Each step needs only the ones before it.

1. `domain/constants.py`: every fixed number (weights, limits, 28 rest days, 21 at-risk days).
2. `domain/models.py`: the nouns. `Volunteer`, `Shift`, `ShiftRole`, `Booking`, and the status enums
   (`BookingStatus`, `ShiftStatus`, `VolunteerStatus`).
3. `domain/issues.py` and `domain/validation.py`: how bad input becomes a list of `Issue`s (never an
   exception).
4. `domain/eligibility.py`: `check_booking`, the rules that stop a booking.
5. `domain/matching.py`: reliability, rest days, `score_person`, `rank_people`.
6. `domain/kuhn.py`: Fill this shift. About 40 lines.
7. `domain/metrics.py`, `domain/report_math.py`: at-risk and report totals.
8. `domain/questions.py` and `question_intents.py`: how Ask reads a sentence.
9. `storage/schema.sql`: the tables. Then `storage/database.py` (transactions) and
   `storage/bookings.py` (one repository, as a sample of the others).
10. `services/results.py` (`Result`, `Undo`), then `services/booking.py`, `matching.py`,
    `attendance.py`, `reports.py`, `ask.py`. `docs/SERVICES.md` lists every service.
11. `ui/app.py`, `ui/shell.py`, then one screen: `ui/pages/coverage.py`.
12. `tests/`: read `test_demo_story.py` last. It is the app's promise, written as code.

## 3. One worked trace: Rosa books Daniel

Rosa Delgado (the coordinator) opens Coverage, picks the open Driver place on Saturday
distribution, and presses **Book Daniel**. Here is every step, by file.

1. **`ui/pages/coverage.py`, `CoverageScreen._book`.** The button's handler. It calls
   `self.ctx.booking.book(volunteer_id, role_id, confirm_warnings=confirm)`. `ctx` is the
   `AppContext` (in `services/app.py`) that holds every service. The screen does no checking
   itself.
2. **`services/booking.py`, `BookingService.book`.** Opens `env.db.transaction()` (`storage/database.py`),
   which runs `BEGIN IMMEDIATE`: nobody else can write until this one finishes, so two clicks cannot
   take the last place.
3. Inside it, **`BookingService.check`** calls **`_context`**. `_context` asks storage for what
   the rules need: the role and the shift (`storage/shifts.py`), the person's live bookings
   (`storage/bookings.py`, `live_for_volunteer`), how many places are taken (`filled`), and whether
   they are already on this shift (`on_shift_ids`). It packs the answers into a `BookingContext`.
4. **`domain/eligibility.py`, `check_booking(volunteer, context)`.** Pure rules, no database.
   It returns a list of `Issue`s: not active, shift not open, already on the shift, place full,
   certificate missing or expired, skill missing, too young, **double booked** (using
   `Shift.overlaps` in `domain/models.py`) and, as a warning only, "has not said they are free then".
5. Back in `book`: **`stopped_by(issues, confirm_warnings)`** (`services/results.py`). Any error stops
   the save. Warnings stop it too, unless the screen asked again with `confirm_warnings=True`.
   If stopped, `book` returns `Result(ok=False, issues=...)` and nothing is written.
6. Otherwise **`env.bookings.insert(role_id, volunteer_id)`** (`storage/bookings.py`) runs the
   `INSERT INTO booking ...` with bound `?` parameters (never text pasted into SQL), reusing an
   older cancelled row for the same person and role if there is one.
7. In the same transaction, **`ChangeLog.add`** (`storage/changelog.py`) writes "Booked a place" with
   the actor's name and time. Triggers in `schema.sql` make `change_log` append-only: it cannot be
   edited or deleted.
8. The transaction commits. `book` builds `Undo("Undo booking Daniel", undo)` where `undo` calls
   `env.bookings.restore(previous, booking_id, ...)`, and returns `saved(booking_id,
   "Booked Daniel.", undo)`.
9. Back in the screen, **`show_result`** (`ui/pages/base.py`) sees `ok`, shows the message and the
   **Undo bar** (`ui/widgets/undo.py`), and `_after_change` reloads Coverage from
   `ShiftService.week_coverage` (`services/shifts.py`). The Driver strip now shows 2 of 2 filled.

What the list shows: the screen decides nothing, the service orders the steps, the domain decides
what is allowed, and storage is the only thing that touches SQL.

## 4. The algorithms, in plain words

### Matching score (Who to ask)

Step 1, **drop** anyone who cannot do it, counting why (`first_exclusion` in `eligibility.py`),
in this order: missing certificate, missing a required skill, too young, not free, booked
elsewhere. Each dropped person is counted once, under the first reason that applies. That is where
"50 people not shown: 38 have no driver certificate, 12 aren't free" comes from.

Step 2, **score** each remaining person out of 100 (`score_person`):

`score = 35 x skill_share + 25 x reliability + 15 x interest_share + 15 x rest + 10 x area`

Worked example, Daniel Okafor for the Saturday Driver place:

| Part | How it is worked out | Points |
| --- | --- | --- |
| Skills (35) | The role asks for 2 skills (lifting training, van experience). He has 2 of 2: share 1 | 35.00 |
| Reliability (25) | Attended 11, missed 1: (11 + 4) / (11 + 1 + 5) = 15 / 17 = 0.882 | 22.06 |
| Interests (15) | He shares the program's cause: share 1 | 15.00 |
| Rest (15) | Last served 17 days ago: 15 x 17 / 28 | 9.11 |
| Area (10) | Same area as the program: 1.0 (a neighboring area counts 0.5) | 10.00 |
| **Total** | 91.17, shown as **91** (rounded half up) | |

Luis Ortega: he has 1 of 2 skills (17.5), 19 of 20 attended gives 23 / 25 = 0.92 (23.0), interests
15, rest 21 days (11.25), area 10: 76.75, shown as **77**. Priya Raman is new: (0 + 4) / (0 + 0 + 5) =
0.8 (20 points), never served counts as 28 days of rest (15 points), but she lives in a different
area (0): 35 + 20 + 15 + 15 + 0 = **85**.

### Reliability, and why +4 and +5

`(attended + 4) / (attended + missed + 5)`. It starts every record as if the person had attended 4
of 5 shifts. A new volunteer starts at 80%, and one missed shift does not drop them to 0%. With many
shifts the extra 4 and 5 matter less and less, so the real record takes over.

### Overlap

Two shifts overlap when each starts before the other ends: `a.start < b.end and b.start < a.end`.
Saturday 8:00 to 11:00 and Saturday 10:00 to 12:00: 8 < 12 and 10 < 11, so they overlap. 8:00 to
11:00 and 11:00 to 12:00: 11 < 11 is false, so they only touch, and the booking is allowed (with a
warning if the places differ and the gap is under 30 minutes).

### Kuhn's algorithm (Fill this shift)

A first-come method fills places in order with the best free person. It can fail: with places
Driver (Daniel or Priya) and Greeter (only Daniel), first-come gives Daniel the Driver place and
leaves Greeter empty, though Priya could have driven.

Kuhn's algorithm (`assign` in `domain/kuhn.py`) fixes this:

1. Visit the places with the fewest candidates first (the hardest).
2. For a place, try each candidate in score order. If the candidate is free, take them.
3. If they already hold another place, ask: can *that* place be given to someone else? (A
   recursive call, `try_place`.) If yes, move them and take the person.
4. If no candidate works, the place stays empty.

In the sample, Greeter needs Spanish, so only Daniel and Maya qualify. Greeter is visited first and
takes Daniel; then Driver wants Daniel too. Driver asks Greeter whether it can use someone else.
Maya takes Greeter, and Daniel moves to Driver. The screen says: "Daniel Okafor was moved from
Greeter to Driver. Greeter went to someone else." The result is always the largest possible number of
filled places, and `tests/test_kuhn.py` checks that against trying every combination.

### How Ask reads a question

No AI model. `read_question` in `domain/questions.py` does five things:

1. **Split into words** (`tokenize`) and shorten each (`stem`): "drive, drives, driver, driving" all
   become "driv".
2. **Find names it knows**: shifts, people, programs, certificates, skills, tolerating small
   spelling mistakes (`difflib`). "Driver certificate" matches the stem "driv".
3. **Find a time** (`parse_when`): "Saturday morning" becomes April 17 and the morning hours.
4. **Score each intent** (`_score`). Each intent has weighted words and things it needs. For "Who
   can drive on Saturday morning?": "who" 1 + "can" 1 + 3 for the certificate found = 5.
   Anything under 4 is not understood. The best score wins.
5. If nothing reaches 4, Ask says so and offers the three example questions that look most like
   what was typed (`closest_questions`).

The chips under an answer ("Driver certificate", "Saturday, morning") are the reading. Removing
one calls `read_question` again with that tag in `removed`.

### At-risk volunteers

`at_risk_threshold` in `domain/metrics.py`: a person needs at least 4 attended shifts. Their own
**median gap** between service days is found. The threshold is **twice that gap, and never less
than 21 days**. Someone who comes every 7 days is flagged after 21 days (2 x 7 = 14 is below the
floor of 21). Someone who comes monthly (31 days) is flagged after 62. Anyone who already has a
coming booking is not flagged. Comparing a person to their own pattern is the point: a monthly
volunteer is not "gone quiet" after three weeks.

## 5. Data structures, and why

| Structure | Where | Why |
| --- | --- | --- |
| Frozen `dataclass` | `domain/models.py`, every view in `services/*_views.py` | Cannot be changed by accident; a screen cannot corrupt a rule's input |
| `Enum` / `StrEnum` | statuses, `Intent`, `Measure` | A typo is an error, not a silent wrong string |
| `set` of skills | `Volunteer.skills` | "Has all the required skills" is `required <= skills`; no duplicates |
| `tuple` | results lists | Fixed once built |
| `dict` | `HANDLERS` (intent to function) in `services/ask.py`; place to person in `kuhn.py` | Look-up by key instead of a long if-chain |
| `Counter` | `rank_people` | Counts why people were dropped |
| `list` of `Issue` | validation | Collects every problem at once, not just the first |
| Closure | `Undo` actions | Remembers the earlier state until the button is pressed |
| SQLite tables | `storage/schema.sql` | Constraints (CHECK, UNIQUE, FOREIGN KEY) protect the data even if code has a bug |

## 6. Scope: what Turnout is and is not

It is a one-computer desk app with one SQLite file. It has no network code, no accounts online, and
no AI model. It does not send email or texts, and it does not sync. Time is injected
(`services/clock.py`), which is why the sample always shows April 12, 2027 and why tests can
never fail because of today's date. Only `clock.py` may read the real time.

## 7. Fifteen "explain this" questions

Cover the answers and say them aloud.

1. **Why does `ui/` never import `storage/`?** So rules and data access can change without touching
   screens, and so a screen can never run SQL. `test_layers.py` enforces it.
2. **What does `BEGIN IMMEDIATE` do, and why is booking in a transaction?** It takes the write lock
   at the start. The checks and the insert then happen as one step, so two clicks cannot both take
   the last place.
3. **A warning and an error both stop `book`. What is the difference?** An error can never be
   overridden. A warning stops the save until the person says yes (`confirm_warnings=True`).
4. **How does Daniel's 91 come about?** 35 + 22.06 + 15 + 9.11 + 10 = 91.17, rounded half up.
5. **Why is a new volunteer's reliability 80%, not 0% or 100%?** `(0 + 4) / (0 + 0 + 5)`. The prior
   assumes 4 of 5 attended, so no record is neither a star nor a failure.
6. **Why is rest capped at 28 days?** So someone gone for a year does not outrank everyone. After
   28 days the rest points are full.
7. **How are people dropped, and counted once?** `first_exclusion` returns only the first reason in
   a fixed order, so the counts add up to the number not shown.
8. **When do two shifts overlap?** When `a.start < b.end and b.start < a.end`. Touching is not
   overlapping.
9. **Why can greedy filling fail, and how does Kuhn fix it?** Greedy gives a scarce person to the
   first place that wants them. Kuhn asks the holder to move when another place needs them.
10. **Why are the hardest places visited first in Kuhn?** Places with few candidates have little
    choice; settling them first leaves flexible places for last.
11. **Where do hours come from, and what is never used?** Only the minutes recorded when a shift is
    closed for people marked attended. A booking, a check-in or a plan never counts as hours.
12. **Why does a report count a person once in the total but in every group row?** A person who served
    in two programs appears in both rows, but is one person in the total. Footnotes say so.
13. **How does Ask decide it does not understand?** The best intent scored under 4. It then shows
    the three closest example questions instead of guessing.
14. **How is a password stored?** Salted scrypt (`domain/security.py`); the compare uses
    `hmac.compare_digest`. The file never holds the password. Five wrong tries pause that name for
    30 seconds.
15. **How does Undo work, and why can it only run once?** Each write returns an `Undo` holding a
    function that restores the earlier state. A `used` flag makes a second press do nothing.

## 8. Five small, safe changes to try

Do each on a copy or a git branch. Run the named test, watch it fail, understand why, then put
the change back.

1. **Change a weight.** In `domain/constants.py` change `"area": 10` to `15`. Run
   `pytest tests/test_matching.py -k weights`. The weights now total 105, and the test that
   insists on 100 fails. Put it back, then make `reliability` 30 and `rest` 10 (still 100): the
   weights test passes, but `tests/test_demo_story.py` fails because Daniel's score becomes 93,
   not 91.
2. **Change the shift length limit.** Set `MAX_SHIFT_HOURS = 10`. Run
   `pytest tests/test_shift_rules.py -k twelve`. The test checking that 12 hours is allowed
   fails.
3. **Change the reliability prior.** Set `RELIABILITY_PRIOR_ATTENDED = 3`. Run
   `pytest tests/test_matching.py -k reliability`. A new volunteer would start at 3/5, not 80%.
4. **Change the at-risk floor.** Set `AT_RISK_MIN_GAP_DAYS = 14`. Run
   `pytest tests/test_report_math.py -k at_risk`. The weekly-volunteer example expects 21.
5. **Teach Ask a new word.** In `domain/question_intents.py`, add `("roster", 2)` to the words of
   `Intent.WHO_ON_SHIFT`. Then add a line to the list in `tests/test_questions.py` such as
   `("Show the roster for Saturday distribution", Intent.WHO_ON_SHIFT)`, and run
   `pytest tests/test_questions.py`. If another intent now wins, the test fails and you see which
   words compete.

## 9. If a judge asks "which parts did AI write?"

All of it was generated with an AI model at your direction. The honest answer, and `AI_USE.md`,
say so. What you add is understanding: you can run it, break it with the changes above, and explain
each decision in this tour.
