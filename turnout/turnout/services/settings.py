"""App settings: organization name, match weights, hourly value, text size, theme and more."""

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime

from turnout.domain.constants import (
    DEFAULT_HOURLY_VALUE,
    DEFAULT_MIN_AGE,
    DEFAULT_TEXT_SIZE,
    DEFAULT_THEME,
    DEFAULT_WEIGHTS,
    HOURLY_VALUE_SOURCE,
    TEXT_SIZES,
    THEMES,
    WEIGHT_TOTAL,
)
from turnout.domain.issues import Issue, error
from turnout.domain.matching import Weights
from turnout.services.env import Env
from turnout.services.results import Result, blocked, saved
from turnout.storage.codec import dt_from, dt_text


@dataclass(frozen=True)
class AppSettings:
    """Every setting, with defaults filled in."""

    org_name: str
    weights: Weights
    hourly_value: float
    value_source: str
    text_size: int
    theme: str
    reduced_motion: bool
    min_age: int
    sample_now: datetime | None  # Set only in the sample database.


_KEYS = ("org_name", "weights", "hourly_value", "value_source", "text_size", "theme",
         "reduced_motion", "min_age")  # fmt: skip


class SettingsService:
    """Reads and changes settings. Changes are checked first and return issues, never raise."""

    def __init__(self, env: Env) -> None:
        """Use the shared toolbox."""
        self.env = env

    def get(self) -> AppSettings:
        """Current settings."""
        raw = self.env.settings.all()
        weights_data = json.loads(raw["weights"]) if "weights" in raw else DEFAULT_WEIGHTS
        return AppSettings(
            org_name=raw.get("org_name", ""),
            weights=Weights(**{k: int(weights_data[k]) for k in DEFAULT_WEIGHTS}),
            hourly_value=float(raw.get("hourly_value", DEFAULT_HOURLY_VALUE)),
            value_source=raw.get("value_source", HOURLY_VALUE_SOURCE),
            text_size=int(raw.get("text_size", DEFAULT_TEXT_SIZE)),
            theme=raw.get("theme", DEFAULT_THEME),
            reduced_motion=raw.get("reduced_motion", "0") == "1",
            min_age=int(raw.get("min_age", DEFAULT_MIN_AGE)),
            sample_now=dt_from(raw.get("sample_now")),
        )

    def update(
        self,
        *,
        org_name: str | None = None,
        weights: Weights | None = None,
        hourly_value: float | str | None = None,
        value_source: str | None = None,
        text_size: int | None = None,
        theme: str | None = None,
        reduced_motion: bool | None = None,
        min_age: int | str | None = None,
    ) -> Result[AppSettings]:
        """Change the settings that are given. Nothing is saved if any value is invalid."""
        issues: list[Issue] = []
        changes: dict[str, str] = {}
        if org_name is not None:
            if not org_name.strip() or len(org_name.strip()) > 80:
                issues.append(error("org_name", "org_name", "Enter a name of 1 to 80 characters."))
            changes["org_name"] = " ".join(org_name.split())
        if weights is not None:
            if not weights.is_valid:
                issues.append(
                    error(
                        "weights",
                        "weights_total",
                        f"The weights must be zero or more and total {WEIGHT_TOTAL}. "
                        f"They total {weights.total}.",
                    )
                )
            changes["weights"] = json.dumps({k: getattr(weights, k) for k in DEFAULT_WEIGHTS})
        if hourly_value is not None:
            value = _number(hourly_value)
            if value is None or not 0 < value <= 1000:
                issues.append(
                    error("hourly_value", "value_range", "Enter a value between $0.01 and $1,000.")
                )
            else:
                changes["hourly_value"] = repr(value)
        if value_source is not None:
            changes["value_source"] = " ".join(value_source.split())[:120]
        if text_size is not None:
            if text_size not in TEXT_SIZES:
                issues.append(error("text_size", "text_size", "Choose 100, 125 or 150 percent."))
            changes["text_size"] = str(text_size)
        if theme is not None:
            if theme not in THEMES:
                issues.append(
                    error("theme", "theme", "Choose the standard or high contrast theme.")
                )
            changes["theme"] = theme
        if reduced_motion is not None:
            changes["reduced_motion"] = "1" if reduced_motion else "0"
        if min_age is not None:
            age = _number(min_age)
            if age is None or age != int(age) or not 0 <= age <= 99:
                issues.append(error("min_age", "min_age", "Enter a whole number from 0 to 99."))
            else:
                changes["min_age"] = str(int(age))
        if issues:
            return blocked(issues)
        with self.env.db.transaction():
            for key, value_text in changes.items():
                self.env.settings.set(key, value_text)
        return saved(self.get(), "Settings saved.")

    def set_sample_now(self, moment: datetime) -> None:
        """Store the pinned sample time (used by sample mode only)."""
        text = dt_text(moment)
        assert text is not None
        self.env.settings.set("sample_now", text)


def _number(value: float | str) -> float | None:
    """Read a number from text or a float; None if it is not one."""
    try:
        number = float(str(value).replace("$", "").replace(",", "").strip())
    except ValueError:
        return None
    return number if number == number and abs(number) != float("inf") else None
