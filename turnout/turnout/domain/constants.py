"""Every fixed number and word the rules use, so none are buried in the code."""

from __future__ import annotations

from datetime import date, datetime

# Matching: points out of 100. The coordinator may change them; they must total 100.
DEFAULT_WEIGHTS: dict[str, int] = {
    "skills": 35,
    "reliability": 25,
    "interests": 15,
    "rest": 15,
    "area": 10,
}
WEIGHT_TOTAL = 100
NEIGHBOR_AREA_SHARE = 0.5  # A neighboring area earns half of the area points.
REST_CAP_DAYS = 28
RELIABILITY_PRIOR_ATTENDED = 4  # Added to every record so one miss is not fatal.
RELIABILITY_PRIOR_TOTAL = 5

# Shifts and bookings.
MAX_SHIFT_HOURS = 12
SHORT_GAP_MINUTES = 30
MIN_NEEDED = 1
MAX_NEEDED = 200
MAX_AGE = 120
ADULT_AGE = 18
QUARTER_HOUR = 15
LATE_GRACE_MINUTES = 10
MAX_SERIES_SHIFTS = 60

# People.
NAME_MIN = 1
NAME_MAX = 80
ROLE_NAME_MAX = 40
DEFAULT_MIN_AGE = 14
PHONE_DIGITS = 10
PIN_LENGTH = 4
MAX_PIN_TRIES = 5
LOCKOUT_SECONDS = 30
MIN_PASSWORD_LENGTH = 6

# Recruiting and retention.
AT_RISK_MIN_SHIFTS = 4
AT_RISK_MIN_GAP_DAYS = 21
AT_RISK_GAP_FACTOR = 2
EXPIRY_WARNING_DAYS = 30
GAP_WINDOW_DAYS = 30

# Reports.
DEFAULT_HOURLY_VALUE = 36.14
HOURLY_VALUE_SOURCE = "Independent Sector, 2025"
AGE_BANDS: tuple[tuple[str, int, int], ...] = (
    ("Under 18", 0, 17),
    ("18 to 24", 18, 24),
    ("25 to 49", 25, 49),
    ("50 and over", 50, 200),
)
CSV_FORMULA_PREFIXES = ("=", "+", "-", "@")

# Longest text each kind of field accepts. Text is cut off by these before any pattern runs.
EMAIL_MAX = 254
PHONE_TEXT_MAX = 40
SHORT_TEXT_MAX = 120  # areas, places, skills, causes, certificate types
NOTE_MAX = 2000  # notes and reasons
DATE_TEXT_MAX = 40
PASSWORD_MAX = 256
LIST_MAX = 60  # skills, interests, certificates or windows on one person
FIRST_YEAR = 2000  # no shift or hours before this
YEARS_AHEAD = 2  # no shift more than this far ahead

# Backups.
BACKUPS_KEPT = 7

# Settings.
TEXT_SIZES = (100, 125, 150)
THEMES = ("standard", "high_contrast")
DEFAULT_TEXT_SIZE = 100
DEFAULT_THEME = "standard"

# Sample story.
SAMPLE_ORG_NAME = "Riverbend Community Services"
SAMPLE_NOW = datetime(2027, 4, 12, 9, 0)
SAMPLE_DAY = date(2027, 4, 12)
SAMPLE_COORDINATOR = "Rosa Delgado"
SAMPLE_PASSWORD = "riverbend"  # noqa: S105 - published on the sign-in screen of the demo.
SAMPLE_VOLUNTEER = "Maya Chen"
SAMPLE_PIN = "2468"
