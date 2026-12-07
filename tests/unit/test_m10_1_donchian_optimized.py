"""Synthetic-only tests for the frozen M10.1 Donchian/ATR rule."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from scripts.run_m10_1_donchian_optimized import (
    ATR_PERIOD,
    ATR_REFERENCE_PERIOD,
    DONCHIAN_ENTRY_PERIOD,
    DONCHIAN_EXIT_PERIOD,
    STOP_ATR_MULTIPLE,
    TARGET_ATR_MULTIPLE,
    add_donchian_atr_indicators,
    resolve_intrabar_exit,
    resample_hourly_to_4h,
)


def _bars(rows: int = 100, *, hours: int = 4) -> pd.DataFrame:
    dates = pd.date_range(
        "2022-01-01T00:00:00Z",
        periods=rows,
        freq=f"{hours}h",
    )
    close = np.full(rows, 100.0, dtype=np.float64)
    return pd.DataFrame(
        {
            "date": dates,
            "open": close.copy(),
            "high": np.full(rows, 101.0, dtype=np.float64),
            "low": np.full(rows, 99.0, dtype=np.float64),
            "close": close,
            "volume": np.ones(rows, dtype=np.float64),
        }
    )


def test_donchian_entry_channel_excludes_signal_candle() -> None:
    frame = _bars(90)
    frame.loc[89, ["high", "close"]] = [105.0, 104.0]

    result = add_donchian_atr_indicators(frame)

    assert result.loc[89, "donchian_high_15"] == pytest.approx(101.0)
    assert bool(result.loc[89, "long_breakout"])
    assert bool(result.loc[89, "high_volatility_regime"])
    assert bool(result.loc[89, "entry_signal"])


def test_m10_1_locked_parameter_deltas_are_exact() -> None:
    assert DONCHIAN_ENTRY_PERIOD == 15
    assert DONCHIAN_EXIT_PERIOD == 10
    assert ATR_PERIOD == 14
    assert ATR_REFERENCE_PERIOD == 50
    assert STOP_ATR_MULTIPLE == pytest.approx(1.5)
    assert TARGET_ATR_MULTIPLE == pytest.approx(3.0)


def test_entry_channel_uses_exactly_fifteen_previous_bars() -> None:
    frame = _bars(90)
    frame.loc[70, "high"] = 150.0

    result = add_donchian_atr_indicators(frame)

    assert result.loc[89, "donchian_high_15"] == pytest.approx(101.0)


def test_donchian_exit_channel_uses_previous_ten_completed_bars() -> None:
    frame = _bars(90)
    frame.loc[89, ["low", "close"]] = [95.0, 96.0]

    result = add_donchian_atr_indicators(frame)

    assert result.loc[89, "donchian_low_10"] == pytest.approx(99.0)
    assert bool(result.loc[89, "opposite_breakout"])


def test_flat_atr_does_not_pass_strict_high_volatility_gate() -> None:
    result = add_donchian_atr_indicators(_bars(100))

    assert result.loc[99, "atr_14"] == pytest.approx(2.0)
    assert result.loc[99, "atr_14_sma_50"] == pytest.approx(2.0)
    assert not bool(result.loc[99, "high_volatility_regime"])
    assert not bool(result.loc[99, "entry_signal"])


def test_future_price_change_does_not_change_prior_indicator_values() -> None:
    original = _bars(100)
    altered = original.copy()
    altered.loc[99, ["high", "close"]] = [500.0, 450.0]

    before = add_donchian_atr_indicators(original)
    after = add_donchian_atr_indicators(altered)

    for column in (
        "donchian_high_15",
        "donchian_low_10",
        "atr_14",
        "atr_14_sma_50",
        "entry_signal",
    ):
        pd.testing.assert_series_equal(
            before.loc[:98, column],
            after.loc[:98, column],
            check_names=True,
        )


def test_same_bar_stop_and_target_touch_resolves_to_stop() -> None:
    result = resolve_intrabar_exit(
        opened=100.0,
        high=109.0,
        low=94.0,
        stop_price=96.0,
        target_price=108.0,
    )

    assert result == (96.0, "stop_loss_both_touched")


def test_gap_through_stop_fills_at_bar_open() -> None:
    result = resolve_intrabar_exit(
        opened=93.0,
        high=96.0,
        low=92.0,
        stop_price=96.0,
        target_price=108.0,
    )

    assert result == (93.0, "stop_loss_gap")


def test_hourly_resampling_uses_ohlcv_aggregation_and_drops_partial_tail() -> None:
    dates = pd.date_range("2022-01-01T00:00:00Z", periods=9, freq="1h")
    frame = pd.DataFrame(
        {
            "date": dates,
            "open": [10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0],
            "high": [12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0, 20.0],
            "low": [9.0, 10.0, 11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0],
            "close": [11.0, 12.0, 13.0, 14.0, 15.0, 16.0, 17.0, 18.0, 19.0],
            "volume": [1.0] * 9,
        }
    )

    result = resample_hourly_to_4h(frame)

    assert len(result) == 2
    assert result.loc[0, "open"] == pytest.approx(10.0)
    assert result.loc[0, "high"] == pytest.approx(15.0)
    assert result.loc[0, "low"] == pytest.approx(9.0)
    assert result.loc[0, "close"] == pytest.approx(14.0)
    assert result.loc[0, "volume"] == pytest.approx(4.0)
    assert result.loc[0, "date"] == dates[3] + pd.Timedelta(hours=1)


def test_hourly_resampling_rejects_missing_candle_without_filling() -> None:
    frame = _bars(12, hours=1).drop(index=4).reset_index(drop=True)

    with pytest.raises(ValueError, match="gap_or_irregular"):
        resample_hourly_to_4h(frame)
