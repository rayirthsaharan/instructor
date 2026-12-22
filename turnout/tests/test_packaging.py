"""The start scripts, pinned requirements and `--self-check` that students and judges rely on."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_requirements_are_pinned_exactly() -> None:
    for name in ("requirements.txt", "requirements-dev.txt"):
        for line in (ROOT / name).read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith(("#", "-r")):
                assert re.fullmatch(r"[A-Za-z0-9_.\-]+==[0-9][0-9A-Za-z.\-]*", line), line


def test_start_scripts_exist_and_check_the_python_version() -> None:
    bat = (ROOT / "run.bat").read_bytes()
    assert b"\r\n" in bat  # Windows batch files need CRLF line endings
    for script in ("run.bat", "run.command", "packaging/build.bat", "packaging/build.command"):
        text = (ROOT / script).read_text(encoding="utf-8")
        assert "3, 11" in text and "python.org" in text, script
    assert os.access(ROOT / "run.command", os.X_OK) or sys.platform == "win32"
    assert os.access(ROOT / "packaging" / "build.command", os.X_OK) or sys.platform == "win32"


def test_icons_exist() -> None:
    folder = ROOT / "packaging"
    assert (folder / "icon.ico").read_bytes()[:4] == b"\x00\x00\x01\x00"
    assert (folder / "icon.icns").read_bytes()[:4] == b"icns"
    assert (folder / "icon.png").read_bytes()[:4] == b"\x89PNG"


def test_self_check_opens_the_sample_and_builds_every_screen(tmp_path: Path) -> None:
    env = {**os.environ, "QT_QPA_PLATFORM": "offscreen", "TURNOUT_HOME": str(tmp_path)}
    done = subprocess.run(
        [sys.executable, "-m", "turnout", "--self-check"],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert done.returncode == 0, done.stdout + done.stderr
    assert "Self-check passed" in done.stdout
    assert not list(tmp_path.iterdir())  # it worked in its own temporary folder
