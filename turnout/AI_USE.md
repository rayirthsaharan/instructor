# How AI was used on this project

**Short version.** The plan, the design, the code, the tests and the documents in this project were
generated with Claude, an AI model from Anthropic, working through a tool called Claude Code. It
did this at the team's direction. That is not the team's own work until the team has read it,
changed it and can explain it, and this file is where the team records that.

## What the AI did

| Area | What was produced with AI |
| --- | --- |
| Plan | The application plan: features, rating-sheet mapping, screens, data design, schedule |
| Design | The visual system, screen mockups and user flows |
| Code | Everything under `turnout/`: rules (`domain/`), saving (`storage/`), actions (`services/`), screens (`ui/`), help text (`help/`), sample data (`demo/`) |
| Tests | Everything under `tests/` |
| Documents | `README.md`, `CREDITS.md`, `docs/CODE_TOUR.md`, `docs/TESTING.md`, this file, and the build scripts |

No AI model runs inside Turnout. The app has no network code. "Ask" is a set of plain rules in
Python (`turnout/domain/questions.py`), so what it does today it will do tomorrow, offline, and
the team can read every line of it.

## What the competition rules say

FBLA's *2025-26 National Competitive Events Operations Manual*, section 3.1, allows AI tools
unless an event's guidelines list them as not allowed. It says AI output is not the team's own
work, it must be credited and cited, and the competitor must be able to explain it. Turnout meets
that by crediting AI here and in the README, and by the self-test in `docs/CODE_TOUR.md`.

**Check the 2026-27 edition of the manual, and the event's current guidelines, and ask your
adviser.** This file was written from the 2025-26 manual. The rules may have changed, and the
adviser makes the final call on what is acceptable for your chapter.

## What the team must do

1. Read every file you will talk about. `docs/CODE_TOUR.md` gives a reading order.
2. Run it, break it on purpose (the "try these changes" list in the tour), and fix it.
3. Be able to answer the 15 questions in `docs/CODE_TOUR.md` without looking.
4. Say plainly, when a judge asks, which parts were generated with AI.
5. Fill in the log below as you go. Dated, honest entries are worth more than a long list.

## Team log (to be completed by the team)

| Date | Who | What I reviewed | What I changed | What I can now explain |
| --- | --- | --- | --- | --- |
| ____-__-__ | | | | |
| ____-__-__ | | | | |
| ____-__-__ | | | | |
| ____-__-__ | | | | |
| ____-__-__ | | | | |
| ____-__-__ | | | | |

Team: ______________________  School: ______________________  Adviser: ______________________
