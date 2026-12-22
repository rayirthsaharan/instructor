"""Proves every exact fact of the sample story (SPEC section 4)."""

from __future__ import annotations

from datetime import date

from turnout.domain.models import ApplicantStage, VolunteerStatus
from turnout.domain.report_math import GroupBy, Measure
from turnout.services.app import AppContext
from turnout.services.people_views import PeopleFilter
from turnout.services.report_views import ReportSpec
from turnout.services.volunteer_views import Session


def _role_id(ctx: AppContext, title: str, role: str) -> int:
    """The id of a role on this week's shift with the given title."""
    card = next(c for c in ctx.shifts.week_coverage().shifts if c.title == title)
    return next(r.role_id for r in card.roles if r.name == role)


def test_organization_and_clock(sample: AppContext) -> None:
    assert sample.settings.get().org_name == "Riverbend Community Services"
    assert sample.clock.now().isoformat() == "2027-04-12T09:00:00"
    assert sample.clock.now().strftime("%A") == "Monday"
    assert sample.is_sample


def test_sign_ins(sample: AppContext) -> None:
    assert sample.accounts.sign_in_coordinator("Rosa Delgado", "riverbend").ok
    assert not sample.accounts.sign_in_coordinator("Rosa Delgado", "wrong").ok
    maya = sample.accounts.sign_in_volunteer("Maya Chen", "2468")
    assert maya.ok and maya.value is not None and maya.value.role == "volunteer"
    detail = sample.people.detail(maya.value.volunteer_id or 0)
    assert detail is not None and detail.age == 16


def test_people_counts(sample: AppContext) -> None:
    people = sample.env.people.all()
    by_status = {s: sum(1 for p in people if p.status is s) for s in VolunteerStatus}
    assert by_status[VolunteerStatus.ACTIVE] == 61
    assert by_status[VolunteerStatus.APPLICANT] == 8
    assert by_status[VolunteerStatus.ARCHIVED] >= 3
    board = sample.recruiting.board()
    assert board.total == 8
    assert {c.stage for c in board.columns} == set(ApplicantStage)


def test_programs(sample: AppContext) -> None:
    names = [r.name for r in sample.programs.overview().rows]
    assert sorted(names) == ["Food pantry", "Park care", "Senior visits", "Tutoring"]


def test_history_and_future(sample: AppContext) -> None:
    cards = sample.shifts.cards_between(
        sample.clock.now().replace(year=2026, month=4, day=1, hour=0),
        sample.clock.now().replace(year=2027, month=6, day=30),
    )
    closed_days = [c.starts_at.date() for c in cards if c.status.value == "closed"]
    assert min(closed_days) <= date(2026, 4, 20)
    assert max(closed_days) >= date(2027, 4, 8)
    assert (max(closed_days) - min(closed_days)).days >= 350
    future = [c for c in cards if c.status.value == "open"]
    assert max(c.starts_at.date() for c in future) >= date(2027, 5, 17)
    assert all(c.starts_at > sample.clock.now() for c in future)


def test_week_coverage(sample: AppContext) -> None:
    week = sample.shifts.week_coverage()
    assert [(c.weekday, c.time_label, c.title, c.place) for c in week.shifts] == [
        ("Mon", "4:00 pm to 6:00 pm", "Shelf restock", "Riverbend Pantry"),
        ("Wed", "3:30 pm to 6:00 pm", "Homework help", "Eastside Library"),
        ("Thu", "5:00 pm to 7:00 pm", "Food sorting", "Riverbend Pantry"),
        ("Sat", "8:00 am to 11:00 am", "Saturday distribution", "Riverbend Pantry"),
        ("Sat", "1:00 pm to 3:00 pm", "Park cleanup", "Mill Creek Park"),
    ]
    shape = [[(r.name, r.filled, r.needed) for r in c.roles] for c in week.shifts]
    assert shape == [
        [("Stocker", 4, 4)],
        [("Tutor", 3, 4)],
        [("Packer", 8, 8)],
        [("Driver", 1, 2), ("Packer", 6, 6), ("Greeter", 1, 2)],
        [("Crew", 5, 12)],
    ]
    assert (week.places_filled, week.places_needed, week.places_open) == (28, 38, 10)
    assert week.heading == "10 places to fill this week"
    assert week.subheading == "April 12 to 18. 28 of 38 places are covered."


def test_who_to_ask_for_the_saturday_driver(sample: AppContext) -> None:
    listing = sample.matching.who_to_ask(_role_id(sample, "Saturday distribution", "Driver"))
    assert listing is not None
    assert [(m.name, m.score) for m in listing.matches] == [
        ("Daniel Okafor", 91),
        ("Priya Raman", 85),
        ("Luis Ortega", 77),
    ]
    daniel, priya, luis = listing.matches
    assert [(f.label, f.points) for f in daniel.factors] == [
        ("Skills", 35), ("Reliability", 22), ("Interests", 15), ("Rest", 9), ("Area", 10),
    ]  # fmt: skip
    assert [f.maximum for f in daniel.factors] == [35, 25, 15, 15, 10]
    assert "Attended 11 of 12 shifts" in daniel.summary
    assert "Driver certificate valid to November 2027" in daniel.summary
    assert "Last served 17 days ago" in " ".join(daniel.reasons)
    assert "New, no shifts yet" in priya.summary and priya.factors[3].points == 15
    assert "Attended 19 of 20 shifts" in luis.summary
    assert "No lifting training" in luis.summary
    assert "Last served 21 days ago" in " ".join(luis.reasons)
    assert listing.excluded_total == 50
    assert {g.code: g.count for g in listing.excluded} == {
        "missing_certificate": 38,
        "not_free": 12,
    }
    assert listing.excluded_headline == "50 people not shown"
    assert listing.excluded_text == ("38 have no driver certificate, 12 aren't free.")
    assert listing.role.min_age == 18


def test_saturday_roster(sample: AppContext) -> None:
    card = next(
        c for c in sample.shifts.week_coverage().shifts if c.title == "Saturday distribution"
    )
    detail = sample.shifts.detail(card.shift_id)
    assert detail is not None
    booked = {(r.name, r.role_name) for r in detail.roster}
    assert booked == {
        ("Ana Flores", "Packer"), ("Ben Whitaker", "Packer"), ("Chloe Nguyen", "Packer"),
        ("Jordan Reyes", "Packer"), ("Leila Haddad", "Packer"), ("Omar Aziz", "Packer"),
        ("Isaac Cole", "Greeter"), ("Sam Porter", "Driver"),
    }  # fmt: skip


def _maya(sample: AppContext) -> Session:
    return sample.accounts.sign_in_volunteer("Maya Chen", "2468").value  # type: ignore[return-value]


def test_maya(sample: AppContext) -> None:
    home = sample.volunteer.home(_maya(sample))
    assert home is not None
    assert home.hours_done == 26.5 and home.goal_hours == 40
    assert home.progress_label == "26.5 of 40 hours"
    assert (
        home.next_shift.startswith("Thu, April 15, 5:00 pm") and "Food sorting" in home.next_shift
    )
    assert [s.heading for s in home.suggestions] == [
        "Homework help: Tutor",
        "Saturday distribution: Greeter",
        "Park cleanup: Crew",
    ]
    assert (
        "Math tutoring" in home.suggestions[0].reason and "Wednesdays" in home.suggestions[0].reason
    )
    assert "Spanish" in home.suggestions[1].reason
    assert "Environment" in home.suggestions[2].reason
    assert home.hidden_count == 1
    assert home.hidden_text == "1 more open shift isn't listed because drivers must be 18 or older."
    assert home.greeting == "Hi Maya, 3 shifts suit you"


def test_fill_shift_moves_someone(sample: AppContext) -> None:
    card = next(
        c for c in sample.shifts.week_coverage().shifts if c.title == "Saturday distribution"
    )
    draft = sample.matching.fill_shift(card.shift_id)
    assert draft is not None
    plan = {a.role_name: a.name for a in draft.assignments}
    assert plan == {"Driver": "Daniel Okafor", "Greeter": "Maya Chen"}
    assert draft.moves and "Daniel Okafor was moved" in draft.moves[0]
    assert not draft.unfilled
    done = sample.matching.approve_fill(draft)
    assert done.ok
    assert sample.shifts.card(card.shift_id).open_places == 0  # type: ignore[union-attr]


def test_first_quarter_report(sample: AppContext) -> None:
    result = sample.reports.run(
        ReportSpec(Measure.HOURS, GroupBy.PROGRAM, date(2027, 1, 1), date(2027, 3, 31))
    )
    hours = {r.label: r.chart_value for r in result.rows}
    total = result.totals.hours
    assert 700 <= total <= 820
    assert hours["Food pantry"] > total / 2
    assert hours["Tutoring"] > hours["Park care"] > hours["Senior visits"]
    assert 50 <= result.totals.people <= 61
    for row in result.rows:
        assert 80 <= int(row.cells[3].rstrip("%")) <= 97
    assert result.headline == "Food pantry earned over half of all volunteer hours."


def test_at_risk_expiring_and_gap(sample: AppContext) -> None:
    assert len(sample.recruiting.at_risk()) >= 2
    expiring = sample.recruiting.expiring_certificates()
    assert len(expiring) == 3
    gap = sample.recruiting.skills_gap()
    assert gap.rows[0].name == "Driver certificate"
    assert gap.rows[0].people_per_place < gap.rows[1].people_per_place / 2
    everyone = sample.people.search(PeopleFilter())
    assert everyone.count_text == "72 people"  # 61 active, 8 applicants, 3 inactive


def test_every_live_booking_is_visible_on_coverage(sample: AppContext) -> None:
    rows = sample.db.rows(
        "SELECT DISTINCT s.id AS sid, substr(s.starts_at, 1, 10) AS day FROM booking b"
        " JOIN shift_role r ON r.id = b.role_id JOIN shift s ON s.id = r.shift_id"
        " WHERE b.status IN ('booked', 'checked_in')"
    )
    assert rows
    for row in rows:
        week = sample.shifts.week_coverage(date.fromisoformat(row["day"]))
        assert row["sid"] in {c.shift_id for c in week.shifts}
