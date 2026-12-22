"""Every row of the plan's input validation table, plus the boundary cases."""

from __future__ import annotations

from datetime import date

from hypothesis import given
from hypothesis import strategies as st

from turnout.domain.issues import Kind, Level
from turnout.domain.validation import (
    AvailabilityDraft,
    CertificateDraft,
    VolunteerContext,
    VolunteerDraft,
    check_certificate,
    check_name,
    validate_volunteer,
)

TODAY = date(2027, 4, 12)
CTX = VolunteerContext(TODAY, 14, {"priya@example.org": (7, "Priya Raman")})


def good(**changes: object) -> VolunteerDraft:
    """A draft that passes, with some fields changed."""
    base = VolunteerDraft(
        name="Maya Chen",
        email="maya@example.org",
        phone="(555) 555-0142",
        birth_date="2010-08-20",
        emergency_name="Lin Chen",
        emergency_phone="555-555-0199",
    )
    from dataclasses import replace

    return replace(base, **changes)  # type: ignore[arg-type]


def codes(draft: VolunteerDraft, ctx: VolunteerContext = CTX) -> dict[str, tuple[Level, Kind]]:
    """Issue code to (level, kind)."""
    return {i.code: (i.level, i.kind) for i in validate_volunteer(draft, ctx)[1]}


def test_good_draft_is_parsed() -> None:
    parsed, issues = validate_volunteer(good(), CTX)
    assert issues == [] and parsed is not None
    assert parsed.phone == "5555550142" and parsed.birth_date == date(2010, 8, 20)


def test_email_shape_then_owner() -> None:
    assert codes(good(email="maya.example.org"))["email_shape"] == (Level.ERROR, Kind.SYNTAX)
    assert "email_shape" in codes(good(email="maya@"))
    assert "email_shape" in codes(good(email="a b@example.org"))
    found = validate_volunteer(good(email="Priya@Example.org"), CTX)[1]
    assert found[0].code == "email_taken" and found[0].kind is Kind.SEMANTIC
    assert found[0].message == "Priya Raman already uses this email. Open Priya's record?"
    assert found[0].related_id == 7  # the form opens that person without reading the message
    own = VolunteerContext(TODAY, 14, CTX.emails, self_id=7)
    assert "email_taken" not in codes(good(email="priya@example.org"), own)


def test_phone_shape_and_emergency_must_differ() -> None:
    assert codes(good(phone="12345"))["phone_shape"] == (Level.ERROR, Kind.SYNTAX)
    same = validate_volunteer(good(emergency_phone="555.555.0142"), CTX)[1]
    assert [i.message for i in same] == ["The emergency contact needs a different number."]
    assert same[0].kind is Kind.SEMANTIC


def test_birth_date_rules() -> None:
    assert codes(good(birth_date="February 30"))["date_shape"][1] is Kind.SYNTAX
    assert "date_shape" in codes(good(birth_date="2027-02-30"))
    assert codes(good(birth_date="2028-01-01"))["date_future"][1] is Kind.SEMANTIC
    young = validate_volunteer(good(birth_date="2015-06-01"), CTX)[1]
    assert young[0].message == "Volunteers must be 14 or older. This date makes them 11."
    assert "age_minimum" not in codes(good(birth_date="2013-04-12"))  # exactly 14 today
    assert "age_minimum" in codes(good(birth_date="2013-04-13"))  # turns 14 tomorrow
    assert "date_old" in codes(good(birth_date="1890-01-01"))


def test_leap_day_birthday() -> None:
    parsed, issues = validate_volunteer(good(birth_date="2008-02-29"), CTX)
    assert issues == [] and parsed is not None


def test_name_length_after_trimming() -> None:
    assert check_name("   ")[0].code == "name_required"
    assert check_name("") != []
    assert check_name("A") == []
    assert check_name("x" * 80) == []
    assert check_name("  " + "x" * 80 + "  ") == []
    assert (
        check_name("x" * 81)[0].message == "A name can have up to 80 characters. This one has 81."
    )
    assert check_name("Zoë  O'Brien-Núñez") == []


def test_minor_without_emergency_contact_is_a_warning() -> None:
    found = validate_volunteer(good(emergency_name="", emergency_phone=""), CTX)
    assert found[0] is not None  # a warning does not block parsing
    assert [(i.code, i.level) for i in found[1]] == [("minor_contact", Level.WARNING)]


def test_certificate_rules() -> None:
    ok = CertificateDraft("Driver certificate", "2025-11-20", "2027-11-30")
    assert check_certificate(ok) == []
    assert (
        check_certificate(CertificateDraft("", "2025-11-20", "2027-11-30"))[0].code == "cert_type"
    )
    assert check_certificate(CertificateDraft("X", "soon", "2027-11-30"))[0].code == "cert_date"
    assert (
        check_certificate(CertificateDraft("X", "2027-11-30", "2025-11-20"))[0].code == "cert_order"
    )
    before = check_certificate(CertificateDraft("X", "2026-01-01", "2027-04-02"), date(2027, 4, 17))
    assert before[0].message == "This certificate ends April 2, before the shift."


def test_availability_rules() -> None:
    bad = good(availability=(AvailabilityDraft(2, "6:00 pm", "3:00 pm"),))
    assert "avail_order" in codes(bad)
    assert "avail_shape" in codes(good(availability=(AvailabilityDraft(9, "1pm", "2pm"),)))
    assert codes(good(availability=(AvailabilityDraft(2, "3pm", "6pm"),))) == {}


def test_goal_hours() -> None:
    assert "goal_shape" in codes(good(goal_hours="lots"))
    assert "goal_range" in codes(good(goal_hours="0"))
    assert codes(good(goal_hours="40")) == {}


@given(st.text(max_size=200), st.text(max_size=100), st.text(max_size=60), st.text(max_size=60))
def test_validators_never_raise_on_arbitrary_text(
    name: str, email: str, phone: str, born: str
) -> None:
    draft = VolunteerDraft(
        name=name, email=email, phone=phone, birth_date=born, emergency_phone=phone,
        certificates=(CertificateDraft(name, born, email),),
        availability=(AvailabilityDraft(3, phone, born),), goal_hours=born,
    )  # fmt: skip
    parsed, issues = validate_volunteer(draft, CTX)
    assert (parsed is None) == any(i.level is Level.ERROR for i in issues)
