"""Test helper: a TurnoutApp on a private copy of the sample data, signed in as the coordinator."""

from __future__ import annotations

from turnout.services.app import AppContext
from turnout.ui.app import TurnoutApp


def coordinator_app(ctx: AppContext, password: str = "riverbend") -> TurnoutApp:
    """Open the app on ``ctx`` and sign in as Rosa Delgado."""
    app = TurnoutApp(ctx, ctx.paths)
    session = ctx.accounts.sign_in_coordinator("Rosa Delgado", password).value
    assert session is not None
    app.sign_in(session)
    app.shell.resize(1024, 680)
    return app
