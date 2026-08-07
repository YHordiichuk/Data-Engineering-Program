from dataclasses import dataclass
from datetime import timedelta

from checkin_store import CheckInRecord

METRICS = ("mood", "physical", "sleep_hours", "productivity")
ROLLING_WINDOW_DAYS = 7
LOW_STREAK_THRESHOLD = 2  # values <= this count as "low" for streak detection
LOW_STREAK_ALERT_DAYS = 3  # consecutive low days before we surface an alert
WEEKDAY_NAMES = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


@dataclass(frozen=True)
class TrackerReport:
    total_days: int
    averages: dict[str, float]
    rolling_averages: dict[str, float]
    weekday_averages: dict[str, dict[int, float]]  # metric -> weekday(0=Mon) -> avg
    streaks: dict[str, int]  # metric -> current low-streak length
    alerts: list[str]


def build_report(records: list[CheckInRecord], rolling_window: int = ROLLING_WINDOW_DAYS) -> TrackerReport:
    if not records:
        empty = {metric: 0.0 for metric in METRICS}
        return TrackerReport(0, empty, dict(empty), {m: {} for m in METRICS}, dict.fromkeys(METRICS, 0), [])

    averages = {metric: _mean(_values(records, metric)) for metric in METRICS}
    recent = records[-rolling_window:]
    rolling_averages = {metric: _mean(_values(recent, metric)) for metric in METRICS}
    weekday_averages = {metric: _weekday_averages(records, metric) for metric in METRICS}
    streaks = {metric: _low_streak(records, metric) for metric in METRICS}
    alerts = [
        f"{metric} has been low (<={LOW_STREAK_THRESHOLD}) for {streak} days in a row"
        for metric, streak in streaks.items()
        if streak >= LOW_STREAK_ALERT_DAYS
    ]

    return TrackerReport(len(records), averages, rolling_averages, weekday_averages, streaks, alerts)


def format_report(report: TrackerReport) -> str:
    if report.total_days == 0:
        return "No check-ins recorded yet."

    lines = [f"Check-ins recorded: {report.total_days}", "", "Averages (all-time / rolling):"]
    for metric in METRICS:
        lines.append(
            f"  {metric}: {report.averages[metric]:.2f} / {report.rolling_averages[metric]:.2f}"
        )

    lines.append("")
    lines.append("Weekday averages:")
    for metric in METRICS:
        parts = [
            f"{WEEKDAY_NAMES[weekday]}={avg:.2f}"
            for weekday, avg in sorted(report.weekday_averages[metric].items())
        ]
        lines.append(f"  {metric}: {', '.join(parts)}")

    if report.alerts:
        lines.append("")
        lines.append("Alerts:")
        lines.extend(f"  - {alert}" for alert in report.alerts)

    return "\n".join(lines)


def _values(records: list[CheckInRecord], metric: str) -> list[float]:
    return [getattr(record, metric) for record in records]


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def _weekday_averages(records: list[CheckInRecord], metric: str) -> dict[int, float]:
    buckets: dict[int, list[float]] = {}
    for record in records:
        buckets.setdefault(record.day.weekday(), []).append(getattr(record, metric))
    return {weekday: _mean(values) for weekday, values in buckets.items()}


def _low_streak(records: list[CheckInRecord], metric: str) -> int:
    streak = 0
    previous_day = None
    for record in reversed(records):
        if previous_day is not None and previous_day - record.day != timedelta(days=1):
            break
        if getattr(record, metric) > LOW_STREAK_THRESHOLD:
            break
        streak += 1
        previous_day = record.day
    return streak
