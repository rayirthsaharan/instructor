#!/bin/bash
# Starts Turnout on a Mac (or Linux). Double-click this file in Finder.
# The first run sets up a private Python environment (.venv) and needs the internet once.
# After that it starts without the internet.
cd "$(dirname "$0")" || exit 1

fail() {
    echo
    echo "$1"
    echo
    read -r -p "Press Return to close this window. " _
    exit 1
}

if [ ! -x ".venv/bin/python" ]; then
    PYTHON_CMD=""
    for candidate in python3.14 python3.13 python3.12 python3.11 python3 python; do
        if command -v "$candidate" >/dev/null 2>&1 &&
            "$candidate" -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >/dev/null 2>&1; then
            PYTHON_CMD="$candidate"
            break
        fi
    done
    [ -n "$PYTHON_CMD" ] || fail "Turnout needs Python 3.11 or newer, and this Mac does not have it.
Install it from https://www.python.org/downloads/ and double-click run.command again.
If Python is installed but older than 3.11, install the newer version the same way."
    echo "Setting up Turnout for the first time. This takes a minute or two."
    "$PYTHON_CMD" -m venv .venv || fail "Could not create the .venv folder. Check that this folder can be written to."
fi

if ! .venv/bin/python -c "import PySide6.QtWidgets" >/dev/null 2>&1; then
    echo "Installing the Qt library. This needs the internet once."
    .venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt ||
        fail "The Qt library could not be installed. Check the internet connection and try again."
fi

.venv/bin/python -m turnout "$@"
status=$?
if [ $status -ne 0 ]; then
    fail "Turnout stopped with an error. The message above says why."
fi
