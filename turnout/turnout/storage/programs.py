"""Saving and loading programs, their causes, neighboring areas and the shared name lists."""

from __future__ import annotations

from collections import defaultdict
from datetime import datetime

from turnout.domain.models import Program
from turnout.storage.changelog import ChangeLog
from turnout.storage.codec import dt_from, dt_text
from turnout.storage.database import Database


class ProgramRepo:
    """Programs and the small lookup tables around them."""

    def __init__(self, db: Database, log: ChangeLog) -> None:
        """Use the given database and change log."""
        self.db = db
        self.log = log

    def all(self, include_archived: bool = False) -> list[Program]:
        """Programs in name order, with their causes."""
        causes: dict[int, set[str]] = defaultdict(set)
        for r in self.db.rows(
            "SELECT pc.program_id, c.name FROM program_cause pc JOIN cause c ON c.id = pc.cause_id"
        ):
            causes[r[0]].add(r[1])
        where = "" if include_archived else " WHERE archived_at IS NULL"
        return [
            Program(
                r["id"], r["name"], r["area"], frozenset(causes[r["id"]]), dt_from(r["archived_at"])
            )
            for r in self.db.rows(f"SELECT * FROM program{where} ORDER BY name COLLATE NOCASE")  # noqa: S608
        ]

    def get(self, program_id: int) -> Program | None:
        """One program, or None."""
        return next((p for p in self.all(include_archived=True) if p.id == program_id), None)

    def insert(self, name: str, area: str, causes: frozenset[str]) -> int:
        """Add a program."""
        with self.db.transaction():
            pid = self.db.run("INSERT INTO program(name, area) VALUES (?, ?)", (name, area))
            self._write_causes(pid, causes)
            self.log.add(
                "program", pid, f"Added program {name}", after={"name": name, "area": area}
            )
        return pid

    def update(self, program_id: int, name: str, area: str, causes: frozenset[str]) -> None:
        """Change a program's name, area and causes."""
        with self.db.transaction():
            old = self.get(program_id)
            self.db.run(
                "UPDATE program SET name = ?, area = ? WHERE id = ?", (name, area, program_id)
            )
            self.db.run("DELETE FROM program_cause WHERE program_id = ?", (program_id,))
            self._write_causes(program_id, causes)
            self.log.add(
                "program",
                program_id,
                f"Edited program {name}",
                before={"name": old.name, "area": old.area} if old else None,
                after={"name": name, "area": area},
            )

    def set_archived(self, program_id: int, archived_at: datetime | None) -> None:
        """Archive a program or bring it back."""
        with self.db.transaction():
            self.db.run(
                "UPDATE program SET archived_at = ? WHERE id = ?",
                (dt_text(archived_at), program_id),
            )
            self.log.add(
                "program", program_id, "Archived program" if archived_at else "Restored program"
            )

    def _write_causes(self, program_id: int, causes: frozenset[str]) -> None:
        """Link a program to its causes, creating causes that are new."""
        for cause in causes:
            self.db.run("INSERT OR IGNORE INTO cause(name) VALUES (?)", (cause,))
            self.db.run(
                "INSERT INTO program_cause SELECT ?, id FROM cause WHERE name = ?",
                (program_id, cause),
            )

    def neighbors(self) -> set[frozenset[str]]:
        """Pairs of neighboring areas, lowercase, as unordered pairs."""
        return {
            frozenset((r["area_a"].lower(), r["area_b"].lower()))
            for r in self.db.rows("SELECT area_a, area_b FROM neighbor_area")
        }

    def add_neighbor(self, one: str, other: str) -> None:
        """Declare two areas neighbors (stored once, in sorted order)."""
        a, b = sorted((one.strip(), other.strip()), key=str.lower)
        if a.lower() != b.lower():
            self.db.run("INSERT OR IGNORE INTO neighbor_area VALUES (?, ?)", (a, b))

    def areas(self) -> list[str]:
        """Every area named by a program or a volunteer."""
        rows = self.db.rows(
            "SELECT area FROM program WHERE area != '' UNION SELECT area FROM volunteer"
            " WHERE area != '' ORDER BY 1 COLLATE NOCASE"
        )
        return [r[0] for r in rows]

    def causes(self) -> list[str]:
        """Every cause name."""
        return [r[0] for r in self.db.rows("SELECT name FROM cause ORDER BY name")]
