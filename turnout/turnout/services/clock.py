"""The clock every service reads. Nothing else in the app asks the system for the time."""

from __future__ import annotations

from datetime import date, datetime, time


class Clock:
    """Source of 'now'. Real mode uses the system clock; subclasses can pin the time."""

    def now(self) -> datetime:
        """Current local time without a time zone."""
        return datetime.now().replace(microsecond=0)  # noqa: DTZ005 - the one allowed call.

    def today(self) -> date:
        """Today's date."""
        return self.now().date()


class PinnedClock(Clock):
    """A clock that stays at one moment until moved. Sample mode and tests use it."""

    def __init__(self, moment: datetime) -> None:
        """Start at the given moment."""
        self._moment = moment

    def now(self) -> datetime:
        """The pinned moment."""
        return self._moment

    def set(self, moment: datetime) -> None:
        """Move the clock."""
        self._moment = moment

    def move_to_day(self, day: date, at: time = time(9, 0)) -> None:
        """Move to another day at a time of day (9:00 am unless told otherwise)."""
        self._moment = datetime.combine(day, at)
