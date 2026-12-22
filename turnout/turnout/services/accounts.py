"""Sign in for the coordinator (password) and volunteers (name and 4-digit PIN)."""

from __future__ import annotations

import functools
import math
import time
from collections.abc import Callable, Iterable
from dataclasses import dataclass

from turnout.domain.constants import (
    LOCKOUT_SECONDS,
    MAX_PIN_TRIES,
    MIN_PASSWORD_LENGTH,
    PASSWORD_MAX,
    PIN_LENGTH,
)
from turnout.domain.issues import Issue, error
from turnout.domain.models import AccountRole, Volunteer, VolunteerStatus
from turnout.domain.security import hash_secret, verify_secret
from turnout.domain.validation import check_name
from turnout.services.env import Env
from turnout.services.results import Result, blocked, saved
from turnout.services.volunteer_views import Session


@functools.cache
def _decoy() -> str:
    """A hash to check against when there is nothing real to check, so timing tells nothing."""
    return hash_secret("not a real secret")


@dataclass
class _Tries:
    """Wrong tries so far for one name, and when the pause ends."""

    wrong: int = 0
    locked_until: float | None = None  # seconds on the monotonic timer
    locked_at: float | None = None  # wall-clock second the pause began (saved with the account)


class AccountService:
    """Creates the coordinator account and checks passwords and PINs.

    Five wrong tries for one name pause that name for 30 seconds. The count lives in this
    object, so it resets when the app restarts (acceptable for a one-computer desk app).
    """

    def __init__(
        self,
        env: Env,
        timer: Callable[[], float] = time.monotonic,
        wall: Callable[[], float] = time.time,
    ) -> None:
        """Use the shared toolbox. The pause runs on a monotonic timer, not the (pinned) clock.

        Wrong tries and a pause in progress are saved in the database, so closing and
        reopening the app does not clear them. After a restart the wall clock tells how much
        of the pause is left; a clock set back gives the full pause, never more and never none.
        """
        self.env = env
        self._timer = timer
        self._wall = wall
        self._tries: dict[str, _Tries] = {}
        self._load()

    # ----- coordinator
    def needs_setup(self) -> bool:
        """True when no coordinator exists yet (first run of a real database)."""
        return self.env.accounts.count() == 0

    @staticmethod
    def check_password(password: str, field_name: str = "password") -> list[Issue]:
        """A password has real characters: at least 6 once trimmed, and no more than 256."""
        if len(password) > PASSWORD_MAX:
            return [
                error(
                    field_name,
                    "password_long",
                    f"Use a password of up to {PASSWORD_MAX} characters.",
                )
            ]
        if len(password.strip()) < MIN_PASSWORD_LENGTH:
            return [
                error(
                    field_name,
                    "password_short",
                    f"Use a password of at least {MIN_PASSWORD_LENGTH} characters that are not "
                    f"spaces.",
                )
            ]
        return []

    def create_coordinator(self, name: str, password: str) -> Result[Session]:
        """Create the first coordinator account."""
        issues = check_name(name, "name") + self.check_password(password)
        if not self.needs_setup():
            issues.append(error("name", "account_exists", "A coordinator account already exists."))
        if issues:
            return blocked(issues)
        clean = " ".join(name.split())
        self.env.accounts.insert(clean, AccountRole.COORDINATOR.value, hash_secret(password))
        return saved(Session("coordinator", clean), "Account created.")

    def sign_in_coordinator(self, name: str, password: str) -> Result[Session]:
        """Check a coordinator's name and password."""
        clean = " ".join(name.split())
        found = self.env.accounts.hash_for(clean)
        ids = [-found[0]] if found else []  # negative: an account, not a volunteer
        if pause := self._paused(name, ids):
            return blocked([pause])
        if found is None:
            verify_secret(password, _decoy())
        elif verify_secret(password, found[1]):
            self._forgive(name, ids)
            self.env.db.actor = clean
            return saved(Session("coordinator", clean))
        return blocked([self._wrong(name, "The name or password is not right.", ids)])

    def verify_coordinator_password(self, password: str) -> bool:
        """Check the password alone (used to leave the check-in screen)."""
        first = self.env.accounts.first()
        key = "check-in"
        if self._paused(key) or first is None:
            return False
        if verify_secret(password, first[2]):
            self._forgive(key)
            return True
        self._wrong(key, "")
        return False

    def change_password(self, old: str, new: str) -> Result[None]:
        """Change the coordinator password after checking the old one."""
        first = self.env.accounts.first()
        if first is None or not verify_secret(old, first[2]):
            return blocked(
                [error("old_password", "password_wrong", "The current password is not right.")]
            )
        if problems := self.check_password(new, "new_password"):
            return blocked(problems)
        self.env.accounts.set_hash(first[0], hash_secret(new))
        return saved(None, "Password changed.")

    # ----- volunteers
    def set_pin(self, volunteer_id: int, pin: str) -> Result[None]:
        """Set a volunteer's 4-digit PIN (the coordinator does this)."""
        if len(pin) != PIN_LENGTH or not (pin.isascii() and pin.isdigit()):
            return blocked(
                [error("pin", "pin_shape", f"A PIN is {PIN_LENGTH} digits, such as 2468.")]
            )
        person = self.env.people.get(volunteer_id)
        if person is not None:
            for other in self._same_name(person.name):
                stored = self.env.people.pin_hash(other.id)
                if other.id != volunteer_id and stored and verify_secret(pin, stored):
                    return blocked(
                        [
                            error(
                                "pin",
                                "pin_taken",
                                f"Another volunteer named {person.name} already uses this PIN. "
                                f"Choose a different one so sign-in can tell you apart.",
                            )
                        ]
                    )
        self.env.people.set_pin_hash(volunteer_id, hash_secret(pin))
        return saved(None, "PIN saved.")

    def _same_name(self, name: str) -> list[Volunteer]:
        """Active volunteers whose name matches, ignoring spaces and case."""
        wanted = self._key(name)
        return [
            p
            for p in self.env.people.all()
            if p.status is VolunteerStatus.ACTIVE and self._key(p.name) == wanted
        ]

    def sign_in_volunteer(self, name: str, pin: str) -> Result[Session]:
        """Check a volunteer's name and PIN. Only active volunteers can sign in.

        If two people share a name, the PIN says which one is signing in (no two people with
        the same name may have the same PIN). Wrong tries count against the name and against
        every account it could mean.
        """
        people = self._same_name(name)
        ids = [p.id for p in people]
        if pause := self._paused(name, ids):
            return blocked([pause])
        for person in people:
            stored = self.env.people.pin_hash(person.id)
            if stored is None:
                verify_secret(pin, _decoy())  # same work whether or not a PIN exists
            elif verify_secret(pin, stored):
                self._forgive(name, ids)
                self.env.db.actor = person.name
                return saved(Session("volunteer", person.name, person.id))
        if not people:
            verify_secret(pin, _decoy())  # an unknown name takes as long as a known one
        return blocked([self._wrong(name, "That name and PIN do not match.", ids)])

    # ----- lockout
    def _load(self) -> None:
        """Read saved tries and turn a pause in progress into a deadline on the timer."""
        saved_tries = self.env.accounts.tries()
        for key, (wrong, locked_at) in saved_tries.items():
            tries = _Tries(wrong, None, locked_at)
            if locked_at is not None:
                elapsed = self._wall() - locked_at
                left = LOCKOUT_SECONDS if elapsed < 0 else LOCKOUT_SECONDS - elapsed
                if left > 0:
                    tries.locked_until = self._timer() + min(left, LOCKOUT_SECONDS)
            self._tries[key] = tries

    @staticmethod
    def _key(name: str) -> str:
        """One key for every way of typing a name: spaces collapsed, case ignored."""
        return " ".join(name.split()).casefold()

    def _keys(self, name: str, ids: Iterable[int] = ()) -> list[str]:
        """The typed name and every account it could mean (so a new spelling is no new try)."""
        return [self._key(name), *(f"person:{i}" for i in ids)]

    def _paused(self, name: str, ids: Iterable[int] = ()) -> Issue | None:
        """An error issue while the name or the account is paused, otherwise None."""
        now = self._timer()
        waits = [
            t.locked_until - now
            for k in self._keys(name, ids)
            if (t := self._tries.get(k)) and t.locked_until is not None and now < t.locked_until
        ]
        if waits:
            seconds = max(1, math.ceil(max(waits)))
            return error(
                "password", "locked", f"Too many wrong tries. Wait {seconds} seconds and try again."
            )
        return None

    def _forgive(self, name: str, ids: Iterable[int] = ()) -> None:
        """Clear the count after a right answer."""
        for k in self._keys(name, ids):
            if self._tries.pop(k, None) is not None:
                self.env.accounts.forget_tries(k)

    def _wrong(self, name: str, message: str, ids: Iterable[int] = ()) -> Issue:
        """Count a wrong try against the name and the accounts; the fifth starts a pause."""
        locked = False
        for k in self._keys(name, ids):
            tries = self._tries.setdefault(k, _Tries())
            tries.wrong += 1
            if tries.wrong >= MAX_PIN_TRIES:
                tries.wrong = 0
                tries.locked_until = self._timer() + LOCKOUT_SECONDS
                tries.locked_at = self._wall()
                locked = True
            self.env.accounts.save_tries(k, tries.wrong, tries.locked_at)
        if locked:
            return error(
                "password", "locked", f"Too many wrong tries. Wait {LOCKOUT_SECONDS} seconds."
            )
        return error("password", "credentials", message)
