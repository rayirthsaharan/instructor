"""Run Turnout with `python -m turnout`."""

from __future__ import annotations

import sys

if __name__ == "__main__":
    if "--self-check" in sys.argv:  # a hidden flag used by the build scripts
        from turnout.selfcheck import run

        sys.exit(run())
    from turnout.ui.app import main

    sys.exit(main(sys.argv))
