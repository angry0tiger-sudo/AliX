"""Mock-only checks for the M14 Nobitex daily timestamp guard."""

from __future__ import annotations

import pytest

from scripts.fetch_m14_nobitex_daily import _validate_daily_grid


def test_daily_grid_reports_raw_pair_for_non_day_aligned_timestamp() -> None:
    prior = 1_700_000_000
    current = prior + 86_401
    rows = [{"timestamp": prior}, {"timestamp": current}]

    with pytest.raises(ValueError) as error:
        _validate_daily_grid("ETHUSDT", rows)

    message = str(error.value)
    assert "m14_daily_timestamp_grid_invalid:ETHUSDT" in message
    assert f"prior={prior}" in message
    assert f"current={current}" in message
    assert "delta_seconds=86401" in message
    assert "prior_utc=" in message
    assert "current_utc=" in message


def test_daily_grid_still_rejects_non_monotonic_timestamps() -> None:
    rows = [{"timestamp": 1_700_000_000}, {"timestamp": 1_699_999_999}]

    with pytest.raises(ValueError, match="non_monotonic"):
        _validate_daily_grid("ETHUSDT", rows)
