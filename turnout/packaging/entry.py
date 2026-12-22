"""The file PyInstaller starts. It does what `python -m turnout` does."""

import sys

if "--self-check" in sys.argv:  # a hidden flag used by the build scripts
    from turnout.selfcheck import run

    sys.exit(run())

from turnout.ui.app import main

sys.exit(main(sys.argv))
