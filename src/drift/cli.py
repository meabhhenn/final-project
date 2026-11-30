from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

from .config import DEFAULT_PARAMETERS, database_path
from .storage import EventStore
from .testdata import InjectedChange, SyntheticConfig, generate_synthetic_events, run_simulation


def _change_argument(value: str) -> InjectedChange:
    parts = value.split(":")
    if len(parts) != 5:
        raise argparse.ArgumentTypeError(
            "change must be METRIC:KIND:MAGNITUDE:START_WEEK:DURATION_WEEKS"
        )
    metric, kind, magnitude, start, duration = parts
    if kind not in {
        "gradual_drift",
        "sudden_shift",
        "return_to_usual",
        "more_variability",
        "less_variability",
    }:
        raise argparse.ArgumentTypeError(f"unsupported change kind: {kind}")
    try:
        return InjectedChange(metric, kind, float(magnitude), int(start), int(duration))  # type: ignore[arg-type]
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="drift")
    commands = parser.add_subparsers(dest="command", required=True)
    test_data = commands.add_parser("test-data", help="generate and inspect isolated synthetic data")
    test_data.add_argument("--months", type=int, default=12)
    test_data.add_argument("--seed", type=int, default=1)
    test_data.add_argument("--change", action="append", type=_change_argument, default=[])
    test_data.add_argument("--database", type=Path, help=argparse.SUPPRESS)
    return parser


def _gate_record(result: object) -> dict[str, object]:
    return {
        "metric": result.metric_id,
        "direction": result.direction,
        "reference": result.reference_value,
        "current": result.current_value,
        "detected": result.detected,
        "gates": {
            name: {"passed": gate.passed, "detail": gate.detail}
            for name, gate in result.gates.items()
        },
    }


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    config = SyntheticConfig(months=args.months, seed=args.seed, changes=tuple(args.change))
    today = date.today()
    database = args.database or database_path(test_data=True)
    # Test data has its own file and Keychain account; it never opens the live database.
    with EventStore(database, test_data=True) as store:
        store.append_events(generate_synthetic_events(config, today=today))
    results, _ = run_simulation(config, parameters=DEFAULT_PARAMETERS, today=today)
    print(json.dumps({"banner": "Test data", "results": [_gate_record(r) for r in results]}, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
