"""Run Turnout with `python -m turnout`."""

from __future__ import annotations

import sys

from turnout.ui.app import main

if __name__ == "__main__":
    sys.exit(main(sys.argv))
