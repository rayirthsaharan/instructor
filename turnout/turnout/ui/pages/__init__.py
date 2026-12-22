"""Page registry: every screen key, the module that holds it and its class.

Modules are imported lazily by ``TurnoutApp.ensure_page`` so start-up stays fast and a screen
that is not built yet shows a plain placeholder instead of stopping the app.
"""

from __future__ import annotations

PAGES: dict[str, tuple[str, str]] = {
    "start": ("turnout.ui.pages.start", "StartScreen"),
    "sign_in": ("turnout.ui.pages.sign_in", "SignInScreen"),
    "coverage": ("turnout.ui.pages.coverage", "CoverageScreen"),
    "shift_form": ("turnout.ui.pages.shift_form", "ShiftFormScreen"),
    "check_in": ("turnout.ui.pages.check_in", "CheckInScreen"),
    "close_shift": ("turnout.ui.pages.close_shift", "CloseShiftScreen"),
    "people": ("turnout.ui.pages.people", "PeopleScreen"),
    "person": ("turnout.ui.pages.person", "PersonScreen"),
    "person_form": ("turnout.ui.pages.person_form", "PersonFormScreen"),
    "applicants": ("turnout.ui.pages.applicants", "ApplicantsScreen"),
    "import_people": ("turnout.ui.pages.import_people", "ImportPeopleScreen"),
    "programs": ("turnout.ui.pages.programs", "ProgramsScreen"),
    "program_form": ("turnout.ui.pages.program_form", "ProgramFormScreen"),
    "reports": ("turnout.ui.pages.reports", "ReportsScreen"),
    "settings": ("turnout.ui.pages.settings", "SettingsScreen"),
    "help": ("turnout.ui.pages.help", "HelpScreen"),
    "find_a_shift": ("turnout.ui.pages.find_a_shift", "FindAShiftScreen"),
    "my_schedule": ("turnout.ui.pages.my_schedule", "MyScheduleScreen"),
    "my_hours": ("turnout.ui.pages.my_hours", "MyHoursScreen"),
}
