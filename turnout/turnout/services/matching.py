"""Who to ask and Fill this shift: ranked people and a draft that fills every place."""

from __future__ import annotations

from collections.abc import Sequence

from turnout.domain import kuhn
from turnout.domain.eligibility import exclusion_label
from turnout.domain.formatting import format_date, format_time_range, plural
from turnout.domain.issues import error
from turnout.domain.matching import Match, MatchResult, RoleContext, rank_people
from turnout.domain.models import Shift, ShiftRole, VolunteerStatus
from turnout.services.booking import BookingService
from turnout.services.cards import role_places
from turnout.services.env import Env
from turnout.services.results import Result, Undo, blocked, saved
from turnout.services.settings import SettingsService
from turnout.services.views import (
    ExcludedGroup,
    FactorView,
    FillAssignment,
    FillDraft,
    MatchList,
    MatchView,
    NotFreeView,
)


class _RollBack(Exception):  # noqa: N818 - private control flow, not an error to show.
    """Raised inside a transaction so that every booking made so far is undone."""


class MatchingService:
    """Ranks people for a place and plans a whole shift."""

    def __init__(self, env: Env, settings: SettingsService, booking: BookingService) -> None:
        """Use the shared toolbox."""
        self.env = env
        self.settings = settings
        self.booking = booking

    def _rank(self, shift: Shift, role: ShiftRole) -> MatchResult:
        """Run both passes for one role of one shift."""
        program = self.env.programs.get(shift.program_id)
        ctx = RoleContext(
            shift,
            role,
            program.area if program else "",
            program.causes if program else frozenset(),
            self.env.clock.today(),
        )
        people = [p for p in self.env.people.all() if p.status is VolunteerStatus.ACTIVE]
        return rank_people(
            people,
            self.env.people.stats(),
            self.env.bookings.busy_ids(shift.starts_at, shift.ends_at, except_shift=shift.id),
            self.env.bookings.on_shift_ids(shift.id),
            ctx,
            self.settings.get().weights,
            self.env.programs.neighbors(),
        )

    def who_to_ask(self, role_id: int, limit: int | None = None) -> MatchList | None:
        """Ranked people for one role of a shift, or None if the role does not exist."""
        role = self.env.shifts.role(role_id)
        shift = self.env.shifts.get(role.shift_id) if role else None
        if role is None or shift is None:
            return None
        result = self._rank(shift, role)
        places = role_places(role, self.env.shifts.filled([role_id])[role_id])
        matches = result.matches[:limit] if limit else result.matches
        groups = tuple(
            ExcludedGroup(reason.value, count, exclusion_label(reason, count, role))
            for reason, count in result.excluded
        )
        total = result.excluded_total
        return MatchList(
            shift_id=shift.id,
            role=places,
            title=f"Who to ask: {role.name}",
            subtitle=(
                f"{format_date(shift.starts_at)}, "
                f"{format_time_range(shift.starts_at, shift.ends_at)}. "
                f"{plural(places.open, 'place')} open."
            ),
            matches=tuple(_view(m) for m in matches),
            excluded=groups,
            excluded_total=total,
            excluded_headline=f"{plural(total, 'person', 'people')} not shown" if total else "",
            excluded_text=_sentence([g.text for g in groups]),
            empty_text="No one can take this place yet. Try the Skills gap list on Programs."
            if not matches
            else "",
            not_free=tuple(NotFreeView(n.volunteer_id, n.name, n.reason) for n in result.not_free),
        )

    def fill_shift(self, shift_id: int) -> FillDraft | None:
        """Plan the best set of people for every open place of a shift (nothing is saved)."""
        shift = self.env.shifts.get(shift_id)
        if shift is None:
            return None
        filled = self.env.shifts.filled()
        places: list[tuple[ShiftRole, int]] = []  # One entry per open place.
        ranked: dict[int, dict[int, Match]] = {}
        for role in self.env.shifts.roles([shift_id]).get(shift_id, []):
            for _ in range(max(0, role.needed - filled.get(role.id, 0))):
                places.append((role, len(places)))
            ranked[role.id] = {m.volunteer_id: m for m in self._rank(shift, role).matches}
        order = {
            role_id: [
                m.volunteer_id
                for m in sorted(found.values(), key=lambda m: (not m.times_known, -m.exact_score))
            ]
            for role_id, found in ranked.items()
        }
        plan = kuhn.assign([order[role.id] for role, _ in places])
        moved = {mv.person: mv for mv in plan.moves}
        assignments, sentences = [], []
        names = {p.id: p.name for p in self.env.people.all()}
        for index, person in plan.owner.items():
            role = places[index][0]
            note = ""
            old_role = places[moved[person].from_place][0].name if person in moved else ""
            if old_role and old_role != role.name:  # moving between two Packer places says nothing
                note = f"Moved from {old_role} so that {role.name} could be filled."
                sentences.append(
                    f"{names[person]} was moved from {old_role} to {role.name}. {old_role} went "
                    f"to someone else."
                )
            assignments.append(
                FillAssignment(
                    role.id, role.name, person, names[person], ranked[role.id][person].score, note
                )
            )
        unfilled = tuple(f"{places[i][0].name}: nobody can take this place." for i in plan.unfilled)
        total = len(places)
        return FillDraft(
            shift_id,
            tuple(assignments),
            unfilled,
            tuple(sentences),
            f"{len(assignments)} of {plural(total, 'open place')} can be filled."
            if total
            else "Every place on this shift is already filled.",
            total,
        )

    def approve_fill(self, draft: FillDraft) -> Result[tuple[int, ...]]:
        """Book everyone in a draft in one transaction. If any booking fails, none are saved."""
        ids: list[int] = []
        try:
            with self.env.db.transaction():
                for a in draft.assignments:
                    outcome = self.booking.book(a.volunteer_id, a.role_id)
                    if not outcome.ok or outcome.value is None:
                        raise _RollBack
                    ids.append(outcome.value)
        except _RollBack:
            return blocked(
                [
                    error(
                        "shift",
                        "fill_changed",
                        "Something changed since the draft was made. Make a new draft.",
                    )
                ]
            )

        def undo() -> None:
            with self.env.db.transaction():
                for bid in ids:
                    row = self.env.bookings.get(bid)
                    if row:
                        self.env.bookings.restore(None, bid, "Fill this shift undone")

        word = plural(len(ids), "person", "people")
        return saved(tuple(ids), f"Booked {word}.", Undo("Undo fill", undo))


def _view(match: Match) -> MatchView:
    """Turn a domain Match into a screen record."""
    first = match.name.split(" ")[0]
    return MatchView(
        match.volunteer_id,
        match.name,
        match.score,
        tuple(FactorView(f.label, f.shown, f.maximum, f.detail) for f in match.factors),
        match.reasons,
        match.summary,
        f"Book {first}",
        match.times_known,
    )


def _sentence(parts: Sequence[str]) -> str:
    """Example text: '38 have no driver certificate, 12 aren't free.'."""
    return (", ".join(parts) + ".") if parts else ""
