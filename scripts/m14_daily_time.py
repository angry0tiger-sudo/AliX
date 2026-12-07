"""Shared timestamp policy for Nobitex daily M14 candles.

Nobitex UDF daily candle boundaries can move by one hour around timezone
transitions. Adjacent daily bars are therefore accepted from 23 through 25
hours. Larger or shorter positive intervals are retained as explicit gaps;
duplicate and non-monotonic timestamps remain invalid.
"""

from __future__ import annotations

DAY_SECONDS = 86_400
MIN_DAILY_INTERVAL_SECONDS = 23 * 60 * 60
MAX_DAILY_INTERVAL_SECONDS = 25 * 60 * 60


def is_acceptable_daily_interval(delta_seconds: int) -> bool:
    """Return whether two timestamps represent adjacent daily candles."""
    return MIN_DAILY_INTERVAL_SECONDS <= delta_seconds <= MAX_DAILY_INTERVAL_SECONDS


def estimated_daily_steps(delta_seconds: int) -> int:
    """Estimate elapsed daily steps by nearest day, without hiding sub-day gaps."""
    if delta_seconds <= 0:
        raise ValueError("m14_daily_timestamps_not_monotonic")
    return max(1, (delta_seconds + DAY_SECONDS // 2) // DAY_SECONDS)


def missing_daily_intervals(timestamps: list[int]) -> int:
    """Count gaps while treating 23–25 hour intervals as one daily step."""
    missing = 0
    for prior, current in zip(timestamps, timestamps[1:]):
        delta = current - prior
        steps = estimated_daily_steps(delta)
        if not is_acceptable_daily_interval(delta):
            missing += max(1, steps - 1)
    return missing


def daily_gap_records(timestamps: list[int]) -> list[dict[str, int]]:
    """Return auditable positive timestamp jumps outside the accepted band."""
    gaps: list[dict[str, int]] = []
    for prior, current in zip(timestamps, timestamps[1:]):
        delta = current - prior
        steps = estimated_daily_steps(delta)
        if not is_acceptable_daily_interval(delta):
            gaps.append(
                {
                    "prior_timestamp": prior,
                    "current_timestamp": current,
                    "delta_seconds": delta,
                    "estimated_missing_daily_intervals": max(1, steps - 1),
                }
            )
    return gaps


def observed_history_days(timestamps: list[int]) -> int:
    """Estimate inclusive daily span while accounting for retained gaps."""
    if not timestamps:
        return 0
    return 1 + sum(
        estimated_daily_steps(current - prior)
        for prior, current in zip(timestamps, timestamps[1:])
    )


def daily_step_indices(timestamps: list[int]) -> list[int]:
    """Return elapsed daily-step indices from the first observed timestamp."""
    if not timestamps:
        return []
    indices = [0]
    for prior, current in zip(timestamps, timestamps[1:]):
        indices.append(indices[-1] + estimated_daily_steps(current - prior))
    return indices
