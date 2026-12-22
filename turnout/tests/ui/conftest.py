"""Shared fixtures: a headless Qt app with the Turnout theme installed and reset per test."""

from __future__ import annotations

import gc
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtCore import QEvent  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from turnout.ui import theme  # noqa: E402


def qapp_instance() -> QApplication:
    """The running QApplication."""
    instance = QApplication.instance()
    assert isinstance(instance, QApplication)
    return instance


def release(qapp: QApplication, *widgets: QWidget) -> None:
    """Delete windows for real, so later tests do not restyle thousands of dead widgets."""
    for widget in widgets:
        widget.hide()
        widget.deleteLater()
    qapp.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    qapp.processEvents()
    gc.collect()


@pytest.fixture(autouse=True)
def _theme(qapp: QApplication):  # type: ignore[no-untyped-def]
    """Install fonts and QSS, and start every test from standard, 100%, motion on."""
    manager = theme.manager()
    manager.install(qapp)
    manager.configure("standard", 1.0, False)
    yield manager
    release(qapp, *qapp.topLevelWidgets())  # nothing from this test may outlive it
    manager.configure("standard", 1.0, False)


# ----- the real app on sample data (copied from one template so each test starts fresh)
import shutil  # noqa: E402
from pathlib import Path  # noqa: E402

from turnout.services.app import AppContext, DataPaths  # noqa: E402
from turnout.services.volunteer_views import Session  # noqa: E402
from turnout.ui.app import TurnoutApp  # noqa: E402


@pytest.fixture(scope="session")
def sample_template(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """Build the sample database once; tests copy it."""
    folder = tmp_path_factory.mktemp("sample-template")
    AppContext.open_sample(DataPaths(folder)).close()
    return folder / "sample.db"


@pytest.fixture
def home(tmp_path: Path, sample_template: Path) -> Path:
    """A fresh TURNOUT_HOME holding a copy of the sample database."""
    shutil.copy(sample_template, tmp_path / "sample.db")
    return tmp_path


@pytest.fixture
def app(qtbot, home: Path):  # type: ignore[no-untyped-def]
    """The Turnout app on sample data, signed in as Rosa the coordinator, window shown."""
    paths = DataPaths(home)
    ctx = AppContext.open_sample(paths)
    turnout = TurnoutApp(ctx, paths)
    qtbot.addWidget(turnout.shell)
    turnout.shell.resize(1024, 680)
    turnout.shell.show()
    turnout.shell.activateWindow()
    turnout.sign_in(Session("coordinator", "Rosa Delgado"))  # password hashing is slow on purpose
    yield turnout
    turnout.close()
    release(qapp_instance(), turnout.shell)
