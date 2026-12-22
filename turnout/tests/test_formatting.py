"""House style for dates, times, phones and counts."""

from __future__ import annotations

from datetime import date, datetime, time

import pytest

from turnout.domain import formatting as f


def test_dates_and_times_in_house_style() -> None:
    assert f.format_date(date(2027, 4, 17)) == "Sat, April 17"
    assert f.format_date_long(date(2027, 4, 17)) == "Saturday, April 17, 2027"
    assert f.format_time(time(8, 0)) == "8:00 am"
    assert f.format_time(datetime(2027, 4, 17, 0, 5)) == "12:05 am"
    assert f.format_time(time(12, 30)) == "12:30 pm"
    assert f.format_time(time(23, 59)) == "11:59 pm"
    assert f.format_time_range(datetime(2027, 4, 17, 8), datetime(2027, 4, 17, 11)) == (
        "8:00 to 11:00 am"
    )
    assert f.format_time_range(datetime(2027, 4, 14, 15, 30), datetime(2027, 4, 14, 18)) == (
        "3:30 to 6:00 pm"
    )
    assert f.format_time_range(datetime(2027, 4, 14, 11), datetime(2027, 4, 14, 13)) == (
        "11:00 am to 1:00 pm"
    )
    assert f.format_time_range(datetime(2027, 4, 14, 22), datetime(2027, 4, 15, 2)) == (
        "10:00 pm to 2:00 am"  # ends on a later day: both are kept
    )
    assert f.format_clock_range(time(7), time(12)) == "7:00 am to 12:00 pm"
    assert f.format_clock_range(time(9), time(11, 30)) == "9:00 to 11:30 am"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("2027-04-17", date(2027, 4, 17)),
        ("4/17/2027", date(2027, 4, 17)),
        (" 2027-4-7 ", date(2027, 4, 7)),
        ("2027-02-30", None),
        ("2/29/2027", None),
        ("2/29/2028", date(2028, 2, 29)),
        ("tomorrow", None),
        ("", None),
    ],
)
def test_parse_date(text: str, expected: date | None) -> None:
    assert f.parse_date(text) == expected


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("8:00 am", time(8, 0)),
        ("8am", time(8, 0)),
        ("3:30 pm", time(15, 30)),
        ("12 am", time(0, 0)),
        ("12:00 pm", time(12, 0)),
        ("14:30", time(14, 30)),
        ("08:05", time(8, 5)),
        ("13 pm", None),
        ("25:00", None),
        ("8:61", None),
        ("noon", None),
    ],
)
def test_parse_time(text: str, expected: time | None) -> None:
    assert f.parse_time(text) == expected


def test_phone_digits_and_format() -> None:
    assert f.phone_digits("(555) 555-0142") == "5555550142"
    assert f.phone_digits("+1 555 555 0142") == "5555550142"
    assert f.format_phone("5555550142") == "(555) 555-0142"
    assert f.format_phone("12345") == "12345"


def test_counts_and_money() -> None:
    assert f.plural(1, "place") == "1 place"
    assert f.plural(2, "place") == "2 places"
    assert f.plural(2, "person", "people") == "2 people"
    assert f.format_hours(1590) == "26.5"
    assert f.format_hours(180) == "3"
    assert f.format_hours(15) == "0.25"
    assert f.format_hours(0) == "0"
    assert f.money(27466.4) == "$27,466"
    assert f.percent(0.714) == "71%"
    assert f.join_words(["a", "b", "c"]) == "a, b and c"
    assert f.join_words(["a"]) == "a"
