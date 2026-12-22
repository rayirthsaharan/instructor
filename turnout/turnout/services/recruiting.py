"""Recruiting and keeping people: applicants, skills gap, at-risk and expiring certificates."""

from __future__ import annotations

from collections import defaultdict
from datetime import timedelta

from turnout.domain.constants import EXPIRY_WARNING_DAYS, GAP_WINDOW_DAYS
from turnout.domain.formatting import format_short_date, join_words, plural
from turnout.domain.issues import error
from turnout.domain.metrics import at_risk_threshold, expiring, median_gap_days
from turnout.domain.models import (
    STEP_LABELS,
    ApplicantStage,
    ApplicantStep,
    ShiftStatus,
    VolunteerStatus,
)
from turnout.services.env import Env
from turnout.services.people_views import (
    ApplicantBoard,
    ApplicantCard,
    ApplicantColumn,
    AtRiskRow,
    ExpiringCertificate,
    GapRow,
    SkillsGap,
    StepView,
)
from turnout.services.results import Result, Undo, blocked, saved
from turnout.services.settings import SettingsService

_COLUMN_TITLES = {
    ApplicantStage.APPLIED: "Applied",
    ApplicantStage.SCREENING: "Screening",
    ApplicantStage.ACTIVE: "Ready to start",
}


class RecruitingService:
    """Moves applicants along, and shows where to recruit and who to check on."""

    def __init__(self, env: Env, settings: SettingsService) -> None:
        """Use the shared toolbox."""
        self.env = env
        self.settings = settings

    # ----- applicants
    def board(self) -> ApplicantBoard:
        """Applicants in three columns: applied, screening, ready to start."""
        today = self.env.clock.today()
        columns: dict[ApplicantStage, list[ApplicantCard]] = {s: [] for s in ApplicantStage}
        for p in self.env.people.all():
            if p.status is not VolunteerStatus.APPLICANT or p.stage is None:
                continue
            steps = tuple(
                StepView(
                    s,
                    STEP_LABELS[s],
                    s in p.steps_done,
                    "Done" if s in p.steps_done else "Not done",
                )
                for s in ApplicantStep
            )
            todo = [STEP_LABELS[s] for s in ApplicantStep if s not in p.steps_done]
            days = (today - (p.created_on or today)).days
            column = ApplicantStage.ACTIVE if not todo else p.stage
            columns[column].append(
                ApplicantCard(
                    p.id,
                    p.name,
                    p.stage,
                    steps,
                    f"Next: {todo[0].lower()}" if todo else "All steps are done",
                    not todo,
                    f"Applied {plural(days, 'day')} ago" if days else "Applied today",
                )
            )
        cols = tuple(
            ApplicantColumn(s, _COLUMN_TITLES[s], tuple(columns[s])) for s in ApplicantStage
        )
        total = sum(len(c.cards) for c in cols)
        return ApplicantBoard(
            cols, total, "" if total else "No new applicants. Import a sign-up sheet."
        )

    def complete_step(self, volunteer_id: int, step: ApplicantStep) -> Result[None]:
        """Record that an applicant finished a step. Undo clears it."""
        p = self.env.people.get(volunteer_id)
        if p is None or p.status is not VolunteerStatus.APPLICANT:
            return blocked(
                [error("volunteer", "not_applicant", "Only applicants have steps to finish.")]
            )
        if step in p.steps_done:
            return saved(None, "That step was already done.")
        self.env.people.complete_step(volunteer_id, step, self.env.clock.today())
        return saved(
            None,
            f"{STEP_LABELS[step]} done.",
            Undo("Undo", lambda: self.env.people.clear_step(volunteer_id, step)),
        )

    def move(self, volunteer_id: int, stage: ApplicantStage) -> Result[None]:
        """Move an applicant to another column. Becoming active needs every required step."""
        p = self.env.people.get(volunteer_id)
        if p is None or p.status is not VolunteerStatus.APPLICANT or p.stage is None:
            return blocked([error("volunteer", "not_applicant", "Only applicants can be moved.")])
        missing = [STEP_LABELS[s] for s in ApplicantStep if s not in p.steps_done]
        if stage is ApplicantStage.SCREENING and ApplicantStep.APPLICATION not in p.steps_done:
            return blocked(
                [error("stage", "needs_application", "Review the application before screening.")]
            )
        if stage is ApplicantStage.ACTIVE and missing:
            return blocked(
                [
                    error(
                        "stage",
                        "steps_missing",
                        f"{p.first_name} still needs: {join_words([m.lower() for m in missing])}.",
                    )
                ]
            )
        status = (
            VolunteerStatus.ACTIVE if stage is ApplicantStage.ACTIVE else VolunteerStatus.APPLICANT
        )
        self.env.people.set_status(volunteer_id, status, stage, None, f"Moved to {stage.value}")

        def undo() -> None:
            self.env.people.set_status(volunteer_id, p.status, p.stage, None, "Move undone")

        done = (
            "is now an active volunteer"
            if status is VolunteerStatus.ACTIVE
            else f"moved to {_COLUMN_TITLES[stage].lower()}"
        )
        return saved(None, f"{p.first_name} {done}.", Undo("Undo", undo))

    # ----- skills gap
    def skills_gap(self, window_days: int = GAP_WINDOW_DAYS) -> SkillsGap:
        """For open places in the next 30 days: certificates and skills with the fewest people."""
        now = self.env.clock.now()
        shifts = self.env.shifts.between(now, now + timedelta(days=window_days))
        roles = self.env.shifts.roles({s.id for s in shifts})
        filled = self.env.shifts.filled()
        open_by: dict[tuple[str, str], int] = defaultdict(int)
        shifts_by: dict[tuple[str, str], set[int]] = defaultdict(set)
        for shift in shifts:
            if shift.status is not ShiftStatus.OPEN:
                continue
            for role in roles.get(shift.id, []):
                free = role.needed - filled.get(role.id, 0)
                if free <= 0:
                    continue
                keys = [("certificate", role.certificate_type)] if role.certificate_type else []
                keys += [("skill", name) for name in role.required_skills]
                for key in keys:
                    open_by[key] += free
                    shifts_by[key].add(shift.id)
        active = [p for p in self.env.people.all() if p.status is VolunteerStatus.ACTIVE]
        today = now.date()
        rows = []
        for (kind, name), places in open_by.items():
            if kind == "certificate":
                people = sum(1 for p in active if p.has_certificate(name, today))
            else:
                people = sum(1 for p in active if name in p.skills)
            n_shifts = len(shifts_by[(kind, name)])
            rows.append(
                GapRow(
                    kind,
                    name,
                    places,
                    n_shifts,
                    people,
                    people / places,
                    f"{name}: {plural(places, 'open place')} on {plural(n_shifts, 'shift')}, "
                    f"{plural(people, 'person', 'people')} could fill them.",
                )
            )
        rows.sort(key=lambda r: (r.people_per_place, r.name))
        headline = (
            f"Recruit people with {rows[0].name}: {plural(rows[0].shifts, 'shift')} in the next "
            f"{window_days} days depend on it."
            if rows
            else "No roles that need a certificate or skill are short in the next "
            f"{window_days} days."
        )
        return SkillsGap(
            tuple(rows), headline, window_days, "Every role with open places has people to ask."
        )

    # ----- at risk and certificates
    def needs_check_ids(self) -> frozenset[int]:
        """Everyone in the expiring-certificate list or the at-risk list (for a people filter)."""
        return frozenset(
            [e.volunteer_id for e in self.expiring_certificates()]
            + [r.volunteer_id for r in self.at_risk()]
        )

    def at_risk(self) -> tuple[AtRiskRow, ...]:
        """Active regulars who have gone quiet compared with their own usual pattern."""
        today = self.env.clock.today()
        stats = self.env.people.stats()
        coming = self.env.bookings.next_by_person(self.env.clock.now())
        org = self.settings.get().org_name
        rows = []
        for p in self.env.people.all():
            s = stats.get(p.id)
            if p.status is not VolunteerStatus.ACTIVE or s is None or p.id in coming:
                continue
            threshold = at_risk_threshold(s.attended_dates)
            if threshold is None or s.last_served is None:
                continue
            quiet = (today - s.last_served).days
            if quiet <= threshold:
                continue
            usual = round(median_gap_days(s.attended_dates) or 0)
            rows.append(
                AtRiskRow(
                    p.id,
                    p.name,
                    s.last_served,
                    format_short_date(s.last_served),
                    quiet,
                    usual,
                    s.attended,
                    (
                        f"Usually serves every {plural(usual, 'day')}. "
                        f"Last served {format_short_date(s.last_served)}, "
                        f"{plural(quiet, 'day')} ago."
                    ),
                    f"Hi {p.first_name}, this is {org or 'your volunteer coordinator'}. "
                    "We have not seen you in a while and we miss you. Would you like to join "
                    "a shift soon? Reply to let us know. Thank you for everything you have done.",
                )
            )
        rows.sort(key=lambda r: (-r.days_quiet / max(r.usual_gap_days, 1), r.name))
        return tuple(rows)

    def expiring_certificates(
        self, days: int = EXPIRY_WARNING_DAYS
    ) -> tuple[ExpiringCertificate, ...]:
        """Certificates of active people that end within the next N days, soonest first."""
        today = self.env.clock.today()
        found = []
        for p in self.env.people.all():
            if p.status is not VolunteerStatus.ACTIVE:
                continue
            for c in expiring(p.certificates, today, days):
                found.append(
                    ExpiringCertificate(
                        p.id,
                        p.name,
                        c.type,
                        f"{format_short_date(c.expires_on)}, {c.expires_on.year}",
                        (c.expires_on - today).days,
                    )
                )
        return tuple(sorted(found, key=lambda e: (e.days_left, e.name)))

    def people_missing_certificate(self, cert_type: str) -> tuple[tuple[int, str], ...]:
        """Active people with no valid certificate of this type (for 'See who needs a check')."""
        today = self.env.clock.today()
        return tuple(
            (p.id, p.name)
            for p in self.env.people.all()
            if p.status is VolunteerStatus.ACTIVE and not p.has_certificate(cert_type, today)
        )
