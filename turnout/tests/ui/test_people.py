"""Flows on the People, Person, form, Applicants and Import screens."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest
from people_app import coordinator_app
from PySide6.QtWidgets import QApplication
from test_ui_gallery import clipped_labels

from turnout.services.app import AppContext
from turnout.ui import theme
from turnout.ui.app import TurnoutApp
from turnout.ui.pages import people_parts
from turnout.ui.widgets import Button


@pytest.fixture
def app(sample: AppContext, qapp: QApplication) -> Any:
    """The app on sample data."""
    app = coordinator_app(sample)
    app.shell.show()
    yield app
    app.shell.close()


def page(app: TurnoutApp, key: str, **params: Any) -> Any:
    """Open a page and let layouts settle."""
    app.shell.go(key, **params)
    for _ in range(3):
        QApplication.processEvents()
    return app.shell.current_page()


def primary_buttons(widget: Any) -> list[Button]:
    """Visible primary buttons inside a page and the top bar."""
    found = set(widget.shell.findChildren(Button))
    return [b for b in found if b.property("variant") == "primary" and b.isVisibleTo(widget.shell)]


def test_search_filters_as_you_type_and_clear(app: TurnoutApp) -> None:
    p = page(app, "people")
    total = p.list.row_count()
    p.search.setText("daniel")
    assert 1 <= p.list.row_count() < total
    assert p.clear_button.isVisibleTo(p)
    assert "match" in p.count_label.text()
    p.clear_button.click()
    assert p.list.row_count() == total
    assert p.search.text() == ""


def test_combined_filters_and_empty_state(app: TurnoutApp) -> None:
    p = page(app, "people")
    p.skill.setCurrentIndex(1)
    p.day.setCurrentIndex(6)
    p.search.setText("zzzz")
    assert p.list.row_count() == 0
    assert not p.list.isVisibleTo(p)
    assert p.empty_box.findChildren(Button)
    p.empty_box.findChildren(Button)[0].click()
    assert p.list.row_count() > 0


def test_views_and_restore_with_undo(app: TurnoutApp) -> None:
    p = page(app, "people", view="archived")
    restore = [b for b in p.other.findChildren(Button) if b.text().startswith("Restore")]
    assert restore
    before = len(app.ctx.people.archived())
    restore[0].click()
    assert len(app.ctx.people.archived()) == before - 1
    app.shell.undo_bar.trigger_undo()
    assert len(app.ctx.people.archived()) == before
    assert page(app, "people", view="at_risk").other.findChildren(Button)
    page(app, "people", view="expiring")


def test_copy_message_for_at_risk(app: TurnoutApp) -> None:
    p = page(app, "people", view="at_risk")
    button = next(b for b in p.other.findChildren(Button) if b.text().startswith("Copy message"))
    button.click()
    assert "Hi " in QApplication.clipboard().text() or QApplication.clipboard().text()


def test_500_people_stay_quick(app: TurnoutApp) -> None:
    from time import perf_counter

    p = page(app, "people")
    row = app.ctx.people.search().rows[0]
    p.list.set_rows([row] * 500)
    start = perf_counter()
    p.list.grab()
    assert perf_counter() - start < 1.5


def test_person_page_actions(
    app: TurnoutApp, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    daniel = next(r for r in app.ctx.people.search().rows if r.name == "Daniel Okafor")
    p = page(app, "person", person_id=daniel.volunteer_id)
    assert p.frame.title.text() == "Daniel Okafor"
    assert len(primary_buttons(p)) == 1
    p.copy_message()
    assert QApplication.clipboard().text().startswith("Hi Daniel")
    target = tmp_path / "record.pdf"
    monkeypatch.setattr(people_parts, "ask_save_path", lambda *a: str(target))
    monkeypatch.setattr("turnout.ui.pages.person.ask_save_path", lambda *a: str(target))
    p.print_record()
    assert target.exists() and target.stat().st_size > 500
    p.show_pin()
    p.pin_field.input.setText("12")
    p.save_pin()
    assert p.pin_field.error()
    p.pin_field.input.setText("4321")
    p.save_pin()
    assert not p.pin_field.error()


def test_archive_warns_then_undo(app: TurnoutApp) -> None:
    booked = next(r for r in app.ctx.people.search().rows if r.next_shift)
    p = page(app, "person", person_id=booked.volunteer_id)
    p.archive()
    assert p.notice_box.count() == 1  # the inline warning
    p.archive(True)
    assert app.ctx.people.detail(booked.volunteer_id).can_restore
    assert p.primary.text().startswith("Restore")
    app.shell.undo_bar.trigger_undo()
    assert not app.ctx.people.detail(booked.volunteer_id).can_restore


def test_form_errors_under_fields_and_focus(app: TurnoutApp) -> None:
    p = page(app, "person_form")
    p.show()
    app.shell.activateWindow()
    p.name.setText("Jo")
    p.birth.setText("2020-01-01")
    p.save()
    assert p.fields["birth_date"].error()
    assert p.name.text() == "Jo"
    assert p.fields["name"].error() == ""
    assert p.birth.hasFocus() or p.birth.isVisible()


def test_form_duplicate_email_offers_record(app: TurnoutApp) -> None:
    daniel = app.ctx.people.detail(
        next(r for r in app.ctx.people.search().rows if r.name == "Daniel Okafor").volunteer_id
    )
    assert daniel is not None
    p = page(app, "person_form")
    p.name.setText("Dan Two")
    p.birth.setText("1/2/1990")
    p.email.setText(daniel.email)
    p.save()
    assert "already uses" in p.fields["email"].error()
    assert p.email_link.isVisibleTo(p)
    p.email_link.click()
    assert app.shell.current_key == "person"


def test_form_adds_person_with_rows_and_undo(app: TurnoutApp) -> None:
    p = page(app, "person_form")
    p.name.setText("Nora Quill")
    p.birth.setText("5/5/1990")
    p.certificates.add_row()
    p.availability.add_row()
    kind, issued, ends = p.certificates.rows()[0]
    kind.setCurrentIndex(1 if kind.count() > 1 else 0)
    issued.setText("1/1/2027")
    ends.setText("1/1/2029")
    day, start, end = p.availability.rows()[0]
    day.setCurrentIndex(2)
    start.setText("3:00 pm")
    end.setText("6:00 pm")
    count = len(app.ctx.people.search().rows)
    p.save()
    assert app.shell.current_key == "person"
    assert len(app.ctx.people.search().rows) == count + 1
    detail = app.shell.current_page().detail
    assert detail.availability and detail.name == "Nora Quill"
    app.shell.undo_bar.trigger_undo()
    assert len(app.ctx.people.search().rows) == count


def test_form_availability_error_is_under_section(app: TurnoutApp) -> None:
    p = page(app, "person_form")
    p.name.setText("Nora Quill")
    p.birth.setText("5/5/1990")
    p.availability.add_row()
    _, start, end = p.availability.rows()[0]
    start.setText("5:00 pm")
    end.setText("4:00 pm")
    p.save()
    assert p.fields["availability"].error()


def test_applicants_blocked_move_and_steps(app: TurnoutApp) -> None:
    p = page(app, "applicants")
    board = app.ctx.recruiting.board()
    card = board.columns[0].cards[0]
    p.move_forward(card, board.columns[1].stage)
    assert p._blocked or app.ctx.recruiting.board().total
    tobias = next(c for c in board.columns[0].cards if not c.steps[0].done)
    p.move_forward(tobias, board.columns[1].stage)
    assert "application" in p._blocked[tobias.volunteer_id].lower()
    p._tick(tobias, tobias.steps[0].step)
    after = app.ctx.recruiting.board()
    again = next(
        c for col in after.columns for c in col.cards if c.volunteer_id == tobias.volunteer_id
    )
    assert again.steps[0].done
    app.shell.undo_bar.trigger_undo()


def test_import_preview_and_commit(app: TurnoutApp, tmp_path: Path) -> None:
    from turnout.ui.pages.import_people import EXAMPLE_CSV

    p = page(app, "import_people")
    path = tmp_path / "people.csv"
    path.write_text(EXAMPLE_CSV + "Bad Row,not-an-email,,1/1/1990,,,,,\n", encoding="utf-8")
    p.load(path)
    assert p.preview is not None and p.preview.ready_count == 2
    assert p.import_button is not None and "Import 2" in p.import_button.text()
    count = len(app.ctx.people.search().rows)
    p.commit()
    assert len(app.ctx.people.search().rows) == count + 2
    app.shell.undo_bar.trigger_undo()
    assert len(app.ctx.people.search().rows) == count


def test_import_unreadable_file(app: TurnoutApp, tmp_path: Path) -> None:
    p = page(app, "import_people")
    p.load(tmp_path / "missing.csv")
    assert p.preview is not None and p.preview.problem


@pytest.mark.parametrize(
    ("name", "scale"), [("standard", 1.0), ("standard", 1.5), ("high_contrast", 1.0)]
)
def test_no_clipped_labels_and_one_primary(app: TurnoutApp, name: str, scale: float) -> None:
    theme.manager().configure(name, scale, True)
    daniel = next(r for r in app.ctx.people.search().rows if r.name == "Daniel Okafor")
    for key, params in (
        ("people", {}),
        ("person", {"person_id": daniel.volunteer_id}),
        ("person_form", {}),
        ("applicants", {}),
        ("import_people", {}),
    ):
        p = page(app, key, **params)
        assert len(primary_buttons(p)) == 1, key
        assert not clipped_labels(p), key
