"""Matching: eligibility, the exact score formula, weights and the worked example."""

from __future__ import annotations

from datetime import date, datetime, time

import pytest

from turnout.domain.eligibility import (
    COORDINATOR_ORDER,
    VOLUNTEER_ORDER,
    BookingContext,
    Exclusion,
    check_booking,
    first_exclusion,
)
from turnout.domain.matching import (
    RoleContext,
    Weights,
    area_share,
    rank_people,
    reliability,
    rest_days,
    round_half_up,
    score_person,
    share_of,
)
from turnout.domain.models import (
    Availability,
    Certificate,
    Shift,
    ShiftRole,
    Volunteer,
    VolunteerStats,
    VolunteerStatus,
)

TODAY = date(2027, 4, 12)
SAT = Shift(
    1,
    1,
    "Saturday distribution",
    "Riverbend Pantry",
    datetime(2027, 4, 17, 8),
    datetime(2027, 4, 17, 11),
)
DRIVER = ShiftRole(
    5, 1, "Driver", 2, 18, "Driver certificate", frozenset(), frozenset({"Lifting", "Van"})
)
FREE = (Availability(5, time(7), time(12)),)
CERT = (Certificate("Driver certificate", date(2025, 11, 1), date(2027, 11, 30)),)
NEIGHBORS = {frozenset(("riverbend", "eastside"))}


def person(pid: int = 1, **kw: object) -> Volunteer:
    """A volunteer who can drive on Saturday, with some fields changed."""
    base: dict[str, object] = dict(
        id=pid, name=f"Person {pid}", email="", phone="", birth_date=date(1991, 6, 3),
        area="Riverbend", emergency_name="", emergency_phone="", status=VolunteerStatus.ACTIVE,
        skills=frozenset({"Lifting", "Van"}), interests=frozenset({"Hunger"}),
        certificates=CERT, availability=FREE,
    )  # fmt: skip
    base.update(kw)
    return Volunteer(**base)  # type: ignore[arg-type]


CTX = RoleContext(SAT, DRIVER, "Riverbend", frozenset({"Hunger"}), TODAY)


def test_reliability_formula() -> None:
    assert reliability(0, 0) == 0.8  # a new volunteer starts at 80%
    assert round(reliability(0, 1), 2) == 0.67  # one miss out of one is not zero
    assert reliability(11, 1) == 15 / 17


def test_daniels_worked_example() -> None:
    stats = VolunteerStats(attended=11, no_shows=1, last_served=date(2027, 3, 26))
    match = score_person(person(), stats, CTX, Weights(), NEIGHBORS)
    assert [round(f.points, 1) for f in match.factors] == [35.0, 22.1, 15.0, 9.1, 10.0]
    assert match.score == 91


def test_new_volunteer_in_other_area() -> None:
    match = score_person(person(area="Harbor"), VolunteerStats(), CTX, Weights(), NEIGHBORS)
    assert match.score == 85  # 35 + 20 + 15 + 15 + 0
    assert match.factors[3].points == 15  # never served counts as 28 days of rest


def test_share_rules() -> None:
    assert share_of(set(), {"x"}) == 1.0  # nothing asked for is a full share
    assert share_of({"a", "b"}, {"a"}) == 0.5
    assert area_share("Riverbend", "riverbend", NEIGHBORS) == 1.0
    assert area_share("Eastside", "Riverbend", NEIGHBORS) == 0.5
    assert area_share("Harbor", "Riverbend", NEIGHBORS) == 0.0
    assert area_share("", "Riverbend", NEIGHBORS) == 0.0


def test_rest_is_capped_at_28_days() -> None:
    assert rest_days(None, TODAY) == 28
    assert rest_days(date(2027, 1, 1), TODAY) == 28
    assert rest_days(date(2027, 4, 2), TODAY) == 10
    assert rest_days(date(2027, 4, 13), TODAY) == 0


def test_rounding_goes_up_at_half() -> None:
    assert round_half_up(2.5) == 3 and round_half_up(0.5) == 1 and round_half_up(76.75) == 77


def test_weights_must_total_100() -> None:
    assert Weights().is_valid
    assert not Weights(skills=40).is_valid
    assert not Weights(skills=-5, reliability=65).is_valid
    heavy = Weights(skills=0, reliability=100, interests=0, rest=0, area=0)
    match = score_person(person(), VolunteerStats(), CTX, heavy, NEIGHBORS)
    assert match.score == 80


def test_exclusion_order_counts_each_person_once() -> None:
    nobody = person(2, certificates=(), birth_date=date(2010, 1, 1), availability=())
    assert first_exclusion(nobody, DRIVER, SAT, True) is Exclusion.MISSING_CERTIFICATE
    young = person(3, birth_date=date(2010, 1, 1), availability=())
    assert first_exclusion(young, DRIVER, SAT, True) is Exclusion.TOO_YOUNG
    away = (Availability(1, time(13), time(17)),)  # free Tuesday afternoons, not Saturday
    busy = person(4, availability=away)
    assert first_exclusion(busy, DRIVER, SAT, True) is Exclusion.NOT_FREE
    # No recorded times means unknown, never "not free".
    assert first_exclusion(person(7, availability=()), DRIVER, SAT, False) is None
    assert first_exclusion(person(7, availability=()), DRIVER, SAT, True) is (
        Exclusion.BOOKED_ELSEWHERE
    )
    assert first_exclusion(person(5), DRIVER, SAT, True) is Exclusion.BOOKED_ELSEWHERE
    assert first_exclusion(person(6), DRIVER, SAT, False) is None
    assert COORDINATOR_ORDER[0] is Exclusion.MISSING_CERTIFICATE
    assert VOLUNTEER_ORDER[0] is Exclusion.TOO_YOUNG


def test_expired_certificate_does_not_count() -> None:
    old = (Certificate("Driver certificate", date(2025, 1, 1), date(2027, 4, 16)),)
    assert (
        first_exclusion(person(certificates=old), DRIVER, SAT, False)
        is Exclusion.MISSING_CERTIFICATE
    )


def test_missing_required_skill_excludes_but_missing_preferred_only_lowers() -> None:
    needs = ShiftRole(6, 1, "Greeter", 2, 0, "", frozenset({"Spanish"}), frozenset())
    assert first_exclusion(person(), needs, SAT, False) is Exclusion.MISSING_SKILL
    stats = VolunteerStats(attended=5)
    full = score_person(person(), stats, CTX, Weights(), NEIGHBORS).exact_score
    lacking = score_person(person(skills=frozenset({"Van"})), stats, CTX, Weights(), NEIGHBORS)
    assert lacking.exact_score == pytest.approx(full - 17.5)
    assert "No lifting" in lacking.summary or "No Lifting" in lacking.summary


def test_ranking_counts_and_orders() -> None:
    people = [
        person(1, name="Zed"), person(2, name="Amy"), person(3, certificates=()),
        person(4, availability=(Availability(1, time(13), time(17)),)), person(5),
        person(6, status=VolunteerStatus.INACTIVE), person(7, name="Ben", availability=()),
    ]  # fmt: skip
    result = rank_people(
        people, {}, busy_ids={5}, skip_ids={6}, ctx=CTX, weights=Weights(), neighbors=NEIGHBORS
    )
    # Equal scores go by name; Ben has no free times recorded (unknown), so he comes last.
    assert [m.name for m in result.matches] == ["Amy", "Zed", "Ben"]
    assert [n.volunteer_id for n in result.not_free] == [4]
    assert dict(result.excluded) == {
        Exclusion.MISSING_CERTIFICATE: 1,
        Exclusion.NOT_FREE: 1,
        Exclusion.BOOKED_ELSEWHERE: 1,
    }
    assert result.excluded_total == 3


def booking_ctx(**kw: object) -> BookingContext:
    """A booking context with places left."""
    base: dict[str, object] = dict(
        shift=SAT, role=DRIVER, places_left=1, on_this_shift=False, live_elsewhere=[]
    )
    base.update(kw)
    return BookingContext(**base)  # type: ignore[arg-type]


def test_booking_messages() -> None:
    maya = person(1, name="Maya Chen", birth_date=date(2010, 8, 20), certificates=())
    messages = {i.code: i.message for i in check_booking(maya, booking_ctx())}
    assert messages["too_young"] == "Maya is 16. Drivers must be 18."
    assert messages["cert_missing"] == "Maya needs a valid Driver certificate on April 17."


def test_booking_blocks_double_booking_and_full_places() -> None:
    other = Shift(
        2,
        1,
        "Park cleanup",
        "Mill Creek Park",
        datetime(2027, 4, 17, 10),
        datetime(2027, 4, 17, 12),
    )
    codes = {
        i.code
        for i in check_booking(person(), booking_ctx(live_elsewhere=[(other, "Park cleanup")]))
    }
    assert "double_booked" in codes
    adjacent = Shift(
        3, 1, "Later", "Mill Creek Park", datetime(2027, 4, 17, 11), datetime(2027, 4, 17, 12)
    )
    codes = {
        i.code for i in check_booking(person(), booking_ctx(live_elsewhere=[(adjacent, "Later")]))
    }
    assert "double_booked" not in codes and "travel_gap" in codes  # touching is not overlapping
    assert "place_full" in {i.code for i in check_booking(person(), booking_ctx(places_left=0))}
    assert "already_on_shift" in {
        i.code for i in check_booking(person(), booking_ctx(on_this_shift=True))
    }


def test_expired_certificate_message_names_the_date() -> None:
    old = (Certificate("Driver certificate", date(2025, 1, 1), date(2027, 4, 2)),)
    issues = check_booking(person(name="Daniel Okafor", certificates=old), booking_ctx())
    assert next(i for i in issues if i.code == "cert_expired").message == (
        "Daniel's Driver certificate ends April 2, before the shift."
    )


def test_not_free_is_a_warning_not_an_error() -> None:
    away = (Availability(1, time(13), time(17)),)
    issues = check_booking(person(availability=away), booking_ctx())
    assert [(i.code, i.level.value) for i in issues] == [("not_free", "warning")]
    unknown = check_booking(person(availability=()), booking_ctx())
    assert [(i.code, i.level.value) for i in unknown] == [("times_unknown", "warning")]
