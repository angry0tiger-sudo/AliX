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
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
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
    seen: set[datetime] = set()
    prev: datetime | None = None
    for candle in candles:
        ts = candle.ts_utc.astimezone(UTC)
        if ts > cutoff:
            raise ValueError("candle_after_cutoff")
        if not candle.is_complete:
            raise ValueError("incomplete_candle")
        if ts in seen:
            raise ValueError("duplicate_candle")
        if prev is not None:
            delta = int((ts - prev).total_seconds())
            if delta <= 0:
                raise ValueError("non_monotonic_timestamp")
            if delta != expected_delta:
                raise ValueError("missing_interval")
        seen.add(ts)
        prev = ts


def dataset_sha256(payload: dict[str, Any]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def manifest_matches_dataset(manifest: dict[str, Any], dataset_payload: dict[str, Any]) -> bool:
    return manifest.get("dataset_sha256") == dataset_sha256(dataset_payload)
