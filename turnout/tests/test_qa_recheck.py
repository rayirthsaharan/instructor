"""QA recheck after the fixes: confirmed open defects, each xfail(strict); remove the mark on fixing."""

from __future__ import annotations

import re
import shutil
import sqlite3
from pathlib import Path

import pytest

from turnout.services.app import AppContext, DataPaths
from turnout.services.volunteer_views import Session

ROSA = Session("coordinator", "Rosa Delgado")


def test_restore_refuses_the_sample_database(tmp_path: Path, sample_master: Path) -> None:
    ctx = AppContext.open_real(DataPaths(tmp_path / "real"))
    try:
        ctx.create_organization("Org", "Rosa", "secret1")
        copy = tmp_path / "pick-me.db"
        shutil.copy(sample_master, copy)
        assert not ctx.backups.restore(copy).ok
    finally:
        ctx.close()


def test_restore_refuses_a_file_without_a_coordinator(tmp_path: Path) -> None:
    ctx = AppContext.open_real(DataPaths(tmp_path / "real"))
    try:
        ctx.create_organization("Org", "Rosa", "secret1")
        good = ctx.backups.backup_now()
        bad = tmp_path / "noacct.db"
        shutil.copy(good, bad)
        conn = sqlite3.connect(bad)
        conn.execute("DELETE FROM account")
        conn.commit()
        conn.close()
        assert not ctx.backups.restore(bad).ok
    finally:
        ctx.close()


def test_lockout_survives_a_restart(tmp_path: Path) -> None:
    paths = DataPaths(tmp_path / "real")
    ctx = AppContext.open_real(paths)
    ctx.create_organization("Org", "Rosa", "secret1")
    for _ in range(5):
        ctx.accounts.sign_in_coordinator("Rosa", "wrong")
    ctx.close()
    again = AppContext.open_real(paths)
    try:
        assert not again.accounts.sign_in_coordinator("Rosa", "secret1").ok
    finally:
        again.close()


def test_who_can_work_is_not_who_is_booked(sample: AppContext) -> None:
    assert "booked" not in sample.ask.ask("Who can work next Tuesday?", ROSA).headline


def test_volunteer_who_is_on_my_shift(sample: AppContext) -> None:
    rows = sample.people.search(
        __import__("turnout.services.people_views", fromlist=["x"]).PeopleFilter(text="Maya Chen")
    ).rows
    maya = Session("volunteer", "Maya Chen", rows[0].volunteer_id)
    assert not sample.ask.ask("who is on my shift", maya).headline.startswith("Your next shift")


@pytest.mark.parametrize(
    "text",
    [
        "what is reliability",
        "how is the score calculated",
        "how do i fix wrong hours",
        "how do I make a backup",
    ],
)
def test_help_questions_reach_an_article(sample: AppContext, text: str) -> None:
    assert sample.ask.ask(text, ROSA).understood


def test_readme_does_not_state_a_count_that_can_go_stale() -> None:
    text = (Path(__file__).resolve().parent.parent / "README.md").read_text()
    assert not re.search(r"\b\d+ kinds of question", text)


def test_testing_md_has_no_stale_failure_report() -> None:
    text = (Path(__file__).resolve().parent.parent / "docs" / "TESTING.md").read_text()
    assert "23 failed" not in text and "not run to the end" not in text
