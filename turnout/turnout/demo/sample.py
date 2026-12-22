"""Builds the sample database: Riverbend Community Services, as of Monday April 12, 2027.

Everything is invented and uses a fixed random seed, so every run gives identical data.
"""

from __future__ import annotations

import random
from datetime import date, datetime, timedelta

from turnout.demo.roster import DRIVER, MATH, SPANISH, Spec, build_roster
from turnout.demo.timeline import (
    NEIGHBORS,
    PROGRAMS,
    Occurrence,
    Template,
    occurrences,
    pick,
)
from turnout.domain.constants import (
    SAMPLE_COORDINATOR,
    SAMPLE_NOW,
    SAMPLE_ORG_NAME,
    SAMPLE_PASSWORD,
    SAMPLE_PIN,
)
from turnout.domain.models import ApplicantStage, BookingStatus, ShiftStatus, VolunteerStatus
from turnout.domain.security import hash_secret
from turnout.services.app import AppContext

SEED = 2027
WEEK_ONE_END = date(2027, 4, 18)
_SPECIAL = ("maya", "daniel", "priya", "luis", "atrisk")


def build_sample(ctx: AppContext) -> None:
    """Fill an empty database with the whole sample story (about two seconds)."""
    with ctx.env.db.transaction(), ctx.env.log.quiet():
        _Builder(ctx).run()
    ctx.env.db.actor = "system"


class _Builder:
    """Builds the sample in steps. One instance per build; it holds the notes between steps."""

    def __init__(self, ctx: AppContext) -> None:
        """Start with empty notes."""
        self.ctx = ctx
        self.env = ctx.env
        self.rnd = random.Random(SEED)
        self.occs = occurrences()
        self.specs: dict[int, Spec] = {}
        self.tags: dict[str, list[int]] = {}
        self.weights: dict[int, float] = {}
        self.shifts: dict[tuple[str, date], tuple[int, dict[str, int]]] = {}
        self.used: dict[tuple[str, date], set[int]] = {}
        self.taken: dict[tuple[str, date, str], int] = {}
        self.busy: dict[int, list[tuple[datetime, datetime]]] = {}
        self.acc: dict[str, float] = {}
        self.counter = 0
        self.short_acc: dict[str, float] = {}

    def run(self) -> None:
        """All the steps, in order."""
        self.ctx.settings.update(org_name=SAMPLE_ORG_NAME, min_age=14)
        self.ctx.settings.set_sample_now(SAMPLE_NOW)
        self.env.accounts.insert(SAMPLE_COORDINATOR, "coordinator", hash_secret(SAMPLE_PASSWORD))
        programs = self._programs()
        self._people()
        self._shifts(programs)
        self._explicit_history()
        self._random_history()
        self._future()
        self._close_past()

    # ----- setup
    def _programs(self) -> dict[str, int]:
        """Programs, their causes and neighboring areas."""
        ids = {n: self.env.programs.insert(n, a, frozenset(c)) for n, (a, c) in PROGRAMS.items()}
        self.env.programs.set_archived(ids["Winter coat drive"], datetime(2027, 3, 1, 9, 0))
        for one, other in NEIGHBORS:
            self.env.programs.add_neighbor(one, other)
        return ids

    def _people(self) -> None:
        """Volunteers, applicants, archived and inactive people."""
        env = self.env
        for spec in build_roster(SEED):
            applicant = spec.status == "applicant"
            vid = env.people.insert(
                spec.parsed,
                VolunteerStatus.APPLICANT if applicant else VolunteerStatus.ACTIVE,
                ApplicantStage(spec.stage) if applicant else None,
                spec.created_on,
            )
            for step in spec.steps:
                env.people.complete_step(vid, step, spec.created_on + timedelta(days=2))
            if spec.status == "inactive":
                env.people.set_status(vid, VolunteerStatus.INACTIVE, None, None, "")
            if spec.status == "archived" and spec.archived_on:
                when = datetime.combine(spec.archived_on, datetime.min.time())
                env.people.set_status(vid, VolunteerStatus.ARCHIVED, None, when, "")
            if spec.pin:
                self.ctx.accounts.set_pin(vid, SAMPLE_PIN)
            self.specs[vid] = spec
            self.weights[vid] = self.rnd.uniform(0.5, 1.6)
            for tag in spec.tags:
                self.tags.setdefault(tag, []).append(vid)
        self.by_name = {s.parsed.name: v for v, s in self.specs.items()}

    def _shifts(self, programs: dict[str, int]) -> None:
        """Every shift, plus the archived program's one leftover shift that blocks Marcus."""
        keys = sorted({o.template.key for o in self.occs})
        for occ in self.occs:
            parsed = occ.parsed(programs[occ.template.program])
            sid = self.env.shifts.insert(
                parsed, occ.starts, occ.ends, keys.index(occ.template.key) + 1
            )
            self.shifts[(occ.template.key, occ.day)] = (sid, self.env.shifts.role_ids(sid))
            self.used[(occ.template.key, occ.day)] = set()

    # ----- bookings
    def _occ(self, key: str, day: date) -> Occurrence:
        """The shift made from a template on a day."""
        return next(o for o in self.occs if o.template.key == key and o.day == day)

    def _book(
        self, key: str, day: date, role: str, vid: int, status: BookingStatus,
        minutes: int | None = None, note: str = "",
    ) -> None:  # fmt: skip
        """Insert one booking and remember the person is busy then."""
        occ = self._occ(key, day)
        came = occ.starts if status is BookingStatus.ATTENDED else None
        roles = self.shifts[(key, day)][1]
        self.env.bookings.insert_final(roles[role], vid, status, came, minutes, note)
        self.used[(key, day)].add(vid)
        self.taken[(key, day, role)] = self.taken.get((key, day, role), 0) + 1
        self.busy.setdefault(vid, []).append((occ.starts, occ.ends))

    def _attended(self, key: str, day: date, role: str, vid: int) -> None:
        """An attended booking for the shift's full length."""
        self._book(key, day, role, vid, BookingStatus.ATTENDED, self._occ(key, day).minutes)

    def _explicit_history(self) -> None:
        """Hand-made history the story depends on: Daniel, Luis, Maya and the quiet regulars."""
        daniel, luis, maya = (self.tags[t][0] for t in ("daniel", "luis", "maya"))
        sats = [
            o.day
            for o in self.occs
            if o.template.key == "distribution" and o.day <= date(2027, 3, 20)
        ]
        for i in range(9):
            self._attended("distribution", sats[2 + i * 5], "Driver", daniel)
        self._book("distribution", sats[44], "Driver", daniel, BookingStatus.NO_SHOW, 0)
        for day in (date(2027, 2, 12), date(2027, 3, 26)):
            self._attended("seniors", day, "Visitor", daniel)
        for k in range(10):
            self._attended("restock", date(2027, 3, 22) - timedelta(days=14 * k), "Stocker", luis)
        for i in range(9):
            self._attended("distribution", sats[4 + i * 5], "Driver", luis)
        self._book("distribution", sats[45], "Driver", luis, BookingStatus.NO_SHOW, 0)
        for day in (
            date(2027, 3, 10),
            date(2027, 3, 17),
            date(2027, 3, 24),
            date(2027, 3, 31),
            date(2027, 4, 7),
        ):
            self._attended("homework", day, "Tutor", maya)
        for day in (date(2027, 3, 27), date(2027, 4, 3)):
            self._attended("distribution", day, "Greeter", maya)
        for day in (date(2027, 2, 20), date(2027, 3, 6), date(2027, 4, 3)):
            self._attended("park", day, "Crew", maya)
        self._attended("sorting", date(2027, 3, 18), "Packer", maya)
        self._at_risk_history()

    def _at_risk_history(self) -> None:
        """Three regulars who stopped coming, each in a different way (different habits and dates)."""
        weekly, fortnightly, park = self.tags["atrisk"]
        day = date(2026, 12, 3)  # Every Thursday, stopped in early February.
        while day <= date(2027, 2, 4):
            self._attended("sorting", day, "Packer", weekly)
            day += timedelta(days=7)
        day = date(2026, 10, 5)  # Every second Monday, stopped in late January.
        while day <= date(2027, 1, 25):
            self._attended("restock", day, "Stocker", fortnightly)
            day += timedelta(days=14)
        for occ in self.occs:  # Park cleanups (first and third Saturdays), stopped in February.
            if occ.template.key == "park" and date(2026, 9, 5) <= occ.day <= date(2027, 2, 20):
                self._attended("park", occ.day, "Crew", park)

    def _can_serve(self, vid: int, role: str, day: date) -> bool:
        """Is this person a sensible random choice for a role on a past day?"""
        spec = self.specs[vid]
        p = spec.parsed
        if any(vid in self.tags.get(t, []) for t in _SPECIAL) or spec.status == "applicant":
            return False
        if spec.created_on > day or day > _until(spec):
            return False
        if role == "Driver":
            return any(
                c.type == DRIVER and c.expires_on > date(2027, 4, 17) for c in p.certificates
            )
        if role == "Tutor":
            return MATH in p.skills
        if role == "Greeter":
            return SPANISH in p.skills
        return True

    def _outcome(self, t: Template) -> BookingStatus:
        """Attended, no-show or excused; each program reaches its attendance rate exactly."""
        self.counter += 1
        self.acc[t.key] = self.acc.get(t.key, 0.0) + (1 - t.attend)
        if self.acc[t.key] >= 1:
            self.acc[t.key] -= 1
            return BookingStatus.NO_SHOW
        return BookingStatus.EXCUSED if self.counter % 41 == 0 else BookingStatus.ATTENDED

    def _random_history(self) -> None:
        """Fill the rest of every past shift with people drawn at random."""
        for occ in self.occs:
            if not occ.is_past:
                continue
            t, key = occ.template, (occ.template.key, occ.day)
            # Most shifts end up full. A few are short: one role misses a few people.
            short_role = self._short_role(t)
            for role in t.roles:
                target = role.needed
                if role.name == short_role:
                    target = max(0, role.needed - self._deficit(role.needed))
                room = max(0, target - self.taken.get((*key, role.name), 0))
                pool = [
                    v
                    for v in self.specs
                    if v not in self.used[key] and self._can_serve(v, role.name, occ.day)
                ]
                for vid in pick(self.rnd, pool, room, self.weights):
                    self._record(occ, role.name, vid)

    def _short_role(self, t: Template) -> str | None:
        """The role that goes short on this shift, or None. Each template gets its exact rate."""
        self.short_acc[t.key] = self.short_acc.get(t.key, 0.0) + (1 - t.fill)
        if self.short_acc[t.key] < 1:
            return None
        self.short_acc[t.key] -= 1
        return self.rnd.choice(t.roles).name

    def _deficit(self, needed: int) -> int:
        """How many people a short role is missing: a quarter to a half of its places."""
        return self.rnd.randint(max(1, needed // 4), max(2, needed // 2))

    def _record(self, occ: Occurrence, role: str, vid: int) -> None:
        """Book one past person with a random but reproducible outcome."""
        status = self._outcome(occ.template)
        key = (occ.template.key, occ.day)
        if status is not BookingStatus.ATTENDED:
            self._book(*key, role, vid, status, 0)
            return
        minutes, note = occ.minutes, ""
        roll = self.rnd.random()
        if roll < 0.15:
            minutes -= 30  # left early
        elif roll < 0.35:
            minutes -= 15
        elif roll > 0.97:
            minutes, note = minutes + 30, "Stayed to help clean up."
        self._book(*key, role, vid, status, minutes, note)

    # ----- the coming weeks
    def _free(self, vid: int, occ: Occurrence) -> bool:
        """Is the person free (by their stated windows) and not already booked then?"""
        spec = self.specs[vid]
        if not any(w.covers(occ.starts, occ.ends) for w in spec.parsed.availability):
            return False
        return not any(a < occ.ends and occ.starts < b for a, b in self.busy.get(vid, []))

    def _book_future(self, occ: Occurrence, role: str, vids: list[int]) -> None:
        """Book named people for a coming shift."""
        for vid in vids:
            self._book(occ.template.key, occ.day, role, vid, BookingStatus.BOOKED)

    def _choose(self, occ: Occurrence, role: str, count: int) -> list[int]:
        """Pick free, eligible people for a coming place."""
        key = (occ.template.key, occ.day)
        pool = [
            v for v in self.specs
            if v not in self.used[key] and self._can_serve(v, role, occ.day) and self._free(v, occ)
        ]  # fmt: skip
        return pick(self.rnd, pool, count, self.weights)

    def _future(self) -> None:
        """Coming shifts: week one is exactly as the story says; later weeks are partly filled."""
        n = self.by_name
        sat = date(2027, 4, 17)
        packers = [
            n[x]
            for x in (
                "Ana Flores",
                "Ben Whitaker",
                "Chloe Nguyen",
                "Jordan Reyes",
                "Leila Haddad",
                "Omar Aziz",
            )
        ]
        thursday = self._occ("sorting", date(2027, 4, 15))
        counts = {("restock", 12): 4, ("homework", 14): 3, ("park", 17): 5}
        for occ in self.occs:
            if occ.is_past:
                continue
            key = occ.template.key
            if key == "distribution" and occ.day == sat:
                self._book_future(occ, "Driver", [n["Sam Porter"]])
                self._book_future(occ, "Packer", packers)
                self._book_future(occ, "Greeter", [n["Isaac Cole"]])
            elif key == "sorting" and occ.day == thursday.day:
                self._book_future(occ, "Packer", [self.tags["maya"][0]])
                self._book_future(occ, "Packer", self._choose(occ, "Packer", 7))
            elif occ.day <= WEEK_ONE_END:
                role = occ.template.roles[0].name
                self._book_future(occ, role, self._choose(occ, role, counts[(key, occ.day.day)]))
            else:
                self._later_week(occ)

    def _later_week(self, occ: Occurrence) -> None:
        """Partly filled shifts after week one. Drivers are left open on purpose."""
        key = occ.template.key
        plan = {"restock": 3, "homework": 3, "sorting": self.rnd.randint(5, 7),
                "park": self.rnd.randint(2, 4), "seniors": self.rnd.randint(2, 4)}  # fmt: skip
        if key == "distribution":
            self._book_future(occ, "Packer", self._choose(occ, "Packer", self.rnd.randint(4, 6)))
            self._book_future(occ, "Greeter", [self.by_name["Isaac Cole"]])
            return
        role = occ.template.roles[0].name
        self._book_future(occ, role, self._choose(occ, role, plan[key]))

    def _close_past(self) -> None:
        """Mark every finished shift closed, so its hours are on record."""
        for occ in self.occs:
            if occ.is_past:
                sid = self.shifts[(occ.template.key, occ.day)][0]
                self.env.shifts.set_status(sid, ShiftStatus.CLOSED, "")


def _until(spec: Spec) -> date:
    """The last day a person can appear in sample history."""
    if spec.status == "archived":
        return date(2026, 12, 26)
    if spec.status == "inactive":
        return date(2026, 11, 1)
    return date(2099, 1, 1)
