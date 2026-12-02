"""Single-page local Drift dashboard."""

from __future__ import annotations

import sqlite3
import secrets
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    from flask import Flask, flash, redirect, render_template, request, url_for
except ImportError as exc:
    raise RuntimeError("Install Flask to run Drift's local web page") from exc

from drift import db
from drift.detect import detect_change
from drift.metrics import daily_start_times, weekly_start_times
from drift.synthetic import generate_events

NOT_ENOUGH_DATA = "Not enough data yet (needs 10 weeks). Try test data."


def _read_events(path: Path) -> tuple[list[tuple[datetime, bool]], str | None]:
    if not path.exists():
        return [], "No database yet. Start the collector to record activity."
    try:
        with sqlite3.connect(path) as connection:
            rows = connection.execute(
                "SELECT ts, active FROM events ORDER BY ts"
            ).fetchall()
    except sqlite3.Error:
        return [], "The activity database could not be read."
    if not rows:
        return [], "No activity has been recorded yet. Start the collector to begin."
    return [(datetime.fromisoformat(ts), bool(active)) for ts, active in rows], None


def _page_data(path: Path) -> dict[str, Any]:
    events, message = _read_events(path)
    if message:
        return {
            "message": message,
            "labels": [],
            "values": [],
            "reference_start": 0,
            "reference_end": 0,
            "current_start": 0,
            "current_end": 0,
        }

    daily = daily_start_times(events)
    weekly = weekly_start_times(daily)
    labels = [week.isoformat() for week in weekly]
    values = list(weekly.values())
    if len(values) < 10:
        message = NOT_ENOUGH_DATA
    else:
        change = detect_change(values)
        if change is None:
            message = "Everything looks like your usual."
        else:
            rounded_change = int(round(abs(change["change"]) / 5) * 5)
            direction = "later" if change["change"] > 0 else "earlier"
            week_starts = list(weekly)
            reference_month = week_starts[-10].strftime("%B")
            message = (
                f"You're starting about {rounded_change} min {direction} "
                f"than in {reference_month}."
            )

    return {
        "message": message,
        "labels": labels,
        "values": values,
        "reference_start": max(0, len(values) - 10),
        "reference_end": max(0, len(values) - 4),
        "current_start": max(0, len(values) - 4),
        "current_end": len(values),
    }


def create_app(
    *,
    real_database: Path | None = None,
    test_database: Path | None = None,
) -> Flask:
    """Create the local-only app, with optional paths for isolated tests."""
    app = Flask(__name__)
    app.secret_key = secrets.token_hex(32)
    app.config["REAL_DATABASE"] = real_database or db.database_path()
    app.config["TEST_DATABASE"] = test_database or db.database_path(test_data=True)

    @app.get("/")
    def index():
        data_mode = request.args.get("data", "real")
        if data_mode not in {"real", "test"}:
            data_mode = "real"
        database = (
            app.config["TEST_DATABASE"]
            if data_mode == "test"
            else app.config["REAL_DATABASE"]
        )
        return render_template(
            "index.html",
            data_mode=data_mode,
            test_data=data_mode == "test",
            generated=request.args.get("generated") == "1",
            weeks=request.args.get("weeks", 12),
            drift=request.args.get("drift", 40),
            noise=request.args.get("noise", 10),
            **_page_data(Path(database)),
        )

    @app.post("/generate")
    def generate_test_data():
        try:
            weeks = int(request.form.get("weeks", "12"))
            drift_minutes = float(request.form.get("drift", "40"))
            noise_minutes = float(request.form.get("noise", "10"))
            if weeks < 10:
                raise ValueError("Choose at least 10 weeks of test data.")
            if drift_minutes < 0 or noise_minutes < 0:
                raise ValueError("Drift and noise must be zero or greater.")
            events = generate_events(
                weeks=weeks,
                drift_minutes=drift_minutes,
                noise_minutes=noise_minutes,
            )
        except (ValueError, OverflowError) as exc:
            flash(str(exc) or "Enter valid numbers for the test data.", "error")
            return redirect(url_for("index", data="test"))

        db.replace_events(
            events, test_data=True, path=Path(app.config["TEST_DATABASE"])
        )
        return redirect(
            url_for(
                "index",
                data="test",
                generated=1,
                weeks=weeks,
                drift=drift_minutes,
                noise=noise_minutes,
            )
        )

    return app


def main() -> None:
    """Run Drift on the local machine only."""
    create_app().run(host="127.0.0.1", port=5000, debug=False)


if __name__ == "__main__":
    main()
