"""Render the Reports, Settings, Help and volunteer screens offscreen to screenshots/.

Run from turnout/:  QT_QPA_PLATFORM=offscreen python tests/ui/shots_reports.py [screen ...]
Each screen is saved at 100%, 150% and in high contrast, 1024 x 680, at 2x. The data is the
sample story in a temporary folder, so nothing real is touched.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_SCALE_FACTOR", "2")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from PySide6.QtWidgets import QApplication, QScrollBar  # noqa: E402

from turnout.services.app import AppContext, DataPaths  # noqa: E402
from turnout.ui import theme  # noqa: E402
from turnout.ui.app import TurnoutApp  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "screenshots"
COORDINATOR = ("reports", "reports-compare", "settings", "help", "help-prompt", "help-keyboard")
VOLUNTEER = ("find_a_shift", "my_schedule", "my_hours", "help-volunteer")
CONFIGS = (("", "standard", 1.0), ("-150", "standard", 1.5), ("-hc", "high_contrast", 1.0))


def _open(role: str, app_dir: str, theme_name: str, scale: float) -> TurnoutApp:
    ctx = AppContext.open_sample(DataPaths(Path(app_dir)))
    app = TurnoutApp(ctx)
    if role == "coordinator":
        session = ctx.accounts.sign_in_coordinator("Rosa Delgado", "riverbend").value
    else:
        session = ctx.accounts.sign_in_volunteer("Maya Chen", "2468").value
    assert session is not None
    ctx.settings.update(theme=theme_name, text_size=round(scale * 100), reduced_motion=True)
    app.sign_in(session)  # sign-in applies the saved look
    return app


def _show(app: TurnoutApp, name: str) -> None:
    from turnout.help.articles import visible_to

    if name == "reports-compare":
        app.shell.go("reports")
        page = app.shell.current_page()
        page.choices.compare.setCurrentIndex(1)  # type: ignore[union-attr]
        page.choices.group.setCurrentIndex(1)  # type: ignore[union-attr]
    elif name.startswith("help-"):
        key = {"prompt": "prompt", "keyboard": "keyboard", "volunteer": "find_a_shift"}[name[5:]]
        assert visible_to("coordinator")
        app.shell.go("help", topic=key)
    else:
        app.shell.go(name)


def main(names: list[str]) -> None:
    """Take every screenshot, or only the named screens."""
    qt = QApplication(sys.argv)
    theme.manager().install(qt)
    OUT.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory() as home:
        for role, screens in (("coordinator", COORDINATOR), ("volunteer", VOLUNTEER)):
            for suffix, theme_name, scale in CONFIGS:
                app = _open(role, str(Path(home) / f"{role}-{suffix}"), theme_name, scale)
                for name in screens:
                    if names and name not in names:
                        continue
                    _show(app, name)
                    app.shell.show()
                    for _ in range(3):  # let queued layouts finish before grabbing
                        QApplication.processEvents()
                    path = OUT / f"{name}{suffix}.png"
                    app.shell.grab().save(str(path))
                    print(path)
                    page = app.shell.current_page()
                    bars = (
                        [b for b in page.findChildren(QScrollBar) if b.maximum() > 0]
                        if page
                        else []
                    )
                    if (
                        bars
                    ):  # a second picture of the lower part, so nothing below the fold is missed
                        for bar in bars:
                            bar.setValue(bar.maximum())
                        QApplication.processEvents()
                        app.shell.grab().save(str(OUT / f"{name}{suffix}-end.png"))
                app.shell.close()
                app.close()


if __name__ == "__main__":
    main(sys.argv[1:])
