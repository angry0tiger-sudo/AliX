"""Data-contract validators for future M21 research (no I/O, no network)."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

ALLOWED_INTRADAY_TIMEFRAMES = {"15m": 15, "30m": 30, "1h": 60, "4h": 240}
PRE_HACK_DATA_CUTOFF_CEILING_UTC = "2025-06-17T23:59:59Z"


def parse_utc(value: str) -> datetime:
    normalized = value.replace("Z", "+00:00")
    if "+" not in normalized[10:] and normalized.count("-") < 3:
        # naive datetime like 2025-06-17T00:00:00
        raise ValueError("timezone_required")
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
    return isinstance(value, (int, float)) and value == value and abs(value) != float("inf") and value > 0


def _is_finite_non_negative(value: float) -> bool:
    return isinstance(value, (int, float)) and value == value and abs(value) != float("inf") and value >= 0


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
        for name, val in [("open", candle.open), ("high", candle.high), ("low", candle.low), ("close", candle.close)]:
            if not _is_finite_positive(float(val)):
                raise ValueError(f"invalid_price_{name}")
        if not _is_finite_non_negative(float(candle.volume)):
            raise ValueError("invalid_volume")
        if candle.high < max(candle.open, candle.close, candle.low):
            raise ValueError("invalid_ohlc")
        if candle.low > min(candle.open, candle.close, candle.high):
            raise ValueError("invalid_ohlc")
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
    return json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def dataset_sha256(payload: dict[str, Any]) -> str:
    return hashlib.sha256(canonical_dataset_payload(payload).encode("utf-8")).hexdigest()


def manifest_matches_dataset(manifest: dict[str, Any], dataset_payload: dict[str, Any]) -> bool:
    expected = dataset_sha256(dataset_payload)
    actual = manifest.get("dataset_sha256")
    if actual is None:
        return False
    return actual == expected


def validate_output_path(path: str) -> str:
    normalized = path.replace('\\', '/')
    if normalized.startswith('/') or normalized.startswith('../') or '/../' in normalized or normalized == '..':
        raise ValueError('output_path_not_allowed')
    if not normalized.startswith('reports/'):
        raise ValueError('output_path_must_be_under_reports')
    if ':' in normalized.split('/')[0]:
        raise ValueError('output_path_not_allowed')
    return path
