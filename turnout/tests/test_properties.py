"""Properties that must hold for any sequence of actions."""

from __future__ import annotations

import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from tests.helpers import add_person, add_program, add_shift
from turnout.domain.constants import SAMPLE_NOW
from turnout.services.app import AppContext
from turnout.services.clock import PinnedClock

# (day offset 0-2, start hour 8-14, length 1-4 hours) for each shift; actions pick person and role.
SHIFTS = st.lists(
    st.tuples(st.integers(0, 2), st.integers(8, 14), st.integers(1, 4)), min_size=1, max_size=6
)
ACTIONS = st.lists(
    st.tuples(
        st.integers(0, 3),
        st.integers(0, 5),
        st.integers(0, 1),
        st.sampled_from(["book", "remove", "undo", "archive"]),
    ),
    max_size=40,
)


@settings(
    max_examples=40, deadline=None, suppress_health_check=[HealthCheck.function_scoped_fixture]
)
@given(shifts=SHIFTS, actions=ACTIONS)
def test_nobody_is_ever_saved_in_two_overlapping_shifts(
    shifts: list[tuple[int, int, int]], actions: list[tuple[int, int, int, str]]
) -> None:
    with tempfile.TemporaryDirectory() as folder:
        ctx = AppContext.open_file(Path(folder) / "p.db", PinnedClock(SAMPLE_NOW))
        try:
            program = add_program(ctx)
            people = [add_person(ctx, f"Person {chr(65 + i)}") for i in range(4)]
            roles: list[int] = []
            for n, (day, hour, length) in enumerate(shifts):
                date = (datetime(2027, 4, 20) + timedelta(days=day)).date().isoformat()
                _, ids = add_shift(
                    ctx,
                    program,
                    date,
                    title=f"Shift {n}",
                    start=f"{hour}:00",
                    end=f"{hour + length}:00",
                )
                roles += [ids["Driver"], ids["Packer"]]
            undos = []
            for person, role, _, action in actions:
                role_id = roles[role % len(roles)]
                if action == "book":
                    result = ctx.booking.book(people[person], role_id, confirm_warnings=True)
                    if result.undo:
                        undos.append(result.undo)
                elif action == "archive":
                    done = ctx.programs.archive(program, confirm_warnings=True)
                    if done.undo:
                        undos.append(done.undo)
                elif action == "undo" and undos:
                    undos.pop()()
                else:
                    live = ctx.env.bookings.live_for_volunteer(people[person])
                    if live:
                        ctx.booking.remove(live[0].booking.id)
                assert_no_overlaps(ctx, people)
        finally:
            ctx.close()


def assert_no_overlaps(ctx: AppContext, people: list[int]) -> None:
    """Nobody is double booked, no role is over its limit, and every live booking is visible."""
    for row in ctx.db.rows(
        "SELECT s.id AS sid, s.starts_at AS starts FROM booking b JOIN shift_role r ON r.id = b.role_id"
        " JOIN shift s ON s.id = r.shift_id WHERE b.status IN ('booked', 'checked_in')"
    ):
        week = ctx.shifts.week_coverage(datetime.fromisoformat(row["starts"]).date())
        assert row["sid"] in {c.shift_id for c in week.shifts}, "a live booking is hidden"
    for pid in people:
        spans = sorted(
            (r.shift.starts_at, r.shift.ends_at) for r in ctx.env.bookings.live_for_volunteer(pid)
        )
        for (_, end), (start, _) in zip(spans, spans[1:], strict=False):
            assert end <= start, f"person {pid} double booked"
    for row in ctx.db.rows(
        "SELECT r.needed AS needed, COUNT(b.id) AS taken FROM shift_role r"
        " LEFT JOIN booking b ON b.role_id = r.id AND b.status IN ('booked', 'checked_in')"
        " GROUP BY r.id"
    ):
        assert row["taken"] <= row["needed"]
