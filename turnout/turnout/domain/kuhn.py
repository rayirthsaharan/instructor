"""Fill this shift: Kuhn's algorithm gives every open place a person, moving people if needed.

A first-come method can leave a place empty even when everyone could be placed. Kuhn's
algorithm notices a stuck place and asks whoever blocks it to move to another place.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class Move:
    """Someone placed earlier who was moved to a different place to free another one."""

    person: int
    from_place: int
    to_place: int


@dataclass(frozen=True)
class Assignment:
    """The finished plan: who takes each place, who was moved, which places stay empty."""

    owner: dict[int, int]  # place index -> person id
    moves: tuple[Move, ...]
    unfilled: tuple[int, ...]


def assign(candidates: Sequence[Sequence[int]]) -> Assignment:
    """Match places to people so the most places are filled.

    `candidates[i]` lists the people who can take place i, best first. Places with the
    fewest candidates are visited first because they are the hardest to fill.
    """
    place_of: dict[int, int] = {}  # person -> place they hold
    owner: dict[int, int] = {}  # place -> person
    moves: list[Move] = []

    def try_place(place: int, seen: set[int], path: list[Move]) -> bool:
        for person in candidates[place]:
            if person in seen:
                continue
            seen.add(person)
            holds = place_of.get(person)
            if holds is None or try_place(holds, seen, path):
                if holds is not None:
                    path.append(Move(person, holds, place))
                place_of[person] = place
                owner[place] = person
                return True
        return False

    order = sorted(range(len(candidates)), key=lambda i: (len(candidates[i]), i))
    for place in order:
        path: list[Move] = []
        if try_place(place, set(), path):
            moves.extend(path)
    unfilled = tuple(i for i in range(len(candidates)) if i not in owner)
    return Assignment(dict(sorted(owner.items())), tuple(moves), unfilled)
