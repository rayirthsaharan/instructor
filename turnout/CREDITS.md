# Credits

Turnout is built from the parts below. Versions and licenses were read from the installed packages
(`importlib.metadata`) on the machine that built this release, not typed from memory. The version
column is the one pinned in `requirements.txt` or `requirements-dev.txt`.

## What the app ships with

| Part | Version | License | Where it is used |
| --- | --- | --- | --- |
| Python (standard library: `sqlite3`, `hashlib` scrypt, `csv`, `dataclasses`, `difflib`) | 3.13 (3.11 or newer works) | PSF License 2.0 | Everything outside the screens |
| SQLite (inside Python's `sqlite3`) | 3.55.0 here | Public domain | The one data file per organization |
| Qt, through PySide6-Essentials | 6.12.1 | LGPL-3.0-only, or GPL-2.0-only, or GPL-3.0-only | Windows, widgets, painting, PDF writing |
| shiboken6 (installed with PySide6) | 6.12.1 | LGPL-3.0-only, or GPL-2.0-only, or GPL-3.0-only | Connects Python to Qt |
| Atkinson Hyperlegible Next (four weights) | 2.001 | SIL Open Font License 1.1 | The app's only typeface |

The font was designed by the Braille Institute for readers with low vision. Its license text is the
file `turnout/assets/fonts/OFL.txt`, and it is copied into every packaged build. Turnout uses Qt
unmodified. In the packaged app Qt stays as separate shared libraries next to the program, so
a person can replace them, which is what the LGPL asks. The packaged app also carries the package
metadata of PySide6 and shiboken6 (including their license files) in its `_internal` folder.

## Tools used to build and check it (not shipped in the app)

| Tool | Version | License | Used for |
| --- | --- | --- | --- |
| pytest | 9.2.0 | MIT | Running the tests |
| pytest-qt | 4.5.0 | MIT | Testing the screens |
| Hypothesis | 6.177.1 | MPL-2.0 | Property tests: no double booking, Kuhn against brute force |
| Ruff | 0.17.8 | MIT | Lint and format checks |
| mypy | 2.5.0 | MIT | Type checks |
| PyInstaller | 6.22.3 | GPL-2.0-or-later with an exception that allows packaging any program | Making the double-click app |

These install with them and have their own licenses: pluggy (MIT), iniconfig (MIT),
Pygments (BSD-2-Clause), packaging (Apache-2.0 or BSD-2-Clause), sortedcontainers (Apache-2.0),
pathspec (MPL-2.0), mypy_extensions (MIT), typing_extensions (PSF-2.0), librt (MIT),
altgraph (MIT), pyinstaller-hooks-contrib (Apache-2.0 and GPL-2.0 with the same exception),
setuptools (MIT).

## Data and facts

- **Value of a volunteer hour: $36.14.** This is the 2025 estimate from Independent Sector,
  *Value of Volunteer Time*: <https://independentsector.org/research/value-of-volunteer-time/>.
  Reports multiply attended hours by this number and say so in a footnote. It is a setting, so an
  organization can change it.
- **Sample organization, people and numbers are invented.** "Riverbend Community Services" and
  every name, email and phone number in the sample data are made up. Any match with a real
  person or group is by chance.
- **Competition rules.** FBLA, *2026-2027 Competitive Events Guidelines: Coding & Programming*, and
  the *National Competitive Events Operations Manual*, section 3.1 on AI (see `AI_USE.md`).

## Images

The app icon (`packaging/icon.png`, `.ico`, `.icns`) is drawn by `packaging/make_icon.py` from the
app's own colors. No stock images, icon packs or clip art are used anywhere.

## Fill in before you submit

- Team name: ______________________
- School: ______________________
- Members: ______________________
- Adviser: ______________________
