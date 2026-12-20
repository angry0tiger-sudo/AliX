"""Data-contract validators for future M21 research (no I/O, no network)."""

from __future__ import annotations

import hashlib
import json
import math
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ALLOWED_INTRADAY_TIMEFRAMES = {"15m": 15, "30m": 30, "1h": 60, "4h": 240}
PRE_HACK_DATA_CUTOFF_CEILING_UTC = "2025-06-17T23:59:59Z"
EXPECTED_CANDLES_PER_DAY = {15: 96, 30: 48, 60: 24, 240: 6}


def parse_utc(value: str) -> datetime:
    normalized = value.replace("Z", "+00:00")
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        raise ValueError("timezone_required")
    return parsed.astimezone(UTC)


def validate_timeframe(value: str) -> int:
    if value not in ALLOWED_INTRADAY_TIMEFRAMES:
        raise ValueError("timeframe_not_allowed")
    return ALLOWED_INTRADAY_TIMEFRAMES[value]


def validate_cutoff_not_after_pre_hack(value: str) -> datetime:
    cutoff = parse_utc(value)
    ceiling = parse_utc(PRE_HACK_DATA_CUTOFF_CEILING_UTC)
    if cutoff > ceiling:
        raise ValueError("cutoff_exceeds_pre_hack_ceiling")
    return cutoff


@dataclass(frozen=True)
class Candle:
    ts_utc: datetime
    open: float
    high: float
    low: float
    close: float
    volume: float
    is_complete: bool = True
    symbol: str = "UNKNOWN"
    timeframe: str = "1h"


def _is_finite_positive(value: float) -> bool:
    return math.isfinite(value) and value > 0


def _is_finite_non_negative(value: float) -> bool:
    return math.isfinite(value) and value >= 0


def _validate_candle_timestamp(
    candle: Candle,
    *,
    timeframe: str,
    cutoff: datetime,
    expected_delta: int,
) -> datetime:
    if candle.ts_utc.tzinfo is None:
        raise ValueError("timezone_required")
    ts = candle.ts_utc.astimezone(UTC)
    if candle.timeframe != timeframe:
        raise ValueError("timeframe_mismatch")
    if int(ts.timestamp()) % expected_delta != 0:
        raise ValueError("timestamp_not_aligned_to_timeframe")
    close_time = ts.timestamp() + expected_delta
    if close_time > cutoff.timestamp() + 1e-9:
        raise ValueError("candle_close_after_cutoff")
    if not candle.is_complete:
        raise ValueError("incomplete_candle")
    return ts


def _validate_candle_prices(candle: Candle) -> None:
    prices = (
        ("open", candle.open),
        ("high", candle.high),
        ("low", candle.low),
        ("close", candle.close),
    )
    for name, val in prices:
        if not _is_finite_positive(float(val)):
            raise ValueError(f"invalid_price_{name}")
    if not _is_finite_non_negative(float(candle.volume)):
        raise ValueError("invalid_volume")
    if candle.high < max(candle.open, candle.close, candle.low):
        raise ValueError("invalid_ohlc")
    if candle.low > min(candle.open, candle.close, candle.high):
        raise ValueError("invalid_ohlc")


def validate_candles(
    candles: list[Candle],
    *,
    timeframe: str,
    data_cutoff_utc: str,
) -> None:
    minutes = validate_timeframe(timeframe)
    cutoff = validate_cutoff_not_after_pre_hack(data_cutoff_utc)
    if not candles:
        raise ValueError("no_candles")
    expected_delta = minutes * 60
    seen: set[tuple[str, str, datetime]] = set()
    prev_by_symbol: dict[tuple[str, str], datetime] = {}
    for candle in candles:
        ts = _validate_candle_timestamp(
            candle,
            timeframe=timeframe,
            cutoff=cutoff,
            expected_delta=expected_delta,
        )
        _validate_candle_prices(candle)
        key = (candle.symbol, candle.timeframe, ts)
        if key in seen:
            raise ValueError("duplicate_candle")
        sym_key = (candle.symbol, candle.timeframe)
        prev = prev_by_symbol.get(sym_key)
        if prev is not None:
            delta = int((ts - prev).total_seconds())
            if delta <= 0:
                raise ValueError("non_monotonic_timestamp")
            if delta != expected_delta:
                raise ValueError("missing_interval")
        seen.add(key)
        prev_by_symbol[sym_key] = ts


def canonical_dataset_payload(payload: dict[str, Any]) -> str:
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )


def dataset_sha256(payload: dict[str, Any]) -> str:
    canonical = canonical_dataset_payload(payload).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def manifest_matches_dataset(
    manifest: dict[str, Any],
    dataset_payload: dict[str, Any],
) -> bool:
    expected = dataset_sha256(dataset_payload)
    actual = manifest.get("dataset_sha256")
    return isinstance(actual, str) and actual == expected


def _validate_relative_output_parts(path: str) -> list[str]:
    raw = path.replace("\\", "/")
    if not raw or raw.startswith("/") or "\x00" in raw:
        raise ValueError("output_path_not_allowed")
    parts = raw.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise ValueError("output_path_not_allowed")
    if any(":" in part for part in parts):
        raise ValueError("output_path_not_allowed")
    return parts


def _validate_reports_prefix(
    parts: list[str],
    reports_root: str,
) -> tuple[Path, list[str]]:
    root_raw = reports_root.replace("\\", "/").strip("/")
    root_parts = root_raw.split("/") if root_raw else []
    if not root_parts:
        raise ValueError("output_path_must_be_under_reports")
    root_depth = len(root_parts)
    if len(parts) <= root_depth or parts[:root_depth] != root_parts:
        raise ValueError("output_path_must_be_under_reports")
    return Path(*root_parts), parts[root_depth:]


def _validate_symlink_containment(root: Path, rel_parts: list[str]) -> Path:
    if root.is_symlink():
        raise ValueError("output_path_symlink_escape")
    if root.exists() and not root.is_dir():
        raise ValueError("output_path_not_allowed")
    root_resolved = root.resolve()
    cur = root
    for part in rel_parts[:-1]:
        cur = cur / part
        if cur.is_symlink():
            raise ValueError("output_path_symlink_escape")
        if cur.exists() and not cur.is_dir():
            raise ValueError("output_path_not_allowed")
    target = root.joinpath(*rel_parts)
    if target.is_symlink():
        raise ValueError("output_path_symlink_escape")
    try:
        target.resolve().relative_to(root_resolved)
    except (OSError, ValueError) as exc:
        raise ValueError("output_path_symlink_escape") from exc
    return target


def validate_output_path(path: str, *, reports_root: str = "reports") -> str:
    parts = _validate_relative_output_parts(path)
    root, rel_parts = _validate_reports_prefix(parts, reports_root)
    target = _validate_symlink_containment(root, rel_parts)
    return target.as_posix()


def _aggregate_day_candles(
    symbol: str,
    timeframe: str,
    day: str,
    ordered: list[Candle],
    *,
    expected: int,
    expected_delta: int,
) -> dict[str, Any]:
    if len(ordered) != expected:
        raise ValueError("incomplete_day")
    high = ordered[0].high
    low = ordered[0].low
    volume = 0.0
    for previous, current in zip(ordered, ordered[1:]):
        delta = int((current.ts_utc - previous.ts_utc).total_seconds())
        if delta != expected_delta:
            raise ValueError("missing_interval")
    for candle in ordered:
        high = max(high, candle.high)
        low = min(low, candle.low)
        volume += candle.volume
    return {
        "symbol": symbol,
        "timeframe": timeframe,
        "day_utc": day,
        "open": ordered[0].open,
        "high": high,
        "low": low,
        "close": ordered[-1].close,
        "volume": volume,
        "candle_count": len(ordered),
    }


def aggregate_intraday_to_daily(
    candles: list[Candle],
    *,
    timeframe: str,
    data_cutoff_utc: str,
) -> list[dict[str, Any]]:
    """Aggregate validated intraday UTC candles into daily OHLCV (fail-closed)."""
    validate_candles(candles, timeframe=timeframe, data_cutoff_utc=data_cutoff_utc)
    minutes = validate_timeframe(timeframe)
    expected = EXPECTED_CANDLES_PER_DAY[minutes]
    expected_delta = minutes * 60
    buckets: dict[tuple[str, str, str], list[Candle]] = {}
    for candle in candles:
        ts = candle.ts_utc.astimezone(UTC)
        day = ts.date().isoformat()
        key = (candle.symbol, candle.timeframe, day)
        buckets.setdefault(key, []).append(candle)
    out: list[dict[str, Any]] = []
    for (symbol, tf, day), items in sorted(buckets.items()):
        ordered = sorted(items, key=lambda candle: candle.ts_utc)
        out.append(
            _aggregate_day_candles(
                symbol,
                tf,
                day,
                ordered,
                expected=expected,
                expected_delta=expected_delta,
            )
        )
    return out
