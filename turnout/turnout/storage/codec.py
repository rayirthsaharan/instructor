"""Converting dates and times to and from the ISO text the database stores."""

from __future__ import annotations

from datetime import date, datetime, time


def dt_text(value: datetime | None) -> str | None:
    """Datetime to ISO text with seconds, or None."""
    return value.replace(microsecond=0).isoformat() if value else None


def dt_from(text: str | None) -> datetime | None:
    """ISO text back to a datetime, or None."""
    return datetime.fromisoformat(text) if text else None


def day_text(value: date | None) -> str | None:
    """Date to ISO text, or None."""
    return value.isoformat() if value else None


def day_from(text: str) -> date:
    """ISO text back to a date."""
    return date.fromisoformat(text)


def time_text(value: time) -> str:
    """Time to HH:MM text, which sorts correctly."""
    return value.strftime("%H:%M")


def time_from(text: str) -> time:
    """HH:MM text back to a time."""
    return time.fromisoformat(text)
