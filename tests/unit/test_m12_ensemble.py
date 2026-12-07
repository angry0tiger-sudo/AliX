"""Synthetic-only tests for M12 ensemble resolution and 4h replay primitives."""

from __future__ import annotations

from typing import cast

import numpy as np
import pandas as pd
import pytest

from scripts.run_m12_ensemble import (
    BASE_POSITION_FRACTION,
    STOP_ATR_MULTIPLE,
    TARGET_ATR_MULTIPLE,
    _create_position,
    _rsi_column,
    _wilder_rma,
    add_m12_indicators,
    add_m12_signals,
    resolve_ensemble_signals,
    resolve_intrabar_exit,
    resample_hourly_to_4h,
)


def _hourly_bars(rows: int = 12) -> pd.DataFrame:
    dates = pd.date_range("2022-01-01T00:30:00Z", periods=rows, freq="1h")
    close = 100.0 + np.arange(rows, dtype=np.float64)
    return pd.DataFrame(
        {
            "date": dates,
            "open": close.copy(),
            "high": close + 2.0,
            "low": close - 2.0,
            "close": close,
            "volume": np.ones(rows, dtype=np.float64),
        }
    )


def _signal_frame() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "date": pd.date_range("2022-01-01T00:00:00Z", periods=4, freq="4h"),
            "open": [100.0] * 4,
            "high": [101.0] * 4,
            "low": [9.0, 9.0, 9.0, 11.0],
            "close": [10.0] * 4,
            "volume": [1.0] * 4,
            "donchian_high_20": [9.0] * 4,
            "donchian_low_10": [8.0, 11.0, 8.0, 8.0],
            "atr_14": [1.0] * 4,
            "atr_14_sma_50": [0.5, 0.5, 0.5, 0.5],
            "bollinger_middle": [12.0] * 4,
            "bollinger_lower": [10.0] * 4,
            "rsi_14": [29.9, 29.9, 30.0, 20.0],
            "adx_14": [24.9, 24.9, 24.9, 25.0],
        }
    )


def test_registered_parameters_are_locked() -> None:
    assert BASE_POSITION_FRACTION == pytest.approx(0.50)
    assert STOP_ATR_MULTIPLE == pytest.approx(2.0)
    assert TARGET_ATR_MULTIPLE == pytest.approx(3.0)


@pytest.mark.parametrize(
    ("trend_buy", "trend_sell", "mean_buy", "expected_action", "expected_size"),
    [
        (True, False, False, "BUY", 1),
        (False, False, True, "BUY", 1),
        (True, False, True, "BUY", 2),
        (False, True, True, "NO_TRADE_CONFLICT", 0),
        (False, True, False, "NO_TRADE", 0),
        (False, False, False, "NO_TRADE", 0),
        (True, True, False, "NO_TRADE_CONFLICT", 0),
        (True, True, True, "NO_TRADE_CONFLICT", 0),
    ],
)
def test_ensemble_truth_table(
    trend_buy: bool,
    trend_sell: bool,
    mean_buy: bool,
    expected_action: str,
    expected_size: int,
) -> None:
    decision = resolve_ensemble_signals(trend_buy, trend_sell, mean_buy)
    assert decision.action == expected_action
    assert decision.size_multiple == expected_size


def test_dual_buy_activates_both_components_and_double_size() -> None:
    decision = resolve_ensemble_signals(True, False, True)
    assert decision.action == "BUY"
    assert decision.size_multiple == 2
    assert decision.trend_active is True
    assert decision.mean_reversion_active is True


def test_single_buy_activates_only_the_originating_component() -> None:
    trend = resolve_ensemble_signals(True, False, False)
    reversion = resolve_ensemble_signals(False, False, True)
    assert trend.trend_active is True
    assert trend.mean_reversion_active is False
    assert reversion.trend_active is False
    assert reversion.mean_reversion_active is True


def test_4h_aggregation_uses_non_overlapping_groups_and_drops_tail() -> None:
    frame = _hourly_bars(9)
    result = resample_hourly_to_4h(frame)
    assert len(result) == 2
    assert result.loc[0, "open"] == pytest.approx(frame.loc[0, "open"])
    assert result.loc[0, "high"] == pytest.approx(frame.loc[:3, "high"].max())
    assert result.loc[0, "low"] == pytest.approx(frame.loc[:3, "low"].min())
    assert result.loc[0, "close"] == pytest.approx(frame.loc[3, "close"])
    assert result.loc[0, "volume"] == pytest.approx(4.0)
    assert result.loc[0, "date"] == frame.loc[3, "date"] + pd.Timedelta(hours=1)
    assert result.loc[1, "open"] == pytest.approx(frame.loc[4, "open"])


def test_4h_aggregation_fails_closed_on_hourly_gap() -> None:
    frame = _hourly_bars(9).drop(index=5).reset_index(drop=True)
    with pytest.raises(ValueError, match="m12_hourly_gap_or_irregular_interval"):
        resample_hourly_to_4h(frame)


def test_wilder_rma_uses_simple_mean_seed_then_recursive_update() -> None:
    values = np.arange(20, dtype=np.float64)
    result = _wilder_rma(values, 14)
    assert np.isnan(result[12])
    assert result[13] == pytest.approx(float(np.mean(values[:14])))
    assert result[14] == pytest.approx((result[13] * 13.0 + values[14]) / 14.0)


def test_rsi_flat_series_returns_fifty() -> None:
    result = _rsi_column(np.full(50, 100.0, dtype=np.float64))
    assert cast(float, result[-1]) == pytest.approx(50.0)


def test_m11_entry_thresholds_are_strict_and_combine_all_conditions() -> None:
    result = add_m12_signals(_signal_frame())
    assert result["mean_reversion_buy_signal"].tolist() == [
        True,
        False,
        False,
        False,
    ]


def test_donchian_breakout_requires_atr_filter_and_bearish_channel_is_distinct() -> (
    None
):
    result = add_m12_signals(_signal_frame())
    assert result["trend_buy_signal"].tolist() == [True, True, True, True]
    assert result["trend_sell_signal"].tolist() == [False, True, False, False]


def test_barrier_gap_fills_at_open_and_simultaneous_touch_is_adverse_first() -> None:
    assert resolve_intrabar_exit(95.0, 98.0, 94.0, 96.0, 106.0) == (
        95.0,
        "stop_loss_gap",
    )
    assert resolve_intrabar_exit(107.0, 108.0, 105.0, 96.0, 106.0) == (
        107.0,
        "take_profit_gap",
    )
    assert resolve_intrabar_exit(100.0, 107.0, 95.0, 96.0, 106.0) == (
        96.0,
        "stop_loss_both_touched",
    )
    assert resolve_intrabar_exit(100.0, 104.0, 97.0, 96.0, 106.0) is None


@pytest.mark.parametrize(("size_multiple", "expected_fraction"), [(1, 0.5), (2, 1.0)])
def test_position_sizing_is_fully_funded_and_capped_at_nav(
    size_multiple: int, expected_fraction: float
) -> None:
    position = _create_position(
        signal_index=10,
        entry_index=11,
        entry_price=100.0,
        signal_atr=2.0,
        equity_before_entry=1_000.0,
        half_side_cost=0.0025,
        size_multiple=size_multiple,
        trend_active=True,
        mean_reversion_active=size_multiple == 2,
    )
    assert position is not None
    allocation = 1_000.0 * expected_fraction
    assert position.cash_after_entry == pytest.approx(1_000.0 - allocation)
    assert position.quantity * position.entry_price * (1.0 + 0.0025) == pytest.approx(
        allocation
    )
    assert position.stop_price == pytest.approx(96.0)
    assert position.target_price == pytest.approx(106.0)


def test_indicator_pipeline_is_causal_for_earlier_closed_bars() -> None:
    frame = _hourly_bars(180)
    before = add_m12_indicators(frame)
    altered = frame.copy()
    altered.loc[179, ["high", "low", "close"]] = [500.0, 50.0, 450.0]
    after = add_m12_indicators(altered)
    for column in (
        "donchian_high_20",
        "donchian_low_10",
        "atr_14",
        "atr_14_sma_50",
        "bollinger_middle",
        "bollinger_lower",
        "rsi_14",
        "adx_14",
        "trend_buy_signal",
        "trend_sell_signal",
        "mean_reversion_buy_signal",
    ):
        pd.testing.assert_series_equal(
            before.loc[:178, column], after.loc[:178, column]
        )
