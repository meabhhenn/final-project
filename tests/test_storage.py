from __future__ import annotations

import sqlite3
import sys
import tempfile
import types
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch

from drift.storage import EventStore
from drift.models import TelemetryEvent


class _CipherConnection:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self._connection = connection

    @property
    def row_factory(self):
        return self._connection.row_factory

    @row_factory.setter
    def row_factory(self, factory) -> None:
        self._connection.row_factory = factory

    def execute(self, sql: str, parameters=()):
        if sql.startswith("PRAGMA key"):
            return self._connection.execute("SELECT 1")
        if sql == "PRAGMA cipher_version":
            return self._connection.execute("SELECT 'test-driver'")
        return self._connection.execute(sql, parameters)

    def executemany(self, sql: str, parameters):
        return self._connection.executemany(sql, parameters)

    def executescript(self, sql: str):
        return self._connection.executescript(sql)

    def commit(self) -> None:
        self._connection.commit()

    def close(self) -> None:
        self._connection.close()

    def __enter__(self):
        self._connection.__enter__()
        return self

    def __exit__(self, *exc_info):
        return self._connection.__exit__(*exc_info)


class StorageTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        dbapi = types.ModuleType("sqlcipher3.dbapi2")
        dbapi.connect = lambda path: _CipherConnection(sqlite3.connect(path))
        dbapi.Row = sqlite3.Row
        sqlcipher = types.ModuleType("sqlcipher3")
        sqlcipher.dbapi2 = dbapi
        self.modules = patch.dict(
            sys.modules,
            {"sqlcipher3": sqlcipher, "sqlcipher3.dbapi2": dbapi},
        )
        self.modules.start()
        self.addCleanup(self.modules.stop)

    def _store(self) -> EventStore:
        return EventStore(
            Path(self.temp_dir.name) / "test.sqlite3",
            key="a" * 64,
            test_data=True,
        )

    def test_event_and_summary_round_trip_and_raw_retention(self) -> None:
        now = datetime(2026, 11, 30, 12, tzinfo=timezone.utc)
        store = self._store()
        self.addCleanup(store.close)
        event = TelemetryEvent(timestamp=now, active=True, app_name="Editor")
        self.assertEqual(store.append_events([event]), 1)
        self.assertEqual(store.events_between(now, now + timedelta(seconds=1)), [event])
        store.save_daily_summary("2026-11-30", "M3", 7.5, valid=True)
        self.assertEqual(
            store.daily_summaries("2026-11-30", "2026-12-01")[0]["value"], 7.5
        )
        self.assertEqual(store.purge_expired_raw_events(now=now), 0)
        self.assertEqual(
            store.purge_expired_raw_events(now=now + timedelta(days=31)), 1
        )

    def test_user_data_and_reaction_thresholds_persist(self) -> None:
        store = self._store()
        self.addCleanup(store.close)
        now = datetime(2026, 11, 30, 12, tzinfo=timezone.utc)
        store.assign_category("Editor", "writing")
        store.save_tag(now, "travel", end=now + timedelta(days=1))
        store.save_note("2026-11-30", "User-owned note")
        store.set_setting("browser_activity", "off")
        store.save_report("r1", "weekly_digest", now, {"summary": "local comparison"})

        self.assertEqual(store.categories(), {"Editor": "writing"})
        self.assertEqual(store.tags_between(now, now + timedelta(days=2))[0]["tag"], "travel")
        self.assertEqual(store.note_for_week("2026-11-30"), "User-owned note")
        self.assertEqual(store.setting("browser_activity"), "off")
        self.assertEqual(store.report_history()[0]["id"], "r1")
        self.assertEqual(store.apply_reaction("o1", "M3", "increase", "more"), 2.25)
        self.assertEqual(store.apply_reaction("o2", "M3", "increase", "more"), 2.0)
        store.apply_reaction("o3", "M3", "increase", "never")
        self.assertFalse(store.metric_preferences()[("M3", "increase")]["enabled"])

    def test_invalid_key_is_rejected_before_opening_database(self) -> None:
        path = Path(self.temp_dir.name) / "bad-key.sqlite3"
        with self.assertRaisesRegex(ValueError, "64 lowercase hexadecimal"):
            EventStore(path, key="not-a-key")
        self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
