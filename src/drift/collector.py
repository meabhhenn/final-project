"""macOS activity sampler; run with ``python -m drift.collector``."""

from __future__ import annotations

import time
from datetime import datetime

from drift.db import insert_event

POLL_SECONDS = 5
IDLE_AFTER_SECONDS = 5 * 60


def collect() -> None:
    """Poll macOS input-idle time and save active state every five seconds."""
    try:
        import Quartz
    except ImportError as exc:
        raise RuntimeError("The collector requires PyObjC on macOS") from exc

    while True:
        idle_seconds = Quartz.CGEventSourceSecondsSinceLastEventType(
            Quartz.kCGEventSourceStateCombinedSessionState,
            Quartz.kCGAnyInputEventType,
        )
        insert_event(datetime.now().astimezone(), idle_seconds < IDLE_AFTER_SECONDS)
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    try:
        collect()
    except KeyboardInterrupt:
        pass
