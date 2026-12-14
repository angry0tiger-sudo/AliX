"""Fail-closed M21 research runner interface (NO EXECUTION).

This module provides a compliant, auditable CLI contract for future research
runs. It intentionally DOES NOT fetch data, run walk-forward, backtest, or
place any orders. Any invocation exits fail-closed.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import UTC, datetime

from risk.m21_data_contracts import validate_output_path

PRE_HACK_DATA_CUTOFF_CEILING_UTC = "2025-06-17T23:59:59Z"
ALLOWED_INTRADAY_TIMEFRAMES = {"15m": 15, "30m": 30, "1h": 60, "4h": 240}
ALLOWED_COST_SCENARIOS = {(50.0, 10.0), (90.0, 10.0)}


def _parse_utc(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("data_cutoff_utc_timezone_required")
    return parsed.astimezone(UTC)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="run_m21_recovery_research")
    parser.add_argument("--walk-forward", action="store_true", required=True)
    parser.add_argument(
        "--intraday-timeframe",
        choices=sorted(ALLOWED_INTRADAY_TIMEFRAMES),
        required=True,
    )
    parser.add_argument("--data-cutoff-utc", required=True)
    parser.add_argument("--fee-bps", type=float, required=True)
    parser.add_argument("--slippage-bps", type=float, required=True)
    parser.add_argument("--output", required=True)
    return parser


def validate_args(args: argparse.Namespace) -> dict[str, object]:
    cutoff = _parse_utc(str(args.data_cutoff_utc))
    ceiling = _parse_utc(PRE_HACK_DATA_CUTOFF_CEILING_UTC)
    if cutoff > ceiling:
        raise ValueError("data_cutoff_exceeds_pre_hack_ceiling")
    scenario = (float(args.fee_bps), float(args.slippage_bps))
    if scenario not in ALLOWED_COST_SCENARIOS:
        raise ValueError("cost_scenario_not_pre_registered")
    resolution = ALLOWED_INTRADAY_TIMEFRAMES[str(args.intraday_timeframe)]
    output = validate_output_path(str(args.output))
    return {
        "status": "NOT_EXECUTED",
        "reason": "FAIL_CLOSED_NO_COMPLIANT_M21_EXECUTION_PATH",
        "trading_authorization": "NO-GO",
        "order_permission": False,
        "champion": None,
        "private_api_calls": 0,
        "real_order_attempts": 0,
        "alix_dry_run": True,
        "alix_allow_live_trading": False,
        "intraday_timeframe": str(args.intraday_timeframe),
        "resolution_minutes": resolution,
        "data_cutoff_utc": cutoff.isoformat(),
        "pre_hack_data_cutoff_ceiling_utc": ceiling.isoformat(),
        "fee_bps": scenario[0],
        "slippage_bps": scenario[1],
        "output": output,
        "dataset_sha256": None,
        "artifact_sha256": None,
        "evaluation_window": None,
        "trade_counts": None,
        "economic_gates": None,
    }


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    manifest = validate_args(args)
    print(json.dumps(manifest, indent=2, sort_keys=True))
    print(
        "INSUFFICIENT EVIDENCE: M21 walk-forward execution is not authorized.",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
