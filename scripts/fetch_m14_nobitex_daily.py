"""Capture the fixed PRE-HACK daily OHLCV universe from Nobitex public UDF only.

This script is intentionally limited to five registered altcoins and a frozen
2021-10-31 through 2025-06-17 PRE-HACK window. It never requests BTC, Holdout,
Post-hack, external venues, private endpoints, or authenticated resources.
"""

from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
from http.client import HTTPSConnection, HTTPException
import hashlib
import json
import math
from pathlib import Path
import ssl
import time
from typing import Any
from urllib.parse import urlencode

from scripts.m14_daily_time import (
    DAY_SECONDS,
    MAX_DAILY_INTERVAL_SECONDS,
    MIN_DAILY_INTERVAL_SECONDS,
    daily_gap_records,
    missing_daily_intervals,
    observed_history_days,
)

ENDPOINT_HOST = "apiv2.nobitex.ir"
ENDPOINT_PATH = "/market/udf/history"
SCHEMA_VERSION = "alix.m14.nobitex-daily-dataset.v1"
SYMBOLS = ("ETHUSDT", "ADAUSDT", "XRPUSDT", "DOGEUSDT", "LINKUSDT")
START_TIMESTAMP = 1_635_712_200
END_TIMESTAMP = 1_750_192_200
MIN_HISTORY_DAYS = 730
WINDOW_DAYS = 350
MAX_RESPONSE_CANDLES = 500
TRANSIENT_STATUSES = frozenset({408, 425, 429, 500, 502, 503, 504})


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def request_public_json(params: dict[str, str]) -> dict[str, Any]:
    query = urlencode(params)
    last_error = "unknown"
    for attempt in range(5):
        connection = HTTPSConnection(
            ENDPOINT_HOST,
            timeout=25,
            context=ssl.create_default_context(),
        )
        retry_after: str | None = None
        try:
            connection.request(
                "GET",
                f"{ENDPOINT_PATH}?{query}",
                headers={
                    "Accept": "application/json",
                    "User-Agent": "AliX-M14-Public-Daily-OHLCV/1.0",
                },
            )
            response = connection.getresponse()
            body = response.read()
            if response.status == 200:
                payload = json.loads(body.decode("utf-8"))
                if not isinstance(payload, dict):
                    raise ValueError("m14_nobitex_payload_not_object")
                return payload
            if response.status not in TRANSIENT_STATUSES:
                raise RuntimeError(f"m14_nobitex_http_status:{response.status}")
            retry_after = response.getheader("Retry-After")
            last_error = f"http_{response.status}"
        except (HTTPException, TimeoutError, OSError, json.JSONDecodeError) as exc:
            last_error = type(exc).__name__
        finally:
            connection.close()
        if attempt == 4:
            break
        try:
            delay = float(retry_after) if retry_after is not None else float(2**attempt)
        except (TypeError, ValueError):
            delay = float(2**attempt)
        time.sleep(min(max(delay, 1.0), 30.0))
    raise RuntimeError(f"m14_nobitex_request_failed:{last_error}") from None


def _payload_arrays(payload: dict[str, Any]) -> list[list[Any]]:
    names = ("t", "o", "h", "l", "c", "v")
    arrays: list[list[Any]] = []
    for name in names:
        values = payload.get(name)
        if not isinstance(values, list):
            raise ValueError("m14_nobitex_arrays_missing")
        arrays.append(values)
    lengths = {len(values) for values in arrays}
    if len(lengths) != 1:
        raise ValueError("m14_nobitex_array_length_mismatch")
    if lengths and next(iter(lengths)) > MAX_RESPONSE_CANDLES:
        raise ValueError("m14_nobitex_response_exceeds_documented_limit")
    return arrays


def _finite_number(raw: Any) -> float:
    try:
        value = float(raw)
    except (TypeError, ValueError):
        raise ValueError("m14_nobitex_value_invalid") from None
    if not math.isfinite(value):
        raise ValueError("m14_nobitex_value_not_finite")
    return value


def _parse_daily_row(index: int, arrays: list[list[Any]]) -> dict[str, Any]:
    raw_timestamp = arrays[0][index]
    if isinstance(raw_timestamp, bool) or not isinstance(raw_timestamp, int):
        raise ValueError("m14_nobitex_timestamp_invalid")
    numbers = [_finite_number(arrays[column][index]) for column in range(1, 6)]
    opened, high, low, close, volume = numbers
    if min(opened, high, low, close) <= 0 or volume < 0:
        raise ValueError("m14_nobitex_price_or_volume_out_of_range")
    if high < max(opened, close) or low > min(opened, close) or high < low:
        raise ValueError("m14_nobitex_ohlc_invariant_failed")
    return {
        "timestamp": raw_timestamp,
        "date": datetime.fromtimestamp(raw_timestamp, timezone.utc)
        .isoformat()
        .replace("+00:00", "Z"),
        "open": opened,
        "high": high,
        "low": low,
        "close": close,
        "volume": volume,
    }


def parse_daily_payload(payload: dict[str, Any]) -> list[dict[str, Any]]:
    status = payload.get("s")
    if status == "no_data":
        return []
    if status != "ok":
        raise ValueError(f"m14_nobitex_udf_status:{status}")
    arrays = _payload_arrays(payload)
    return [_parse_daily_row(index, arrays) for index in range(len(arrays[0]))]


def _merge_daily_batch(
    symbol: str,
    rows_by_timestamp: dict[int, dict[str, Any]],
    batch: list[dict[str, Any]],
) -> None:
    for row in batch:
        stamp = int(row["timestamp"])
        if START_TIMESTAMP <= stamp and stamp + DAY_SECONDS <= END_TIMESTAMP:
            prior = rows_by_timestamp.get(stamp)
            if prior is not None and prior != row:
                raise ValueError(f"m14_conflicting_duplicate_candle:{symbol}")
            rows_by_timestamp[stamp] = row


def _fetch_daily_chunk(
    symbol: str,
    cursor: int,
    chunk_end: int,
    rows_by_timestamp: dict[int, dict[str, Any]],
) -> str | None:
    request_from = max(START_TIMESTAMP - DAY_SECONDS, cursor - 2 * DAY_SECONDS)
    request_to = min(END_TIMESTAMP - 1, chunk_end + 2 * DAY_SECONDS)
    params = {
        "symbol": symbol,
        "resolution": "D",
        "from": str(request_from),
        "to": str(request_to),
    }
    try:
        batch = parse_daily_payload(request_public_json(params))
        _merge_daily_batch(symbol, rows_by_timestamp, batch)
    except (RuntimeError, ValueError) as exc:
        return f"{cursor}:{chunk_end}:{exc}"
    return None


def _validate_daily_grid(symbol: str, rows: list[dict[str, Any]]) -> None:
    timestamps = [int(row["timestamp"]) for row in rows]
    for prior, current in zip(timestamps, timestamps[1:]):
        if current <= prior:
            raise ValueError(
                f"m14_daily_timestamp_grid_invalid:{symbol}:"
                f"non_monotonic:prior={prior}:current={current}:"
                f"delta_seconds={current - prior}"
            )
    # Positive intervals outside 23–25 hours are retained and explicitly
    # recorded as daily gaps in the symbol manifest; they are not fabricated.


def fetch_symbol(symbol: str) -> tuple[list[dict[str, Any]], list[str]]:
    rows_by_timestamp: dict[int, dict[str, Any]] = {}
    errors: list[str] = []
    chunk_seconds = WINDOW_DAYS * DAY_SECONDS
    cursor = START_TIMESTAMP
    while cursor <= END_TIMESTAMP:
        chunk_end = min(cursor + chunk_seconds, END_TIMESTAMP)
        error = _fetch_daily_chunk(symbol, cursor, chunk_end, rows_by_timestamp)
        if error is not None:
            errors.append(error)
        cursor = chunk_end + DAY_SECONDS
        if cursor <= END_TIMESTAMP:
            time.sleep(1.1)
    rows = [rows_by_timestamp[key] for key in sorted(rows_by_timestamp)]
    _validate_daily_grid(symbol, rows)
    return rows, errors


def _write_symbol_csv(csv_path: Path, rows: list[dict[str, Any]]) -> None:
    with csv_path.open("x", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=("date", "open", "high", "low", "close", "volume")
        )
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "date": row["date"],
                    "open": format(float(row["open"]), ".12g"),
                    "high": format(float(row["high"]), ".12g"),
                    "low": format(float(row["low"]), ".12g"),
                    "close": format(float(row["close"]), ".12g"),
                    "volume": format(float(row["volume"]), ".12g"),
                }
            )


def _missing_interval_count(rows: list[dict[str, Any]]) -> int:
    timestamps = [int(row["timestamp"]) for row in rows]
    return missing_daily_intervals(timestamps)


def _symbol_manifest(
    *,
    output_dir: Path,
    symbol: str,
    rows: list[dict[str, Any]],
    errors: list[str],
    commit_sha: str,
    retrieved_at: datetime,
    digest: str,
    missing: int,
) -> dict[str, Any]:
    csv_path = output_dir / f"{symbol.lower()}_1d.csv"
    timestamps = [int(row["timestamp"]) for row in rows]
    history_days = observed_history_days(timestamps)
    last_timestamp = int(rows[-1]["timestamp"]) if rows else None
    last_close_timestamp = (
        last_timestamp + DAY_SECONDS if last_timestamp is not None else None
    )
    return {
        "schema_version": SCHEMA_VERSION,
        "provider": "Nobitex public UDF history API",
        "endpoint": ENDPOINT_PATH,
        "resolution": "D",
        "interval_seconds": DAY_SECONDS,
        "daily_interval_min_seconds": MIN_DAILY_INTERVAL_SECONDS,
        "daily_interval_max_seconds": MAX_DAILY_INTERVAL_SECONDS,
        "symbol": symbol,
        "market_type": "Spot",
        "quote_currency": "USDT",
        "data_scope": "PRE_HACK_ONLY",
        "requested_start_timestamp": START_TIMESTAMP,
        "requested_end_timestamp": END_TIMESTAMP,
        "start_timestamp": int(rows[0]["timestamp"]) if rows else None,
        "end_timestamp": last_timestamp,
        "end_candle_close_timestamp": last_close_timestamp,
        "last_candle_completed_by_cutoff": (
            last_close_timestamp is not None and last_close_timestamp <= END_TIMESTAMP
        ),
        "start_utc": rows[0]["date"] if rows else None,
        "end_utc": rows[-1]["date"] if rows else None,
        "row_count": len(rows),
        "history_days": history_days,
        "minimum_history_days": MIN_HISTORY_DAYS,
        "minimum_two_year_history_met": history_days >= MIN_HISTORY_DAYS,
        "missing_daily_intervals": missing,
        "daily_gaps": daily_gap_records(timestamps),
        "request_errors": errors,
        "csv_file": csv_path.name,
        "csv_sha256": digest,
        "retrieved_at_utc": retrieved_at.astimezone(timezone.utc).isoformat(),
        "capture_code_commit_sha": commit_sha,
        "source_policy": "NOBITEX_PUBLIC_API_ONLY_NO_BACKFILL",
        "credentials_used": False,
        "private_api_calls": 0,
        "external_venue_calls": 0,
        "holdout_access": False,
        "posthack_access": False,
        "paper_orders": 0,
        "real_order_attempts": 0,
        "Champion": None,
        "order_permission": False,
        "trading_authorization": "NO-GO",
    }


def write_symbol(
    output_dir: Path,
    symbol: str,
    rows: list[dict[str, Any]],
    errors: list[str],
    commit_sha: str,
    retrieved_at: datetime,
) -> dict[str, Any]:
    csv_path = output_dir / f"{symbol.lower()}_1d.csv"
    manifest_path = output_dir / f"{symbol.lower()}_1d.manifest.json"
    _write_symbol_csv(csv_path, rows)
    digest = sha256_file(csv_path)
    missing = _missing_interval_count(rows)
    manifest = _symbol_manifest(
        output_dir=output_dir,
        symbol=symbol,
        rows=rows,
        errors=errors,
        commit_sha=commit_sha,
        retrieved_at=retrieved_at,
        digest=digest,
        missing=missing,
    )
    manifest_path.write_text(
        json.dumps(manifest, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return manifest


def run_capture(output_dir: Path, commit_sha: str) -> dict[str, Any]:
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError("m14_immutable_output_directory_not_empty")
    output_dir.mkdir(parents=True, exist_ok=True)
    retrieved_at = datetime.now(timezone.utc)
    symbol_manifests: dict[str, dict[str, Any]] = {}
    for symbol in SYMBOLS:
        rows, errors = fetch_symbol(symbol)
        symbol_manifests[symbol] = write_symbol(
            output_dir, symbol, rows, errors, commit_sha, retrieved_at
        )
    aggregate: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "dataset_id": "ALIX-M14-NOBITEX-DAILY-PREHACK-01",
        "provider": "Nobitex public UDF history API",
        "endpoint": ENDPOINT_PATH,
        "resolution": "D",
        "data_scope": "PRE_HACK_ONLY",
        "requested_start_timestamp": START_TIMESTAMP,
        "requested_end_timestamp": END_TIMESTAMP,
        "candle_completion_cutoff_timestamp": END_TIMESTAMP,
        "candle_cutoff_policy": "exclude_daily_candles_whose_close_is_after_cutoff",
        "requested_start_utc": "2021-10-31T20:30:00Z",
        "requested_end_utc": "2025-06-17T20:30:00Z",
        "minimum_history_days_per_symbol": MIN_HISTORY_DAYS,
        "daily_interval_min_seconds": MIN_DAILY_INTERVAL_SECONDS,
        "daily_interval_max_seconds": MAX_DAILY_INTERVAL_SECONDS,
        "gap_policy": (
            "retain raw candles; accept adjacent 23-25 hour daily intervals; "
            "record intervals outside that band as gaps; never interpolate"
        ),
        "symbol_count": len(SYMBOLS),
        "symbols": symbol_manifests,
        "capture_status": (
            "COMPLETE"
            if all(item["row_count"] > 0 for item in symbol_manifests.values())
            else "PARTIAL"
        ),
        "capture_code_commit_sha": commit_sha,
        "retrieved_at_utc": retrieved_at.isoformat(),
        "source_policy": "NOBITEX_PUBLIC_API_ONLY_NO_BACKFILL",
        "public_api_only": True,
        "credentials_used": False,
        "private_api_calls": 0,
        "external_venue_calls": 0,
        "holdout_access": False,
        "posthack_access": False,
        "new_btc_capture": False,
        "paper_orders": 0,
        "real_order_attempts": 0,
        "Champion": None,
        "order_permission": False,
        "trading_authorization": "NO-GO",
    }
    aggregate_path = output_dir / "m14_data_manifest.json"
    aggregate_path.write_text(
        json.dumps(aggregate, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    aggregate_digest = sha256_file(aggregate_path)
    aggregate["aggregate_manifest_sha256"] = aggregate_digest
    aggregate_path.with_suffix(".json.sha256").write_text(
        f"{aggregate_digest}  {aggregate_path.name}\n", encoding="utf-8"
    )
    return aggregate


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--commit-sha", default="UNKNOWN")
    args = parser.parse_args()
    report = run_capture(args.output_dir, args.commit_sha)
    print(json.dumps(report, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
