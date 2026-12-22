"""Regression tests for the QA and security review: matching rules, corrections, accounts."""

from __future__ import annotations

import os
import shutil
import sqlite3
import stat
import sys
from pathlib import Path

import pytest

from tests.helpers import add_person, add_program, add_shift, person_draft, shift_draft
from turnout.domain.models import BookingStatus, ShiftStatus
from turnout.domain.validation import AvailabilityDraft
from turnout.services.accounts import AccountService
from turnout.services.app import (
    AlreadyOpenError,
    AppContext,
    DataFolderError,
    DataPaths,
    FolderNotWritableError,
)
from turnout.services.views import CloseInput


def closed_shift(ctx: AppContext) -> tuple[int, int, int]:
    """A closed shift with one attended person. Returns shift, booking and person ids."""
    person = add_person(ctx, "Ana Flores", availability=())
    _, roles = add_shift(ctx, add_program(ctx), "2027-04-10")
    booked = ctx.booking.book(person, roles["Packer"], confirm_warnings=True)
    assert booked.ok and booked.value
    sid = ctx.env.shifts.role(roles["Packer"]).shift_id  # type: ignore[union-attr]
    closed = ctx.attendance.close(
        sid, [CloseInput(booked.value, BookingStatus.ATTENDED, "3")], confirm_warnings=True
    )
    assert closed.ok, closed.issues
    return sid, booked.value, person


def test_correct_a_closed_shift_logs_and_undoes(empty: AppContext) -> None:
    sid, bid, person = closed_shift(empty)
    form = empty.attendance.correct_form(sid)
    assert form is not None and form.rows[0].hours == "3"
    done = empty.attendance.correct(
        sid, [CloseInput(bid, BookingStatus.ATTENDED, "2")], "Left an hour early"
    )
    assert done.ok and done.value == 1
    assert empty.env.bookings.get(bid).booking.minutes == 120  # type: ignore[union-attr]
    assert empty.env.shifts.get(sid).status is ShiftStatus.CLOSED  # type: ignore[union-attr]
    assert done.undo is not None
    done.undo()
    assert empty.env.bookings.get(bid).booking.minutes == 180  # type: ignore[union-attr]
    _ = person


def test_correct_needs_a_reason_the_same_checks_and_a_closed_shift(empty: AppContext) -> None:
    sid, bid, _ = closed_shift(empty)
    missing = empty.attendance.correct(sid, [CloseInput(bid, BookingStatus.ATTENDED, "2")], " ")
    assert [i.code for i in missing.issues] == ["reason_needed"]
    over = empty.attendance.correct(sid, [CloseInput(bid, BookingStatus.ATTENDED, "9")], "typo")
    assert "hours_over" in {i.code for i in over.issues}
    absent = empty.attendance.correct(sid, [CloseInput(bid, BookingStatus.NO_SHOW)], "was away")
    assert absent.ok and empty.env.bookings.get(bid).booking.minutes == 0  # type: ignore[union-attr]
    other_program = add_program(empty, "Park care")
    open_sid, _ = add_shift(empty, other_program, "2027-05-01")
    assert not empty.attendance.correct(open_sid, [], "x").ok
    assert empty.attendance.correct_form(open_sid) is None


def test_people_without_free_times_are_unknown_not_unfree(empty: AppContext) -> None:
    program = add_program(empty)
    _, roles = add_shift(empty, program)
    known = add_person(empty, "Zed Known")
    unknown = add_person(empty, "Amy Unknown", availability=())
    away = add_person(
        empty,
        "Bob Away",
        availability=(AvailabilityDraft(5, "1:00 pm", "5:00 pm"),),
    )
    found = empty.matching.who_to_ask(roles["Packer"])
    assert found is not None
    names = [m.name for m in found.matches]
    assert names.index("Zed Known") < names.index("Amy Unknown")  # unknown people come last
    unknown_view = next(m for m in found.matches if m.name == "Amy Unknown")
    assert "Free times not recorded." in unknown_view.summary
    assert [n.name for n in found.not_free] == ["Bob Away"]
    assert found.not_free[0].reason == "Free Saturday 1:00 to 5:00 pm, not 8:00 to 11:00 am."
    assert found.not_free[0].volunteer_id == away
    booked = empty.booking.book(unknown, roles["Packer"])
    assert not booked.ok and booked.issues[0].code == "times_unknown"
    assert empty.booking.book(unknown, roles["Packer"], confirm_warnings=True).ok
    _ = known


def test_a_second_copy_gets_a_plain_message_and_a_stale_lock_does_not_block(
    paths: DataPaths,
) -> None:
    first = AppContext.open_real(paths)
    try:
        with pytest.raises(AlreadyOpenError) as raised:
            AppContext.open_real(paths)
        assert raised.value.message.startswith("Turnout is already open.")
        assert "locked" not in raised.value.message
    finally:
        first.close()
    AppContext.open_real(paths).close()  # closing released it
    (paths.home / "turnout.db.lock").write_text("99999")  # a leftover file from a crash
    AppContext.open_real(paths).close()


def test_the_sample_and_the_real_data_can_be_open_together(paths: DataPaths) -> None:
    real = AppContext.open_real(paths)
    sample = AppContext.open_sample(paths)
    sample.close()
    real.close()


def test_an_unwritable_folder_raises_one_specific_error(tmp_path: Path) -> None:
    blocker = tmp_path / "file"
    blocker.write_text("not a folder")
    with pytest.raises(FolderNotWritableError) as raised:
        AppContext.open_real(DataPaths(blocker / "Turnout"))
    assert "cannot save" in raised.value.message and isinstance(raised.value, DataFolderError)


@pytest.mark.skipif(sys.platform == "win32", reason="modes do not apply on Windows")
def test_the_data_folder_and_files_are_private(paths: DataPaths) -> None:
    os.umask(0o022)
    ctx = AppContext.open_real(paths)
    ctx.create_organization("Org", "Pat Lee", "longpassword1")
    backup = ctx.backups.backup_now()
    out = paths.home / "report.csv"
    ctx.reports.write_csv(ctx.reports.run(ctx.reports.ready_made()[0].spec), out)
    ctx.close()
    for folder in (paths.home, paths.backups):
        assert stat.S_IMODE(folder.stat().st_mode) == 0o700
    for file in (paths.real_db, backup, out):
        assert stat.S_IMODE(file.stat().st_mode) == 0o600, file


def test_the_sample_has_no_backups_and_never_touches_the_real_ones(paths: DataPaths) -> None:
    real = AppContext.open_real(paths)
    real.create_organization("Real Org", "Pat Lee", "longpassword1")
    kept = real.backups.backup_now()
    real.close()
    sample = AppContext.open_sample(paths)
    try:
        assert sample.is_sample and sample.backups.unavailable_reason
        assert sample.backups.list() == () and sample.backups.daily_backup() is None
        blocked_backup = sample.backups.make_backup()
        assert [i.code for i in blocked_backup.issues] == ["sample_no_backups"]
        restored = sample.backups.restore(kept)
        assert not restored.ok and restored.issues[0].code == "sample_no_backups"
        assert paths.sample_backups != paths.backups
        assert not paths.sample_backups.exists() and list(paths.backups.iterdir()) == [kept]
    finally:
        sample.close()


class FakeTimer:
    """A monotonic timer the test moves by hand."""

    def __init__(self) -> None:
        """Start at zero."""
        self.now = 0.0

    def __call__(self) -> float:
        """Read it."""
        return self.now


def test_lockout_ignores_spacing_and_case_and_counts_per_account(sample: AppContext) -> None:
    timer = FakeTimer()
    accounts = AccountService(sample.env, timer)
    for spelling in ("Maya Chen", "maya  chen", "MAYA CHEN", "Maya   Chen ", " maya chen"):
        accounts.sign_in_volunteer(spelling, "0000")
    for guess in ("Maya Chen", "maya   CHEN"):  # new spellings find the same pause
        blocked = accounts.sign_in_volunteer(guess, "2468")
        assert [i.code for i in blocked.issues] == ["locked"]
    timer.now += 31  # the pause runs on its own timer, whatever the pinned clock says
    assert accounts.sign_in_volunteer("maya  chen", "2468").ok


def test_the_pause_does_not_depend_on_the_pinned_clock(sample: AppContext) -> None:
    timer = FakeTimer()
    accounts = AccountService(sample.env, timer)
    for _ in range(5):
        accounts.verify_coordinator_password("wrong")
    assert not accounts.verify_coordinator_password("riverbend")
    timer.now += 30.5
    assert accounts.verify_coordinator_password("riverbend")


def test_two_people_with_one_name_sign_in_by_pin(empty: AppContext) -> None:
    first = add_person(empty, "Sam Twin", email="s1@example.org")
    second = add_person(empty, "Sam Twin", email="s2@example.org")
    assert empty.accounts.set_pin(first, "1111").ok and empty.accounts.set_pin(second, "2222").ok
    assert empty.accounts.sign_in_volunteer("Sam Twin", "1111").value.volunteer_id == first  # type: ignore[union-attr]
    assert empty.accounts.sign_in_volunteer("sam twin", "2222").value.volunteer_id == second  # type: ignore[union-attr]
    same = empty.accounts.set_pin(second, "1111")
    assert not same.ok and same.issues[0].code == "pin_taken"
    assert "Sam Twin" in same.issues[0].message


def test_restore_refuses_files_with_extra_triggers_views_or_missing_parts(
    empty: AppContext, tmp_path: Path
) -> None:
    empty.create_organization("Org", "Pat Lee", "longpassword1")
    good = empty.backups.backup_now()
    assert empty.backups.restore(good).ok
    for extra in (
        "CREATE TRIGGER t AFTER INSERT ON change_log BEGIN DELETE FROM volunteer; END;",
        "CREATE VIEW leak AS SELECT * FROM volunteer;",
        "CREATE INDEX sneaky ON volunteer(name);",
        "DROP INDEX IF EXISTS idx_booking_shift; DROP TABLE change_log;",
    ):
        bad = tmp_path / f"bad{abs(hash(extra))}.db"
        shutil.copy(good, bad)
        conn = sqlite3.connect(bad)
        try:
            conn.executescript(extra)
        except sqlite3.Error:
            conn.close()
            continue
        conn.close()
        refused = empty.backups.restore(bad)
        assert not refused.ok and refused.issues[0].code == "bad_backup", extra
    foreign = tmp_path / "foreign.db"
    conn = sqlite3.connect(foreign)
    conn.executescript(
        "PRAGMA user_version=1; CREATE TABLE volunteer(x); CREATE TABLE shift(x);"
        "CREATE TABLE booking(x);"
    )
    conn.close()
    assert not empty.backups.restore(foreign).ok
    assert empty.accounts.needs_setup() is False  # the live data is untouched


def test_shift_dates_outside_the_sensible_range_are_refused_not_raised(empty: AppContext) -> None:
    program = add_program(empty)
    for day in ("9999-12-31", "1999-12-31", "2030-01-01", "0001-01-01"):
        refused = empty.shifts.create(shift_draft(program, day), confirm_warnings=True)
        assert not refused.ok and "date_range" in {i.code for i in refused.issues}, day
        assert "January 1, 2000 to" in next(i.message for i in refused.issues)
    until = empty.shifts.preview_series(
        shift_draft(program, "2027-04-17", repeat_until="9999-12-31")
    )
    assert until.count <= 200
    assert not empty.shifts.check_draft(
        shift_draft(program, "2027-04-17")
    )  # an ordinary date is fine


def test_long_text_is_refused_before_any_pattern_runs(empty: AppContext) -> None:
    huge = "a@" + "a." * 50_000 + "@"
    issues = empty.people.check_draft(
        person_draft("Zed Zed", email=huge, phone="5" * 5000, area="x" * 5000)
    )
    fields = {i.field for i in issues}
    assert {"email", "phone", "area"} <= fields
    assert "email_shape" in {i.code for i in issues}
    over = empty.people.check_draft(
        person_draft("N" * 500, skills=tuple(f"s{i}" for i in range(80)))
    )
    assert {"name", "skills"} <= {i.field for i in over}


def test_message_wording_in_review_fixes(empty: AppContext) -> None:
    messages = {
        i.code: i.message
        for i in empty.people.check_draft(
            person_draft(
                "Zed Zed", birth_date="0001-01-01", emergency_name="", emergency_phone="5555550142"
            )
        )
    }
    assert messages["name_required"] == "Enter an emergency contact name."
    assert messages["date_old"] == "Check the year. This date is more than 120 years ago."
    long_shift = empty.shifts.check_draft(
        shift_draft(add_program(empty), end="11:00 pm", start="8:00 am")
    )
    assert any(i.message.endswith("lasts 15 hours.") for i in long_shift)


def test_a_new_organization_reports_every_problem_and_refuses_blank_passwords(
    paths: DataPaths,
) -> None:
    ctx = AppContext.open_real(paths)
    try:
        result = ctx.create_organization("", "", "abc")
        assert {i.field for i in result.issues} == {"org_name", "name", "password"}
        assert not ctx.create_organization("Org", "Rosa", "      ").ok
        assert not ctx.create_organization("Org", "Rosa", "x" * 300).ok
        assert ctx.create_organization("Org", "Rosa", "good password").ok
    finally:
        ctx.close()


def test_csv_rows_past_the_limit_are_reported(empty: AppContext) -> None:
    from turnout.services.csv_import import MAX_ROWS

    lines = ["name,email,phone,birth date"] + [
        f"P {i},p{i}@x.org,555-555-0101,1/1/1990" for i in range(MAX_ROWS + 3)
    ]
    preview = empty.csv_import.preview("\n".join(lines))
    assert preview.ready_count == MAX_ROWS and preview.left_out == 3
    assert "3 rows past the first 5,000 were left out" in preview.summary


def test_a_volunteer_acting_on_themselves_gets_you_messages(sample: AppContext) -> None:
    maya = sample.accounts.sign_in_volunteer("Maya Chen", "2468").value
    assert maya is not None
    role = next(
        r.role_id
        for c in sample.shifts.week_coverage().shifts
        for r in c.roles
        if c.title == "Homework help" and r.open
    )
    booked = sample.volunteer.sign_up(maya, role, confirm_warnings=True)
    assert booked.ok and booked.message.startswith("You're booked for Homework help on ")
    assert booked.undo is not None and booked.undo.label == "Undo sign-up"
    bid = booked.value
    assert bid is not None
    gone = sample.volunteer.cancel(maya, bid)
    assert gone.message == "You're no longer booked for Homework help."
    again = sample.booking.book(1, role, confirm_warnings=True)
    assert again.message.startswith("Booked ")  # a coordinator booking someone else


def test_urgent_shift_prefers_certificate_places_then_soonest(sample: AppContext) -> None:
    week = sample.shifts.week_coverage()
    urgent = next(c for c in week.shifts if c.shift_id == week.urgent_shift_id)
    assert urgent.title == "Saturday distribution"


def test_shift_form_offers_existing_role_names(sample: AppContext) -> None:
    names = sample.shifts.role_names()
    assert "Driver" in names and names == tuple(dict.fromkeys(names))


def test_people_can_be_filtered_to_those_who_need_a_check(sample: AppContext) -> None:
    from turnout.services.people_views import PeopleFilter

    everyone = sample.people.search().rows
    checked = sample.people.search(PeopleFilter(needs_check=True)).rows
    wanted = sample.recruiting.needs_check_ids()
    assert {r.volunteer_id for r in checked} == set(wanted) and 0 < len(checked) < len(everyone)


def test_a_huge_reason_or_hours_text_is_refused(empty: AppContext) -> None:
    from turnout.domain.shift_rules import validate_hours

    assert validate_hours("3", 180, "r" * 5000)[1][0].code == "text_long"
    assert validate_hours("9" * 5000, 180)[1][0].code == "hours_shape"


def test_durations_read_the_way_people_say_them() -> None:
    from turnout.domain.formatting import format_duration

    assert [format_duration(m) for m in (780 + 1, 120, 45, 90, 0, 60)] == [
        "13 hours 1 minute",
        "2 hours",
        "45 minutes",
        "1 hour 30 minutes",
        "0 minutes",
        "1 hour",
    ]


def test_role_names_stop_at_40_characters(empty: AppContext) -> None:
    from dataclasses import replace

    from turnout.domain.shift_rules import RoleDraft

    draft = shift_draft(add_program(empty), roles=(RoleDraft("R" * 41, "1"),))
    assert "name_long" in {i.code for i in empty.shifts.check_draft(draft)}
    fine = replace(draft, roles=(RoleDraft("R" * 40, "1"),))
    assert "name_long" not in {i.code for i in empty.shifts.check_draft(fine)}


def test_warnings_carry_the_words_for_their_yes_button(empty: AppContext) -> None:
    person = add_person(empty, "Ana Flores", availability=())
    _, roles = add_shift(empty, add_program(empty))
    asked = empty.booking.book(person, roles["Packer"])
    assert asked.needs_confirmation and asked.confirm_label == "Book anyway"
    assert asked.issues[0].message.endswith("Book anyway?")


def test_a_move_between_two_places_of_one_role_is_not_announced(sample: AppContext) -> None:
    draft = sample.matching.fill_shift(sample.shifts.week_coverage().urgent_shift_id or 0)
    assert draft is not None
    for line in draft.moves:
        old, new = line.split(" was moved from ")[1].split(". ")[0].split(" to ")
        assert old != new, line


def test_restore_refuses_the_sample_and_files_without_a_coordinator(
    tmp_path: Path, sample_master: Path
) -> None:
    ctx = AppContext.open_real(DataPaths(tmp_path / "real"))
    try:
        ctx.create_organization("Org", "Rosa", "secret1")
        copy = tmp_path / "pick-me.db"
        shutil.copy(sample_master, copy)
        refused = ctx.backups.restore(copy)
        assert "invented sample data" in refused.issues[0].message
        good = ctx.backups.backup_now()
        bad = tmp_path / "noacct.db"
        shutil.copy(good, bad)
        conn = sqlite3.connect(bad)
        conn.execute("DELETE FROM account")
        conn.commit()
        conn.close()
        assert "no coordinator account" in ctx.backups.restore(bad).issues[0].message
    finally:
        ctx.close()


def test_the_pause_survives_a_restart_and_a_clock_set_back(tmp_path: Path) -> None:
    paths = DataPaths(tmp_path / "real")
    ctx = AppContext.open_real(paths)
    ctx.create_organization("Org", "Rosa", "secret1")
    for _ in range(5):
        ctx.accounts.sign_in_coordinator("Rosa", "wrong")
    ctx.close()
    again = AppContext.open_real(paths)
    try:
        assert again.accounts.sign_in_coordinator("Rosa", "secret1").issues[0].code == "locked"
    finally:
        again.close()
    now, wall = [0.0], [1_000_000.0]
    # Reopened 10 seconds later: 20 seconds are left. Reopened after the clock moved back:
    # the whole 30, never more and never none.
    later = AppContext.open_real(paths)
    try:
        started = later.env.accounts.tries()["rosa"][1]
        assert started is not None
        for opened_at, expected in ((started + 10, 20), (started - 5000, 30), (started + 500, 0)):
            wall[0] = opened_at
            service = AccountService(later.env, lambda: now[0], lambda: wall[0])
            locked = service.sign_in_coordinator("Rosa", "secret1")
            if expected:
                assert locked.issues[0].code == "locked"
                now[0] += expected - 1
                assert service.sign_in_coordinator("Rosa", "secret1").issues[0].code == "locked"
                now[0] += 2
            assert service.sign_in_coordinator("Rosa", "secret1").ok
            now[0] += 100
            later.env.accounts.save_tries(
                "rosa", 0, started
            )  # put the pause back for the next case
    finally:
        later.close()


def test_an_older_file_and_an_older_backup_are_brought_up_to_date(tmp_path: Path) -> None:
    paths = DataPaths(tmp_path / "real")
    ctx = AppContext.open_real(paths)
    ctx.create_organization("Org", "Rosa", "secret1")
    backup = ctx.backups.backup_now()
    ctx.close()
    for target in (paths.real_db, backup):  # make both look like version 1
        conn = sqlite3.connect(target)
        conn.execute("DROP TABLE sign_in_try")
        conn.execute("PRAGMA user_version = 1")
        conn.commit()
        conn.close()
    reopened = AppContext.open_real(paths)
    try:
        assert reopened.db.row("PRAGMA user_version")[0] == 2  # type: ignore[index]
        assert reopened.backups.restore(backup).ok  # a version 1 backup is accepted
        assert reopened.db.row("PRAGMA user_version")[0] == 2  # type: ignore[index]
        assert not reopened.accounts.sign_in_coordinator("Rosa", "bad").ok  # table is back
    finally:
        reopened.close()
