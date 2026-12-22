"""People: the list with combined filters, a person's page, adding, editing and archiving."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol

from turnout.domain.constants import EXPIRY_WARNING_DAYS
from turnout.domain.formatting import (
    WEEKDAYS,
    format_clock_range,
    format_date,
    format_date_long,
    format_hours,
    format_phone,
    format_short_date,
    format_time,
    format_time_range,
    hours_text,
    plural,
)
from turnout.domain.issues import Issue, error, warning
from turnout.domain.matching import reliability
from turnout.domain.metrics import expiring
from turnout.domain.models import (
    LIVE_BOOKING,
    STEP_LABELS,
    ApplicantStage,
    ApplicantStep,
    BookingStatus,
    Certificate,
    Volunteer,
    VolunteerStats,
    VolunteerStatus,
)
from turnout.domain.validation import (
    AvailabilityDraft,
    CertificateDraft,
    VolunteerContext,
    VolunteerDraft,
    validate_volunteer,
)
from turnout.services.env import Env
from turnout.services.people_filters import booking_word, empty_hint, matches
from turnout.services.people_views import (
    CertificateView,
    ChangeView,
    HistoryRow,
    PeopleFilter,
    PeopleList,
    PersonDetail,
    PersonRow,
    StepView,
    UpcomingRow,
)
from turnout.services.results import Result, Undo, blocked, saved, stopped_by
from turnout.services.settings import SettingsService

_STATUS_LABEL = {
    VolunteerStatus.APPLICANT: "Applicant",
    VolunteerStatus.ACTIVE: "Active",
    VolunteerStatus.INACTIVE: "Inactive",
    VolunteerStatus.ARCHIVED: "Archived",
}


def cert_view(cert: Certificate, today: datetime) -> CertificateView:
    """A certificate with its state in words."""
    day = today.date()
    days_left = (cert.expires_on - day).days
    expired = days_left < 0
    soon = 0 <= days_left <= EXPIRY_WARNING_DAYS
    if expired:
        status = "Expired"
    elif soon:
        status = f"Ends in {plural(days_left, 'day')}"
    else:
        status = f"Valid to {format_short_date(cert.expires_on)}, {cert.expires_on.year}"
    return CertificateView(
        cert.type,
        f"{format_short_date(cert.issued_on)}, {cert.issued_on.year}",
        f"{format_short_date(cert.expires_on)}, {cert.expires_on.year}",
        status,
        soon,
        expired,
    )


def draft_of(person: Volunteer) -> VolunteerDraft:
    """Turn a saved volunteer into form text, for the edit form."""
    return VolunteerDraft(
        name=person.name,
        email=person.email,
        phone=format_phone(person.phone),
        birth_date=person.birth_date.isoformat(),
        area=person.area,
        emergency_name=person.emergency_name,
        emergency_phone=format_phone(person.emergency_phone),
        skills=tuple(sorted(person.skills)),
        interests=tuple(sorted(person.interests)),
        certificates=tuple(
            CertificateDraft(c.type, c.issued_on.isoformat(), c.expires_on.isoformat())
            for c in person.certificates
        ),
        availability=tuple(
            AvailabilityDraft(a.weekday, format_time(a.start), format_time(a.end))
            for a in person.availability
        ),
        goal_hours=format_hours(person.goal_hours * 60) if person.goal_hours else "",
    )


class AttentionSource(Protocol):
    """Who needs a check: a certificate ending soon, or a regular who has gone quiet."""

    def needs_check_ids(self) -> frozenset[int]:
        """Volunteer ids to show under "See who needs a check"."""


class PeopleService:
    """Volunteers and applicants as a coordinator sees them."""

    def __init__(self, env: Env, settings: SettingsService) -> None:
        """Use the shared toolbox."""
        self.env = env
        self.settings = settings
        self.attention: AttentionSource | None = None  # set by AppContext (recruiting)

    # ----- checking
    def _context(self, self_id: int | None) -> VolunteerContext:
        """What a volunteer form is compared against."""
        return VolunteerContext(
            self.env.clock.today(), self.settings.get().min_age, self.env.people.emails(), self_id
        )

    def check_draft(
        self, draft: VolunteerDraft, volunteer_id: int | None = None
    ) -> tuple[Issue, ...]:
        """Live validation for the volunteer form (errors and warnings, nothing saved)."""
        return tuple(validate_volunteer(draft, self._context(volunteer_id))[1])

    # ----- lists
    def vocabulary(
        self,
    ) -> tuple[tuple[str, ...], tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
        """Names for form pickers: skills, certificate types, causes, areas."""
        skills, certs, causes = self.env.people.vocabulary()
        return tuple(skills), tuple(certs), tuple(causes), tuple(self.env.programs.areas())

    def _rows(self, people: list[Volunteer], stats: dict[int, VolunteerStats]) -> list[PersonRow]:
        """Build list rows for the given people."""
        now = self.env.clock.now()
        nxt = self.env.bookings.next_by_person(now)
        out = []
        for p in people:
            s = stats.get(p.id, VolunteerStats())
            soon = expiring(p.certificates, now.date(), EXPIRY_WARNING_DAYS)
            flags = tuple(
                f"{c.type} ends in {plural((c.expires_on - now.date()).days, 'day')}" for c in soon
            )
            upcoming = nxt.get(p.id)
            out.append(
                PersonRow(
                    p.id,
                    p.name,
                    p.status,
                    _STATUS_LABEL[p.status],
                    p.area,
                    tuple(sorted(p.skills)),
                    f"{upcoming.shift.title}, {format_date(upcoming.shift.starts_at)}"
                    if upcoming
                    else "",
                    s.minutes / 60,
                    hours_text(s.minutes),
                    flags,
                )
            )
        return out

    def search(self, flt: PeopleFilter = PeopleFilter()) -> PeopleList:  # noqa: B008 - frozen.
        """People matching every filter given. Archived people are on their own list."""
        everyone = [p for p in self.env.people.all() if p.status is not VolunteerStatus.ARCHIVED]
        shown = [p for p in everyone if matches(p, flt)]
        if flt.needs_check and self.attention is not None:
            wanted = self.attention.needs_check_ids()
            shown = [p for p in shown if p.id in wanted]
        rows = self._rows(shown, self.env.people.stats())
        skills = tuple(self.env.people.vocabulary()[0])
        return PeopleList(
            tuple(rows),
            plural(len(rows), "person", "people"),
            empty_hint(everyone, flt) if not rows else "",
            skills,
        )

    def archived(self) -> tuple[PersonRow, ...]:
        """Archived people (their hours are kept)."""
        people = [p for p in self.env.people.all() if p.status is VolunteerStatus.ARCHIVED]
        return tuple(self._rows(people, self.env.people.stats()))

    # ----- a person
    def detail(self, volunteer_id: int) -> PersonDetail | None:
        """Everything on one person's page. Coordinator screens only: it has private fields."""
        p = self.env.people.get(volunteer_id)
        if p is None:
            return None
        now = self.env.clock.now()
        stats = self.env.people.stats().get(p.id, VolunteerStats())
        upcoming, history = [], []
        for row in self.env.bookings.for_volunteer(p.id):
            b, shift = row.booking, row.shift
            when = (
                f"{format_date(shift.starts_at)}, "
                f"{format_time_range(shift.starts_at, shift.ends_at)}"
            )
            if b.status in LIVE_BOOKING and shift.ends_at > now:
                upcoming.append(
                    UpcomingRow(b.id, shift.id, shift.title, row.role_name, shift.place, when, True)
                )
            elif b.status in (BookingStatus.ATTENDED, BookingStatus.NO_SHOW, BookingStatus.EXCUSED):
                history.append(
                    HistoryRow(
                        shift.id,
                        shift.title,
                        row.role_name,
                        when,
                        booking_word(b.status),
                        hours_text(b.minutes or 0) if b.status is BookingStatus.ATTENDED else "",
                    )
                )
        history.reverse()
        total = stats.attended + stats.no_shows
        return PersonDetail(
            volunteer_id=p.id,
            name=p.name,
            status=p.status,
            status_label=_STATUS_LABEL[p.status],
            email=p.email,
            phone=format_phone(p.phone),
            birth_date=format_date_long(p.birth_date),
            age=p.age_on(now.date()),
            area=p.area,
            emergency_name=p.emergency_name,
            emergency_phone=format_phone(p.emergency_phone),
            skills=tuple(sorted(p.skills)),
            interests=tuple(sorted(p.interests)),
            certificates=tuple(cert_view(c, now) for c in p.certificates),
            availability=tuple(
                f"{WEEKDAYS[a.weekday]}, {format_clock_range(a.start, a.end)}"
                for a in p.availability
            ),
            upcoming=tuple(upcoming),
            upcoming_empty=""
            if upcoming
            else f"No shifts yet. Find one that suits {p.first_name}.",
            history=tuple(history),
            changes=tuple(
                ChangeView(f"{format_date(c.at)}, {format_time(c.at)}", c.actor, c.summary)
                for c in self.env.log.for_record("volunteer", p.id)
            ),
            hours=stats.minutes / 60,
            hours_label=hours_text(stats.minutes),
            attended=stats.attended,
            no_shows=stats.no_shows,
            reliability_label=f"Attended {stats.attended} of {plural(total, 'shift')}"
            if total
            else "New, no shifts yet",
            goal_hours=p.goal_hours,
            steps=tuple(
                StepView(
                    s,
                    STEP_LABELS[s],
                    s in p.steps_done,
                    "Done" if s in p.steps_done else "Not done",
                )
                for s in ApplicantStep
            )
            if p.status is VolunteerStatus.APPLICANT
            else (),
            draft=draft_of(p),
            can_archive=p.status is not VolunteerStatus.ARCHIVED,
            can_restore=p.status is VolunteerStatus.ARCHIVED,
        )

    def reliability_share(self, volunteer_id: int) -> float:
        """The reliability share used in matching (0.8 for a new volunteer)."""
        s = self.env.people.stats().get(volunteer_id, VolunteerStats())
        return reliability(s.attended, s.no_shows)

    # ----- writing
    def create(
        self, draft: VolunteerDraft, confirm_warnings: bool = False, as_applicant: bool = False
    ) -> Result[int]:
        """Add a volunteer (or an applicant). Errors block; warnings ask once."""
        parsed, issues = validate_volunteer(draft, self._context(None))
        if parsed is None or stopped_by(issues, confirm_warnings):
            return Result(False, None, tuple(issues))
        status = VolunteerStatus.APPLICANT if as_applicant else VolunteerStatus.ACTIVE
        stage = ApplicantStage.APPLIED if as_applicant else None
        vid = self.env.people.insert(parsed, status, stage, self.env.clock.today())
        first = parsed.name.split(" ")[0]

        def undo() -> None:
            self.env.people.delete_new(vid)

        return saved(
            vid, f"Added {parsed.name}.", Undo(f"Undo adding {first}", undo), tuple(issues)
        )

    def update(
        self, volunteer_id: int, draft: VolunteerDraft, confirm_warnings: bool = False
    ) -> Result[int]:
        """Save changes to a person. Undo restores the earlier details."""
        before = self.env.people.get(volunteer_id)
        if before is None:
            return blocked([error("volunteer", "not_found", "That person no longer exists.")])
        parsed, issues = validate_volunteer(draft, self._context(volunteer_id))
        if parsed is None or stopped_by(issues, confirm_warnings):
            return Result(False, None, tuple(issues))
        self.env.people.update(volunteer_id, parsed)

        def undo() -> None:
            old, _ = validate_volunteer(
                draft_of(before), VolunteerContext(self.env.clock.today(), 0, {}, volunteer_id)
            )
            if old:
                self.env.people.update(volunteer_id, old)

        return saved(volunteer_id, "Saved.", Undo("Undo changes", undo), tuple(issues))

    def archive(self, volunteer_id: int, confirm_warnings: bool = False) -> Result[int]:
        """Archive a person (never delete: their hours are records).

        Coming bookings are " "cancelled.
        """
        person = self.env.people.get(volunteer_id)
        if person is None or person.status is VolunteerStatus.ARCHIVED:
            return blocked(
                [error("volunteer", "cannot_archive", "That person is already archived.")]
            )
        coming = self.env.bookings.live_for_volunteer(volunteer_id)
        if coming and not confirm_warnings:
            return Result(
                False,
                None,
                (
                    warning(
                        "volunteer",
                        "has_bookings",
                        f"{person.first_name} has {plural(len(coming), 'coming shift')}. "
                        "Archiving cancels them. Archive anyway?",
                        confirm="Archive anyway",
                    ),
                ),
            )
        with self.env.db.transaction():
            for row in coming:
                self.env.bookings.update(
                    row.booking.id,
                    BookingStatus.CANCELLED,
                    None,
                    None,
                    row.booking.note,
                    "Cancelled: person archived",
                )
            self.env.people.set_status(
                volunteer_id,
                VolunteerStatus.ARCHIVED,
                person.stage,
                self.env.clock.now(),
                "Archived",
            )

        def undo() -> None:
            with self.env.db.transaction():
                self.env.people.set_status(
                    volunteer_id, person.status, person.stage, None, "Archive undone"
                )
                for row in coming:
                    self.env.bookings.restore(row.booking, row.booking.id, "Booking restored")

        return saved(
            volunteer_id,
            f"Archived {person.name}.",
            Undo(f"Undo archiving {person.first_name}", undo),
        )

    def restore(self, volunteer_id: int) -> Result[int]:
        """Bring an archived person back."""
        person = self.env.people.get(volunteer_id)
        if person is None or person.status is not VolunteerStatus.ARCHIVED:
            return blocked([error("volunteer", "not_archived", "That person is not archived.")])
        waiting = person.stage in (ApplicantStage.APPLIED, ApplicantStage.SCREENING)
        status = VolunteerStatus.APPLICANT if waiting else VolunteerStatus.ACTIVE
        self.env.people.set_status(volunteer_id, status, person.stage, None, "Restored")

        def undo() -> None:
            self.env.people.set_status(
                volunteer_id,
                VolunteerStatus.ARCHIVED,
                person.stage,
                person.archived_at,
                "Restore undone",
            )

        return saved(volunteer_id, f"Restored {person.name}.", Undo("Undo restore", undo))

    def set_active(self, volunteer_id: int, active: bool) -> Result[int]:
        """Mark an active person inactive (on a break) or back to active."""
        person = self.env.people.get(volunteer_id)
        if person is None or person.status not in (
            VolunteerStatus.ACTIVE,
            VolunteerStatus.INACTIVE,
        ):
            return blocked(
                [
                    error(
                        "volunteer",
                        "cannot_change",
                        "Only active or inactive people can change this.",
                    )
                ]
            )
        new = VolunteerStatus.ACTIVE if active else VolunteerStatus.INACTIVE
        self.env.people.set_status(volunteer_id, new, None, None, f"Marked {new.value}")
        return saved(
            volunteer_id,
            f"Marked {new.value}.",
            Undo(
                "Undo",
                lambda: self.env.people.set_status(
                    volunteer_id, person.status, None, None, "Change undone"
                ),
            ),
        )
