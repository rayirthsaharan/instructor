"""Flows on the Programs screen and the program form."""

from __future__ import annotations

from typing import Any

import pytest
from people_app import coordinator_app
from PySide6.QtWidgets import QApplication
from test_people import page, primary_buttons
from test_ui_gallery import clipped_labels

from turnout.services.app import AppContext
from turnout.ui import theme
from turnout.ui.app import TurnoutApp
from turnout.ui.pages.people_parts import LinkRow
from turnout.ui.widgets import Button


@pytest.fixture
def app(sample: AppContext, qapp: QApplication) -> Any:
    """The app on sample data."""
    app = coordinator_app(sample)
    app.shell.show()
    yield app
    app.shell.close()


def buttons(p: Any, start: str) -> list[Button]:
    return [b for b in p.findChildren(Button) if b.text().startswith(start)]


def test_programs_list_gap_and_links(app: TurnoutApp) -> None:
    p = page(app, "programs")
    assert buttons(p, "New shift for Food pantry")
    link = p.findChildren(LinkRow)[0]
    link.activated.emit()
    assert app.shell.current_key == "coverage"


def test_new_shift_button_names_program(app: TurnoutApp) -> None:
    p = page(app, "programs")
    names = {b.text() for b in buttons(p, "New shift for")}
    assert len(names) == len(app.ctx.programs.overview().rows)


def test_gap_lists_people_missing_certificate(app: TurnoutApp) -> None:
    p = page(app, "programs")
    open_list = buttons(p, "Who has no")
    assert open_list
    open_list[0].click()
    QApplication.processEvents()
    assert any(b.accessibleName().startswith("Open ") for b in p.findChildren(Button))


def test_add_edit_archive_program(app: TurnoutApp) -> None:
    f = page(app, "program_form")
    f.name.setText("")
    f.save()
    assert f.fields["name"].error()
    f.name.setText("Garden club")
    f.area.setText("Harbor")
    f.save()
    assert app.shell.current_key == "programs"
    new = next(r for r in app.ctx.programs.overview().rows if r.name == "Garden club")
    f = page(app, "program_form", program_id=new.program_id)
    assert f.name.text() == "Garden club"
    f.name.setText("Food pantry")
    f.save()
    assert "already exists" in f.fields["name"].error()
    p = page(app, "programs")
    buttons(p, "Archive Garden club")[0].click()
    assert all(r.name != "Garden club" for r in app.ctx.programs.overview().rows)
    app.shell.undo_bar.trigger_undo()
    assert any(r.name == "Garden club" for r in app.ctx.programs.overview().rows)


def test_empty_state_for_no_programs(empty: AppContext, qapp: QApplication) -> None:
    if empty.accounts.needs_setup():
        empty.create_organization("Test org", "Rosa Delgado", "riverbend1")
    app = coordinator_app(empty, "riverbend1")
    app.shell.show()
    p = page(app, "programs")
    assert "Add your first program" in " ".join(
        label.text() for label in p.findChildren(type(p.frame.title))
    )
    app.shell.close()


@pytest.mark.parametrize(
    ("name", "scale"), [("standard", 1.0), ("standard", 1.5), ("high_contrast", 1.0)]
)
def test_programs_screens_fit(app: TurnoutApp, name: str, scale: float) -> None:
    theme.manager().configure(name, scale, True)
    for key, params in (("programs", {}), ("program_form", {"program_id": 1})):
        p = page(app, key, **params)
        assert len(primary_buttons(p)) == 1, key
        assert not clipped_labels(p), key
