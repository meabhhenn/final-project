"""SQLite event storage for real and synthetic activity."""

from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Iterable

DATA_DIRECTORY = Path.home() / "Library" / "Application Support" / "Drift"


def database_path(*, test_data: bool = False) -> Path:
    """Return the appropriate local database path."""
    filename = "drift_test.db" if test_data else "drift.db"
    return DATA_DIRECTORY / filename


def connect(*, test_data: bool = False, path: Path | None = None) -> sqlite3.Connection:
    """Open the selected database and ensure its events table exists."""
    path = path or database_path(test_data=test_data)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.execute(
        """CREATE TABLE IF NOT EXISTS events (
            ts TEXT NOT NULL,
            active INTEGER NOT NULL CHECK (active IN (0, 1))
        )"""
    )
    connection.commit()
    return connection


def insert_events(
    events: Iterable[tuple[datetime, bool]], *, test_data: bool = False
) -> int:
    """Insert timestamp/activity pairs and return how many rows were written."""
    rows = [(timestamp.isoformat(), int(active)) for timestamp, active in events]
    if not rows:
        return 0
    with connect(test_data=test_data) as connection:
        connection.executemany("INSERT INTO events(ts, active) VALUES (?, ?)", rows)
    return len(rows)


def insert_event(timestamp: datetime, active: bool, *, test_data: bool = False) -> None:
    """Insert one activity sample."""
    insert_events([(timestamp, active)], test_data=test_data)


def read_events(
    *, test_data: bool = False
) -> list[tuple[datetime, bool]]:
    """Read all stored samples in timestamp order."""
    with connect(test_data=test_data) as connection:
        rows = connection.execute(
            "SELECT ts, active FROM events ORDER BY ts"
        ).fetchall()
    return [(datetime.fromisoformat(timestamp), bool(active)) for timestamp, active in rows]


def replace_events(
    events: Iterable[tuple[datetime, bool]],
    *,
    test_data: bool = False,
    path: Path | None = None,
) -> int:
    """Replace the selected event history; intended for synthetic test data."""
    rows = [(timestamp.isoformat(), int(active)) for timestamp, active in events]
    with connect(test_data=test_data, path=path) as connection:
        connection.execute("DELETE FROM events")
        connection.executemany("INSERT INTO events(ts, active) VALUES (?, ?)", rows)
    return len(rows)
