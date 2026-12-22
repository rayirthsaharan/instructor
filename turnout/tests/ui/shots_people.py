"""Save screenshots of the People and Programs screens at 1024 x 680 to turnout/screenshots/.

Run from turnout/:  QT_QPA_PLATFORM=offscreen python tests/ui/shots_people.py [name ...]
Each screen is saved at 100%, 150% and high contrast (names end in -150 and -hc).
"""

from __future__ import annotations

import os
import shutil
import sys
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_SCALE_FACTOR", "2")

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # run as a plain script

from PySide6.QtWidgets import QApplication  # noqa: E402

from turnout.services.app import AppContext, DataPaths  # noqa: E402
from turnout.ui import theme  # noqa: E402
from turnout.ui.app import TurnoutApp  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "screenshots"
SIZES = {"": ("standard", 1.0), "-150": ("standard", 1.5), "-hc": ("high_contrast", 1.0)}


def screens(app: TurnoutApp) -> dict[str, Callable[[], None]]:
    """What to show for each screenshot name: a function that opens the page."""
    shell = app.shell
    ctx = app.ctx
    daniel = next(r for r in ctx.people.search().rows if r.name == "Daniel Okafor")
    applicant = ctx.recruiting.board().columns[0].cards[0]

    def import_preview() -> None:
        from turnout.ui.pages.import_people import EXAMPLE_CSV

        shell.go("import_people")
        page: Any = shell.current_page()
        sheet = Path(tempfile.mkdtemp()) / "people.csv"
        sheet.write_text(EXAMPLE_CSV + "Bad Row,not-an-email,,1/1/2020,,,,,\n", encoding="utf-8")
        page.load(sheet)

    def form_errors() -> None:
        shell.go("person_form")
        page: Any = shell.current_page()
        page.name.setText("Jo")
        page.birth.setText("1/1/2020")
        page.availability.add_row()
        page.save()

    return {
        "import-preview": import_preview,
        "person-form-errors": form_errors,
        "people": lambda: shell.go("people"),
        "people-filtered": lambda: shell.go("people", view="all", text="a", free_day=5),
        "people-at-risk": lambda: shell.go("people", view="at_risk"),
        "people-expiring": lambda: shell.go("people", view="expiring"),
        "people-archived": lambda: shell.go("people", view="archived"),
        "person": lambda: shell.go("person", person_id=daniel.volunteer_id),
        "person-form": lambda: shell.go("person_form"),
        "person-edit": lambda: shell.go("person_form", person_id=daniel.volunteer_id),
        "applicants": lambda: shell.go("applicants"),
        "applicant": lambda: shell.go("person", person_id=applicant.volunteer_id),
        "import": lambda: shell.go("import_people"),
        "programs": lambda: shell.go("programs"),
        "program-form": lambda: shell.go("program_form", program_id=1),
    }


def main(names: list[str]) -> None:
    """Take every screenshot, or only the named ones."""
    qapp = QApplication(sys.argv)
    theme.manager().install(qapp)
    home = Path(tempfile.mkdtemp())
    ctx = AppContext.open_sample(DataPaths(home))
    app = TurnoutApp(ctx, DataPaths(home))
    session = ctx.accounts.sign_in_coordinator("Rosa Delgado", "riverbend").value
    assert session is not None
    app.sign_in(session)
    OUT.mkdir(exist_ok=True)
    shell: Any = app.shell
    shell.resize(1024, 680)
    shell.show()
    try:
        for suffix, (theme_name, scale) in SIZES.items():
            theme.manager().configure(theme_name, scale, True)
            for name, opener in screens(app).items():
                if names and name not in names and name + suffix not in names:
                    continue
                opener()
                for _ in range(3):  # layouts settle over a few passes of the event loop
                    QApplication.processEvents()
                path = OUT / f"{name}{suffix}.png"
                shell.grab().save(str(path))
                print(path)
                page = shell.current_page()
                scroll = getattr(getattr(page, "frame", None), "scroll", None)
                if scroll is not None and not suffix:  # the whole page, not just what fits
                    scroll.widget().grab().save(str(OUT / f"{name}-full.png"))
    finally:
        app.close()
        shutil.rmtree(home, ignore_errors=True)


if __name__ == "__main__":
    main(sys.argv[1:])
