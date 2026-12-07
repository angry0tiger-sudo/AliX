"""Synthetic-only tests for M11 Bollinger/RSI/ADX and spot execution rules."""

from __future__ import annotations

from typing import cast

import numpy as np
import pandas as pd
import pytest

from scripts.run_m11_mean_reversion import (
    ADX_PERIOD,
    ATR_PERIOD,
    BOLLINGER_PERIOD,
    BOLLINGER_STDDEV,
    POSITION_FRACTION,
    RSI_PERIOD,
    STOP_ATR_MULTIPLE,
    _create_position,
    _resolve_stop_exit,
    _wilder_rma,
    add_mean_reversion_indicators,
    add_mean_reversion_signals,
)


def _bars(rows: int = 100) -> pd.DataFrame:
    dates = pd.date_range("2022-01-01T00:00:00Z", periods=rows, freq="1h")
    close = np.full(rows, 100.0, dtype=np.float64)
    return pd.DataFrame(
        {
            "date": dates,
            "open": close.copy(),
            "high": close + 1.0,
            "low": close - 1.0,
            "close": close,
            "volume": np.ones(rows, dtype=np.float64),
        }
    )


def test_registered_indicator_parameters_are_fixed() -> None:
    assert BOLLINGER_PERIOD == 20
    assert BOLLINGER_STDDEV == pytest.approx(2.0)
    assert RSI_PERIOD == 14
    assert ADX_PERIOD == 14
    assert ATR_PERIOD == 14
    assert POSITION_FRACTION == pytest.approx(0.50)
    assert STOP_ATR_MULTIPLE == pytest.approx(2.0)


def test_bollinger_uses_twenty_closes_and_population_standard_deviation() -> None:
    frame = _bars(30)
    close = np.arange(30, dtype=np.float64) + 100.0
    frame["open"] = close
    frame["high"] = close + 1.0
    frame["low"] = close - 1.0
    frame["close"] = close
    result = add_mean_reversion_indicators(frame)
    window = close[10:30]
    expected_middle = float(np.mean(window))
    expected_deviation = float(np.std(window, ddof=0))
    assert result.loc[29, "bollinger_middle"] == pytest.approx(expected_middle)
    assert result.loc[29, "bollinger_lower"] == pytest.approx(
        expected_middle - 2.0 * expected_deviation
    )
    assert result.loc[29, "bollinger_upper"] == pytest.approx(
        expected_middle + 2.0 * expected_deviation
    )


def test_rsi_wilder_reaches_one_hundred_and_zero_for_monotonic_moves() -> None:
    upward = _bars(60)
    close_up = 100.0 + np.arange(60, dtype=np.float64)
    upward["open"] = close_up
    upward["high"] = close_up + 1.0
    upward["low"] = close_up - 1.0
    upward["close"] = close_up
    downward = _bars(60)
    close_down = 200.0 - np.arange(60, dtype=np.float64)
    downward["open"] = close_down
    downward["high"] = close_down + 1.0
    downward["low"] = close_down - 1.0
    downward["close"] = close_down
    assert add_mean_reversion_indicators(upward).loc[59, "rsi_14"] == pytest.approx(
        100.0
    )
    assert add_mean_reversion_indicators(downward).loc[59, "rsi_14"] == pytest.approx(
        0.0
    )


def test_flat_price_series_has_neutral_rsi_and_zero_adx() -> None:
    result = add_mean_reversion_indicators(_bars(100))
    assert result.loc[99, "rsi_14"] == pytest.approx(50.0)
    assert cast(float, result.loc[99, "adx_14"]) == pytest.approx(0.0)
    assert cast(float, result.loc[99, "adx_14"]) < 25.0


def test_directional_trend_produces_adx_above_range_threshold() -> None:
    frame = _bars(100)
    close = 100.0 + np.arange(100, dtype=np.float64)
    frame["open"] = close
    frame["high"] = close + 1.0
    frame["low"] = close - 1.0
    frame["close"] = close
    result = add_mean_reversion_indicators(frame)
    assert cast(float, result.loc[99, "adx_14"]) > 25.0


def test_entry_signal_requires_lower_touch_rsi_and_adx_all_strictly() -> None:
    frame = pd.DataFrame(
        {
            "low": [9.0, 9.0, 9.0, 10.1],
            "close": [10.0] * 4,
            "bollinger_middle": [11.0] * 4,
            "bollinger_lower": [10.0] * 4,
            "rsi_14": [29.9, 30.0, 20.0, 20.0],
            "adx_14": [24.9, 20.0, 25.0, 20.0],
        }
    )
    result = add_mean_reversion_signals(frame)
    assert result["entry_signal"].tolist() == [True, False, False, False]


def test_bollinger_and_indicators_do_not_look_ahead() -> None:
    original = _bars(100)
    altered = original.copy()
    altered.loc[99, ["high", "low", "close"]] = [250.0, 50.0, 230.0]
    before = add_mean_reversion_indicators(original)
    after = add_mean_reversion_indicators(altered)
    for column in (
        "bollinger_middle",
        "bollinger_upper",
        "bollinger_lower",
        "rsi_14",
        "adx_14",
        "atr_14",
        "entry_signal",
    ):
        pd.testing.assert_series_equal(before.loc[:98, column], after.loc[:98, column])


def test_wilder_rma_seeds_from_first_fourteen_valid_values() -> None:
    values = np.arange(20, dtype=np.float64)
    result = _wilder_rma(values, 14)
    assert np.isnan(result[12])
    assert result[13] == pytest.approx(float(np.mean(values[:14])))
    assert result[14] == pytest.approx((result[13] * 13.0 + values[14]) / 14.0)


def test_stop_gap_fills_at_open_and_intrabar_touch_fills_at_stop() -> None:
    gap = _resolve_stop_exit(opened=90.0, low=88.0, stop_price=95.0)
    touch = _resolve_stop_exit(opened=100.0, low=94.0, stop_price=95.0)
    assert gap == (90.0, "stop_loss_gap")
    assert touch == (95.0, "stop_loss")


def test_position_uses_fifty_percent_nav_including_entry_fee() -> None:
    position = _create_position(
        signal_index=10,
        entry_index=11,
        entry_price=100.0,
        signal_atr=2.0,
        equity_before_entry=1_000.0,
        half_side_cost=0.0025,
    )
    assert position is not None
    assert position.cash_after_entry == pytest.approx(500.0)
    assert position.quantity * position.entry_price * (1.0 + 0.0025) == pytest.approx(
        500.0
    )
    assert position.stop_price == pytest.approx(96.0)
