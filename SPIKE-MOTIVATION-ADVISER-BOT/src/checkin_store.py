import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path

from checkin_parser import CheckInValues

_SCHEMA = """
CREATE TABLE IF NOT EXISTS checkins (
    day TEXT PRIMARY KEY,
    mood REAL NOT NULL,
    physical REAL NOT NULL,
    sleep_hours REAL NOT NULL,
    productivity REAL NOT NULL,
    recorded_at TEXT NOT NULL
);
"""


@dataclass(frozen=True)
class CheckInRecord:
    day: date
    mood: float
    physical: float
    sleep_hours: float
    productivity: float
    recorded_at: str


class CheckInStore:
    """SQLite-backed repository for daily check-ins.

    Keeps one open connection for the store's lifetime so db_path=':memory:'
    works correctly (a fresh connection per call would see an empty db).
    """

    def __init__(self, db_path: str | Path = ":memory:"):
        self.db_path = str(db_path)
        self._conn = sqlite3.connect(self.db_path)
        self._conn.execute(_SCHEMA)
        self._conn.commit()

    def save(self, day: date, values: CheckInValues) -> None:
        self._conn.execute(
            """
            INSERT INTO checkins (day, mood, physical, sleep_hours, productivity, recorded_at)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(day) DO UPDATE SET
                mood=excluded.mood, physical=excluded.physical,
                sleep_hours=excluded.sleep_hours, productivity=excluded.productivity,
                recorded_at=excluded.recorded_at
            """,
            (
                day.isoformat(),
                values.mood,
                values.physical,
                values.sleep_hours,
                values.productivity,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        self._conn.commit()

    def all_records(self) -> list[CheckInRecord]:
        rows = self._conn.execute(
            "SELECT day, mood, physical, sleep_hours, productivity, recorded_at "
            "FROM checkins ORDER BY day"
        ).fetchall()
        return [
            CheckInRecord(date.fromisoformat(row[0]), row[1], row[2], row[3], row[4], row[5])
            for row in rows
        ]

    def close(self) -> None:
        self._conn.close()
