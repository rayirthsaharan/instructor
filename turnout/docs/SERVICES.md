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

`ask(text, session, removed=frozenset()) -> Answer(question, understood, intent, headline, rows: tuple[AnswerRow(title, detail, target)], tags: tuple[ReadingTag(tag_id, label, removable)], target: Target(screen, item_id, label, report), suggestions, notes)`. To remove a tag, call `ask` again with the same text and `removed={tag.tag_id}`. `examples(session)` gives hint text. Target screens: coverage, people, person, programs, reports, help, settings, find_a_shift, my_schedule, my_hours. For `reports`, `target.report` is a `ReportSpec` (dates, grouping, program) to open Reports with: pass it as `spec=`.

**Ask answers only what it fully read.** Every meaningful word must be used (by the intent, a name, a time, a number, or as a filler word such as "please", "anything", "someone", "all"). When it is not, `understood=False`, no rows are given, and:
* `headline` is always "I can't answer that one yet." (or, for a name two people share, "That name could be A or B. Which one do you mean?" with both as rows);
* `notes` says what was read ("I read: a question like 'Who can drive on Saturday morning?', Driver certificate and Sat, April 17."), the words Ask does not know at all ("I didn't recognize 'quit'."; never filler words or words Ask knows), and any problem ("February 30 is not a real date in 2027.", "The question names more than one time: 'March' and 'April'.", "I cannot answer this kind of question with 'not' in it yet.");
* `suggestions` has up to three questions built from what was recognized (the person, certificate, program, time ...), filtered by role, and each one checked to be fully answered for this person before it is offered.

What Ask understands (each is one `Intent` in `domain/question_intents.py`; `tests/test_ask_reading_table.py` lists the exact readings):
* **People who fit conditions**: certificates, skills, areas ("volunteers in Riverbend"), ages ("who is under 18", "how many are 16", coordinators only), roles ("which drivers live in Riverbend"), and being free at a time. Each "not" turns around the next condition only: "who can drive but doesn't speak Spanish" gives people with a Driver certificate and without Spanish; "who isn't free on Saturday" turns around the time.
* **Tense counts.** "did", "been", "came" make a question past and "will" makes it future (`Reading.tense`). A past question is never answered with shifts to come ("has Uma been coming" is her attendance, not her bookings), "Saturday" in a past question means the last Saturday, and a time on the wrong side of today is reported ("which shifts were short last week" is declined with the reason). A part of the day ("who can drive in the evening") always appears in the answer.
* **One person**: came ("did Maya come last Saturday", "has Uma been coming"), missed, certificates with expiry ("does Daniel have a driver certificate", "when does Oscar's first aid expire"), skills, age, contact (coordinators only: a link to the record, never the phone number or email), hours, next shift, free or not ("Is Daniel free on Saturday?": yes or no, the free time on record that day, and any booking), booked or not ("Is Maya working on Saturday?"), or a name alone (hours and next shift). When a name fits two people, both are listed; Ask never chooses. A spelling guess is made only for an unknown word where a name fits ("hours for Danl"), and is said in `notes` ("I read 'Danl' as Daniel Okafor.").
* **Roles**: "list all tutors", "who are the drivers": who is booked in that role in the next 30 days, then who else qualifies, and what the role needs.
* **Shifts**: short ("are we short on anything this week"), who to ask (short places and the best match for each), who is working (bookings), the shifts in a time ("shifts next month", or "Saturday" alone), a shift title alone (who is booked), a program alone (hours and coming shifts). "Saturday or Sunday" means both days.
* **What happened**: who came ("who showed up last week", "who worked last Saturday"), who missed (marked no-show), top volunteers, total hours, value of hours, hours by program/month/volunteer/skill/age ("hours by program last quarter", opens the matching report), and "compare March with February" (hours in each, with a link to Reports). "Showed up" and "didn't show up" are different questions.
* **Lists**: applicants, certificates ending soon ("who needs to renew"), expired certificates, at-risk regulars ("who hasn't come in a while", "who is about to quit").
* **Orders** ("book Daniel for Saturday", "delete Daniel", "undo") are never carried out. Ask says it only looks things up and links to the screen where that is done (`ask_lists.ACTION_SCREENS`). Text that looks like code ("'; DELETE FROM ...") is not an order.
* **How-to** questions pick a help topic the asker may see (19 + "Undo a change").
* **One shift by name**: when the next one is, where, what time, whether it is covered, open places, "does Saturday distribution have enough drivers". "Do we have enough drivers for Saturday" checks that role on every shift that day.
* **Rankings**: which program, weekday or person has the most or fewest hours, open places, missed shifts or best attendance, and the youngest or oldest volunteer. "Who's the best driver" is declined: Who to ask on a shift does that.
* **Missing things**: no shift booked ("who isn't coming on Saturday", "who has no shifts booked"), no certificate ("who hasn't been trained in first aid"), an applicant check not done ("who still needs a background check").
* **Greetings**: "hello", "thanks", "help" or nothing typed get one friendly line and three questions (`understood=True`, intent `greeting`).
* **Declined with a reason**: birthdays, the weather, impossible dates ("April 31 is not a real date in 2027.").
* **Volunteers** get answers only about themselves (hours, "how many hours until 40", "how many hours did I do last month", next shift and where it is). A volunteer's question that does not work as typed is read again with "I", "me" and "my" as their own name, so every one-person question works for themself: "am I working Saturday", "did I miss any shifts", "can I drive", "how many shifts have I done", "how old am I". "How do I change my PIN" says only the coordinator can, open shifts and help topics for volunteers. "What can I sign up for on Saturday" lists only what their Find a shift would offer, plus why others are hidden. A question naming anyone else gets one sentence (`ask.NOT_ALLOWED`) and nothing else. Every link in a volunteer's answer, including row links, is limited to `ask.VOLUNTEER_SCREENS`.

Headlines are complete sentences that read well for none, one or many results. Tests: `tests/test_ask_headlines.py` (headline table), `tests/test_ask_reading_table.py` (accepted and declined readings), `tests/test_ask_help_and_roles.py` (how-to topics and role rules), `tests/test_ask_everyday.py` (everyday phrasings checked against the raw sample data, declined wording, and every suggestion answered when clicked, for both roles), `tests/test_ask_facts.py` (one-person, self, shift, ranking and missing-thing answers checked against the raw data). The reading table also checks that every time, part-of-day and tense word in an accepted question shows up in the reading.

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
* Ask is split by topic: `ask.py` reads the question, checks the role and looks up a small answer function in the `HANDLERS` dict (intent to function). The functions are in `ask_people.py` (people who fit conditions, roles), `ask_person.py` (one person's hours, next shift, free or booked; who is on a shift), `ask_facts.py` (one person's attendance, certificates, skills, age, contact; one shift's details; applicant checks), `ask_shifts.py` (shifts to come, a program, the volunteer's own data, how-to), `ask_history.py` (hours, who came or missed, value, comparisons, rankings) and `ask_lists.py` (counts, applicants, certificates, at-risk, orders); `ask_context.py` holds the services and helpers they share and `ask_replies.py` what Ask says when it does not answer. The reading step is in `domain/questions.py` (choosing the intent, accounting for every word) and `domain/question_names.py` (finding names, roles, areas and applicant checks), `domain/question_details.py` (ages, numbers, what each "not" applies to, the asker's "I", tense, greetings, rankings), with word lists (`question_words.py`), times (`question_time.py`), intents (`question_intents.py`, one table row each) and how-to topics (`question_help.py`, each with an audience). `services/help_topics.py` gives the topics to services by role (`visible_topics`, `best_topics`).
* A person moved by Fill this shift is explained in `FillDraft.moves`.

## Layers

`domain` imports only the standard library and itself. `storage` imports domain and itself, and is the only place with SQL. `services` imports domain, storage and itself (and lazily `turnout.demo` to build the sample). `demo` builds sample data through repositories, with no SQL. `ui` imports services (and domain constants/enums). `tests/test_layers.py` enforces this by reading imports.


## Review hardening: new and changed calls (posted for the screens)

**Who to ask and unknown free times (rule 6).** A person with no free times recorded is *unknown*, never "not free".
* `MatchView.times_known: bool` (False: `summary` ends "Free times not recorded."). `MatchList.matches` lists known-free people first, then unknown ones. Fill this shift uses unknown people last.
* `MatchList.not_free: tuple[NotFreeView(volunteer_id, name, reason)]`: qualified people whose recorded times do not fit ("Free Saturday 1:00 to 5:00 pm, not 8:00 to 11:00 am."). They are also counted in `excluded` ("12 aren't free"), as before. Offer "Book anyway" with `booking.book(volunteer_id, role_id, confirm_warnings=True)`.
* Booking someone with no recorded times asks first with warning code `times_unknown` ("Daniel's free times are not recorded. Book anyway?"); someone whose times do not fit gets `not_free`.

**Correct a closed shift (rule 7), coordinators only (the screen checks the session).**
* `ctx.attendance.correct_form(shift_id) -> CloseForm | None`: the close form filled with what was recorded (status and hours per person); None unless the shift is closed.
* `ctx.attendance.correct(shift_id, changes: Sequence[CloseInput], reason: str, confirm_warnings=False) -> Result[int]`: same checks as `close`; `reason` is required (code `reason_needed`); people you leave out keep their record; one transaction, written to the change log with the reason; value is the number of people changed; `Undo("Undo correction")` restores them. A shift that is not closed gives `not_closed`.

**A second running copy and an unwritable folder (rule 12).**
* `AppContext.open_real(paths)` and `open_sample(paths)` take an operating-system lock on `turnout.db.lock` or `sample.db.lock` (released by `ctx.close()` or when the program ends, so a leftover file never blocks).
* They raise `AlreadyOpenError` ("Turnout is already open. Close the other window first, then start it again.") or `FolderNotWritableError` ("Turnout cannot save its files in ..."), both subclasses of `DataFolderError`, all importable from `turnout.services.app`. Show `error.message` as it is. `AppContext.first_run()` can raise them too.
* The data folder is created `0700` and the database, backups, lock and CSV files `0600` where the system supports it. `ui/app.py` should not create the folder itself; opening a context does it (it currently calls `paths.home.mkdir`).

**Backups (security 1).** `DataPaths.sample_backups` is separate from `DataPaths.backups`. In sample mode `ctx.backups.unavailable_reason` is a sentence (else ""), `list()` is empty, `daily_backup()` returns None, and `restore()` and the new `make_backup() -> Result[Path]` return an error with code `sample_no_backups`. The Backups panel should hide its buttons and show `unavailable_reason`. `ctx.is_sample` exists.

**Sign-in (security 2, rule 8).**
* `AccountService(env, timer=time.monotonic)`: the 30-second pause runs on the injected monotonic timer, never the pinned clock. The pause key ignores case and extra spaces and also counts against every account a name could mean; an unknown name takes as long to refuse as a known one.
* Two volunteers with one name: `sign_in_volunteer` tries each one's PIN. `set_pin` refuses a PIN another same-named person uses (code `pin_taken`, "Another volunteer named Sam Twin already uses this PIN. Choose a different one ...").
* `AccountService.check_password(password) -> list[Issue]` (6 or more characters that are not spaces, up to 256). `create_organization(org_name, coordinator, password)` returns **every** problem at once (`org_name`, `name`, `password`).

**Restore (security 4).** `ctx.backups.restore(path)` compares every table, index, trigger and view in the file (`sqlite_master`) with the real schema and refuses any difference (code `bad_backup`, "That file is not a Turnout database, or its structure has been changed.").

**Limits (security 5).** Shift dates must be from January 1, 2000 to two years ahead (code `date_range`, "Choose a date from January 1, 2000 to Tue, April 12, 2029."); `shifts.create/check_draft/preview_series` never raise for any date. Text limits, checked before any pattern runs (code `text_long` or `list_long`): names 80, email 254, phone 40, area/skill/interest/certificate type/place 120, notes and reasons 2000, dates and times 40, password 256, 60 entries in any list. The same rules apply to CSV rows.

**Messages.** "Enter an emergency contact name." (a/an); "This birth date is 2025 years ago. Check the year." (`date_old`); "Shifts can last up to 12 hours. This one lasts 13.02 hours."; an invalid phone no longer also blames a blank emergency phone.

**CSV.** `ImportPreview.left_out: int` counts rows past 5,000; `summary` says "3 rows past the first 5,000 were left out. Split the file and import the rest."

**Acting on yourself.** `booking.book(..., for_self=True)` and `booking.remove(id, for_self=True)` (used by `volunteer.sign_up` and `volunteer.cancel`) say "You're booked for Homework help on Wed, April 14." and "You're no longer booked for Homework help." (undo labels "Undo sign-up", "Undo cancelling").

**Coverage and forms.**
* `week.urgent_shift_id`: the open shift that has an open place needing a certificate comes first, then the soonest start, then the most open places (the sample gives Saturday distribution).
* `ctx.shifts.role_names() -> tuple[str, ...]`: role names already used, most used first, for the shift form to offer.
* `PeopleFilter(needs_check=True)`: only people with a certificate ending soon or who went quiet ("See who needs a check"); `ctx.recruiting.needs_check_ids()` gives the ids.

**Final items.** Restore also refuses the sample database and any file with no coordinator account. Wrong sign-in tries and a pause in progress are saved in the new `sign_in_try` table (schema version 2; version 1 files and backups are brought up to date on open and on restore). A restart gives the pause its remaining time from the wall clock; a clock set back gives the full 30 seconds. `Issue.confirm` and `Result.confirm_label` give the Yes button words ("Book anyway", "Create anyway", "Close anyway", "Archive anyway", "Save anyway", else "Continue anyway"). Durations read "13 hours 1 minute" (`format_duration`). `date_old` reads "Check the year. This date is more than 120 years ago." Role names stop at 40 characters. Fill no longer announces a move between two places of the same role.
