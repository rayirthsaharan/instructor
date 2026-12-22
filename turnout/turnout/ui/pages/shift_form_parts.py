"""RoleRow: one kind of place on the shift form (role, people needed, age, certificate, skills)."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from turnout.domain.constants import MAX_NEEDED, MIN_NEEDED
from turnout.domain.shift_rules import RoleDraft
from turnout.ui import theme
from turnout.ui.widgets import (
    Button,
    ChipSelect,
    ComboBox,
    Field,
    NumberInput,
    TextInput,
)

NONE = "None"


class RoleRow(QWidget):
    """One kind of place on the shift: role, people needed, minimum age, certificate, skills."""

    def __init__(self, index: int, certificates: list[str], skills: list[str]) -> None:
        super().__init__()
        self.index = index
        t = theme.current()
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(t.space(3))
        top = QHBoxLayout()
        top.setSpacing(t.space(3.5))
        self.role_input = TextInput("For example Driver")
        self.needed_input = NumberInput(MIN_NEEDED, MAX_NEEDED, 1)
        self.age_input = NumberInput(0, 99, 0)
        self.cert_input = ComboBox([NONE, *certificates])
        self.role = Field("Role", self.role_input)
        self.needed = Field("People needed", self.needed_input)
        self.age = Field("Minimum age", self.age_input)
        self.age_input.setAccessibleDescription("Use 0 for no minimum age.")
        self.cert = Field("Certificate required", self.cert_input, optional=True)
        top.addWidget(self.role, 3)
        top.addWidget(self.needed, 2)
        top.addWidget(self.age, 2)
        column.addLayout(top)
        column.addWidget(self.cert)
        self.skill_choices = ChipSelect([(name, name) for name in skills])
        self.skill_choices.setAccessibleName("Skills needed")
        self.skills_field = Field("Skills needed", self.skill_choices, optional=True)
        self.skills_field.setVisible(bool(skills))
        column.addWidget(self.skills_field)
        self.remove_button = Button("Remove this role", "link")
        column.addWidget(self.remove_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.remove_button.hide()
        self.fields = {
            f"roles.{index}.name": self.role,
            f"roles.{index}.needed": self.needed,
            f"roles.{index}.min_age": self.age,
        }

    def draft(self) -> RoleDraft:
        """What is typed, as text for the service to check."""
        cert = self.cert_input.currentText()
        return RoleDraft(
            self.role.text(),
            str(self.needed_input.value()),
            str(self.age_input.value()),
            "" if cert == NONE else cert,
            tuple(self.skill_choices.selected()),
        )

    def set_draft(self, role: RoleDraft) -> None:
        """Fill the row from an existing shift."""
        self.role_input.setText(role.name)
        self.needed_input.setValue(int(role.needed or 1))
        self.age_input.setValue(int(role.min_age or 0))
        at = self.cert_input.findText(role.certificate_type or NONE)
        self.cert_input.setCurrentIndex(max(0, at))
        self.skill_choices.set_selected(list(role.required_skills))

    def watch(self, callback: Any) -> None:
        """Call ``callback(key)`` when any part of the row changes."""
        self.role_input.textEdited.connect(lambda _t: callback(f"roles.{self.index}.name"))
        self.needed_input.valueChanged.connect(lambda _v: callback(f"roles.{self.index}.needed"))
        self.age_input.valueChanged.connect(lambda _v: callback(f"roles.{self.index}.min_age"))
        self.cert_input.currentIndexChanged.connect(lambda _i: callback("roles"))
        self.skill_choices.changed.connect(lambda: callback("roles"))
