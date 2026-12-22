"""Shared fixtures. Tests always use a temporary data folder, never the real ~/Turnout."""

from __future__ import annotations

import shutil
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path

import pytest

from turnout.domain.constants import SAMPLE_NOW
from turnout.services.app import AppContext, DataPaths
from turnout.services.clock import PinnedClock
from turnout.services.volunteer_views import Session


@pytest.fixture(autouse=True)
def _isolated_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Point TURNOUT_HOME at a temporary folder for every test."""
    monkeypatch.setenv("TURNOUT_HOME", str(tmp_path / "home"))


@pytest.fixture(scope="session")
def sample_master(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Build the sample database once; each test gets its own copy."""
    folder = tmp_path_factory.mktemp("sample-master")
    ctx = AppContext.open_sample(DataPaths(folder))
    ctx.close()
    return folder / "sample.db"


@pytest.fixture
def paths(tmp_path: Path) -> DataPaths:
    """A fresh data folder."""
    return DataPaths(tmp_path / "data")


@pytest.fixture
def sample(sample_master: Path, paths: DataPaths) -> Iterator[AppContext]:
    """A private copy of the sample data, closed after the test."""
    paths.home.mkdir(parents=True, exist_ok=True)
    shutil.copy(sample_master, paths.sample_db)
    ctx = AppContext.open_sample(paths)
    yield ctx
    ctx.close()


@pytest.fixture
def empty(tmp_path: Path) -> Iterator[AppContext]:
    """A new empty real database with the clock pinned at the sample moment."""
    ctx = AppContext.open_file(tmp_path / "real.db", PinnedClock(SAMPLE_NOW), "real")
    yield ctx
    ctx.close()


@pytest.fixture
def coordinator() -> Session:
    """A coordinator session."""
    return Session("coordinator", "Rosa Delgado")


@pytest.fixture
def now() -> datetime:
    """The sample moment."""
    return SAMPLE_NOW
