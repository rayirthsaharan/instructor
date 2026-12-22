"""Ask: lists kept by the app (counts, applicants, certificates, at-risk) and orders.

An order ("book Daniel for Saturday", "delete Daniel") is never carried out: Ask only looks
things up, so it says so and links to the screen where that is done (ACTION_SCREENS).
"""

from __future__ import annotations

from turnout.domain.formatting import format_date, plural
from turnout.domain.models import VolunteerStatus
from turnout.domain.questions import Reading
from turnout.services.ask_context import AskContext, Reply
from turnout.services.ask_views import AnswerRow, Target
from turnout.services.volunteer_views import Session

# Where each kind of order is done: (coordinator screen, label), (volunteer screen, label).
ACTION_SCREENS = {
    "book": (("coverage", "Open Coverage"), ("find_a_shift", "Open Find a shift")),
    "cancel": (("coverage", "Open Coverage"), ("my_schedule", "Open My schedule")),
    "remove": (("people", "Open People"), None),
    "add": (("people", "Open People"), None),
    "edit": (("people", "Open People"), None),
    "close": (("coverage", "Open Coverage"), None),
    "import": (("people", "Open People"), None),
    "export": (("reports", "Open Reports"), ("my_hours", "Open My hours")),
    "backup": (("settings", "Open Settings"), None),
    "message": (("people", "Open People"), None),
    "approve": (("people", "Open applicants"), None),
    "undo": (None, None),
}
# Words that move an order to another screen: "add a shift" is done in Coverage, not People.
_SHIFT_WORDS = {"shift", "shifts", "Shift", "Shifts"}


def action(ask: AskContext, r: Reading, s: Session) -> Reply:
    """An order: say that Ask only looks things up, and where it is done."""
    coordinator, volunteer = ACTION_SCREENS.get(r.action, (None, None))
    if r.action in ("add", "edit", "remove") and (
        _SHIFT_WORDS & set(r.rest) or any(e.kind == "shift" for e in r.entities)
    ):
        coordinator = ("coverage", "Open Coverage")
    if r.action == "undo":
        return ("Ask only looks things up. To undo a change, press Undo on the bar that appears "
                "for 10 seconds after it, or press Ctrl+Z.", [], None)  # fmt: skip
    place = coordinator if s.is_coordinator else volunteer
    if place is None:
        return "Ask only looks things up, and that is not something you can do here.", [], None
    screen, label = place
    return (f"Ask only looks things up; it does not change anything. You can do that on "
            f"{label.removeprefix('Open ')}.", [], Target(screen, None, label))  # fmt: skip


def volunteer_count(ask: AskContext, r: Reading, s: Session) -> Reply:
    """How many volunteers there are."""
    people = ask.env.people.all()
    active = sum(1 for p in people if p.status is VolunteerStatus.ACTIVE)
    applicants = sum(1 for p in people if p.status is VolunteerStatus.APPLICANT)
    return (
        f"{plural(active, 'active volunteer') if active else 'No active volunteers'} and "
        f"{plural(applicants, 'applicant') if applicants else 'no applicants'} waiting.",
        [],
        Target("people", None, "Open People"),
    )


def applicants_waiting(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Applicants waiting."""
    cards = [c for col in ask.recruiting.board().columns for c in col.cards]
    rows = [AnswerRow(c.name, f"{c.stage.value.capitalize()}. {c.next_step}.",
                      Target("person", c.volunteer_id)) for c in cards]  # fmt: skip
    head = (
        f"{plural(len(rows), 'applicant')} {'is' if len(rows) == 1 else 'are'} waiting."
        if rows
        else "No applicants are waiting."
    )
    return head, rows, Target("people", None, "Open applicants")


def _noun(r: Reading) -> tuple[str, str]:
    """The certificate type asked about ("" for all), and the noun for the headline."""
    kind = next((e.value for e in r.entities if e.kind == "certificate"), "")
    what = f"{kind} certificate" if kind and "certificate" not in kind.lower() else kind
    return kind, what or "certificate"


def expiring_certificates(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Certificates ending in the next 30 days (of one type when the question names one)."""
    kind, noun = _noun(r)
    found = [e for e in ask.recruiting.expiring_certificates() if not kind or e.cert_type == kind]
    rows = [AnswerRow(f"{e.name}: {e.cert_type}", f"Ends {e.expires_label} "
                      f"({plural(e.days_left, 'day')})", Target("person", e.volunteer_id))
            for e in found]  # fmt: skip
    head = (
        f"{plural(len(rows), noun)} {'ends' if len(rows) == 1 else 'end'} in the next 30 days."
        if rows
        else f"No {noun}s end in the next 30 days."
    )
    return head, rows, Target("people", None, "Open People")


def expired_certificates(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Certificates of active people that have already ended and were not renewed."""
    kind, noun = _noun(r)
    today = ask.today()
    rows = []
    for p in ask.env.people.all():
        if p.status is not VolunteerStatus.ACTIVE:
            continue
        for c in p.certificates:
            if (kind and c.type != kind) or c.expires_on >= today:
                continue
            if not p.has_certificate(c.type, today):
                ended = f"Ended {format_date(c.expires_on)}"
                rows.append(AnswerRow(f"{p.name}: {c.type}", ended, Target("person", p.id)))
    one = len(rows) == 1
    head = (
        f"{plural(len(rows), noun)} {'has' if one else 'have'} expired and "
        f"{'was' if one else 'were'} not renewed."
        if rows
        else f"No {noun}s have expired."
    )
    return head, rows, Target("people", None, "Open People")


def at_risk(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Regulars who have gone quiet ("who hasn't come in a while", "who might quit")."""
    found = ask.recruiting.at_risk()
    rows = [AnswerRow(x.name, x.reason, Target("person", x.volunteer_id)) for x in found]
    head = (
        f"{plural(len(rows), 'regular volunteer')} {'has' if len(rows) == 1 else 'have'} gone "
        f"quiet."
        if rows
        else "No regular volunteers have gone quiet."
    )
    return head, rows, Target("people", None, "Open the at-risk list")
