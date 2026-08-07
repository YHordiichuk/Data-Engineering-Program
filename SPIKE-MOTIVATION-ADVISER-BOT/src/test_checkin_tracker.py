from datetime import date

import pytest

from checkin_store import CheckInRecord
from checkin_tracker import build_report


def _record(day, mood=4, physical=4, sleep_hours=7, productivity=4):
    return CheckInRecord(day, mood, physical, sleep_hours, productivity, recorded_at="2026-01-01T00:00:00")


def test_empty_records_gives_zero_report():
    report = build_report([])

    assert report.total_days == 0
    assert report.alerts == []


def test_rolling_average_matches_manual_mean_of_last_n():
    records = [_record(date(2026, 1, i + 1), mood=i + 1) for i in range(10)]

    report = build_report(records, rolling_window=3)

    # last 3 moods are 8, 9, 10
    assert report.rolling_averages["mood"] == pytest.approx((8 + 9 + 10) / 3)
    assert report.averages["mood"] == pytest.approx(sum(range(1, 11)) / 10)


def test_weekday_average_surfaces_low_monday_pattern():
    # 2026-01-05 is a Monday
    monday1 = date(2026, 1, 5)
    monday2 = date(2026, 1, 12)
    tuesday = date(2026, 1, 6)

    records = [
        _record(monday1, sleep_hours=3),
        _record(monday2, sleep_hours=3),
        _record(tuesday, sleep_hours=8),
    ]

    report = build_report(records)

    assert report.weekday_averages["sleep_hours"][0] == pytest.approx(3)  # Monday
    assert report.weekday_averages["sleep_hours"][1] == pytest.approx(8)  # Tuesday


def test_low_streak_detected_for_consecutive_recent_days():
    records = [
        _record(date(2026, 1, 1), mood=4),
        _record(date(2026, 1, 2), mood=1),
        _record(date(2026, 1, 3), mood=2),
        _record(date(2026, 1, 4), mood=1),
    ]

    report = build_report(records)

    assert report.streaks["mood"] == 3
    assert any("mood" in alert for alert in report.alerts)


def test_low_streak_breaks_on_non_low_value():
    records = [
        _record(date(2026, 1, 1), mood=1),
        _record(date(2026, 1, 2), mood=4),  # breaks the streak
        _record(date(2026, 1, 3), mood=1),
    ]

    report = build_report(records)

    assert report.streaks["mood"] == 1


def test_low_streak_breaks_on_calendar_gap():
    records = [
        _record(date(2026, 1, 1), mood=1),
        # missing 2026-01-02: a gap
        _record(date(2026, 1, 3), mood=1),
    ]

    report = build_report(records)

    assert report.streaks["mood"] == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
