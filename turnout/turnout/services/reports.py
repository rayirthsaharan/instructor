"""Reports: the builder, five ready-made reports, saved reports, CSV export and service records."""

from __future__ import annotations

from datetime import date, timedelta
from pathlib import Path

from turnout.domain.formatting import (
    format_date,
    format_date_long,
    format_hours,
    format_time,
    hours_text,
    money,
    percent,
)
from turnout.domain.issues import error
from turnout.domain.models import ApplicantStage, BookingStatus
from turnout.domain.report_math import (
    CompareWith,
    Fact,
    Figures,
    GroupBy,
    GroupFigures,
    Measure,
    figures_for,
)
from turnout.domain.validation import check_name, clean_text
from turnout.services.env import Env
from turnout.services.recruiting import RecruitingService
from turnout.services.report_compare import pair_rows, rows_for
from turnout.services.report_export import spec_from_json, spec_to_json, to_csv
from turnout.services.report_text import change_text, date_label, headline
from turnout.services.report_views import (
    ReadyMade,
    ReportResult,
    ReportRow,
    ReportSpec,
    ReportTotals,
    SavedReport,
    ServiceRecord,
    ServiceRow,
)
from turnout.services.results import Result, blocked, saved
from turnout.services.settings import SettingsService
from turnout.storage.private import private_file

_GROUP_TITLE = {
    GroupBy.PROGRAM: "Program",
    GroupBy.MONTH: "Month",
    GroupBy.VOLUNTEER: "Volunteer",
    GroupBy.SKILL: "Skill",
    GroupBy.AGE_BAND: "Age band",
}
_UNIT = {
    Measure.HOURS: "hours",
    Measure.PEOPLE: "volunteers",
    Measure.ATTENDANCE: "percent attended",
    Measure.PLACES: "places filled",
    Measure.VALUE: "dollars",
}
_COLUMNS = ("Volunteers", "Shifts", "Hours", "Attended", "Places filled", "Value")


def _shift_year(day: date, years: int) -> date:
    """The same calendar day some years earlier (February 29 becomes February 28)."""
    try:
        return day.replace(year=day.year + years)
    except ValueError:
        return day.replace(year=day.year + years, day=28)


class ReportService:
    """Builds report results from closed shifts. Hours come only from attended minutes."""

    def __init__(self, env: Env, settings: SettingsService, recruiting: RecruitingService) -> None:
        """Use the shared toolbox."""
        self.env = env
        self.settings = settings
        self.recruiting = recruiting

    # ----- choices
    def default_range(self) -> tuple[date, date]:
        """The last full calendar quarter before today."""
        today = self.env.clock.today()
        first_of_quarter = date(today.year, 3 * ((today.month - 1) // 3) + 1, 1)
        end = first_of_quarter - timedelta(days=1)
        return end.replace(day=1).replace(month=end.month - 2), end

    def ready_made(self) -> tuple[ReadyMade, ...]:
        """The five ready-made reports, set to the last full quarter."""
        start, end = self.default_range()
        table = (
            (
                "impact",
                "Impact summary",
                "What to tell the board and funders",
                Measure.HOURS,
                GroupBy.PROGRAM,
            ),
            (
                "coverage",
                "Shift coverage",
                "Which programs or times keep coming up short",
                Measure.PLACES,
                GroupBy.PROGRAM,
            ),
            (
                "participation",
                "Participation and attendance",
                "Who to thank, and who to check on",
                Measure.HOURS,
                GroupBy.VOLUNTEER,
            ),
            (
                "recruiting",
                "Recruiting",
                "Where applicants stall, and which skills to recruit",
                Measure.PEOPLE,
                GroupBy.SKILL,
            ),
            (
                "service_record",
                "Service record",
                "One volunteer's verified hours, with a signature line",
                Measure.HOURS,
                GroupBy.MONTH,
            ),
        )  # fmt: skip
        return tuple(
            ReadyMade(
                key, name, decision, ReportSpec(measure, group, start, end, title=name, preset=key)
            )
            for key, name, decision, measure, group in table
        )

    # ----- running
    def run(self, spec: ReportSpec) -> ReportResult:
        """Build a report. Totals count each person once, even if they appear in several groups."""
        cfg = self.settings.get()
        value = cfg.hourly_value
        facts = self._facts(spec.start, spec.end, spec)
        places = (
            self.env.reports.places(spec.start, spec.end, spec.program_ids)
            if spec.volunteer_id is None
            else []
        )
        rows = rows_for(facts, places, spec.group_by, value, spec.start, spec.end)
        if spec.group_by is not GroupBy.MONTH:
            rows.sort(key=lambda r: (-r.figures.pick(spec.measure), r.label))
        total = figures_for(facts, places if spec.volunteer_id is None else None, value)
        paired: dict[str, tuple[GroupFigures, str]] = {}
        before_total: Figures | None = None
        compare_label = ""
        if spec.compare is not CompareWith.NOTHING:
            b_start, b_end, compare_label = self._compare_range(spec)
            b_facts = self._facts(b_start, b_end, spec)
            b_places = (
                self.env.reports.places(b_start, b_end, spec.program_ids)
                if spec.volunteer_id is None
                else []
            )
            earlier = rows_for(b_facts, b_places, spec.group_by, value, b_start, b_end)
            paired = pair_rows(spec.compare, spec.group_by, rows, earlier)
            before_total = figures_for(
                b_facts, b_places if spec.volunteer_id is None else None, value
            )
        report_rows = tuple(
            self._row(r, spec, paired.get(r.key), before_total is not None) for r in rows
        )
        label = date_label(spec.start, spec.end)
        title = (
            spec.title
            or f"{_UNIT[spec.measure].capitalize()} by {_GROUP_TITLE[spec.group_by].lower()}"
        )
        return ReportResult(
            title=title,
            headline=headline(spec.measure, spec.group_by, rows, total),
            org_name=cfg.org_name,
            date_label=label,
            generated_label=f"Made on {format_date_long(self.env.clock.today())}",
            totals=self._totals(total),
            columns=(_GROUP_TITLE[spec.group_by], *_COLUMNS),
            rows=report_rows,
            chart_title=(
                f"{_UNIT[spec.measure].capitalize()} by {_GROUP_TITLE[spec.group_by].lower()}"
            ),
            chart_unit=_UNIT[spec.measure],
            chart_labels=tuple(r.label for r in report_rows),
            chart_values=tuple(r.chart_value for r in report_rows),
            compare_label=compare_label,
            compare_values=tuple(r.compare_value or 0.0 for r in report_rows)
            if before_total is not None
            else (),
            compare_totals_text=self._compare_text(total, before_total, spec.measure),
            footnotes=self._footnotes(spec, total, len(rows), cfg.hourly_value, cfg.value_source),
            empty_text=(
                "No closed shifts fall in this period. Change the dates, or close a shift "
                "to see numbers."
            ),
            spec=spec,
        )

    def _facts(self, start: date, end: date, spec: ReportSpec) -> list[Fact]:
        """Facts for the range, limited to one person when the spec asks."""
        facts = self.env.reports.facts(start, end, spec.program_ids)
        if spec.volunteer_id is not None:
            facts = [f for f in facts if f.volunteer_id == spec.volunteer_id]
        return facts

    @staticmethod
    def _compare_range(spec: ReportSpec) -> tuple[date, date, str]:
        """The earlier period to compare with, and its label."""
        if spec.compare is CompareWith.LAST_YEAR:
            start, end = _shift_year(spec.start, -1), _shift_year(spec.end, -1)
            return start, end, f"Same period last year ({date_label(start, end)})"
        length = (spec.end - spec.start).days + 1
        end = spec.start - timedelta(days=1)
        start = end - timedelta(days=length - 1)
        return start, end, f"Previous period ({date_label(start, end)})"

    @staticmethod
    def _row(
        row: GroupFigures,
        spec: ReportSpec,
        match: tuple[GroupFigures, str] | None,
        comparing: bool,
    ) -> ReportRow:
        """One display row: strings for the table, a number for the chart."""
        f = row.figures
        rate = f.attendance_rate
        places = (
            f"{f.places_filled} of {f.places_needed}" if f.places_needed else str(f.places_filled)
        )
        now = f.pick(spec.measure)
        earlier = match[0] if match else None
        then = earlier.figures.pick(spec.measure) if earlier else (0.0 if comparing else None)
        return ReportRow(
            row.key,
            row.label,
            (
                str(f.people),
                str(f.shifts),
                format_hours(f.hours * 60),
                percent(rate) if rate is not None else "none yet",
                places,
                money(f.value),
            ),
            round(now, 2),
            round(then, 2) if then is not None else None,
            change_text(now, then),
            match[1] if match else "",
        )

    @staticmethod
    def _totals(t: Figures) -> ReportTotals:
        """Headline totals with their display text."""
        rate = t.attendance_rate
        return ReportTotals(
            round(t.hours, 2), t.people, t.shifts, rate, t.places_filled, round(t.value, 2),
            format_hours(t.hours * 60), str(t.people), money(t.value),
            percent(rate) if rate is not None else "none yet",
        )  # fmt: skip

    @staticmethod
    def _compare_text(now: Figures, before: Figures | None, measure: Measure) -> str:
        """One sentence comparing the totals."""
        if before is None:
            return ""
        a, b = (
            now.pick(measure) if measure is not Measure.ATTENDANCE else now.hours,
            before.pick(measure) if measure is not Measure.ATTENDANCE else before.hours,
        )
        word = change_text(a, b)
        return f"Compared with the earlier period, the total is {word}." if word else ""

    def _footnotes(
        self, spec: ReportSpec, total: Figures, groups: int, hourly: float, source: str
    ) -> tuple[str, ...]:
        """Notes that explain how the numbers were made."""
        notes = [
            "Only closed shifts are counted. Hours are the attended minutes recorded when each "
            "shift was closed."
        ]
        if spec.group_by is not GroupBy.VOLUNTEER and groups > 1:
            notes.append(
                "People who served in more than one group are counted once in the total of "
                f"{total.people}."
            )
        if spec.group_by is GroupBy.SKILL:
            notes.append(
                "A volunteer with several skills appears under each one, so group rows add up to "
                "more than the total."
            )
        notes.append("Attendance leaves out excused absences.")
        notes.append(f"Hourly value: ${hourly:.2f}, {source}.")
        if spec.preset == "recruiting":
            counts = {c.stage: len(c.cards) for c in self.recruiting.board().columns}
            notes.append(
                f"Applicants now: {counts[ApplicantStage.APPLIED]} applied, "
                f"{counts[ApplicantStage.SCREENING]} in screening, "
                f"{counts[ApplicantStage.ACTIVE]} ready to start."
            )
            notes.append(self.recruiting.skills_gap().headline)
        return tuple(notes)

    # ----- saved reports
    def save(self, name: str, spec: ReportSpec) -> Result[SavedReport]:
        """Save the choices under a name (the same name replaces the earlier one)."""
        issues = check_name(name, "report name")
        if issues:
            return blocked(issues)
        clean = clean_text(name)
        rid = self.env.reports.save(clean, spec_to_json(spec))
        return saved(SavedReport(rid, clean, spec), f"Saved {clean}.")

    def saved_reports(self) -> tuple[SavedReport, ...]:
        """All saved reports by name."""
        return tuple(SavedReport(i, n, spec_from_json(s)) for i, n, s in self.env.reports.saved())

    def run_saved(
        self, report_id: int, start: date | None = None, end: date | None = None
    ) -> ReportResult | None:
        """Run a saved report again, optionally with new dates."""
        for item in self.saved_reports():
            if item.report_id == report_id:
                spec = item.spec
                if start and end:
                    spec = ReportSpec(
                        spec.measure,
                        spec.group_by,
                        start,
                        end,
                        spec.program_ids,
                        spec.compare,
                        item.name,
                        spec.preset,
                        spec.volunteer_id,
                    )
                return self.run(spec)
        return None

    def delete_saved(self, report_id: int) -> Result[None]:
        """Remove a saved report."""
        if all(s.report_id != report_id for s in self.saved_reports()):
            return blocked([error("report", "not_found", "That saved report no longer exists.")])
        self.env.reports.delete(report_id)
        return saved(None, "Report deleted.")

    # ----- export
    @staticmethod
    def to_csv(result: ReportResult) -> str:
        """The report as CSV text (see report_export.to_csv)."""
        return to_csv(result)

    def write_csv(self, result: ReportResult, path: Path) -> None:
        """Write the CSV as UTF-8 with a byte order mark so Excel reads accents correctly."""
        path.write_text(to_csv(result), encoding="utf-8-sig", newline="")
        private_file(path)

    # ----- service record
    def service_record(
        self, volunteer_id: int, start: date | None = None, end: date | None = None
    ) -> ServiceRecord | None:
        """One volunteer's verified hours, ready to print (no private fields beyond the name)."""
        person = self.env.people.get(volunteer_id)
        if person is None:
            return None
        rows: list[ServiceRow] = []
        total = 0
        for row in self.env.bookings.for_volunteer(volunteer_id):
            day = row.shift.starts_at.date()
            if (
                row.booking.status is not BookingStatus.ATTENDED
                or (start and day < start)
                or (end and day > end)
            ):
                continue
            minutes = row.booking.minutes or 0
            total += minutes
            rows.append(
                ServiceRow(
                    format_date(row.shift.starts_at),
                    row.shift.title,
                    row.shift.place,
                    row.role_name,
                    hours_text(minutes),
                    minutes,
                )
            )
        cfg = self.settings.get()
        period = "All service to date" if not (start and end) else date_label(start, end)
        goal = f"Goal: {format_hours(person.goal_hours * 60)} hours" if person.goal_hours else ""
        return ServiceRecord(
            volunteer_id,
            person.name,
            cfg.org_name,
            period,
            tuple(rows),
            total,
            hours_text(total),
            goal,
            f"Made on {format_date_long(self.env.clock.today())} at "
            f"{format_time(self.env.clock.now())}",
            "Coordinator signature: ______________________   Date: ______________",
            ("Hours are the attended minutes recorded when each shift was closed.",),
        )
