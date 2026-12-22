"""Shift form checks: times, length, roles, repeats, travel warnings and hours."""

from __future__ import annotations

from datetime import date, datetime

from hypothesis import given
from hypothesis import strategies as st

from turnout.domain.issues import Kind, Level
from turnout.domain.shift_rules import (
    NearbyShift,
    RoleDraft,
    ShiftDraft,
    repeat_dates,
    validate_hours,
    validate_shift,
)

TODAY = date(2027, 4, 12)


def draft(**changes: object) -> ShiftDraft:
    """A valid draft with some fields changed."""
    from dataclasses import replace

    base = ShiftDraft(
        program_id=1, title="Homework help", place="Eastside Library", date="2027-04-21",
        start="3:30 pm", end="6:00 pm", roles=(RoleDraft("Tutor", "4", "14"),),
    )  # fmt: skip
    return replace(base, **changes)  # type: ignore[arg-type]


def codes(d: ShiftDraft, nearby: tuple[NearbyShift, ...] = ()) -> dict[str, Level]:
    """Issue codes with levels."""
    return {i.code: i.level for i in validate_shift(d, TODAY, nearby)[1]}


def test_valid_draft_parses() -> None:
    parsed, issues = validate_shift(draft(), TODAY)
    assert issues == [] and parsed is not None
    assert parsed.starts_at == datetime(2027, 4, 21, 15, 30)
    assert parsed.roles[0].needed == 4


def test_end_before_start_message() -> None:
    issues = validate_shift(draft(end="2:00 pm"), TODAY)[1]
    assert issues[0].message == (
        "This shift ends before it starts. Change the end time to later than 3:30 pm."
    )
    assert issues[0].kind is Kind.SEMANTIC and issues[0].field == "end"
    assert "end_before_start" in codes(draft(end="3:30 pm"))


def test_midnight_needs_explicit_later_end_date() -> None:
    assert "end_before_start" in codes(draft(start="10 pm", end="2 am"))
    assert codes(draft(start="10 pm", end="2 am", end_date="2027-04-22")) == {}
    assert "end_date_early" in codes(draft(end_date="2027-04-20"))


def test_twelve_hour_limit() -> None:
    assert codes(draft(start="8 am", end="8 pm")) == {}
    assert "shift_long" in codes(draft(start="8 am", end="8:15 pm"))


def test_real_time_and_date_required() -> None:
    assert "date_shape" in codes(draft(date="2027-02-30"))
    assert "time_shape" in codes(draft(start="25:00"))
    assert codes(draft(date="2027-04-01"))["date_past"] is Level.WARNING


def test_needed_between_1_and_200() -> None:
    for bad in ("0", "201", "-3", "many", "", "2.5"):
        assert "needed_range" in codes(draft(roles=(RoleDraft("Tutor", bad),))), bad
    for fine in ("1", "200"):
        assert codes(draft(roles=(RoleDraft("Tutor", fine),))) == {}


def test_roles_required_unique_and_named() -> None:
    assert "roles_required" in codes(draft(roles=()))
    assert "role_twice" in codes(draft(roles=(RoleDraft("Tutor"), RoleDraft("tutor"))))
    assert "name_required" in codes(draft(roles=(RoleDraft(""),)))
    assert "age_range" in codes(draft(roles=(RoleDraft("Tutor", "2", "x"),)))


def test_two_shifts_at_different_places_under_30_minutes_apart_warn() -> None:
    near = NearbyShift(
        "Park cleanup", "Mill Creek Park", datetime(2027, 4, 21, 6), datetime(2027, 4, 21, 15, 20)
    )
    found = codes(draft(), (near,))
    assert found == {"travel_gap": Level.WARNING}
    same_place = NearbyShift("Sorting", "Eastside Library", near.starts_at, near.ends_at)
    assert codes(draft(), (same_place,)) == {}
    far = NearbyShift(
        "Park cleanup", "Mill Creek Park", datetime(2027, 4, 21, 6), datetime(2027, 4, 21, 14, 59)
    )
    assert codes(draft(), (far,)) == {}


def test_weekly_repeat() -> None:
    dates = repeat_dates(date(2027, 4, 21), date(2027, 6, 9))
    assert len(dates) == 8 and dates[0] == date(2027, 4, 21) and dates[-1] == date(2027, 6, 9)
    assert repeat_dates(date(2027, 4, 21), None) == [date(2027, 4, 21)]
    assert repeat_dates(date(2027, 4, 21), date(2027, 4, 27)) == [date(2027, 4, 21)]
    assert "repeat_order" in codes(draft(repeat_until="2027-04-21"))
    assert "repeat_many" in codes(draft(repeat_until="2030-01-01"))
    parsed = validate_shift(draft(repeat_until="2027-06-09"), TODAY)[0]
    assert parsed is not None and parsed.repeat_until == date(2027, 6, 9)


def test_hours_rules() -> None:
    assert validate_hours("3", 180) == (180, [])
    assert validate_hours("2.75", 180) == (165, [])
    assert validate_hours("0", 180) == (0, [])
    over = validate_hours("5", 180)
    assert over[0] is None
    assert over[1][0].message == "The shift was 3 hours. Add a reason to record 5 hours."
    assert validate_hours("5", 180, "Stayed to clean up") == (300, [])
    assert validate_hours("2.1", 180)[1][0].code == "hours_quarter"
    for junk in ("", "abc", "-1", "25", "nan", "inf"):
        assert validate_hours(junk, 180)[0] is None, junk


@given(
    st.text(max_size=40),
    st.text(max_size=40),
    st.text(max_size=20),
    st.text(max_size=20),
    st.text(max_size=20),
    st.text(max_size=20),
    st.text(max_size=10),
    st.text(max_size=10),
)
def test_shift_validation_never_raises(title: str, place: str, day: str, start: str, end: str,
                                       end_day: str, needed: str, until: str) -> None:  # fmt: skip
    d = ShiftDraft(
        1, title, place, day, start, end, end_day, (RoleDraft(title, needed, needed),), until
    )
    parsed, issues = validate_shift(d, TODAY)
    assert (parsed is None) == any(i.level is Level.ERROR for i in issues)
