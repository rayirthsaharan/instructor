"""Ask's link to Reports opens Reports with the answer's own choices (dates and grouping)."""

from __future__ import annotations

from turnout.ui.app import TurnoutApp
from turnout.ui.widgets import Button


def test_hours_by_program_link_opens_reports_with_that_spec(app: TurnoutApp) -> None:
    question = "hours by program last quarter"
    app.shell.open_ask(question)
    app.shell.ask.submitted.emit(question)
    answer = app._ask.answer  # type: ignore[attr-defined]
    assert answer.understood and answer.target is not None and answer.target.report is not None
    holder = app.shell.ask._scroll.widget()
    link = next(b for b in holder.findChildren(Button) if b.text() == answer.target.label)
    link.click()
    assert app.shell.current_key == "reports"
    shown = app.shell._pages["reports"]._spec()
    wanted = answer.target.report
    assert (shown.start, shown.end, shown.group_by) == (wanted.start, wanted.end, wanted.group_by)
