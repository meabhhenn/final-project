from __future__ import annotations

import json
import secrets
from collections.abc import Iterable
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Protocol

from .models import TelemetryEvent

SERVICE_NAME = "Drift"


class KeyProvider(Protocol):
    def get_or_create_key(self, account: str) -> str: ...


class MacOSKeychain:
    def get_or_create_key(self, account: str) -> str:
        if __import__("sys").platform != "darwin":
            raise RuntimeError("The production encryption key is stored in macOS Keychain")
        try:
            import keyring
        except ImportError as exc:
            raise RuntimeError("Install Drift's macOS dependencies to use Keychain storage") from exc

        backend = keyring.get_keyring()
        if not type(backend).__module__.startswith("keyring.backends.macOS"):
            raise RuntimeError("Drift requires the native macOS Keychain keyring backend")
        key = keyring.get_password(SERVICE_NAME, account)
        if key is None:
            key = secrets.token_hex(32)
            keyring.set_password(SERVICE_NAME, account, key)
        if len(key) != 64 or any(character not in "0123456789abcdef" for character in key):
            raise RuntimeError("The Keychain returned an invalid Drift encryption key")
        return key


class EventStore:
    """SQLCipher-backed persistence; raw events and test data use separate files/keys."""

    def __init__(
        self,
        path: Path,
        *,
        key_provider: KeyProvider | None = None,
        key: str | None = None,
        test_data: bool = False,
    ) -> None:
        if key is not None and key_provider is not None:
            raise ValueError("pass either key or key_provider, not both")
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        account = "test-data" if test_data else "production"
        self._key = key or (key_provider or MacOSKeychain()).get_or_create_key(account)
        if len(self._key) != 64 or any(c not in "0123456789abcdef" for c in self._key):
            raise ValueError("SQLCipher keys must be 64 lowercase hexadecimal characters")

        try:
            from sqlcipher3 import dbapi2 as sqlcipher
        except ImportError as exc:
            raise RuntimeError(
                "SQLCipher is required; install the declared 'sqlcipher3-binary' dependency"
            ) from exc

        self._connection = sqlcipher.connect(str(path))
        self._connection.execute(f"PRAGMA key = \"x'{self._key}'\"")
        cipher_version = self._connection.execute("PRAGMA cipher_version").fetchone()
        if not cipher_version or not cipher_version[0]:
            self._connection.close()
            raise RuntimeError("The SQLite driver does not provide SQLCipher encryption")
        self._connection.row_factory = sqlcipher.Row
        self._initialize()

    def _initialize(self) -> None:
        self._connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS raw_events (
                id INTEGER PRIMARY KEY,
                timestamp TEXT NOT NULL,
                kind TEXT NOT NULL,
                payload TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS raw_events_timestamp ON raw_events(timestamp);
            CREATE TABLE IF NOT EXISTS daily_summaries (
                day TEXT NOT NULL,
                metric_id TEXT NOT NULL,
                value_json TEXT NOT NULL,
                valid INTEGER NOT NULL,
                PRIMARY KEY (day, metric_id)
            );
            CREATE TABLE IF NOT EXISTS app_categories (
                app_name TEXT PRIMARY KEY,
                category TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS tags (
                start_at TEXT NOT NULL,
                end_at TEXT,
                tag TEXT NOT NULL,
                PRIMARY KEY (start_at, tag)
            );
            CREATE TABLE IF NOT EXISTS notes (
                week_start TEXT PRIMARY KEY,
                note TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS reactions (
                observation_id TEXT PRIMARY KEY,
                metric_id TEXT NOT NULL,
                direction TEXT NOT NULL,
                reaction TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS metric_preferences (
                metric_id TEXT NOT NULL,
                direction TEXT NOT NULL,
                size_multiplier REAL NOT NULL,
                enabled INTEGER NOT NULL DEFAULT 1,
                PRIMARY KEY (metric_id, direction)
            );
            CREATE TABLE IF NOT EXISTS weekly_values (
                week_start TEXT NOT NULL,
                metric_id TEXT NOT NULL,
                value_json TEXT NOT NULL,
                valid INTEGER NOT NULL,
                tagged INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY (week_start, metric_id)
            );
            CREATE TABLE IF NOT EXISTS reports (
                id TEXT PRIMARY KEY,
                report_type TEXT NOT NULL,
                created_at TEXT NOT NULL,
                content_json TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS settings (
                name TEXT PRIMARY KEY,
                value_json TEXT NOT NULL
            );
            """
        )
        self._connection.commit()

    def append_events(self, events: Iterable[TelemetryEvent]) -> int:
        rows = []
        for event in events:
            timestamp = event.timestamp.astimezone(timezone.utc).isoformat()
            rows.append((timestamp, event.kind.value, json.dumps(event.to_record())))
        if not rows:
            return 0
        with self._connection:
            self._connection.executemany(
                "INSERT INTO raw_events(timestamp, kind, payload) VALUES (?, ?, ?)", rows
            )
        return len(rows)

    def events_between(self, start: datetime, end: datetime) -> list[TelemetryEvent]:
        rows = self._connection.execute(
            """SELECT payload FROM raw_events
               WHERE timestamp >= ? AND timestamp < ? ORDER BY timestamp, id""",
            (
                start.astimezone(timezone.utc).isoformat(),
                end.astimezone(timezone.utc).isoformat(),
            ),
        )
        return [TelemetryEvent.from_record(json.loads(row["payload"])) for row in rows]

    def save_daily_summary(
        self, day: str, metric_id: str, value: Any, *, valid: bool
    ) -> None:
        with self._connection:
            self._connection.execute(
                """INSERT INTO daily_summaries(day, metric_id, value_json, valid)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(day, metric_id) DO UPDATE SET
                     value_json=excluded.value_json, valid=excluded.valid""",
                (day, metric_id, json.dumps(value), int(valid)),
            )

    def daily_summaries(self, start_day: str, end_day: str) -> list[dict[str, Any]]:
        rows = self._connection.execute(
            """SELECT day, metric_id, value_json, valid FROM daily_summaries
               WHERE day >= ? AND day < ? ORDER BY day, metric_id""",
            (start_day, end_day),
        )
        return [
            {
                "day": row["day"],
                "metric_id": row["metric_id"],
                "value": json.loads(row["value_json"]),
                "valid": bool(row["valid"]),
            }
            for row in rows
        ]

    def assign_category(self, app_name: str, category: str) -> None:
        with self._connection:
            self._connection.execute(
                """INSERT INTO app_categories(app_name, category) VALUES (?, ?)
                   ON CONFLICT(app_name) DO UPDATE SET category=excluded.category""",
                (app_name, category),
            )

    def categories(self) -> dict[str, str]:
        return {
            row["app_name"]: row["category"]
            for row in self._connection.execute(
                "SELECT app_name, category FROM app_categories ORDER BY app_name"
            )
        }

    def save_tag(self, start: datetime, tag: str, *, end: datetime | None = None) -> None:
        if tag not in {"holiday", "travel", "illness", "new job", "other"}:
            raise ValueError(f"unsupported tag: {tag}")
        with self._connection:
            self._connection.execute(
                """INSERT INTO tags(start_at, end_at, tag) VALUES (?, ?, ?)
                   ON CONFLICT(start_at, tag) DO UPDATE SET end_at=excluded.end_at""",
                (
                    start.astimezone(timezone.utc).isoformat(),
                    end.astimezone(timezone.utc).isoformat() if end else None,
                    tag,
                ),
            )

    def tags_between(self, start: datetime, end: datetime) -> list[dict[str, str | None]]:
        rows = self._connection.execute(
            """SELECT start_at, end_at, tag FROM tags
               WHERE start_at < ? AND COALESCE(end_at, start_at) >= ?
               ORDER BY start_at""",
            (
                end.astimezone(timezone.utc).isoformat(),
                start.astimezone(timezone.utc).isoformat(),
            ),
        )
        return [
            {"start": row["start_at"], "end": row["end_at"], "tag": row["tag"]}
            for row in rows
        ]

    def save_note(self, week_start: str, note: str) -> None:
        with self._connection:
            self._connection.execute(
                """INSERT INTO notes(week_start, note) VALUES (?, ?)
                   ON CONFLICT(week_start) DO UPDATE SET note=excluded.note""",
                (week_start, note),
            )

    def note_for_week(self, week_start: str) -> str | None:
        row = self._connection.execute(
            "SELECT note FROM notes WHERE week_start = ?", (week_start,)
        ).fetchone()
        return row["note"] if row else None

    def save_weekly_value(
        self, week_start: str, metric_id: str, value: Any, *, valid: bool, tagged: bool = False
    ) -> None:
        with self._connection:
            self._connection.execute(
                """INSERT INTO weekly_values(week_start, metric_id, value_json, valid, tagged)
                   VALUES (?, ?, ?, ?, ?)
                   ON CONFLICT(week_start, metric_id) DO UPDATE SET
                     value_json=excluded.value_json, valid=excluded.valid, tagged=excluded.tagged""",
                (week_start, metric_id, json.dumps(value), int(valid), int(tagged)),
            )

    def save_report(self, report_id: str, report_type: str, created_at: datetime, content: Any) -> None:
        with self._connection:
            self._connection.execute(
                """INSERT INTO reports(id, report_type, created_at, content_json)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(id) DO UPDATE SET
                     report_type=excluded.report_type, created_at=excluded.created_at,
                     content_json=excluded.content_json""",
                (
                    report_id,
                    report_type,
                    created_at.astimezone(timezone.utc).isoformat(),
                    json.dumps(content),
                ),
            )

    def report_history(self, limit: int = 100) -> list[dict[str, Any]]:
        if limit < 1:
            raise ValueError("limit must be positive")
        rows = self._connection.execute(
            """SELECT id, report_type, created_at, content_json FROM reports
               ORDER BY created_at DESC LIMIT ?""",
            (limit,),
        )
        return [
            {
                "id": row["id"],
                "report_type": row["report_type"],
                "created_at": row["created_at"],
                "content": json.loads(row["content_json"]),
            }
            for row in rows
        ]

    def setting(self, name: str, default: Any = None) -> Any:
        row = self._connection.execute(
            "SELECT value_json FROM settings WHERE name = ?", (name,)
        ).fetchone()
        return json.loads(row["value_json"]) if row else default

    def set_setting(self, name: str, value: Any) -> None:
        with self._connection:
            self._connection.execute(
                """INSERT INTO settings(name, value_json) VALUES (?, ?)
                   ON CONFLICT(name) DO UPDATE SET value_json=excluded.value_json""",
                (name, json.dumps(value)),
            )

    def apply_reaction(
        self,
        observation_id: str,
        metric_id: str,
        direction: str,
        reaction: str,
        *,
        initial_size: float = 2.5,
        minimum_size: float = 1.5,
        adjust_step: float = 0.25,
    ) -> float:
        if reaction not in {"more", "fewer", "never"}:
            raise ValueError("reaction must be 'more', 'fewer', or 'never'")
        if direction not in {"increase", "decrease", "more_variable", "less_variable"}:
            raise ValueError(f"unsupported observation direction: {direction}")
        if initial_size < minimum_size or minimum_size <= 0 or adjust_step < 0:
            raise ValueError("invalid reaction threshold parameters")

        with self._connection:
            row = self._connection.execute(
                """SELECT size_multiplier, enabled FROM metric_preferences
                   WHERE metric_id=? AND direction=?""",
                (metric_id, direction),
            ).fetchone()
            size = float(row["size_multiplier"]) if row else initial_size
            enabled = bool(row["enabled"]) if row else True
            if reaction == "more":
                size = max(minimum_size, size - adjust_step)
            elif reaction == "fewer":
                size += adjust_step
            else:
                enabled = False
            self._connection.execute(
                """INSERT INTO reactions(observation_id, metric_id, direction, reaction)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(observation_id) DO UPDATE SET reaction=excluded.reaction""",
                (observation_id, metric_id, direction, reaction),
            )
            self._connection.execute(
                """INSERT INTO metric_preferences(metric_id, direction, size_multiplier, enabled)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(metric_id, direction) DO UPDATE SET
                     size_multiplier=excluded.size_multiplier, enabled=excluded.enabled""",
                (metric_id, direction, size, int(enabled)),
            )
        return size

    def metric_preferences(self) -> dict[tuple[str, str], dict[str, float | bool]]:
        rows = self._connection.execute(
            """SELECT metric_id, direction, size_multiplier, enabled
               FROM metric_preferences ORDER BY metric_id, direction"""
        )
        return {
            (row["metric_id"], row["direction"]): {
                "size_multiplier": float(row["size_multiplier"]),
                "enabled": bool(row["enabled"]),
            }
            for row in rows
        }

    def delete_raw_events_before(self, cutoff: datetime) -> int:
        with self._connection:
            cursor = self._connection.execute(
                "DELETE FROM raw_events WHERE timestamp < ?", (cutoff.isoformat(),)
            )
        return cursor.rowcount

    def purge_expired_raw_events(self, *, now: datetime | None = None) -> int:
        current_time = now or datetime.now().astimezone()
        return self.delete_raw_events_before(current_time - timedelta(days=30))

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> EventStore:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()
