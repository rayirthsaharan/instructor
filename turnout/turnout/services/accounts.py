"""Sign in for the coordinator (password) and volunteers (name and 4-digit PIN)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from turnout.domain.constants import (
    LOCKOUT_SECONDS,
    MAX_PIN_TRIES,
    MIN_PASSWORD_LENGTH,
    PIN_LENGTH,
)
from turnout.domain.issues import Issue, error
from turnout.domain.models import AccountRole, VolunteerStatus
from turnout.domain.security import hash_secret, verify_secret
from turnout.domain.validation import check_name
from turnout.services.env import Env
from turnout.services.results import Result, blocked, saved
from turnout.services.volunteer_views import Session


@dataclass
class _Tries:
    """Wrong tries so far for one name, and when the pause ends."""

    wrong: int = 0
    locked_until: datetime | None = None


class AccountService:
    """Creates the coordinator account and checks passwords and PINs.

    Five wrong tries for one name pause that name for 30 seconds. The count lives in this
    object, so it resets when the app restarts (acceptable for a one-computer desk app).
    """

    def __init__(self, env: Env) -> None:
        """Use the shared toolbox."""
        self.env = env
        self._tries: dict[str, _Tries] = {}

    # ----- coordinator
    def needs_setup(self) -> bool:
        """True when no coordinator exists yet (first run of a real database)."""
        return self.env.accounts.count() == 0

    def create_coordinator(self, name: str, password: str) -> Result[Session]:
        """Create the first coordinator account."""
        issues = check_name(name, "name")
        if len(password) < MIN_PASSWORD_LENGTH:
            issues.append(
                error(
                    "password",
                    "password_short",
                    f"Use a password of at least {MIN_PASSWORD_LENGTH} characters.",
                )
            )
        if not self.needs_setup():
            issues.append(error("name", "account_exists", "A coordinator account already exists."))
        if issues:
            return blocked(issues)
        clean = " ".join(name.split())
        self.env.accounts.insert(clean, AccountRole.COORDINATOR.value, hash_secret(password))
        return saved(Session("coordinator", clean), "Account created.")

    def sign_in_coordinator(self, name: str, password: str) -> Result[Session]:
        """Check a coordinator's name and password."""
        if pause := self._paused(name):
            return blocked([pause])
        found = self.env.accounts.hash_for(name)
        if found and verify_secret(password, found[1]):
            self._tries.pop(name.strip().lower(), None)
            self.env.db.actor = " ".join(name.split())
            return saved(Session("coordinator", " ".join(name.split())))
        return blocked([self._wrong(name, "The name or password is not right.")])

    def verify_coordinator_password(self, password: str) -> bool:
        """Check the password alone (used to leave the check-in screen)."""
        first = self.env.accounts.first()
        key = "check-in"
        if self._paused(key) or first is None:
            return False
        if verify_secret(password, first[2]):
            self._tries.pop(key, None)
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
        if len(new) < MIN_PASSWORD_LENGTH:
            return blocked(
                [
                    error(
                        "new_password",
                        "password_short",
                        f"Use at least {MIN_PASSWORD_LENGTH} characters.",
                    )
                ]
            )
        self.env.accounts.set_hash(first[0], hash_secret(new))
        return saved(None, "Password changed.")

    # ----- volunteers
    def set_pin(self, volunteer_id: int, pin: str) -> Result[None]:
        """Set a volunteer's 4-digit PIN (the coordinator does this)."""
        if len(pin) != PIN_LENGTH or not (pin.isascii() and pin.isdigit()):
            return blocked(
                [error("pin", "pin_shape", f"A PIN is {PIN_LENGTH} digits, such as 2468.")]
            )
        self.env.people.set_pin_hash(volunteer_id, hash_secret(pin))
        return saved(None, "PIN saved.")

    def sign_in_volunteer(self, name: str, pin: str) -> Result[Session]:
        """Check a volunteer's name and PIN. Only active volunteers can sign in."""
        if pause := self._paused(name):
            return blocked([pause])
        wanted = " ".join(name.split()).lower()
        for person in self.env.people.all():
            if person.status is not VolunteerStatus.ACTIVE or person.name.lower() != wanted:
                continue
            stored = self.env.people.pin_hash(person.id)
            if stored and verify_secret(pin, stored):
                self._tries.pop(name.strip().lower(), None)
                self.env.db.actor = person.name
                return saved(Session("volunteer", person.name, person.id))
        return blocked([self._wrong(name, "That name and PIN do not match.")])

    # ----- lockout
    def _paused(self, key: str) -> Issue | None:
        """An error issue while the name is paused, otherwise None."""
        tries = self._tries.get(key.strip().lower())
        now = self.env.clock.now()
        if tries and tries.locked_until and now < tries.locked_until:
            seconds = max(1, int((tries.locked_until - now).total_seconds() + 0.999))
            return error(
                "password", "locked", f"Too many wrong tries. Wait {seconds} seconds and try again."
            )
        return None

    def _wrong(self, key: str, message: str) -> Issue:
        """Count a wrong try; the fifth starts a pause."""
        tries = self._tries.setdefault(key.strip().lower(), _Tries())
        tries.wrong += 1
        if tries.wrong >= MAX_PIN_TRIES:
            tries.wrong = 0
            tries.locked_until = self.env.clock.now() + timedelta(seconds=LOCKOUT_SECONDS)
            return error(
                "password", "locked", f"Too many wrong tries. Wait {LOCKOUT_SECONDS} seconds."
            )
        return error("password", "credentials", message)
