"""Storage: constraints the database enforces, transactions, reloading and backups."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

import pytest

from tests.helpers import add_person, add_program, add_shift
from turnout.domain.constants import BACKUPS_KEPT
from turnout.services.app import AppContext
from turnout.services.clock import PinnedClock
from turnout.storage import backup as files
from turnout.storage.database import SCHEMA_VERSION, Database, SchemaError

NOW = datetime(2027, 4, 12, 9)


def make(path: Path) -> Database:
    """Open a database file."""
    return Database(path, lambda: NOW)


def test_new_file_gets_schema_and_version(tmp_path: Path) -> None:
    db = make(tmp_path / "t.db")
    assert db.row("PRAGMA user_version")[0] == SCHEMA_VERSION  # type: ignore[index]
    assert db.row("PRAGMA foreign_keys")[0] == 1  # type: ignore[index]
    db.close()


def test_newer_or_foreign_files_are_refused(tmp_path: Path) -> None:
    newer = sqlite3.connect(tmp_path / "newer.db")
    newer.execute("PRAGMA user_version = 99")
    newer.close()
    with pytest.raises(SchemaError):
        make(tmp_path / "newer.db")
    other = sqlite3.connect(tmp_path / "other.db")
    other.execute("CREATE TABLE x(a)")
    other.commit()
    other.close()
    with pytest.raises(SchemaError):
        make(tmp_path / "other.db")


def test_constraints(empty: AppContext) -> None:
    db = empty.db
    add_person(empty, "Daniel Okafor")
    bad = [
        "INSERT INTO volunteer(name, email, birth_date, status, created_on) VALUES ('X', 'DANIEL.OKAFOR@example.org', '2000-01-01', 'active', '2027-01-01')",
        "INSERT INTO volunteer(name, birth_date, status, created_on) VALUES ('X', '2000-01-01', 'retired', '2027-01-01')",
        "INSERT INTO volunteer(name, birth_date, status, created_on) VALUES ('', '2000-01-01', 'active', '2027-01-01')",
        "INSERT INTO certificate(volunteer_id, type, issued_on, expires_on) VALUES (1, 'x', '2027-01-02', '2027-01-01')",
        "INSERT INTO availability(volunteer_id, weekday, start, \"end\") VALUES (1, 9, '08:00', '09:00')",
        "INSERT INTO availability(volunteer_id, weekday, start, \"end\") VALUES (1, 1, '09:00', '08:00')",
        "INSERT INTO booking(role_id, volunteer_id, status) VALUES (999, 1, 'booked')",
    ]
    for sql in bad:
        with pytest.raises(sqlite3.IntegrityError):
            db.run(sql)


def test_shift_and_role_constraints(empty: AppContext) -> None:
    pid = add_program(empty)
    sid, roles = add_shift(empty, pid)
    with pytest.raises(sqlite3.IntegrityError):
        empty.db.run("UPDATE shift SET ends_at = starts_at WHERE id = ?", (sid,))
    with pytest.raises(sqlite3.IntegrityError):
        empty.db.run("UPDATE shift_role SET needed = 0 WHERE id = ?", (roles["Driver"],))
    with pytest.raises(sqlite3.IntegrityError):
        empty.db.run(
            "INSERT INTO shift_role(shift_id, name, needed) VALUES (?, 'Driver', 1)", (sid,)
        )
    vid = add_person(empty)
    empty.db.run(
        "INSERT INTO booking(role_id, volunteer_id, status) VALUES (?, ?, 'booked')",
        (roles["Packer"], vid),
    )
    with pytest.raises(sqlite3.IntegrityError):  # one booking per person per role
        empty.db.run(
            "INSERT INTO booking(role_id, volunteer_id, status) VALUES (?, ?, 'booked')",
            (roles["Packer"], vid),
        )


def test_change_log_only_grows(empty: AppContext) -> None:
    add_person(empty)
    assert empty.env.log.count() >= 1
    with pytest.raises(sqlite3.DatabaseError):
        empty.db.run("UPDATE change_log SET summary = 'x'")
    with pytest.raises(sqlite3.DatabaseError):
        empty.db.run("DELETE FROM change_log")


def test_failed_transaction_saves_nothing(empty: AppContext) -> None:
    before = len(empty.env.people.all())
    with pytest.raises(RuntimeError), empty.db.transaction():
        empty.db.run("INSERT INTO skill(name) VALUES ('A')")
        empty.db.run("INSERT INTO skill(name) VALUES ('B')")
        raise RuntimeError("boom")
    assert empty.db.rows("SELECT * FROM skill") == []
    assert len(empty.env.people.all()) == before


def test_nested_transactions_join_the_outer_one(empty: AppContext) -> None:
    with pytest.raises(RuntimeError), empty.db.transaction():
        with empty.db.transaction():
            empty.db.run("INSERT INTO skill(name) VALUES ('A')")
        raise RuntimeError("outer fails after inner succeeded")
    assert empty.db.rows("SELECT * FROM skill") == []
    with empty.db.transaction(), empty.db.transaction():
        empty.db.run("INSERT INTO skill(name) VALUES ('A')")
    assert len(empty.db.rows("SELECT * FROM skill")) == 1


def test_data_survives_close_and_reopen(tmp_path: Path) -> None:
    path = tmp_path / "keep.db"
    ctx = AppContext.open_file(path, PinnedClock(NOW))
    vid = add_person(ctx, "Priya Raman", skills=("Lifting", "Van"))
    ctx.close()
    again = AppContext.open_file(path, PinnedClock(NOW))
    person = again.env.people.get(vid)
    assert person is not None and person.name == "Priya Raman"
    assert person.skills == {"Lifting", "Van"} and person.phone == "5555550101"
    assert person.certificates[0].type == "Driver certificate"
    again.close()
    path.unlink()  # a closed database file can be deleted (Windows would refuse otherwise)


def test_backup_copy_check_and_prune(tmp_path: Path, empty: AppContext) -> None:
    add_person(empty)
    empty.create_organization("Org", "Rosa", "secret1")  # a backup needs someone who can sign in
    target = tmp_path / "b" / "turnout-2027-04-12-090000.db"
    files.copy_database(empty.db.conn, target)
    assert files.check_backup(target) is None
    assert files.check_backup(tmp_path / "missing.db") is not None
    junk = tmp_path / "junk.db"
    junk.write_bytes(b"not a database at all" * 50)
    assert files.check_backup(junk) is not None
    newer = sqlite3.connect(tmp_path / "v9.db")
    newer.execute("PRAGMA user_version = 9")
    newer.close()
    assert "different version" in (files.check_backup(tmp_path / "v9.db") or "")
    for i in range(12):
        (target.parent / f"turnout-2027-04-{i + 1:02d}-000000.db").write_bytes(b"x")
    files.prune(target.parent, BACKUPS_KEPT)
    assert len(files.list_backups(target.parent)) == BACKUPS_KEPT
    assert files.list_backups(target.parent)[0].name > files.list_backups(target.parent)[-1].name
