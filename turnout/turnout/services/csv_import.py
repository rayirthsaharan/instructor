"""Importing volunteers from a CSV file: a preview that shows every row's problems first."""

from __future__ import annotations

import csv
import io
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from turnout.domain.formatting import join_words, plural
from turnout.domain.issues import Issue, Kind, Level, error
from turnout.domain.models import ApplicantStage, VolunteerStatus
from turnout.domain.validation import (
    ParsedVolunteer,
    VolunteerContext,
    VolunteerDraft,
    validate_volunteer,
)
from turnout.services.env import Env
from turnout.services.results import Result, Undo, blocked, saved
from turnout.services.settings import SettingsService

MAX_ROWS = 5000
_ALIASES: dict[str, tuple[str, ...]] = {
    "name": ("name", "full name", "volunteer", "volunteer name"),
    "email": ("email", "e-mail", "email address"),
    "phone": ("phone", "phone number", "mobile", "cell"),
    "birth_date": ("birth date", "birthdate", "birth_date", "dob", "date of birth", "birthday"),
    "area": ("area", "neighborhood", "neighbourhood"),
    "emergency_name": ("emergency contact", "emergency name", "emergency contact name"),
    "emergency_phone": ("emergency phone", "emergency contact phone", "emergency number"),
    "skills": ("skills", "skill"),
    "interests": ("interests", "causes", "interest"),
}
_SPLIT = re.compile(r"[|;,]")


@dataclass(frozen=True)
class ImportRow:
    """One row of the file with what is wrong with it."""

    line: int  # The row number as a spreadsheet shows it (the header is row 1).
    values: tuple[tuple[str, str], ...]
    draft: VolunteerDraft
    issues: tuple[Issue, ...]
    ready: bool


@dataclass(frozen=True)
class ImportPreview:
    """What an import would do. If `problem` is set the file could not be read at all."""

    rows: tuple[ImportRow, ...]
    ready_count: int
    problem_lines: tuple[int, ...]
    summary: str  # "42 rows are ready. 3 need fixing: rows 7, 19 and 30."
    problem: str
    extra_columns: tuple[str, ...]
    left_out: int = 0  # rows past the 5,000 limit, never checked or imported


def _decode(raw: bytes) -> str:
    """Read bytes as UTF-8 (with or without a BOM), or as Windows-1252 from older Excel files."""
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        return raw.decode("cp1252", errors="replace")


def _delimiter(first_line: str) -> str:
    """Pick the delimiter Excel used: comma, semicolon or tab, whichever is most common."""
    counts = {d: first_line.count(d) for d in (",", ";", "\t")}
    best = max(counts, key=lambda d: counts[d])
    return best if counts[best] else ","


def _canonical(header: str) -> str | None:
    """Map a header to one of our column names, or None for extra columns."""
    cleaned = " ".join(header.strip().lower().replace("_", " ").split())
    for key, names in _ALIASES.items():
        if cleaned in {n.replace("_", " ") for n in names}:
            return key
    return None


def _list(text: str) -> tuple[str, ...]:
    """Split a cell holding several skills or interests."""
    return tuple(p.strip() for p in _SPLIT.split(text) if p.strip())


class CsvImportService:
    """Previews and imports volunteers from a CSV file."""

    def __init__(self, env: Env, settings: SettingsService) -> None:
        """Use the shared toolbox."""
        self.env = env
        self.settings = settings

    def preview_file(self, path: Path) -> ImportPreview:
        """Preview a file on disk."""
        try:
            return self.preview(path.read_bytes())
        except OSError:
            return ImportPreview((), 0, (), "", "That file could not be opened.", ())

    def preview(self, content: bytes | str) -> ImportPreview:
        """Check every row without saving anything."""
        text = content if isinstance(content, str) else _decode(content)
        text = text.lstrip("\ufeff")
        if not text.strip():
            return ImportPreview((), 0, (), "", "The file is empty.", ())
        reader = csv.reader(
            io.StringIO(text, newline=""), delimiter=_delimiter(text.splitlines()[0])
        )
        try:
            header = next(reader)
            columns = [_canonical(h) for h in header]
            body = list(reader)
        except csv.Error:
            return ImportPreview((), 0, (), "", "That file is not a readable CSV.", ())
        if "name" not in columns or "birth_date" not in columns:
            return ImportPreview(
                (),
                0,
                (),
                "",
                "The file needs a Name column and a Birth date column in its first row.",
                tuple(h for h, c in zip(header, columns, strict=False) if c is None),
            )  # fmt: skip
        extra = tuple(h for h, c in zip(header, columns, strict=False) if c is None and h.strip())
        ctx = VolunteerContext(
            self.env.clock.today(), self.settings.get().min_age, self.env.people.emails()
        )
        seen: dict[str, int] = {}
        rows: list[ImportRow] = []
        for offset, cells in enumerate(body[:MAX_ROWS], start=2):
            if not any(c.strip() for c in cells):
                continue
            values = {c: v.strip() for c, v in zip(columns, cells, strict=False) if c}
            rows.append(self._row(offset, values, ctx, seen))
        ready = sum(1 for r in rows if r.ready)
        bad = tuple(r.line for r in rows if not r.ready)
        left_out = max(0, len([c for c in body[MAX_ROWS:] if any(x.strip() for x in c)]))
        summary = _summary(ready, bad)
        if left_out:
            summary += (
                f" {plural(left_out, 'row')} past the first {MAX_ROWS:,} "
                f"{'was' if left_out == 1 else 'were'} left out. Split the file and import "
                f"the rest."
            )
        return ImportPreview(tuple(rows), ready, bad, summary, "", extra, left_out)

    @staticmethod
    def _row(
        line: int, values: Mapping[str, str], ctx: VolunteerContext, seen: dict[str, int]
    ) -> ImportRow:
        """Check one row, including an email repeated earlier in the same file."""
        draft = VolunteerDraft(
            name=values.get("name", ""),
            email=values.get("email", ""),
            phone=values.get("phone", ""),
            birth_date=values.get("birth_date", ""),
            area=values.get("area", ""),
            emergency_name=values.get("emergency_name", ""),
            emergency_phone=values.get("emergency_phone", ""),
            skills=_list(values.get("skills", "")),
            interests=_list(values.get("interests", "")),
        )
        _, issues = validate_volunteer(draft, ctx)
        email = draft.email.strip().lower()
        if (
            email
            and email in seen
            and not any(i.field == "email" and i.level is Level.ERROR for i in issues)
        ):
            issues.append(
                error(
                    "email",
                    "email_repeat",
                    f"This email is also in row {seen[email]} of the file.",
                    Kind.SEMANTIC,
                )
            )
        if email:
            seen.setdefault(email, line)
        ready = not any(i.level is Level.ERROR for i in issues)
        return ImportRow(line, tuple(values.items()), draft, tuple(issues), ready)

    def commit(
        self, preview: ImportPreview, as_applicants: bool = False
    ) -> Result[tuple[int, ...]]:
        """Import only the ready rows, all in one transaction. Undo removes the new people."""
        if preview.problem:
            return blocked([error("file", "unreadable", preview.problem)])
        ctx = VolunteerContext(
            self.env.clock.today(), self.settings.get().min_age, self.env.people.emails()
        )
        parsed: list[ParsedVolunteer] = []
        for row in preview.rows:
            if not row.ready:
                continue
            found, issues = validate_volunteer(row.draft, ctx)
            if found is None:
                continue
            # Later rows must not reuse an email an earlier row in this import already takes.
            if found.email:
                ctx = VolunteerContext(
                    ctx.today, ctx.min_age, {**ctx.emails, found.email: (-1, found.name)}
                )
            parsed.append(found)
        status = VolunteerStatus.APPLICANT if as_applicants else VolunteerStatus.ACTIVE
        stage = ApplicantStage.APPLIED if as_applicants else None
        with self.env.db.transaction():
            ids = tuple(self.env.people.insert(p, status, stage, ctx.today) for p in parsed)

        def undo() -> None:
            with self.env.db.transaction():
                for vid in ids:
                    self.env.people.delete_new(vid)

        return saved(
            ids, f"Imported {plural(len(ids), 'person', 'people')}.", Undo("Undo import", undo)
        )


def _summary(ready: int, bad: tuple[int, ...]) -> str:
    """Example text: '42 rows are ready. 3 need fixing: rows 7, 19 and 30.'."""
    ready_text = f"{plural(ready, 'row')} {'is' if ready == 1 else 'are'} ready."
    if not bad:
        return ready_text if ready else "The file has no rows to import."
    rows = join_words([str(n) for n in bad])
    word = "row" if len(bad) == 1 else "rows"
    return f"{ready_text} {len(bad)} need{'s' if len(bad) == 1 else ''} fixing: {word} {rows}."
