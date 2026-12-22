"""Small builders used by many tests to set up people, programs and shifts through the services."""

from __future__ import annotations

from dataclasses import replace

from turnout.domain.shift_rules import RoleDraft, ShiftDraft
from turnout.domain.validation import AvailabilityDraft, CertificateDraft, VolunteerDraft
from turnout.services.app import AppContext

SAT_MORNING = (AvailabilityDraft(5, "7:00 am", "12:00 pm"),)


def person_draft(name: str = "Daniel Okafor", **changes: object) -> VolunteerDraft:
    """A valid adult volunteer, free on Saturday mornings."""
    slug = name.lower().replace(" ", ".")
    base = VolunteerDraft(
        name=name,
        email=f"{slug}@example.org",
        phone="555-555-0101",
        birth_date="1991-06-03",
        area="Riverbend",
        emergency_name="Contact",
        emergency_phone="555-555-0199",
        skills=("Lifting",),
        interests=("Hunger relief",),
        certificates=(CertificateDraft("Driver certificate", "2025-11-01", "2027-11-30"),),
        availability=SAT_MORNING,
    )
    return replace(base, **changes)  # type: ignore[arg-type]


def add_person(ctx: AppContext, name: str = "Daniel Okafor", **changes: object) -> int:
    """Create a volunteer and return the id."""
    result = ctx.people.create(person_draft(name, **changes))
    assert result.ok and result.value is not None, result.issues
    return result.value


def add_program(ctx: AppContext, name: str = "Food pantry", area: str = "Riverbend") -> int:
    """Create a program and return the id."""
    result = ctx.programs.create(name, area, ("Hunger relief",))
    assert result.ok and result.value is not None, result.issues
    return result.value


def shift_draft(program_id: int, day: str = "2027-04-17", **changes: object) -> ShiftDraft:
    """A Saturday distribution draft with a Driver and a Packer."""
    base = ShiftDraft(
        program_id=program_id,
        title="Saturday distribution",
        place="Riverbend Pantry",
        date=day,
        start="8:00 am",
        end="11:00 am",
        roles=(
            RoleDraft("Driver", "2", "18", "Driver certificate", (), ("Lifting",)),
            RoleDraft("Packer", "3"),
        ),
    )
    return replace(base, **changes)  # type: ignore[arg-type]


def add_shift(
    ctx: AppContext, program_id: int, day: str = "2027-04-17", **changes: object
) -> tuple[int, dict[str, int]]:
    """Create one shift; return its id and a map of role name to role id."""
    result = ctx.shifts.create(shift_draft(program_id, day, **changes), confirm_warnings=True)
    assert result.ok and result.value, result.issues
    sid = result.value[0]
    return sid, ctx.env.shifts.role_ids(sid)
