#!/bin/bash
# Builds the Turnout app for this Mac (or Linux) into packaging/dist/Turnout.
# Needs Python 3.11 or newer and the internet once (to install the build tools).
cd "$(dirname "$0")/.." || exit 1

fail() {
    echo
    echo "$1"
    read -r -p "Press Return to close this window. " _
    exit 1
}

[ -x ".venv/bin/python" ] || {
    for candidate in python3.13 python3.12 python3.11 python3; do
        if command -v "$candidate" >/dev/null 2>&1 &&
            "$candidate" -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >/dev/null 2>&1; then
            "$candidate" -m venv .venv && break
        fi
    done
}
[ -x ".venv/bin/python" ] || fail "Turnout needs Python 3.11 or newer to build. Install it from https://www.python.org/downloads/ ."

.venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt pyinstaller==6.22.3 ||
    fail "Could not install the build tools. Check the internet connection."
.venv/bin/python packaging/make_icon.py || fail "Could not draw the icon."
.venv/bin/python -m PyInstaller packaging/turnout.spec --noconfirm --clean \
    --distpath packaging/dist --workpath packaging/build || fail "The build failed. The message above says why."

if [ -d "packaging/dist/Turnout.app" ]; then
    APP_BIN="packaging/dist/Turnout.app/Contents/MacOS/Turnout"
else
    APP_BIN="packaging/dist/Turnout/Turnout"
fi
echo "Checking the built app..."
"$APP_BIN" --self-check || fail "The built app did not pass its own check."
echo
echo "Done. The app is in packaging/dist. Copy that folder to any computer; no Python is needed there."
