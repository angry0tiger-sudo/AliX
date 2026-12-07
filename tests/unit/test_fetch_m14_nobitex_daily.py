"""Mock-only checks for the M14 Nobitex daily timestamp guard."""

from __future__ import annotations

import pytest

from scripts.fetch_m14_nobitex_daily import (
    _missing_interval_count,
    _validate_daily_grid,
)
from scripts.m14_daily_time import daily_gap_records


def test_observed_23_hour_nobitex_daily_interval_is_accepted() -> None:
    rows = [
        {"timestamp": 1_647_894_600},
        {"timestamp": 1_647_977_400},
    ]

    _validate_daily_grid("ETHUSDT", rows)

    assert _missing_interval_count(rows) == 0
    assert daily_gap_records([row["timestamp"] for row in rows]) == []
    assert [row["timestamp"] for row in rows] == [1_647_894_600, 1_647_977_400]


def test_25_hour_daily_interval_is_accepted() -> None:
    prior = 1_700_000_000
    rows = [{"timestamp": prior}, {"timestamp": prior + 90_000}]

    _validate_daily_grid("ETHUSDT", rows)

    assert _missing_interval_count(rows) == 0
    assert daily_gap_records([row["timestamp"] for row in rows]) == []


def test_gap_outside_tolerance_is_retained_and_recorded() -> None:
    prior = 1_700_000_000
    current = prior + 172_800
    rows = [{"timestamp": prior}, {"timestamp": current}]

    _validate_daily_grid("ETHUSDT", rows)

    assert _missing_interval_count(rows) == 1
    assert daily_gap_records([row["timestamp"] for row in rows]) == [
        {
            "prior_timestamp": prior,
            "current_timestamp": current,
            "delta_seconds": 172_800,
            "estimated_missing_daily_intervals": 1,
        }
    ]
    assert rows[1]["timestamp"] == current


def test_non_monotonic_or_duplicate_timestamps_still_fail_closed() -> None:
    with pytest.raises(ValueError, match="non_monotonic"):
        _validate_daily_grid(
            "ETHUSDT",
            [{"timestamp": 1_700_000_001}, {"timestamp": 1_700_000_000}],
        )
    with pytest.raises(ValueError, match="non_monotonic"):
        _validate_daily_grid(
            "ETHUSDT",
            [{"timestamp": 1_700_000_000}, {"timestamp": 1_700_000_000}],
        )
