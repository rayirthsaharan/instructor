"""Builds the application style sheet from a Theme.

Qt widgets that Turnout does not paint itself (scrollbars, popups, tooltips, menus,
calendars) are styled here so the platform look never shows through. Borders of inputs
and buttons, and all focus rings, are painted by the widgets, not by this sheet.
"""

from __future__ import annotations

from turnout.ui.theme import Theme


def _font(theme: Theme, role: str) -> str:
    return f"font-size: {theme.px(role)}px; font-weight: {theme.weight(role)};"


def _labels(t: Theme) -> str:
    return f"""
QLabel {{ background: transparent; color: {t.hex("ink")}; }}
QLabel[tone="quiet"] {{ color: {t.hex("quiet")}; }}
QLabel[tone="red"] {{ color: {t.hex("red")}; }}
QLabel[tone="green"] {{ color: {t.hex("green")}; }}
QLabel[tone="blue"] {{ color: {t.hex("blue")}; }}
QLabel[tone="white"] {{ color: {t.hex("surface")}; }}
QLabel[tone="nav"] {{ color: {t.hex("nav_quiet")}; }}
QLabel[tag] {{ min-height: {t.line_height("small_strong")}px;
    padding: {t.space(0.5)}px {t.space(2.25)}px;
    border-radius: {t.radius_tag}px; }}
QLabel[tag="open"] {{ background: {t.hex("high_vis")}; color: {t.hex("ink")};
    {"border: 2px solid " + t.hex("ink") + ";" if t.high_contrast else ""} }}
QLabel[tag="covered"] {{ color: {t.hex("green")}; padding: 0; }}
QLabel[tag="muted"] {{ color: {t.hex("quiet")}; padding: 0; }}
"""


def _buttons(t: Theme) -> str:
    ink, white = t.hex("ink"), t.hex("surface")
    base = (
        f"border-radius: {t.radius}px; padding: 0 {t.space(3.5)}px;"
        f"min-height: {t.control_h - 4}px;"
        f"{_font(t, 'button')}"
    )
    return f"""
QPushButton {{ {base} border: 2px solid {ink}; background: {white}; color: {ink}; }}
QPushButton:hover {{ background: {t.hex("ground")}; }}
QPushButton:pressed {{ background: {t.hex("line")}; }}
QPushButton[variant="primary"] {{ background: {ink}; color: {white}; }}
QPushButton[variant="primary"]:hover {{ background: {t.hex("ink_hover")}; }}
QPushButton[variant="primary"]:pressed {{ background: {t.hex("quiet")}; }}
QPushButton[variant="danger"] {{ border-color: {t.hex("red")}; color: {t.hex("red")}; }}
QPushButton[variant="link"] {{ border: none; background: transparent; color: {t.hex("blue")};
    padding: 0; min-height: {t.s(24)}px; min-width: {t.s(24)}px; text-decoration: underline; }}
QPushButton[variant="link"]:hover {{ background: transparent; }}
QPushButton[variant="linkdark"] {{ border: none; background: transparent; color: {white};
    padding: 0; min-height: {t.s(24)}px; min-width: {t.s(24)}px; text-decoration: underline; }}
QPushButton[variant="linkdark"]:hover {{ background: transparent; }}
QPushButton[kiosk="true"] {{ min-height: {t.kiosk_h - 4}px; {_font(t, "kiosk_button")} }}
QPushButton[variant="inverse"] {{ background: transparent; color: {white}; border-color: {white}; }}
QPushButton[variant="inverse"]:hover {{ background: {t.hex("ink_hover")}; }}
QPushButton:disabled {{ background: {t.hex("disabled_bg")}; color: {t.hex("disabled_text")};
    border-color: {t.hex("line")}; }}
QPushButton[variant="link"]:disabled, QPushButton[variant="linkdark"]:disabled {{
    background: transparent; border: none; }}
"""


def _inputs(t: Theme) -> str:
    ink, white = t.hex("ink"), t.hex("surface")
    arrow_room = t.space(9)
    field = (
        f"background: {white}; color: {ink}; border: none; border-radius: {t.radius}px;"
        f"min-height: {t.control_h}px; padding: 0 {t.space(3)}px; {_font(t, 'body')}"
        f"selection-background-color: {t.hex('blue')}; selection-color: {white};"
    )
    off = f"background: {t.hex('disabled_bg')}; color: {t.hex('disabled_text')};"
    return f"""
QLineEdit, QAbstractSpinBox {{ {field} }}
QLineEdit {{ placeholder-text-color: {t.hex("quiet")}; }}
QLineEdit:disabled, QAbstractSpinBox:disabled, QComboBox:disabled {{ {off} }}
QAbstractSpinBox QLineEdit {{ background: transparent; padding: 0; min-height: 0; }}
QComboBox {{ {field} padding-right: {arrow_room}px; combobox-popup: 0; }}
QComboBox::drop-down {{ border: none; width: {arrow_room}px; subcontrol-origin: padding;
    subcontrol-position: center right; }}
QComboBox::down-arrow {{ image: none; }}
QDateEdit::drop-down, QTimeEdit::drop-down {{ border: none; width: {arrow_room}px; }}
QDateEdit::down-arrow {{ image: none; }}
QComboBox QAbstractItemView {{ background: {white}; color: {ink}; border: 2px solid {ink};
    border-radius: {t.radius}px; padding: {t.space(1)}px; outline: 0;
    selection-background-color: {t.hex("ground")}; selection-color: {ink}; }}
QComboBox QAbstractItemView::item {{ min-height: {t.control_h - 6}px; padding: 0 {t.space(2)}px;
    border-radius: {t.radius_tag}px; }}
QComboBox QAbstractItemView::item:selected {{ background: {t.hex("ground")}; color: {ink}; }}
QTextEdit, QPlainTextEdit {{ background: {white}; color: {ink};
    border: {t.frame}px solid {t.hex("quiet")}; border-radius: {t.radius}px;
    padding: {t.space(2)}px; selection-background-color: {t.hex("blue")};
    selection-color: {white}; }}
QCalendarWidget {{ background: {white}; }}
QCalendarWidget QWidget#qt_calendar_navigationbar {{ background: {ink}; }}
QCalendarWidget QToolButton {{ color: {white}; background: transparent; border: none;
    padding: {t.space(1)}px {t.space(2)}px; border-radius: {t.radius_tag}px;
    {_font(t, "small_strong")} }}
QCalendarWidget QToolButton:hover, QCalendarWidget QToolButton:focus {{
    background: {t.hex("ink_hover")}; }}
QCalendarWidget QToolButton::menu-indicator {{ image: none; width: 0; }}
QCalendarWidget QMenu {{ background: {white}; color: {ink}; }}
QCalendarWidget QSpinBox {{ min-height: 0; border: none; background: {white}; }}
QCalendarWidget QAbstractItemView:enabled {{ color: {ink}; background: {white};
    selection-background-color: {ink}; selection-color: {white}; outline: 0; }}
QCalendarWidget QAbstractItemView:disabled {{ color: {t.hex("disabled_text")}; }}
"""


def _chrome(t: Theme) -> str:
    ink, white = t.hex("ink"), t.hex("surface")
    quiet = t.color("quiet")
    # a soft tint of the quiet color (3.4:1 on white); full ink on hover; solid in high contrast
    handle = (
        t.hex("ink")
        if t.high_contrast
        else f"rgba({quiet.red()}, {quiet.green()}, {quiet.blue()}, 70%)"
    )
    return f"""
QToolTip {{ background: {ink}; color: {white}; border: 2px solid {white};
    padding: {t.space(1)}px {t.space(2)}px; {_font(t, "small")} }}
QScrollBar:vertical {{ background: transparent; width: {t.space(2.5)}px; margin: 0; }}
QScrollBar:horizontal {{ background: transparent; height: {t.space(2.5)}px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {handle}; border-radius: {t.space(1)}px;
    min-height: {t.space(8)}px; margin: {t.space(0.25)}px; }}
QScrollBar::handle:horizontal {{ background: {handle}; border-radius: {t.space(1)}px;
    min-width: {t.space(8)}px; margin: {t.space(0.25)}px; }}
QScrollBar::handle:hover {{ background: {ink}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; background: none; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
QMenu {{ background: {white}; color: {ink}; border: 2px solid {ink};
    border-radius: {t.radius}px; padding: {t.space(1)}px; {_font(t, "body")} }}
QMenu::item {{ padding: {t.space(2)}px {t.space(4)}px; border-radius: {t.radius_tag}px; }}
QMenu::item:selected {{ background: {t.hex("ground")}; color: {ink}; }}
QMenu::item:disabled {{ color: {t.hex("disabled_text")}; }}
QMenu::separator {{ height: 1px; background: {t.hex("line")}; margin: {t.space(1)}px 0; }}
QAbstractItemView {{ outline: 0; background: {white}; color: {ink}; }}
QDialog, QMessageBox {{ background: {white}; }}
QMessageBox QLabel {{ color: {ink}; }}
QScrollArea {{ background: transparent; border: none; }}
QLineEdit#askinput {{ {_font(t, "h2")} font-weight: 400; border-radius: 0; background: transparent;
    min-height: {t.s(56)}px; padding: 0 {t.space(4.5)}px; }}
QFrame#askpanel {{ background: {t.hex("surface")}; border: 2px solid {t.hex("ink")};
    border-radius: {t.radius_card}px; }}
QWidget#scrollholder, QWidget#askresults {{ background: {t.hex("surface")}; }}
QProgressBar {{ background: {t.hex("track_strong")}; border: none; border-radius: 3px;
    min-height: {t.s(12)}px; max-height: {t.s(12)}px; }}
QProgressBar::chunk {{ background: {t.hex("blue")}; border-radius: 3px; }}
QFrame#page {{ background: {white}; }}
"""


def build_qss(theme: Theme) -> str:
    """Return the full application style sheet for ``theme``."""
    return (
        f"QWidget {{ color: {theme.hex('ink')}; }}\n"
        + _labels(theme)
        + _buttons(theme)
        + _inputs(theme)
        + _chrome(theme)
    )
