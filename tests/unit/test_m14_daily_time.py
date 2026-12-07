"""Unit tests for the shared M14 daily timestamp and gap policy."""

from __future__ import annotations

import pytest

from scripts.m14_daily_time import (
    MAX_DAILY_INTERVAL_SECONDS,
    MIN_DAILY_INTERVAL_SECONDS,
    daily_gap_records,
    daily_step_indices,
    estimated_daily_steps,
    is_acceptable_daily_interval,
    missing_daily_intervals,
    observed_history_days,
)


@pytest.mark.parametrize(
    "delta",
    [MIN_DAILY_INTERVAL_SECONDS, 86_400, MAX_DAILY_INTERVAL_SECONDS],
)
def test_daily_intervals_from_23_through_25_hours_are_contiguous(delta: int) -> None:
    assert is_acceptable_daily_interval(delta)
    assert missing_daily_intervals([1_700_000_000, 1_700_000_000 + delta]) == 0
    assert daily_gap_records([1_700_000_000, 1_700_000_000 + delta]) == []


@pytest.mark.parametrize("delta", [82_799, 90_001, 172_800, 259_200])
def test_intervals_outside_tolerance_are_explicit_gaps(delta: int) -> None:
    prior = 1_700_000_000
    timestamps = [prior, prior + delta]

    assert not is_acceptable_daily_interval(delta)
    assert missing_daily_intervals(timestamps) >= 1
    assert daily_gap_records(timestamps)[0]["delta_seconds"] == delta


def test_large_gap_counts_estimated_missing_daily_bars() -> None:
    assert estimated_daily_steps(172_800) == 2
    assert missing_daily_intervals([100, 100 + 172_800]) == 1
    assert missing_daily_intervals([100, 100 + 259_200]) == 2


def test_history_span_counts_calendar_daily_steps_across_dst_shift() -> None:
    timestamps = [1_647_894_600, 1_647_977_400, 1_647_977_400 + 86_400]

    assert observed_history_days(timestamps) == 3


@pytest.mark.parametrize("timestamps", [[100, 100], [101, 100]])
def test_duplicate_and_non_monotonic_timestamps_are_rejected(
    timestamps: list[int],
) -> None:
    with pytest.raises(ValueError, match="not_monotonic"):
        missing_daily_intervals(timestamps)



def test_weekly_day_indices_survive_dst_shifts_and_explicit_gaps() -> None:
    base = 1_700_000_000
    timestamps = [
        base,
        base + 82_800,  # 23-hour daily transition
        base + 82_800 + 90_000,  # 25-hour daily transition
        base + 82_800 + 90_000 + 172_800,  # retained two-day gap
    ]

    assert daily_step_indices(timestamps) == [0, 1, 2, 4]
