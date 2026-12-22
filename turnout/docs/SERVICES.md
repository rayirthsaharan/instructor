# Turnout services reference

For anyone building screens. Screens import only `turnout.services.*` (view records, drafts, results) and, for plain constants or the shared `Issue` type, `turnout.domain`. They never import `turnout.storage` or run SQL. Every service method returns frozen dataclasses with text already worded for the screen.

## Start-up and the context

```python
from turnout.services.app import AppContext, DataPaths

paths = DataPaths.default()  # ~/Turnout, or env TURNOUT_HOME
if AppContext.first_run(paths):  # no real data yet: show the Start screen
    ctx = AppContext.open_sample(paths)  # "Explore with sample data"
    # or: ctx = AppContext.open_real(paths); ctx.create_organization("Org", "Rosa", "password")
else:
    ctx = AppContext.open_real(paths)
ctx.backups.daily_backup()  # real mode only; keeps 7
```

`AppContext` attributes: `mode` ("sample" or "real"), `is_sample`, `clock`, `settings`, `accounts`, `people`, `programs`, `shifts`, `booking`, `matching`, `attendance`, `recruiting`, `reports`, `csv_import`, `ask`, `volunteer`, `backups`. Methods: `create_organization(org, coordinator, password) -> Result[Session]`, `move_sample_day(day, at=9:00) -> Result`, `reset_sample() -> AppContext` (closes this one, returns a new one), `close()` (always call on exit; Windows keeps open files locked). `sample_day() -> datetime | None`. Static: `first_run`, `sample_exists`, `open_real`, `open_sample(paths, reset=False)`, `open_file(db_path, clock, mode)` (tests).

**Sample mode.** `sample.db` and `turnout.db` are separate files, so resetting the sample never touches real data. The sample clock is pinned (Monday April 12, 2027, 9:00 am) and stored in settings, so `ctx.clock.now()` is the same every run until `move_sample_day`. Show "Sample data" and `ctx.clock.now()` in the menu when `ctx.is_sample`. `open_sample` builds the data (`turnout.demo.sample.build_sample`, fixed seed, so identical every time) in well under a second when the file is missing, and reopens the same file afterwards at the day it was left on.

**Clock.** Use `ctx.clock.now()` / `ctx.clock.today()`. Never call `datetime.now()`.

## Results, issues, undo

* `Issue(field, level, message, code, kind)` (`turnout.domain.issues`): `level` is `Level.ERROR` or `Level.WARNING`; `kind` is `Kind.SYNTAX` or `Kind.SEMANTIC`. `field` names the form field (`roles.0.needed` for role rows, `hours.<booking_id>` on the close form). Show `message` under the field; move focus to the first field with an error.
* `Result[T]`: `ok`, `value`, `issues`, `undo`, `message`, plus `errors`, `warnings`, `needs_confirmation`. Errors block. When only warnings exist, `ok` is False and `needs_confirmation` is True: show the warnings inline, and if the user agrees call the same method again with `confirm_warnings=True`.
* Services never raise for bad input or text typed by a user. Missing ids return `None` or a blocked `Result`.
* `Result.undo` is an `Undo` (callable, `label` such as "Undo booking Daniel"). Call `result.undo()` once; calling it returns `None`, so it fits any `Callable[[], None]` hook; a second call does nothing. `result.undo.run()` does the same and returns `True` if it reversed the write, `False` if it was already used. Writes with undo: book, remove, check-in, mark absent, close shift, create/edit/cancel shift, add/edit/archive/restore person, complete step, move applicant, import, fill-this-shift approval, program add/edit/archive (archiving restores shifts and bookings too).
* Every write to people, shifts, bookings and hours adds a row to the change log (shown on a person's page).

## House style the services follow

* **Times** are `8:00 to 11:00 am` when both halves share am or pm, and `11:00 am to 1:00 pm` when they differ (`format_time_range`, `format_clock_range`). A shift that ends on a later day keeps both.
* **Hours** are `1 hour`, `0 hours`, `26.5 hours` (`hours_text`).
* **Programs "Short on N of M shifts"** counts a past shift as short when fewer people were booked than places needed; a no-show was still booked.
* **Issues** can carry `related_id`: `email_taken` holds the existing person's id so a form can open that record without reading the text.

## Settings (`ctx.settings`)

`get() -> AppSettings(org_name, weights: Weights, hourly_value, value_source, text_size 100|125|150, theme "standard"|"high_contrast", reduced_motion, min_age, sample_now)`. `update(org_name=, weights=Weights(skills,reliability,interests,rest,area), hourly_value=, value_source=, text_size=, theme=, reduced_motion=, min_age=) -> Result[AppSettings]` (weights must total 100; nothing saves if any value is invalid).

## Accounts (`ctx.accounts`)

`needs_setup()`, `create_coordinator(name, password)`, `sign_in_coordinator(name, password) -> Result[Session]`, `sign_in_volunteer(name, pin) -> Result[Session]`, `verify_coordinator_password(password) -> bool` (leave check-in), `change_password(old, new)`, `set_pin(volunteer_id, pin)`. Five wrong tries pause that name for 30 seconds (the error message gives the seconds). `Session(role, name, volunteer_id)` has `is_coordinator`. Sample: Rosa Delgado / `riverbend`; Maya Chen / `2468`.

## Coverage and shifts (`ctx.shifts`)

* `week_coverage(week_start=None) -> CoverageWeek`: `heading` ("10 places to fill this week"), `subheading` ("April 12 to 18. 28 of 38 places are covered."), `shifts: tuple[ShiftCard]`, `places_needed/filled/open`, `urgent_shift_id`, `previous_week`/`next_week` (dates for the arrows), `is_current_week`, `empty_text`.
* `ShiftCard`: `shift_id, program, title, place, starts_at, ends_at, weekday ("Wed"), day_number, date_label, time_label, roles: tuple[RolePlaces], needed, filled, open_places, covered, status, status_label ("1 open", "Covered", "Closed"), needs_closing`. `RolePlaces`: `role_id, name, needed, filled, open, min_age, certificate, accessible` ("Driver, 1 of 2 places filled": use as the accessible name of a PlaceStrip).
* `detail(shift_id) -> ShiftDetail | None`: `card`, `roster: tuple[RosterEntry(booking_id, volunteer_id, name, role_id, role_name, status, status_label, minutes)]`, `can_check_in`, `can_close`, `roster_text`.
* `card(shift_id)`, `cards_between(start, end)`.
* Drafts: `ShiftDraft(program_id, title, place, date, start, end, end_date="", roles=(RoleDraft(name, needed, min_age, certificate_type, required_skills, preferred_skills),), repeat_until="")` (all text: dates `2027-04-21` or `4/21/2027`, times `3:30 pm`). `draft_for(shift_id)` fills the edit form.
* `check_draft(draft) -> tuple[Issue]` for live validation. `preview_series(draft) -> SeriesPreview(count, dates, repeats_text, creates_text)` ("Every Wednesday until June 9", "Creates 8 shifts, April 21 to June 9."). `feasibility(draft) -> Feasibility(level "none"|"good"|"warn", lines: tuple[FeasibilityLine(text, emphasis, people_ids, action_label)])` for "Before you create it"; it never writes.
* `create(draft, confirm_warnings=False) -> Result[tuple[int, ...]]` (several ids for a weekly series; undo removes them), `update(shift_id, draft, confirm_warnings=False) -> Result[int]`, `cancel(shift_id) -> Result` (undo restores).

## Booking and who to ask

* `ctx.booking`: `check(volunteer_id, role_id) -> tuple[Issue]`, `book(volunteer_id, role_id, confirm_warnings=False) -> Result[int]` (one `BEGIN IMMEDIATE` transaction that re-checks place open, status, certificate, age, required skills and overlap; "not free then" is a warning), `remove(booking_id) -> Result`, `ask_message(volunteer_id, role_id) -> str` and `reminder_message(booking_id) -> str` (text to copy to the clipboard).
* `ctx.matching.who_to_ask(role_id, limit=None) -> MatchList | None`: `title` ("Who to ask: Driver"), `subtitle`, `matches: tuple[MatchView(volunteer_id, name, score, factors: tuple[FactorView(label, points, maximum, detail)], reasons, summary, book_label)]` (`summary` is the one short sentence under the name, such as "Attended 11 of 12 shifts. Driver certificate valid to Nov 2027.", plus "No lifting training." when a preferred skill is missing; it does not repeat the score bars, which come from `factors`), `excluded: tuple[ExcludedGroup(code, count, text)]`, `excluded_headline` ("50 people not shown"), `excluded_text` ("38 have no driver certificate, 12 aren't free."), `empty_text`.
* `ctx.matching.fill_shift(shift_id) -> FillDraft | None` (Kuhn's algorithm; nothing is saved): `assignments: tuple[FillAssignment(role_id, role_name, volunteer_id, name, score, note)]`, `unfilled`, `moves` (sentences about who was moved), `headline`, `open_before`. `approve_fill(draft) -> Result[tuple[int, ...]]` books everyone in one transaction (all or none); one undo.

## Check-in and closing (`ctx.attendance`)

`check_in_roster(shift_id) -> CheckInRoster(title, subtitle, entries: tuple[CheckInEntry(booking_id, volunteer_id, name, role_name, status, checked_in, late, label)], present, total)`, `check_in(booking_id)`, `mark_no_show(booking_id)`, `close_form(shift_id) -> CloseForm(rows: tuple[CloseRow(booking_id, name, role_name, status, hours)])` (defaults: checked-in people are attended for the shift length, the rest no-show), `close(shift_id, answers: Sequence[CloseInput(booking_id, status, hours="3", reason="")], confirm_warnings=False) -> Result[int]`. Everyone booked needs an answer; hours are quarter hours from 0 to 24 and need a reason above the shift length. Closing a shift that has not started is a warning.

## People (`ctx.people`) and recruiting (`ctx.recruiting`)

* `people.search(PeopleFilter(text, skill, statuses, free_day)) -> PeopleList(rows: tuple[PersonRow], count_text, empty_text, skills)`; `empty_text` is "No one matches. Clear the Saturday filter to see 14 people." `archived() -> tuple[PersonRow]`. `PersonRow`: `volunteer_id, name, status, status_label, area, skills, next_shift, hours, hours_label, flags`.
* `people.detail(id) -> PersonDetail | None` (private fields: coordinator screens only): profile, `certificates: tuple[CertificateView]`, `availability`, `upcoming`, `upcoming_empty`, `history`, `changes` (change log), hours, `reliability_label`, `steps`, and `draft: VolunteerDraft` to prefill the edit form.
* `VolunteerDraft(name, email, phone, birth_date, area, emergency_name, emergency_phone, skills, interests, certificates=(CertificateDraft(type, issued_on, expires_on),), availability=(AvailabilityDraft(weekday, start, end),), goal_hours)` (all text). `check_draft(draft, volunteer_id=None)`, `create(draft, confirm_warnings=False, as_applicant=False)`, `update(id, draft, ...)`, `archive(id, confirm_warnings=False)` (warns if they have coming shifts, then cancels them), `restore(id)`, `set_active(id, active)`, `vocabulary() -> (skills, certificate types, causes, areas)` for pickers.
* `recruiting.board() -> ApplicantBoard(columns: tuple[ApplicantColumn(stage, title, cards: tuple[ApplicantCard])], total, empty_text)`; the third column is applicants whose four steps are all done. `complete_step(id, ApplicantStep)`, `move(id, ApplicantStage)` (becoming active needs every step; the error names the missing ones).
* `recruiting.at_risk() -> tuple[AtRiskRow(volunteer_id, name, last_served, last_served_label, days_quiet, usual_gap_days, attended, reason, message)]`. **`reason` is the one full sentence to show** ("Usually serves every 7 days. Last served February 4, 67 days ago."); `last_served_label` is only the date ("February 4"), for a column or sort, so do not print both after each other, `expiring_certificates(days=30)`, `skills_gap(window_days=30) -> SkillsGap(rows: tuple[GapRow(kind, name, open_places, shifts, people, people_per_place, text)], headline)` (fewest people per open place first), `people_missing_certificate(type)`.

## Programs (`ctx.programs`)

`overview(include_archived=False) -> ProgramList(rows: tuple[ProgramRow(program_id, name, area, causes, upcoming, past, short, short_text, next_shifts)], empty_text)`, `create(name, area="", causes=())`, `update(id, name, area, causes)`, `archive(id, confirm_warnings=False)` (a program with coming shifts returns a warning naming how many shifts and booked people are affected; once confirmed it cancels those shifts and bookings in one transaction and the undo restores all of it, so nothing live is ever left hidden), `vocabulary() -> (causes, areas)`.

## Reports (`ctx.reports`)

* `ReportSpec(measure, group_by, start, end, program_ids=(), compare=CompareWith.NOTHING, title="", preset="", volunteer_id=None)` (`volunteer_id` limits a report to one person) with enums `Measure` (HOURS, PEOPLE, ATTENDANCE, PLACES, VALUE), `GroupBy` (PROGRAM, MONTH, VOLUNTEER, SKILL, AGE_BAND), `CompareWith` (NOTHING, PREVIOUS, LAST_YEAR) from `turnout.domain.report_math`.
* `run(spec) -> ReportResult`: `title`, `headline` (one sentence from the numbers), `org_name`, `date_label`, `totals: ReportTotals` (people counted once), `columns`, `rows: tuple[ReportRow(key, label, cells, chart_value, compare_value, change_label, compare_period)]`, `chart_labels/values/unit`, `compare_label`, `compare_values`, `footnotes`, `empty_text`. Draw the chart from `chart_*` and show the same numbers in the table below it. Only closed shifts count; hours are attended minutes. `headline` is a title: no full stop at the end. Compare with: most groups match by name; **months match by position** for "previous period" (first month against first month) and by the same calendar month for "same period last year", and `compare_period` names the month a row was compared with ("October 2026"); every month in the range gets a row, even with no service, so the rows add up to the total.
* `ready_made() -> tuple[ReadyMade(key, name, decision, spec)]` (five), `default_range()`, `save(name, spec)`, `saved_reports()`, `run_saved(id, start=None, end=None)`, `delete_saved(id)`.
* `to_csv(result) -> str`, `write_csv(result, path)` (UTF-8 with BOM; cells starting `= + - @` get a leading apostrophe). Matching, ask and reports all read from the same closed-shift facts, so numbers agree across screens. PDF: the UI draws it with `QPdfWriter` from `ReportResult` or `ServiceRecord` (no Qt in services).
* `service_record(volunteer_id, start=None, end=None) -> ServiceRecord(name, org_name, period_label, rows, total_label, goal_label, signature_line, footnotes)`.

## Ask (`ctx.ask`)

`ask(text, session, removed=frozenset()) -> Answer(question, understood, intent, headline, rows: tuple[AnswerRow(title, detail, target)], tags: tuple[ReadingTag(tag_id, label, removable)], target: Target(screen, item_id, label), suggestions)`. To remove a tag, call `ask` again with the same text and `removed={tag.tag_id}`. Unknown questions return `understood=False` and the three closest questions in `suggestions`. `examples(session)` gives hint text. Target screens: coverage, people, person, programs, reports, help, settings, find_a_shift, my_schedule, my_hours. Volunteers get answers only about themselves, open shifts and help. Headlines are complete sentences that read well for none, one or many results ("No one with a Driver certificate is free on Monday morning, April 12.", "1 person is booked for ...", "3 people with a Driver certificate are free on Saturday morning, April 17."); `tests/test_ask_headlines.py` holds the table. A word that is also a name guess ("when" and Wen, "March" and Marsh) is never taken as a person.

## Volunteer self-service (`ctx.volunteer`, every method takes the `Session`)

`home(session, week_start=None) -> FindAShift` (`greeting`, `progress_label`, `progress_share`, `next_shift`, `suggestions: tuple[Suggestion(shift_id, role_id, date_label, time_label, heading, place_line, reason, sign_up_label)]`, `hidden_text` "1 more open shift isn't listed because drivers must be 18 or older.", week arrows), `sign_up(session, role_id, confirm_warnings=False)`, `schedule(session) -> MySchedule`, `cancel(session, booking_id)`, `hours(session) -> MyHours(total_label, goal_label, progress_share, rows, record)`, `service_record(session)`. A coordinator session gets `None` / a blocked result from these.

## CSV import (`ctx.csv_import`)

`preview(bytes|str)` / `preview_file(path) -> ImportPreview(rows: tuple[ImportRow(line, values, draft, issues, ready)], ready_count, problem_lines, summary, problem, extra_columns)`; summary reads "42 rows are ready. 3 need fixing: rows 7, 19 and 30." Handles a BOM, comma/semicolon/tab, extra columns, repeated emails in the file. `commit(preview, as_applicants=False) -> Result[tuple[int, ...]]` imports ready rows only; undo removes them.

## Backups (`ctx.backups`)

`daily_backup() -> Path | None`, `backup_now() -> Path`, `list() -> tuple[BackupInfo(path, label, size_kb)]`, `restore(path) -> Result` (checks integrity and version, saves the current data first).

## Example

```python
cover = ctx.shifts.week_coverage()
card = next(c for c in cover.shifts if c.title == "Saturday distribution")
driver = next(r for r in card.roles if r.open)
listing = ctx.matching.who_to_ask(driver.role_id)
result = ctx.booking.book(listing.matches[0].volunteer_id, driver.role_id)
if result.ok:
    show_undo_bar(result.message, result.undo)  # call result.undo() on click
elif result.needs_confirmation:
    ask_inline(result.warnings)  # then book(..., confirm_warnings=True)
else:
    show_errors(result.errors)
```

## Interpretations worth knowing

* The sample has no one in the "booked elsewhere" state (a booking nobody can see on Coverage would be wrong), so the Saturday Driver list says "38 have no driver certificate, 12 aren't free." "Booked elsewhere" is still a reason in the code and has its own unit test. Coverage shows every non-cancelled shift in the week whatever state its program is in.
* "Last served N days ago" counts from today, not from the shift date.
* The volunteer Find a shift list covers the current week only (`week_start` moves it).
* Ask is split by topic: `ask.py` reads the question and looks up a small answer function in the `HANDLERS` dict (intent to function); `ask_people.py` and `ask_shifts.py` hold those functions and `ask_context.py` the services and helpers they share. Help topics live in `turnout/services/help_topics.py`; the UI shows them on the Help screen and Ask uses them for how-to questions.
* A person moved by Fill this shift is explained in `FillDraft.moves`.

## Layers

`domain` imports only the standard library and itself. `storage` imports domain and itself, and is the only place with SQL. `services` imports domain, storage and itself (and lazily `turnout.demo` to build the sample). `demo` builds sample data through repositories, with no SQL. `ui` imports services (and domain constants/enums). `tests/test_layers.py` enforces this by reading imports.
