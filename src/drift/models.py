from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any


class EventKind(StrEnum):
    SAMPLE = "sample"
    TAG = "tag"
    SLEEP = "sleep"
    WAKE = "wake"
    LOCK = "lock"
    UNLOCK = "unlock"


@dataclass(frozen=True, slots=True)
class TelemetryEvent:
    """A timestamped sample; deliberately has no key or pointer-position fields."""

    timestamp: datetime
    kind: EventKind = EventKind.SAMPLE
    active: bool | None = None
    app_name: str | None = None
    app_category: str | None = None
    window_title: str | None = None
    movement_amount: float = 0.0
    click_count: int = 0
    display_setup: str | None = None
    camera_in_use: bool | None = None
    microphone_in_use: bool | None = None
    tag: str | None = None

    def __post_init__(self) -> None:
        if self.timestamp.tzinfo is None:
            raise ValueError("event timestamps must be timezone-aware")
        if self.movement_amount < 0:
            raise ValueError("movement_amount cannot be negative")
        if self.click_count < 0:
            raise ValueError("click_count cannot be negative")
        if self.kind is EventKind.TAG and not self.tag:
            raise ValueError("tag events require a tag value")

    def to_record(self) -> dict[str, Any]:
        record = asdict(self)
        record["timestamp"] = self.timestamp.isoformat()
        record["kind"] = self.kind.value
        return record

    @classmethod
    def from_record(cls, record: dict[str, Any]) -> TelemetryEvent:
        values = dict(record)
        values["timestamp"] = datetime.fromisoformat(values["timestamp"])
        values["kind"] = EventKind(values["kind"])
        return cls(**values)
