"""What a write returns: the saved thing or the issues, plus a way to undo it."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Generic, TypeVar

from turnout.domain.issues import Issue, Level

T = TypeVar("T")


class Undo:
    """A one-time way to reverse a write. `label` is the button text; call it to undo."""

    def __init__(self, label: str, action: Callable[[], None]) -> None:
        """Keep the label ('Undo booking') and the action to run."""
        self.label = label
        self._action = action
        self.used = False

    def __call__(self) -> None:
        """Reverse the write (does nothing if already undone). Fits `Callable[[], None]` hooks."""
        self.run()

    def run(self) -> bool:
        """Reverse the write. Returns True if it did, False if it was already undone."""
        if self.used:
            return False
        self.used = True
        self._action()
        return True


@dataclass(frozen=True)
class Result(Generic[T]):  # noqa: UP046 - kept simple for readers who know classic generics.
    """Outcome of a write.

    ok is True when the change was saved. When it is False, look at `issues`: if every issue is
    a warning, `needs_confirmation` is True and calling again with confirm_warnings=True saves.
    """

    ok: bool
    value: T | None = None
    issues: tuple[Issue, ...] = ()
    undo: Undo | None = None
    message: str = ""

    @property
    def errors(self) -> tuple[Issue, ...]:
        """Issues that block the save."""
        return tuple(i for i in self.issues if i.level is Level.ERROR)

    @property
    def warnings(self) -> tuple[Issue, ...]:
        """Issues that ask the user once."""
        return tuple(i for i in self.issues if i.level is Level.WARNING)

    @property
    def confirm_label(self) -> str:
        """Words for the button that says yes to the warnings: "Book anyway"."""
        return next((i.confirm for i in self.warnings if i.confirm), "Continue anyway")

    @property
    def needs_confirmation(self) -> bool:
        """True when nothing was saved only because warnings need a yes."""
        return not self.ok and bool(self.warnings) and not self.errors


def saved(
    value: T, message: str = "", undo: Undo | None = None, issues: tuple[Issue, ...] = ()
) -> Result[T]:
    """A successful write."""
    return Result(True, value, issues, undo, message)


def blocked(issues: list[Issue] | tuple[Issue, ...]) -> Result[T]:
    """A write that did not happen because of these issues."""
    return Result(False, None, tuple(issues))


def stopped_by(issues: list[Issue], confirm_warnings: bool) -> bool:
    """True when the write must not go ahead: any error, or warnings not yet confirmed."""
    if any(i.level is Level.ERROR for i in issues):
        return True
    return bool(issues) and not confirm_warnings
