"""Fill this shift: Kuhn's algorithm against a brute-force check."""

from __future__ import annotations

from itertools import product

from hypothesis import given
from hypothesis import strategies as st

from turnout.domain.kuhn import assign


def brute_force_size(candidates: list[list[int]]) -> int:
    """The most places that can be filled, found by trying every assignment."""
    best = 0
    options = [[None, *c] for c in candidates]
    for choice in product(*options):
        chosen = [p for p in choice if p is not None]
        if len(chosen) == len(set(chosen)):
            best = max(best, len(chosen))
    return best


def first_come(candidates: list[list[int]]) -> int:
    """Fill places in order with the best person still free. Returns how many were filled."""
    taken: set[int] = set()
    for people in candidates:
        free = [p for p in people if p not in taken]
        if free:
            taken.add(free[0])
    return len(taken)


def test_first_come_fails_where_kuhn_fills_everything() -> None:
    # The driver place can be filled by Daniel (1) or Priya (2); the greeter place only by Daniel.
    candidates = [[1, 2], [1]]
    assert first_come(candidates) == 1  # Daniel drives, the greeter place stays empty
    plan = assign(candidates)
    assert plan.owner == {0: 2, 1: 1} and plan.unfilled == ()


def test_someone_is_moved_when_two_places_are_equally_hard() -> None:
    plan = assign([[1, 2], [1, 2]])
    assert len(plan.owner) == 2
    assert [(m.person, m.from_place, m.to_place) for m in plan.moves] == [(1, 0, 1)]
    assert plan.owner == {0: 2, 1: 1}


def test_unfillable_places_are_reported() -> None:
    plan = assign([[1], [1], []])
    assert len(plan.owner) == 1 and set(plan.unfilled) == {1, 2} | ({0} - set(plan.owner))


def test_best_candidate_is_preferred_when_nothing_blocks() -> None:
    assert assign([[3, 1, 2]]).owner == {0: 3}


def test_empty_input() -> None:
    assert assign([]).owner == {} and assign([]).unfilled == ()


@given(st.lists(st.lists(st.integers(0, 5), max_size=5, unique=True), max_size=6))
def test_kuhn_matches_brute_force(candidates: list[list[int]]) -> None:
    plan = assign(candidates)
    assert len(plan.owner) == brute_force_size(candidates)
    people = list(plan.owner.values())
    assert len(people) == len(set(people))  # nobody holds two places
    assert all(person in candidates[place] for place, person in plan.owner.items())
    assert set(plan.unfilled) == set(range(len(candidates))) - set(plan.owner)
