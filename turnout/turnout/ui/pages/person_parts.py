"""Sections of a person's page: facts, certificates, coming shifts, history and changes."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from turnout.services.people_views import (
    CertificateView,
    ChangeView,
    HistoryRow,
    PersonDetail,
    UpcomingRow,
)
from turnout.ui import theme
from turnout.ui.pages.people_parts import Rule, first_name
from turnout.ui.widgets import Button, Column, DataTable, Label, ProgressBar


def facts_grid(rows: Sequence[tuple[str, str]]) -> QWidget:
    """Label and value pairs. Missing values say "Not given" so nothing looks forgotten."""
    t = theme.current()
    holder = QWidget()
    grid = QGridLayout(holder)
    grid.setContentsMargins(0, 0, 0, 0)
    grid.setHorizontalSpacing(t.space(5))
    grid.setVerticalSpacing(t.space(1.5))
    for i, (label, value) in enumerate(rows):
        key = Label(label, "body", "quiet")
        key.setMinimumWidth(t.s(150))
        grid.addWidget(key, i, 0, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(
            Label(value or "Not given", "body", None if value else "quiet", wrap=True), i, 1
        )
    grid.setColumnStretch(1, 1)
    return holder


def contact_rows(d: PersonDetail) -> list[tuple[str, str]]:
    """The contact facts in the order a coordinator looks for them."""
    emergency = ", ".join(x for x in (d.emergency_name, d.emergency_phone) if x)
    return [
        ("Email", d.email),
        ("Phone", d.phone),
        ("Birth date", f"{d.birth_date}, age {d.age}" if d.birth_date else ""),
        ("Area", d.area),
        ("Emergency contact", emergency),
    ]


def hours_block(d: PersonDetail, reliability_points: int) -> QWidget:
    """Hours served, the goal bar and what the reliability sentence means."""
    t = theme.current()
    holder = QWidget()
    column = QVBoxLayout(holder)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(t.space(2))
    top = QHBoxLayout()
    top.setSpacing(t.space(6))
    top.addWidget(_number(d.hours_label.removesuffix(" hours"), "hours served"))
    top.addWidget(_number(str(d.attended), "shifts attended"))
    top.addWidget(_number(str(d.no_shows), "missed without notice"))
    top.addStretch(1)
    column.addLayout(top)
    if d.goal_hours:
        bar = ProgressBar("Hours toward goal")
        spoken = f"{d.hours_label} of {d.goal_hours:g} hours"
        bar.set_progress(d.hours, d.goal_hours, spoken)
        column.addWidget(bar)
        column.addWidget(Label(f"{spoken} toward the goal.", "small", "quiet"))
    column.addWidget(
        Label(
            f"{d.reliability_label}. Reliability compares shifts attended with shifts missed "
            f"without notice. It is worth up to {reliability_points} of 100 points when "
            "Who to ask ranks people.",
            "body",
            wrap=True,
        )
    )
    return holder


def _number(value: str, caption: str) -> QWidget:
    holder = QWidget()
    column = QVBoxLayout(holder)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(0)
    column.addWidget(Label(value, "key_number"))
    column.addWidget(Label(caption, "small", "quiet"))
    holder.setAccessibleName(f"{value} {caption}")
    return holder


def certificate_rows(certificates: Sequence[CertificateView]) -> list[QWidget]:
    """One line per certificate with its state in words (valid, ends soon, expired)."""
    out: list[QWidget] = []
    for c in certificates:
        holder = QWidget()
        column = QVBoxLayout(holder)
        column.setContentsMargins(0, 0, 0, theme.current().space(1))
        column.setSpacing(0)
        column.addWidget(Label(c.type, "body_strong", wrap=True))
        tone = "red" if c.expired or c.expiring else None
        column.addWidget(Label(c.status_label, "body_strong" if tone else "body", tone, wrap=True))
        column.addWidget(
            Label(f"Issued {c.issued_label}. Ends {c.expires_label}.", "small", "quiet")
        )
        holder.setAccessibleName(f"{c.type}: {c.status_label}. Issued {c.issued_label}.")
        out.append(holder)
    return out


def upcoming_rows(
    person_name: str, rows: Sequence[UpcomingRow], on_remove: Callable[[UpcomingRow], None]
) -> list[QWidget]:
    """Coming shifts, each with a button that names what it does."""
    t = theme.current()
    out: list[QWidget] = []
    for r in rows:
        if out:
            out.append(Rule())
        holder = QWidget()
        column = QVBoxLayout(holder)
        column.setContentsMargins(0, t.space(1), 0, t.space(1))
        column.setSpacing(0)
        column.addWidget(Label(r.title, "body_strong", wrap=True))
        column.addWidget(Label(f"{r.role_name} at {r.place}", "small", wrap=True))
        column.addWidget(Label(r.when, "small", "quiet", wrap=True))
        if r.can_cancel:
            remove = Button(f"Remove {first_name(person_name)} from {r.title}", "danger")
            remove.clicked.connect(lambda _=False, row=r: on_remove(row))
            column.addSpacing(t.space(2))
            column.addWidget(remove, 0, Qt.AlignmentFlag.AlignLeft)
        out.append(holder)
    return out


def history_table(rows: Sequence[HistoryRow]) -> DataTable:
    """Past shifts and what happened."""
    table = DataTable(
        [
            Column("When", stretch=True),
            Column("Shift"),
            Column("Role"),
            Column("Result"),
            Column("Hours"),
        ],
        "Shift history",
    )
    table.set_rows([(r.when, r.title, r.role_name, r.status_label, r.hours_label) for r in rows])
    return table


def changes_table(rows: Sequence[ChangeView]) -> DataTable:
    """Who changed this record and what they changed."""
    table = DataTable(
        [Column("When"), Column("Who"), Column("Change", stretch=True)], "Change history"
    )
    table.set_rows([(r.when, r.actor, r.summary) for r in rows])
    return table
