"""Calculations about a person's pattern of service: gaps, at-risk, expiring certificates."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from statistics import median

from turnout.domain.constants import (
    AT_RISK_GAP_FACTOR,
    AT_RISK_MIN_GAP_DAYS,
    AT_RISK_MIN_SHIFTS,
)
from turnout.domain.models import Certificate


def median_gap_days(days: Sequence[date]) -> float | None:
    """Median number of days between consecutive service days; None with fewer than two."""
    ordered = sorted(set(days))
    if len(ordered) < 2:
        return None
    return float(median((b - a).days for a, b in zip(ordered, ordered[1:], strict=False)))


def at_risk_threshold(days: Sequence[date]) -> float | None:
    """Days of silence after which a regular volunteer counts as at risk, or None if too new.

    Twice their own median gap, and never fewer than 21 days, so weekly regulars are not
    flagged after one missed week.
    """
    if len(set(days)) < AT_RISK_MIN_SHIFTS:
        return None
    gap = median_gap_days(days)
    if gap is None:
        return None
    return max(float(AT_RISK_MIN_GAP_DAYS), AT_RISK_GAP_FACTOR * gap)


def is_at_risk(days: Sequence[date], today: date, has_future_booking: bool) -> bool:
    """True for a regular quiet for longer than their own pattern, with nothing booked."""
    threshold = at_risk_threshold(days)
    if threshold is None or has_future_booking:
        return False
    return (today - max(days)).days > threshold


def expiring(
    certificates: Sequence[Certificate], today: date, within_days: int
) -> list[Certificate]:
    """Certificates that are still valid today but end within the next N days."""
    limit = today + timedelta(days=within_days)
    return [c for c in certificates if today <= c.expires_on <= limit]
