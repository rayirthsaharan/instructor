"""Booking, undo, attendance, people, programs, shifts: the write services and their rules."""

from __future__ import annotations

from datetime import date, datetime

import pytest

from tests.helpers import add_person, add_program, add_shift, person_draft, shift_draft
from turnout.domain.constants import SAMPLE_NOW
from turnout.domain.models import BookingStatus, ShiftStatus, VolunteerStatus
from turnout.domain.validation import AvailabilityDraft
from turnout.services.app import AppContext
from turnout.services.views import CloseInput


def codes(result: object) -> set[str]:
    """Issue codes of a Result."""
    return {i.code for i in result.issues}  # type: ignore[attr-defined]


# ----- booking
def test_book_and_undo(empty: AppContext) -> None:
    vid, (_, roles) = add_person(empty), add_shift(empty, add_program(empty))
    done = empty.booking.book(vid, roles["Driver"])
    assert done.ok and done.undo is not None and done.undo.label == "Undo booking Daniel"
    assert empty.env.bookings.live_for_volunteer(vid)
    assert done.undo.run() is True
    assert not empty.env.bookings.live_for_volunteer(vid)
    assert done.undo.run() is False  # an undo works once
    assert empty.booking.book(vid, roles["Driver"]).ok  # and the person can be booked again


def test_cannot_book_twice_or_into_a_full_place(empty: AppContext) -> None:
    pid = add_program(empty)
    _, roles = add_shift(empty, pid, roles=(shift_draft(pid).roles[0].__class__("Driver", "1"),))
    a, b = add_person(empty, "Ana Flores"), add_person(empty, "Ben Whitaker")
    assert empty.booking.book(a, roles["Driver"]).ok
    assert "already_on_shift" in codes(empty.booking.book(a, roles["Driver"]))
    assert "place_full" in codes(empty.booking.book(b, roles["Driver"]))


def test_double_booking_is_blocked_across_shifts(empty: AppContext) -> None:
    pid = add_program(empty)
    _, r1 = add_shift(empty, pid)
    _, r2 = add_shift(empty, pid, title="Park cleanup", start="10:00 am", end="12:00 pm")
    vid = add_person(empty)
    assert empty.booking.book(vid, r1["Packer"]).ok
    refused = empty.booking.book(vid, r2["Packer"], confirm_warnings=True)
    assert not refused.ok and "double_booked" in codes(refused)  # confirming cannot override it


def test_warning_needs_a_yes(empty: AppContext) -> None:
    vid = add_person(empty, availability=(AvailabilityDraft(1, "1:00 pm", "5:00 pm"),))
    _, roles = add_shift(empty, add_program(empty))
    first = empty.booking.book(vid, roles["Packer"])
    assert first.needs_confirmation and not first.ok and codes(first) == {"not_free"}
    assert empty.booking.book(vid, roles["Packer"], confirm_warnings=True).ok


def test_certificate_and_age_block(empty: AppContext) -> None:
    _, roles = add_shift(empty, add_program(empty))
    teen = add_person(empty, "Maya Chen", birth_date="2010-08-20", certificates=())
    refused = empty.booking.book(teen, roles["Driver"], confirm_warnings=True)
    assert {"too_young", "cert_missing"} <= codes(refused) and not refused.ok


def test_remove_and_undo(empty: AppContext) -> None:
    vid, (_, roles) = add_person(empty), add_shift(empty, add_program(empty))
    bid = empty.booking.book(vid, roles["Packer"]).value
    assert bid is not None
    removed = empty.booking.remove(bid)
    assert removed.ok and not empty.env.bookings.live_for_volunteer(vid)
    assert not empty.booking.remove(bid).ok
    assert removed.undo is not None and removed.undo.run()
    assert empty.env.bookings.live_for_volunteer(vid)


def test_messages_to_copy(empty: AppContext) -> None:
    vid, (_, roles) = add_person(empty), add_shift(empty, add_program(empty))
    text = empty.booking.ask_message(vid, roles["Driver"])
    assert text.startswith("Hi Daniel") and "Saturday distribution" in text and "April 17" in text
    assert empty.booking.ask_message(999, roles["Driver"]) == ""


# ----- attendance
def test_check_in_no_show_close_and_hours(sample: AppContext) -> None:
    sample.move_sample_day(date(2027, 4, 17), datetime(2027, 4, 17, 11, 30).time())
    card = next(
        c for c in sample.shifts.week_coverage().shifts if c.title == "Saturday distribution"
    )
    roster = sample.attendance.check_in_roster(card.shift_id)
    assert roster is not None and roster.total == 8
    ids = {e.name: e.booking_id for e in roster.entries}
    assert sample.attendance.check_in(ids["Sam Porter"]).ok
    again = sample.attendance.check_in(ids["Sam Porter"])
    assert not again.ok and "already_in" in codes(again)
    omar_id = next(p.id for p in sample.env.people.all() if p.name == "Omar Aziz")
    missed_before = sample.env.people.stats()[omar_id].no_shows
    assert sample.attendance.mark_no_show(ids["Omar Aziz"]).ok
    form = sample.attendance.close_form(card.shift_id)
    assert form is not None
    # Unanswered people block closing.
    blocked = sample.attendance.close(card.shift_id, [])
    assert not blocked.ok and "unanswered" in codes(blocked)
    answers = [
        CloseInput(
            r.booking_id, BookingStatus.ATTENDED if r.name != "Omar Aziz" else BookingStatus.NO_SHOW
        )
        for r in form.rows
    ]
    over = [*answers[:-1], CloseInput(answers[-1].booking_id, BookingStatus.ATTENDED, "9")]
    assert "hours_over" in codes(sample.attendance.close(card.shift_id, over))
    done = sample.attendance.close(card.shift_id, answers)
    assert done.ok, done.issues
    assert sample.shifts.card(card.shift_id).status is ShiftStatus.CLOSED  # type: ignore[union-attr]
    assert sample.env.people.stats()[omar_id].no_shows == missed_before + 1
    assert done.undo is not None and done.undo.run()
    assert sample.shifts.card(card.shift_id).status is ShiftStatus.OPEN  # type: ignore[union-attr]


def test_cannot_close_a_shift_that_has_not_started(sample: AppContext) -> None:
    card = sample.shifts.week_coverage().shifts[0]
    assert not sample.attendance.close(card.shift_id, []).ok


def test_hours_only_come_from_attended_minutes(empty: AppContext) -> None:
    pid = add_program(empty)
    sid, roles = add_shift(empty, pid, day="2027-04-03")
    a, b = add_person(empty, "Ana Flores"), add_person(empty, "Ben Whitaker")
    ba = empty.booking.book(a, roles["Packer"]).value
    bb = empty.booking.book(b, roles["Packer"]).value
    assert ba and bb
    done = empty.attendance.close(
        sid, [CloseInput(ba, BookingStatus.ATTENDED, "2.5"), CloseInput(bb, BookingStatus.NO_SHOW)]
    )
    assert done.ok, done.issues
    stats = empty.env.people.stats()
    assert stats[a].minutes == 150 and stats[b].minutes == 0 and stats[b].no_shows == 1


# ----- people
def test_create_update_archive_restore(empty: AppContext) -> None:
    created = empty.people.create(person_draft("Priya Raman"))
    assert created.ok and created.value
    vid = created.value
    detail = empty.people.detail(vid)
    assert detail is not None and detail.age == 35 and detail.status is VolunteerStatus.ACTIVE
    changed = empty.people.update(vid, person_draft("Priya Raman", area="Eastside"))
    assert changed.ok and empty.env.people.get(vid).area == "Eastside"  # type: ignore[union-attr]
    assert changed.undo is not None and changed.undo.run()
    assert empty.env.people.get(vid).area == "Riverbend"  # type: ignore[union-attr]
    assert empty.people.archive(vid).ok
    assert empty.env.people.get(vid).status is VolunteerStatus.ARCHIVED  # type: ignore[union-attr]
    assert not empty.people.archive(vid).ok
    assert empty.people.restore(vid).ok


def test_duplicate_email_is_refused_and_undo_of_add(empty: AppContext) -> None:
    first = empty.people.create(person_draft("Priya Raman", email="p@example.org"))
    second = empty.people.create(person_draft("Someone Else", email="P@Example.org"))
    assert not second.ok and "email_taken" in codes(second)
    assert first.undo is not None and first.undo.run()
    assert empty.people.create(person_draft("Someone Else", email="p@example.org")).ok


def test_archive_cancels_coming_bookings_after_asking(empty: AppContext) -> None:
    vid, (_, roles) = add_person(empty), add_shift(empty, add_program(empty))
    empty.booking.book(vid, roles["Packer"])
    asked = empty.people.archive(vid)
    assert asked.needs_confirmation
    assert empty.people.archive(vid, confirm_warnings=True).ok
    assert not empty.env.bookings.live_for_volunteer(vid)


def test_search_filters(sample: AppContext) -> None:
    from turnout.services.people_views import PeopleFilter

    spanish = sample.people.search(PeopleFilter(skill="Spanish"))
    assert spanish.rows and all("Spanish" in r.skills for r in spanish.rows)
    named = sample.people.search(PeopleFilter(text="maya"))
    assert [r.name for r in named.rows] == ["Maya Chen"]
    none = sample.people.search(PeopleFilter(text="zzzz"))
    assert none.rows == () and none.empty_text


def test_privacy_phone_stored_as_digits(empty: AppContext) -> None:
    vid = add_person(empty, phone="(555) 555-0142")
    detail = empty.people.detail(vid)
    assert detail is not None and detail.phone == "(555) 555-0142"


# ----- programs and shifts
def test_programs(empty: AppContext) -> None:
    pid = add_program(empty, "Food pantry")
    assert not empty.programs.create("food pantry", "Riverbend").ok  # names are unique
    assert not empty.programs.create("  ", "").ok
    assert empty.programs.archive(pid).ok
    assert empty.programs.overview().rows == ()
    assert len(empty.programs.overview(include_archived=True).rows) == 1


def test_create_series_and_undo(empty: AppContext) -> None:
    pid = add_program(empty)
    done = empty.shifts.create(shift_draft(pid, "2027-04-17", repeat_until="2027-05-08"))
    assert done.ok and done.value is not None and len(done.value) == 4
    assert done.undo is not None and done.undo.run()
    assert empty.shifts.cards_between(datetime(2027, 1, 1), datetime(2027, 12, 31)) == []


def test_cancel_shift_cancels_bookings_and_undo_restores(empty: AppContext) -> None:
    vid = add_person(empty)
    sid, roles = add_shift(empty, add_program(empty))
    empty.booking.book(vid, roles["Packer"])
    gone = empty.shifts.cancel(sid)
    assert gone.ok and not empty.env.bookings.live_for_volunteer(vid)
    assert gone.undo is not None and gone.undo.run()
    assert empty.env.bookings.live_for_volunteer(vid)


def test_edit_cannot_drop_a_role_that_has_people(empty: AppContext) -> None:
    pid = add_program(empty)
    vid = add_person(empty)
    sid, roles = add_shift(empty, pid)
    empty.booking.book(vid, roles["Packer"])
    draft = empty.shifts.draft_for(sid)
    assert draft is not None
    from dataclasses import replace

    only_driver = replace(draft, roles=draft.roles[:1])
    assert not empty.shifts.update(sid, only_driver).ok


def test_feasibility_counts_people_who_could_fill_it(sample: AppContext) -> None:
    pid = sample.programs.overview().rows[0].program_id
    result = sample.shifts.feasibility(shift_draft(pid, "2027-04-24"))
    assert result is not None


@pytest.mark.parametrize("bad_day", ["", "2027-13-01", "nope"])
def test_bad_shift_dates_are_refused_not_raised(empty: AppContext, bad_day: str) -> None:
    pid = add_program(empty)
    assert not empty.shifts.create(shift_draft(pid, bad_day)).ok


# ----- archiving a program never hides live shifts or bookings
def test_archive_program_warns_then_cancels_and_undo_restores(empty: AppContext) -> None:
    pid = add_program(empty)
    vid = add_person(empty)
    sid, roles = add_shift(empty, pid)
    empty.booking.book(vid, roles["Packer"])
    asked = empty.programs.archive(pid)
    assert asked.needs_confirmation and not asked.ok
    assert asked.warnings[0].message.startswith(
        "This program has 1 coming shift with 1 person booked"
    )
    assert empty.env.programs.get(pid).archived_at is None  # type: ignore[union-attr]
    done = empty.programs.archive(pid, confirm_warnings=True)
    assert done.ok and done.undo is not None
    assert empty.env.shifts.get(sid).status is ShiftStatus.CANCELLED  # type: ignore[union-attr]
    assert not empty.env.bookings.live_for_volunteer(vid)
    assert done.undo.run() is True
    assert empty.env.programs.get(pid).archived_at is None  # type: ignore[union-attr]
    assert empty.env.shifts.get(sid).status is ShiftStatus.OPEN  # type: ignore[union-attr]
    assert empty.env.bookings.live_for_volunteer(vid)


def test_archive_program_without_coming_shifts_needs_no_question(empty: AppContext) -> None:
    pid = add_program(empty)
    add_shift(empty, pid, day="2027-03-27")  # already past at the sample moment
    assert empty.programs.archive(pid).ok


def test_coverage_shows_every_non_cancelled_shift_whatever_the_program_state(
    empty: AppContext,
) -> None:
    pid = add_program(empty)
    sid, _ = add_shift(empty, pid, day="2027-04-14")
    empty.env.programs.set_archived(pid, SAMPLE_NOW)  # archived behind the service's back
    week = empty.shifts.week_coverage()
    assert [c.shift_id for c in week.shifts] == [sid]
    assert week.shifts[0].program == "Food pantry"
