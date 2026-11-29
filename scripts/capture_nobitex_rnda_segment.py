"""Apply the RND-A public-only policy around the existing Nobitex capture engine."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from scripts import capture_nobitex_microstructure as capture


def read_public_market_metadata() -> tuple[dict[str, Any] | None, str | None]:
    """Read public BTCUSDT amount/price precision and USDT minimum order."""
    try:
        payload = capture.fetch_public_json("/v2/options")
        options = payload.get("nobitex")
        if not isinstance(options, dict):
            raise ValueError("NOBITEX_OPTIONS_OBJECT_MISSING")
        amount_precisions = options.get("amountPrecisions")
        price_precisions = options.get("pricePrecisions")
        minimum_orders = options.get("minOrders")
        if (
            not isinstance(amount_precisions, dict)
            or not isinstance(price_precisions, dict)
            or not isinstance(minimum_orders, dict)
        ):
            raise ValueError("NOBITEX_OPTIONS_PRECISION_FIELDS_MISSING")
        amount_step = amount_precisions.get("BTCUSDT")
        price_tick = price_precisions.get("BTCUSDT")
        minimum_notional = minimum_orders.get("usdt")
        values = [str(amount_step), str(price_tick), str(minimum_notional)]
        from decimal import Decimal

        parsed = [Decimal(value) for value in values]
        if any(not item.is_finite() or item <= 0 for item in parsed):
            raise ValueError("NOBITEX_OPTIONS_PRECISION_VALUE_INVALID")
        return (
            {
                "source": "NOBITEX_PUBLIC_REST",
                "endpoint": "/v2/options",
                "observed_at_utc": datetime.now(timezone.utc).isoformat(
                    timespec="milliseconds"
                ),
                "symbol": "BTCUSDT",
                "amount_step": str(parsed[0]),
                "price_tick": str(parsed[1]),
                "minimum_order_notional_usdt": str(parsed[2]),
                "source_field_names": {
                    "amount_step": "nobitex.amountPrecisions.BTCUSDT",
                    "price_tick": "nobitex.pricePrecisions.BTCUSDT",
                    "minimum_order_notional_usdt": "nobitex.minOrders.usdt",
                },
            },
            None,
        )
    except (ArithmeticError, KeyError, RuntimeError, TypeError, ValueError) as exc:
        return None, f"{type(exc).__name__}:{exc}"


def _pin_rnda_metadata(
    output_dir: Path,
    manifest: dict[str, Any],
    market_metadata: dict[str, Any] | None,
    metadata_error: str | None,
) -> dict[str, Any]:
    manifest["rest_trade_seed_records"] = 0
    manifest["rest_trade_seed_skipped_by_policy"] = True
    manifest["market_metadata"] = market_metadata
    manifest["market_metadata_error"] = metadata_error
    manifest["rnda_trade_source_policy"] = "PUBLIC_WEBSOCKET_TRADES_ONLY"

    coverage = manifest.get("coverage_segment")
    if not isinstance(coverage, dict):
        coverage = {}
    previous_finished = os.environ.get(
        "ALIX_PREVIOUS_CAPTURE_FINISHED_AT_UTC", ""
    ).strip()
    if previous_finished:
        previous = datetime.fromisoformat(previous_finished.replace("Z", "+00:00"))
        started = datetime.fromisoformat(
            str(manifest["started_at_utc"]).replace("Z", "+00:00")
        )
        seconds = (started - previous).total_seconds()
        if seconds < 600.0:
            raise ValueError("ACTUAL_INTER_SEGMENT_GAP_BELOW_10_MINUTES")
        gap = {
            "start_utc": previous.isoformat(),
            "end_utc": started.isoformat(),
            "duration_seconds": round(seconds, 3),
            "status": "MEASURED",
        }
    else:
        gap = {"status": "FIRST_SEGMENT"}
    coverage["actual_inter_segment_gap"] = gap
    coverage["nominal_inter_segment_missing_minutes"] = 10
    coverage["capture_segments_must_not_be_joined_as_continuous"] = True
    manifest["coverage_segment"] = coverage

    manifest_path = output_dir / "manifest.json"
    raw = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    manifest_path.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    (output_dir / "manifest.sha256").write_text(
        f"{digest}  manifest.json\n", encoding="utf-8"
    )
    return manifest


def run_capture_segment(duration_minutes: int, output_dir: Path) -> dict[str, Any]:
    if duration_minutes != 110:
        raise ValueError("RND_A_SEGMENT_DURATION_MUST_BE_110_MINUTES")
    if os.environ.get("ALIX_MARKET", "BTCUSDT").upper() != "BTCUSDT":
        raise ValueError("RND_A_CAPTURE_MARKET_MUST_BE_BTCUSDT")
    if os.environ.get("ALIX_DRY_RUN", "true").lower() != "true":
        raise RuntimeError("RND_A_CAPTURE_DRY_RUN_GUARD_FAILED")
    if os.environ.get("ALIX_ALLOW_LIVE_TRADING", "false").lower() != "false":
        raise RuntimeError("RND_A_LIVE_TRADING_GUARD_FAILED")

    market_metadata, metadata_error = read_public_market_metadata()
    original_seed = capture._seed_recent_trades

    def suppress_rest_trade_seed(state: capture.CaptureState) -> None:
        del state

    capture._seed_recent_trades = suppress_rest_trade_seed
    os.environ["ALIX_DISABLE_REST_TRADE_SEED"] = "true"
    try:
        manifest = capture.run_capture(duration_minutes, output_dir)
    finally:
        capture._seed_recent_trades = original_seed
    if not isinstance(manifest, dict):
        raise TypeError("CAPTURE_ENGINE_MANIFEST_INVALID")
    return _pin_rnda_metadata(output_dir, manifest, market_metadata, metadata_error)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--duration-minutes", type=int, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    manifest = run_capture_segment(args.duration_minutes, args.output_dir)
    counts = manifest.get("record_counts", {})
    print(
        json.dumps(
            {
                "market": manifest.get("market"),
                "capture_status": manifest.get("capture_status"),
                "record_counts": counts,
                "market_metadata_present": manifest.get("market_metadata") is not None,
            },
            sort_keys=True,
        )
    )
    return (
        0
        if isinstance(counts, dict) and counts.get("orderbook") and counts.get("trades")
        else 1
    )


if __name__ == "__main__":
    raise SystemExit(main())
