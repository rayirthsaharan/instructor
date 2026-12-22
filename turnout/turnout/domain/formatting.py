"""Parsing and showing dates, times, phone numbers and counts in the app's one house style."""

from __future__ import annotations

import re
from datetime import date, datetime, time

WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MONTHS = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
_DATE_SLASH = re.compile(r"^(\d{1,2})/(\d{1,2})/(\d{4})$")
_DATE_ISO = re.compile(r"^(\d{4})-(\d{1,2})-(\d{1,2})$")
_TIME = re.compile(r"^(\d{1,2})(?::(\d{2}))?\s*([ap])?\.?m?\.?$")


def _make_date(year: int, month: int, day: int) -> date | None:
    """Build a date, or None for impossible ones such as February 30."""
    try:
        return date(year, month, day)
    except ValueError:
        return None


def parse_date(text: str) -> date | None:
    """Read 2027-04-17 or 4/17/2027; return None when the text is not a real date."""
    cleaned = text.strip()
    if match := _DATE_ISO.match(cleaned):
        return _make_date(int(match[1]), int(match[2]), int(match[3]))
    if match := _DATE_SLASH.match(cleaned):
        return _make_date(int(match[3]), int(match[1]), int(match[2]))
    return None


def parse_time(text: str) -> time | None:
    """Read 8:00 am, 8am, 14:30 or 08:00; return None when it is not a real time."""
    match = _TIME.match(text.strip().lower())
    if not match:
        return None
    hour, minute = int(match[1]), int(match[2] or 0)
    meridiem = match[3]
    if meridiem:
        if not 1 <= hour <= 12:
            return None
        hour = hour % 12 + (12 if meridiem == "p" else 0)
    if hour > 23 or minute > 59:
        return None
    return time(hour, minute)


def phone_digits(text: str) -> str:
    """Keep only the digits of a phone number, dropping a leading US country code 1."""
    digits = "".join(ch for ch in text if ch.isdigit() and ch.isascii())
    if len(digits) == 11 and digits.startswith("1"):
        digits = digits[1:]
    return digits


def format_phone(digits: str) -> str:
    """Show ten digits as (555) 555-0142; anything else is returned unchanged."""
    if len(digits) != 10 or not digits.isdigit():
        return digits
    return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"


def hours_text(minutes: float) -> str:
    """Show minutes as hours with the right noun: 0 hours, 1 hour, 26.5 hours."""
    text = format_hours(minutes)
    return f"{text} {'hour' if text == '1' else 'hours'}"


def format_time(value: time | datetime) -> str:
    """Show a time as 8:00 am."""
    hour12 = value.hour % 12 or 12
    return f"{hour12}:{value.minute:02d} {'am' if value.hour < 12 else 'pm'}"


def format_clock_range(start: time | datetime, end: time | datetime) -> str:
    """Show hours as 8:00 to 11:00 am, or 11:00 am to 1:00 pm when am and pm differ.

    The first am or pm is dropped when both halves share it, so it is said once.
    """
    first, last = format_time(start), format_time(end)
    if first[-2:] == last[-2:]:
        first = first[:-3]
    return f"{first} to {last}"


def format_time_range(start: datetime, end: datetime) -> str:
    """Show a shift's hours. A shift that ends on a later day keeps both am or pm labels."""
    if start.date() != end.date():
        return f"{format_time(start)} to {format_time(end)}"
    return format_clock_range(start, end)


def format_date(day: date | datetime) -> str:
    """Show a date as Sat, April 17."""
    return f"{WEEKDAYS[day.weekday()][:3]}, {MONTHS[day.month - 1]} {day.day}"


def format_date_long(day: date | datetime) -> str:
    """Show a date with its year, as Saturday, April 17, 2027."""
    return f"{WEEKDAYS[day.weekday()]}, {MONTHS[day.month - 1]} {day.day}, {day.year}"


def format_short_date(day: date | datetime) -> str:
    """Show a date as April 17."""
    return f"{MONTHS[day.month - 1]} {day.day}"


def format_month_year(day: date | datetime) -> str:
    """Show a date as April 2027."""
    return f"{MONTHS[day.month - 1]} {day.year}"


def format_short_month_year(day: date | datetime) -> str:
    """Show a date as Apr 2027."""
    return f"{MONTHS[day.month - 1][:3]} {day.year}"


def format_duration(minutes: float) -> str:
    """Show a length of time the way people say it: 13 hours 1 minute, 2 hours, 45 minutes."""
    whole = round(minutes)
    hours, rest = divmod(whole, 60)
    parts = []
    if hours:
        parts.append(plural(hours, "hour"))
    if rest or not parts:
        parts.append(plural(rest, "minute"))
    return " ".join(parts)


def format_hours(minutes: float) -> str:
    """Show minutes as hours with the fewest decimals: 26.5, 3, 0.25."""
    hours = round(minutes / 60, 2)
    text = f"{hours:.2f}".rstrip("0").rstrip(".")
    return text or "0"


def plural(count: int, word: str, many: str | None = None) -> str:
    """Join a count and a word: 1 place, 2 places."""
    if count == 1:
        return f"1 {word}"
    return f"{count} {many or word + 's'}"


def join_words(items: list[str]) -> str:
    """Join with commas and 'and': a, b and c."""
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


def money(amount: float) -> str:
    """Show dollars with thousands separators and no cents: $27,466."""
    return f"${amount:,.0f}"


def percent(share: float) -> str:
    """Show a share between 0 and 1 as a whole percent."""
    return f"{round(share * 100)}%"
