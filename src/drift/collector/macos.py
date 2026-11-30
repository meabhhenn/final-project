from __future__ import annotations

import math
import platform
import threading
import time
from dataclasses import dataclass
from datetime import datetime
from typing import Callable

from ..config import DEFAULT_PARAMETERS, Parameters
from ..models import EventKind, TelemetryEvent

EventCallback = Callable[[TelemetryEvent], None]


@dataclass(frozen=True, slots=True)
class CollectorStatus:
    running: bool
    started_at: datetime | None
    accessibility_available: bool
    input_monitoring_available: bool
    last_sample_at: datetime | None


class MacOSCollector:
    """One-second macOS sampler; the listen-only tap retains timing and counts only."""

    def __init__(
        self,
        *,
        parameters: Parameters = DEFAULT_PARAMETERS,
        browser_activity: str = "off",
    ) -> None:
        if platform.system() != "Darwin":
            raise RuntimeError("MacOSCollector can only run on macOS")
        if browser_activity not in {"off", "site_categories"}:
            raise ValueError("browser_activity must be 'off' or 'site_categories'")

        try:
            import AppKit
            import Quartz
        except ImportError as exc:
            raise RuntimeError("Install Drift's PyObjC macOS dependencies first") from exc

        self._appkit = AppKit
        self._quartz = Quartz
        self._parameters = parameters
        self._browser_activity = browser_activity
        self._callback: EventCallback | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._tap_thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._movement = 0.0
        self._clicks = 0
        self._tap_run_loop: object | None = None
        self._observers: list[tuple[object, object]] = []
        self._last_sample_at: datetime | None = None
        self._started_at: datetime | None = None
        self._accessibility_available = False
        self._input_monitoring_available = False

    @property
    def status(self) -> CollectorStatus:
        return CollectorStatus(
            running=self._thread is not None and self._thread.is_alive(),
            started_at=self._started_at,
            accessibility_available=self._accessibility_available,
            input_monitoring_available=self._input_monitoring_available,
            last_sample_at=self._last_sample_at,
        )

    def start(self, callback: EventCallback) -> None:
        if self._thread is not None and self._thread.is_alive():
            raise RuntimeError("collector is already running")
        self._callback = callback
        self._stop.clear()
        self._started_at = datetime.now().astimezone()
        self._accessibility_available = bool(self._quartz.AXIsProcessTrusted())
        self._tap_thread = threading.Thread(
            target=self._run_input_tap, name="drift-input-tap", daemon=True
        )
        self._tap_thread.start()
        self._thread = threading.Thread(target=self._sample_loop, name="drift-collector", daemon=True)
        self._thread.start()
        self._install_system_notifications()

    def stop(self) -> None:
        self._stop.set()
        if self._tap_run_loop is not None:
            self._quartz.CFRunLoopStop(self._tap_run_loop)
            self._quartz.CFRunLoopWakeUp(self._tap_run_loop)
        if self._thread is not None:
            self._thread.join(timeout=5)
        if self._tap_thread is not None:
            self._tap_thread.join(timeout=5)
        for center, observer in self._observers:
            center.removeObserver_(observer)
        self._observers.clear()

    def _install_system_notifications(self) -> None:
        appkit = self._appkit
        workspace_center = appkit.NSWorkspace.sharedWorkspace().notificationCenter()
        distributed_center = appkit.NSDistributedNotificationCenter.defaultCenter()
        notifications = (
            (workspace_center, appkit.NSWorkspaceWillSleepNotification, EventKind.SLEEP),
            (workspace_center, appkit.NSWorkspaceDidWakeNotification, EventKind.WAKE),
            (distributed_center, "com.apple.screenIsLocked", EventKind.LOCK),
            (distributed_center, "com.apple.screenIsUnlocked", EventKind.UNLOCK),
        )
        for center, name, kind in notifications:
            observer = center.addObserverForName_object_queue_usingBlock_(
                name,
                None,
                None,
                lambda _notification, event_kind=kind: self.emit_system_event(event_kind),
            )
            self._observers.append((center, observer))

    def _run_input_tap(self) -> None:
        quartz = self._quartz
        event_types = (
            quartz.kCGEventMouseMoved,
            quartz.kCGEventLeftMouseDragged,
            quartz.kCGEventRightMouseDragged,
            quartz.kCGEventOtherMouseDragged,
            quartz.kCGEventLeftMouseDown,
            quartz.kCGEventRightMouseDown,
            quartz.kCGEventOtherMouseDown,
            quartz.kCGEventKeyDown,
            quartz.kCGEventKeyUp,
        )
        mask = sum(1 << int(event_type) for event_type in event_types)

        def tap_callback(_proxy: object, event_type: int, event: object, _refcon: object) -> object:
            with self._lock:
                if event_type in {
                    quartz.kCGEventMouseMoved,
                    quartz.kCGEventLeftMouseDragged,
                    quartz.kCGEventRightMouseDragged,
                    quartz.kCGEventOtherMouseDragged,
                }:
                    delta_x = quartz.CGEventGetIntegerValueField(
                        event, quartz.kCGMouseEventDeltaX
                    )
                    delta_y = quartz.CGEventGetIntegerValueField(
                        event, quartz.kCGMouseEventDeltaY
                    )
                    self._movement += math.hypot(float(delta_x), float(delta_y))
                elif event_type in {
                    quartz.kCGEventLeftMouseDown,
                    quartz.kCGEventRightMouseDown,
                    quartz.kCGEventOtherMouseDown,
                }:
                    self._clicks += 1
            return event

        tap = quartz.CGEventTapCreate(
            quartz.kCGSessionEventTap,
            quartz.kCGHeadInsertEventTap,
            quartz.kCGEventTapOptionListenOnly,
            mask,
            tap_callback,
            None,
        )
        self._input_monitoring_available = tap is not None
        if tap is None:
            return
        source = quartz.CFMachPortCreateRunLoopSource(None, tap, 0)
        run_loop = quartz.CFRunLoopGetCurrent()
        self._tap_run_loop = run_loop
        quartz.CFRunLoopAddSource(run_loop, source, quartz.kCFRunLoopCommonModes)
        quartz.CGEventTapEnable(tap, True)
        quartz.CFRunLoopRun()

    def _sample_loop(self) -> None:
        interval = self._parameters.sample_interval
        while not self._stop.is_set():
            started = time.monotonic()
            event = self._sample()
            callback = self._callback
            if callback is None:
                raise RuntimeError("collector callback is not configured")
            callback(event)
            self._last_sample_at = event.timestamp
            remaining = interval - (time.monotonic() - started)
            if remaining > 0:
                self._stop.wait(remaining)

    def _sample(self) -> TelemetryEvent:
        quartz = self._quartz
        app = self._appkit.NSWorkspace.sharedWorkspace().frontmostApplication()
        app_name = str(app.localizedName()) if app and app.localizedName() else None
        bundle_id = str(app.bundleIdentifier()) if app and app.bundleIdentifier() else None
        is_browser = bundle_id in {
            "com.apple.Safari",
            "com.google.Chrome",
            "org.mozilla.firefox",
            "com.microsoft.edgemac",
            "com.brave.Browser",
        }
        idle_seconds = quartz.CGEventSourceSecondsSinceLastEventType(
            quartz.kCGEventSourceStateCombinedSessionState,
            quartz.kCGAnyInputEventType,
        )
        with self._lock:
            movement, clicks = self._movement, self._clicks
            self._movement = 0.0
            self._clicks = 0
        display_setup = self._display_setup()
        title = self._focused_window_title(app) if self._accessibility_available else None
        if is_browser and self._browser_activity == "off":
            title = None
        return TelemetryEvent(
            timestamp=datetime.now().astimezone(),
            active=float(idle_seconds) < self._parameters.idle_after,
            app_name=app_name,
            window_title=title,
            movement_amount=movement,
            click_count=clicks,
            display_setup=display_setup,
        )

    def _focused_window_title(self, app: object) -> str | None:
        if app is None:
            return None
        quartz = self._quartz
        application = quartz.AXUIElementCreateApplication(app.processIdentifier())
        result = quartz.AXUIElementCopyAttributeValue(
            application, quartz.kAXFocusedWindowAttribute, None
        )
        if isinstance(result, tuple):
            error, window = result[0], result[-1]
            if error != quartz.kAXErrorSuccess:
                return None
        else:
            window = result
        title_result = quartz.AXUIElementCopyAttributeValue(
            window, quartz.kAXTitleAttribute, None
        )
        if isinstance(title_result, tuple):
            error, title = title_result[0], title_result[-1]
            if error != quartz.kAXErrorSuccess:
                return None
        else:
            title = title_result
        return str(title) if title else None

    def _display_setup(self) -> str:
        screens = self._appkit.NSScreen.screens()
        built_in = False
        external = False
        for screen in screens:
            display_id = screen.deviceDescription().get("NSScreenNumber")
            if display_id is not None and self._quartz.CGDisplayIsBuiltin(display_id):
                built_in = True
            else:
                external = True
        if built_in and external:
            return "built-in-and-external"
        if built_in:
            return "built-in"
        if external:
            return "clamshell"
        return "unknown"

    def emit_system_event(self, kind: EventKind) -> None:
        if kind not in {EventKind.SLEEP, EventKind.WAKE, EventKind.LOCK, EventKind.UNLOCK}:
            raise ValueError("only sleep, wake, lock, and unlock are system events")
        if self._callback is None:
            raise RuntimeError("collector has not been started")
        self._callback(TelemetryEvent(timestamp=datetime.now().astimezone(), kind=kind))
