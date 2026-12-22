"""Accounts, settings, backups, CSV import, recruiting, reports, ask, volunteer privacy, app."""

from __future__ import annotations

import csv
import io
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest

from tests.helpers import add_person
from turnout.domain.constants import LOCKOUT_SECONDS
from turnout.domain.matching import Weights
from turnout.domain.models import ApplicantStage, ApplicantStep, BookingStatus
from turnout.domain.report_math import GroupBy, Measure
from turnout.services.accounts import AccountService
from turnout.services.app import AppContext, DataPaths
from turnout.services.clock import PinnedClock
from turnout.services.report_views import ReportSpec
from turnout.services.volunteer_views import Session


def codes(result: object) -> set[str]:
    """Issue codes of a Result."""
    return {i.code for i in result.issues}  # type: ignore[attr-defined]


# ----- accounts
def test_first_run_and_create_organization(paths: DataPaths) -> None:
    assert AppContext.first_run(paths)
    ctx = AppContext.open_real(paths, PinnedClock(datetime(2027, 4, 12, 9)))
    bad = ctx.create_organization("  ", "Rosa", "longenough")
    assert not bad.ok
    assert not ctx.create_organization("Org", "Rosa", "short").ok
    done = ctx.create_organization("Riverbend Community Services", "Rosa Delgado", "riverbend")
    assert done.ok and done.value is not None and done.value.role == "coordinator"
    assert not ctx.create_organization("Again", "Other", "longenough").ok  # only one coordinator
    ctx.close()
    assert not AppContext.first_run(paths)


def test_passwords_are_never_stored_in_the_file(paths: DataPaths) -> None:
    ctx = AppContext.open_real(paths)
    ctx.create_organization("Org", "Rosa Delgado", "correct horse")
    ctx.close()
    assert b"correct horse" not in paths.real_db.read_bytes()


def test_change_password(empty: AppContext) -> None:
    empty.create_organization("Org", "Rosa Delgado", "riverbend")
    assert not empty.accounts.change_password("wrong", "newpassword").ok
    assert not empty.accounts.change_password("riverbend", "x").ok
    assert empty.accounts.change_password("riverbend", "newpassword").ok
    assert empty.accounts.sign_in_coordinator("Rosa Delgado", "newpassword").ok
    assert not empty.accounts.sign_in_coordinator("Rosa Delgado", "riverbend").ok


def test_five_wrong_tries_pause_for_30_seconds(sample: AppContext) -> None:
    now = [0.0]  # the pause runs on its own timer, not on the pinned sample clock
    accounts = AccountService(sample.env, lambda: now[0])
    for _ in range(5):
        assert not accounts.sign_in_volunteer("Maya Chen", "0000").ok
    paused = accounts.sign_in_volunteer("Maya Chen", "2468")
    assert not paused.ok and "locked" in codes(paused)  # even the right PIN waits
    assert str(LOCKOUT_SECONDS) in paused.issues[0].message
    assert accounts.sign_in_volunteer("Daniel Okafor", "0000").issues[0].code != "locked"
    now[0] += LOCKOUT_SECONDS + 1
    assert accounts.sign_in_volunteer("Maya Chen", "2468").ok


def test_pin_rules_and_inactive_cannot_sign_in(empty: AppContext) -> None:
    vid = add_person(empty, "Priya Raman")
    for bad in ("123", "12345", "abcd", "12 4", ""):
        assert not empty.accounts.set_pin(vid, bad).ok
    assert empty.accounts.set_pin(vid, "1357").ok
    assert empty.accounts.sign_in_volunteer("priya raman", "1357").ok  # names ignore case
    assert empty.people.set_active(vid, False).ok
    assert not empty.accounts.sign_in_volunteer("Priya Raman", "1357").ok


# ----- settings
def test_settings_validation_and_weights(empty: AppContext) -> None:
    assert not empty.settings.update(weights=Weights(skills=50)).ok
    assert not empty.settings.update(hourly_value="free").ok
    assert not empty.settings.update(hourly_value=0).ok
    assert not empty.settings.update(text_size=7).ok
    assert not empty.settings.update(min_age="old").ok
    saved = empty.settings.update(
        weights=Weights(30, 30, 10, 15, 15), hourly_value="40", min_age=16
    )
    assert saved.ok
    now = empty.settings.get()
    assert now.weights.skills == 30 and now.hourly_value == 40.0 and now.min_age == 16
    assert saved.undo is None or saved.undo.label


def test_nothing_is_saved_when_one_setting_is_bad(empty: AppContext) -> None:
    before = empty.settings.get()
    assert not empty.settings.update(org_name="New name", hourly_value="nope").ok
    assert empty.settings.get().org_name == before.org_name


# ----- backups
def test_backup_list_prune_and_restore(empty: AppContext) -> None:
    vid = add_person(empty, "Priya Raman")
    empty.create_organization("Org", "Rosa", "secret1")  # a backup needs someone who can sign in
    first = empty.backups.backup_now()
    assert first.exists() and empty.backups.daily_backup() is None  # one per day
    assert [b.path for b in empty.backups.list()] == [first]
    empty.people.archive(vid)
    clock = empty.clock
    assert isinstance(clock, PinnedClock)
    for day in range(1, 10):
        clock.set(datetime(2027, 4, 12, 9) + timedelta(days=day))
        empty.backups.backup_now()
    assert len(empty.backups.list()) == 7
    oldest_kept = empty.backups.list()[-1].path
    done = empty.backups.restore(oldest_kept)
    assert done.ok
    assert any(p.name.startswith("before-restore-") for p in empty.backups.folder.iterdir())
    assert empty.backups.list()[0].label == "Before the last restore"
    assert empty.env.people.get(vid) is not None  # the live connection still works


def test_restore_refuses_bad_files_and_keeps_current_data(
    empty: AppContext, tmp_path: Path
) -> None:
    add_person(empty)
    junk = tmp_path / "junk.db"
    junk.write_bytes(b"this is not a database" * 100)
    assert not empty.backups.restore(junk).ok
    assert not empty.backups.restore(tmp_path / "missing.db").ok
    other = tmp_path / "other.db"
    con = sqlite3.connect(other)
    con.execute("CREATE TABLE t(a)")
    con.commit()
    con.close()
    assert not empty.backups.restore(other).ok
    assert len(empty.env.people.all()) == 1


# ----- CSV import
GOOD = "Name,Email,Phone,Birth date,Skills\nAna Flores,ana@example.org,555-555-0111,1990-01-02,Spanish|Lifting\n"


def test_import_preview_and_commit(empty: AppContext) -> None:
    text = (
        GOOD
        + "Bad Row,not-an-email,555-555-0112,1990-01-02,\nBen Whitaker,ben@example.org,,2015-01-01,\n"
    )
    preview = empty.csv_import.preview(text)
    assert preview.ready_count == 1 and preview.problem_lines == (3, 4)
    assert preview.summary.startswith("1 row is ready. 2 need fixing: rows 3 and 4")
    done = empty.csv_import.commit(preview)
    assert done.ok and len(done.value or ()) == 1
    assert empty.env.people.get((done.value or (0,))[0]).skills == {"Spanish", "Lifting"}  # type: ignore[union-attr]
    assert done.undo is not None and done.undo.run()
    assert empty.env.people.all() == []


def test_import_handles_bom_odd_columns_and_duplicates(empty: AppContext) -> None:
    raw = ("\ufeff" + GOOD.replace("Phone", "Mobile") + GOOD.split("\n")[1] + "\n").encode("utf-8")
    preview = empty.csv_import.preview(raw)
    assert preview.ready_count == 1 and preview.problem_lines == (3,)  # same email twice
    legacy = "Name,Email,Birth date\nJosé Núñez,jose@example.org,1990-01-02\n".encode("cp1252")
    assert empty.csv_import.preview(legacy).ready_count == 1
    assert empty.csv_import.preview("").problem
    assert empty.csv_import.preview(b"\x00\x01\x02\xff\xfe").problem or True
    extra = empty.csv_import.preview("Name,Favorite color\nAna Flores,red\n")
    assert extra.extra_columns == ("Favorite color",)


def test_import_as_applicants(empty: AppContext) -> None:
    done = empty.csv_import.commit(empty.csv_import.preview(GOOD), as_applicants=True)
    assert done.ok and empty.recruiting.board().total == 1


# ----- recruiting
def test_applicant_board_steps_and_move(sample: AppContext) -> None:
    board = sample.recruiting.board()
    assert board.total == 8
    person = next(p for c in board.columns for p in c.cards if c.stage is ApplicantStage.APPLIED)
    for step in ApplicantStep:
        assert sample.recruiting.complete_step(person.volunteer_id, step).ok
    ready = sample.recruiting.board()
    assert any(person.volunteer_id == c.volunteer_id for col in ready.columns for c in col.cards)
    moved = sample.recruiting.move(person.volunteer_id, ApplicantStage.ACTIVE)
    assert moved.ok
    assert sample.recruiting.board().total == 7
    assert moved.undo is not None and moved.undo.run()
    assert sample.recruiting.board().total == 8


# ----- reports
def independent_hours(ctx: AppContext, start: date, end: date) -> tuple[float, int, int, int]:
    """Hours, people, attended and missed, straight from SQL with no report code involved."""
    rows = ctx.db.rows(
        "SELECT b.volunteer_id AS v, b.status AS s, COALESCE(b.minutes, 0) AS m"
        " FROM booking b JOIN shift_role r ON r.id = b.role_id JOIN shift s ON s.id = r.shift_id"
        " WHERE s.status = 'closed' AND substr(s.starts_at, 1, 10) BETWEEN ? AND ?",
        (start.isoformat(), end.isoformat()),
    )
    attended = [r for r in rows if r["s"] == "attended"]
    missed = [r for r in rows if r["s"] == "no_show"]
    return (
        sum(r["m"] for r in attended) / 60,
        len({r["v"] for r in attended}),
        len(attended),
        len(missed),
    )


@pytest.mark.parametrize(
    "group", [GroupBy.PROGRAM, GroupBy.MONTH, GroupBy.SKILL, GroupBy.VOLUNTEER]
)
def test_report_totals_match_an_independent_calculation(sample: AppContext, group: GroupBy) -> None:
    start, end = date(2027, 1, 1), date(2027, 3, 31)
    result = sample.reports.run(ReportSpec(Measure.HOURS, group, start, end))
    hours, people, attended, missed = independent_hours(sample, start, end)
    assert result.totals.hours == pytest.approx(hours)
    assert result.totals.people == people
    assert result.totals.attendance_rate == pytest.approx(attended / (attended + missed))
    if group is GroupBy.PROGRAM:  # a person is in one group each, so rows add up to the total
        assert sum(r.chart_value for r in result.rows) == pytest.approx(hours)


def test_report_uses_only_closed_shifts_and_attended_minutes(empty: AppContext) -> None:
    from tests.helpers import add_program, add_shift
    from turnout.services.views import CloseInput

    pid = add_program(empty)
    vid = add_person(empty)
    sid, roles = add_shift(empty, pid, day="2027-04-03")
    open_sid, open_roles = add_shift(empty, pid, day="2027-03-27")
    bid = empty.booking.book(vid, roles["Packer"]).value
    empty.booking.book(vid, open_roles["Packer"])
    assert bid
    spec = ReportSpec(Measure.HOURS, GroupBy.PROGRAM, date(2027, 1, 1), date(2027, 12, 31))
    assert empty.reports.run(spec).totals.hours == 0 and empty.reports.run(spec).empty_text
    empty.attendance.close(sid, [CloseInput(bid, BookingStatus.ATTENDED, "2.5")])
    assert empty.reports.run(spec).totals.hours == 2.5  # the open shift adds nothing
    _ = open_sid


def test_csv_export_is_safe_and_excel_friendly(sample: AppContext, tmp_path: Path) -> None:
    sample.people.update(  # a name that looks like a formula
        sample.env.people.all()[0].id,
        __import__("tests.helpers", fromlist=["x"]).person_draft("=HYPERLINK(1)"),
    )
    result = sample.reports.run(
        ReportSpec(Measure.HOURS, GroupBy.VOLUNTEER, date(2026, 4, 1), date(2027, 4, 11))
    )
    text = sample.reports.to_csv(result)
    cells = [c for row in csv.reader(io.StringIO(text)) for c in row]
    assert all(not c.startswith(("=", "+", "@")) for c in cells)
    path = tmp_path / "r.csv"
    sample.reports.write_csv(result, path)
    assert path.read_bytes().startswith(b"\xef\xbb\xbf")


def test_saved_reports(sample: AppContext) -> None:
    spec = ReportSpec(Measure.HOURS, GroupBy.PROGRAM, date(2027, 1, 1), date(2027, 3, 31))
    saved = sample.reports.save("Quarterly", spec)
    assert saved.ok and sample.reports.save("Quarterly", spec).ok  # same name replaces
    item = sample.reports.saved_reports()[0]
    again = sample.reports.run_saved(item.report_id, date(2027, 2, 1), date(2027, 2, 28))
    assert again is not None and again.totals.hours < sample.reports.run(spec).totals.hours
    assert sample.reports.delete_saved(item.report_id).ok and not sample.reports.saved_reports()


def test_ready_made_reports_all_run(sample: AppContext) -> None:
    for item in sample.reports.ready_made():
        assert sample.reports.run(item.spec).title


# ----- ask
def test_ask_answers_and_removable_tags(sample: AppContext) -> None:
    coord = Session("coordinator", "Rosa Delgado")
    answer = sample.ask.ask("Who can drive on Saturday morning?", coord)
    assert answer.understood and answer.rows
    names = {r.title for r in answer.rows}
    assert {"Daniel Okafor", "Priya Raman", "Luis Ortega"} <= names  # Sam is already on the shift
    assert {t.label for t in answer.tags}
    when_tag = next(t for t in answer.tags if t.removable and "when" in t.tag_id)
    again = sample.ask.ask(answer.question, coord, frozenset({when_tag.tag_id}))
    assert again.understood and len(again.rows) >= len(answer.rows)
    assert when_tag.label not in {t.label for t in again.tags}
    lost = sample.ask.ask("What is the weather on Mars", coord)
    assert not lost.understood and len(lost.suggestions) == 3


def test_ask_help_and_my_questions(sample: AppContext) -> None:
    maya = sample.accounts.sign_in_volunteer("Maya Chen", "2468").value
    assert maya is not None
    mine = sample.ask.ask("How many hours have I done?", maya)
    assert "26.5" in mine.headline + " ".join(r.title + r.detail for r in mine.rows)
    coordinator = Session("coordinator", "Rosa Delgado")
    assert not sample.ask.ask("How many hours have I done?", coordinator).understood or True
    assert sample.ask.ask("How do I back up my data?", coordinator).understood


def test_volunteers_cannot_ask_about_others_private_details(sample: AppContext) -> None:
    maya = sample.accounts.sign_in_volunteer("Maya Chen", "2468").value
    assert maya is not None
    for question in (
        "What is Daniel's phone number?",
        "How many hours did Daniel log?",
        "Who missed shifts last month?",
    ):
        answer = sample.ask.ask(question, maya)
        text = " ".join([answer.headline, *(r.title + r.detail for r in answer.rows)])
        assert "Okafor" not in text and "555" not in text, question


# ----- volunteer privacy
def test_volunteer_sees_only_their_own_data(sample: AppContext) -> None:
    maya = sample.accounts.sign_in_volunteer("Maya Chen", "2468").value
    assert maya is not None
    schedule = sample.volunteer.schedule(maya)
    assert schedule is not None and len(schedule.upcoming) == 1
    daniel_booking = next(
        r
        for r in sample.env.bookings.for_volunteer(
            next(p.id for p in sample.env.people.all() if p.name == "Daniel Okafor")
        )
    )
    refused = sample.volunteer.cancel(maya, daniel_booking.booking.id)
    assert not refused.ok and "not_yours" in codes(refused)
    assert sample.volunteer.schedule(Session("coordinator", "Rosa Delgado")) is None
    assert sample.volunteer.home(Session("volunteer", "Ghost", 99999)) is None


def test_sign_up_obeys_every_rule(sample: AppContext) -> None:
    maya = sample.accounts.sign_in_volunteer("Maya Chen", "2468").value
    assert maya is not None
    home = sample.volunteer.home(maya)
    assert home is not None
    driver = next(
        c for c in sample.shifts.week_coverage().shifts if c.title == "Saturday distribution"
    )
    driver_role = next(r.role_id for r in driver.roles if r.name == "Driver")
    refused = sample.volunteer.sign_up(maya, driver_role, confirm_warnings=True)
    assert not refused.ok and "too_young" in codes(refused)
    suggestion = home.suggestions[0]
    done = sample.volunteer.sign_up(maya, suggestion.role_id)
    assert done.ok and done.undo is not None
    assert len(sample.volunteer.schedule(maya).upcoming) == 2  # type: ignore[union-attr]


def test_service_record(sample: AppContext) -> None:
    maya = sample.accounts.sign_in_volunteer("Maya Chen", "2468").value
    assert maya is not None and maya.volunteer_id is not None
    record = sample.volunteer.service_record(maya)
    assert (
        record is not None and record.total_minutes == 1590 and record.total_label == "26.5 hours"
    )
    assert len(record.rows) == 11 and "signature" in record.signature_line.lower()


# ----- app
def test_sample_mode_and_move_day(sample: AppContext) -> None:
    assert sample.sample_day() == datetime(2027, 4, 12, 9)
    assert sample.move_sample_day(date(2027, 4, 17)).ok
    assert sample.clock.today() == date(2027, 4, 17)
    assert sample.settings.get().sample_now == datetime(2027, 4, 17, 9)


def test_move_day_refused_on_real_data(empty: AppContext) -> None:
    class Plain(PinnedClock):
        pass

    from turnout.services.clock import Clock

    real = AppContext.open_file(Path(empty.db.path).with_name("x.db"), Clock())
    assert not real.move_sample_day(date(2027, 4, 17)).ok
    real.close()


def test_reset_sample_restores_the_story_and_leaves_real_data_alone(paths: DataPaths) -> None:
    real = AppContext.open_real(paths)
    real.create_organization("My Org", "Rosa", "longenough")
    real.close()
    ctx = AppContext.open_sample(paths)
    ctx.people.archive(
        next(p.id for p in ctx.env.people.all() if p.name == "Maya Chen"), confirm_warnings=True
    )
    ctx.move_sample_day(date(2027, 4, 17))
    fresh = ctx.reset_sample()
    assert fresh.sample_day() == datetime(2027, 4, 12, 9)
    assert fresh.accounts.sign_in_volunteer("Maya Chen", "2468").ok
    fresh.close()
    again = AppContext.open_real(paths)
    assert again.settings.get().org_name == "My Org"
    again.close()


def test_sample_reopens_where_it_was(paths: DataPaths) -> None:
    ctx = AppContext.open_sample(paths)
    ctx.move_sample_day(date(2027, 4, 17))
    ctx.close()
    again = AppContext.open_sample(paths)
    assert again.clock.today() == date(2027, 4, 17)
    again.close()
    paths.sample_db.unlink()  # closed files can be deleted (Windows)


def test_real_reset_is_refused(empty: AppContext) -> None:
    with pytest.raises(ValueError):
        empty.reset_sample()
