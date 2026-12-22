"""Key and value settings, and sign-in accounts."""

from __future__ import annotations

from turnout.storage.database import Database


class SettingsRepo:
    """Small key and value store for settings, including the pinned sample day."""

    def __init__(self, db: Database) -> None:
        """Use the given database."""
        self.db = db

    def all(self) -> dict[str, str]:
        """Every setting."""
        return {r["key"]: r["value"] for r in self.db.rows("SELECT key, value FROM settings")}

    def get(self, key: str, default: str = "") -> str:
        """One setting, or the default."""
        row = self.db.row("SELECT value FROM settings WHERE key = ?", (key,))
        return str(row["value"]) if row else default

    def set(self, key: str, value: str) -> None:
        """Write one setting."""
        self.db.run(
            "INSERT INTO settings(key, value) VALUES (?, ?)"
            " ON CONFLICT(key) DO UPDATE SET value = excluded.value",
            (key, value),
        )


class AccountRepo:
    """Coordinator accounts. Only hashes are stored."""

    def __init__(self, db: Database) -> None:
        """Use the given database."""
        self.db = db

    def count(self) -> int:
        """How many accounts exist (zero means first run)."""
        return int(self.db.rows("SELECT count(*) AS n FROM account")[0]["n"])

    def hash_for(self, name: str) -> tuple[int, str] | None:
        """(id, password hash) for a name, ignoring case, or None."""
        row = self.db.row("SELECT id, password_hash FROM account WHERE name = ?", (name.strip(),))
        return (row["id"], row["password_hash"]) if row else None

    def first(self) -> tuple[int, str, str] | None:
        """(id, name, hash) of the first coordinator, or None."""
        row = self.db.row("SELECT id, name, password_hash FROM account ORDER BY id LIMIT 1")
        return (row["id"], row["name"], row["password_hash"]) if row else None

    def insert(self, name: str, role: str, password_hash: str) -> int:
        """Add an account."""
        return self.db.run(
            "INSERT INTO account(name, role, password_hash) VALUES (?, ?, ?)",
            (name, role, password_hash),
        )

    def set_hash(self, account_id: int, password_hash: str) -> None:
        """Change a password hash."""
        self.db.run(
            "UPDATE account SET password_hash = ? WHERE id = ?", (password_hash, account_id)
        )
