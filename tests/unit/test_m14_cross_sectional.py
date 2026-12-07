"""Mock-only tests for M14 ranking, barrier execution and return accounting."""

from __future__ import annotations

import numpy as np
import pytest

from scripts.run_m14_cross_sectional import (
    _has_daily_window,
    _validate_minimum_history_registration,
    apply_round_trip_cost,
    calculate_metrics,
    select_top_two,
    simulate_trade,
)


def _bar(
    opened: float = 100.0,
    high: float = 105.0,
    low: float = 95.0,
    close: float = 100.0,
) -> dict[str, float]:
    return {"open": opened, "high": high, "low": low, "close": close}


def test_selects_two_highest_predictions() -> None:
    selected = select_top_two(
        {
            "ETHUSDT": 0.08,
            "ADAUSDT": 0.02,
            "XRPUSDT": 0.06,
            "DOGEUSDT": 0.01,
            "LINKUSDT": 0.04,
        }
    )
    assert selected == ["ETHUSDT", "XRPUSDT"]


def test_selects_top_two_even_when_all_predictions_are_negative() -> None:
    selected = select_top_two(
        {
            "ETHUSDT": -0.02,
            "ADAUSDT": -0.01,
            "XRPUSDT": -0.04,
            "DOGEUSDT": -0.03,
            "LINKUSDT": -0.05,
        }
    )
    assert selected == ["ADAUSDT", "ETHUSDT"]


def test_prediction_ties_break_by_symbol() -> None:
    selected = select_top_two(
        {
            "ETHUSDT": 0.1,
            "ADAUSDT": 0.1,
            "XRPUSDT": 0.1,
            "DOGEUSDT": 0.0,
            "LINKUSDT": -0.1,
        }
    )
    assert selected == ["ADAUSDT", "ETHUSDT"]


def test_selection_rejects_missing_or_non_finite_scores() -> None:
    with pytest.raises(ValueError, match="universe_mismatch"):
        select_top_two({"ETHUSDT": 0.1})
    with pytest.raises(ValueError, match="non_finite"):
        select_top_two(
            {
                "ETHUSDT": 0.1,
                "ADAUSDT": 0.2,
                "XRPUSDT": float("nan"),
                "DOGEUSDT": 0.0,
                "LINKUSDT": -0.1,
            }
        )


def test_stop_loss_triggers_at_registered_stop_level() -> None:
    bars = [_bar() for _ in range(7)]
    bars[2] = _bar(high=102.0, low=88.0)
    result, reason = simulate_trade(entry_price=100.0, holding_bars=bars)
    assert result == pytest.approx(-0.10)
    assert reason == "STOP"


def test_take_profit_triggers_at_registered_target_level() -> None:
    bars = [_bar() for _ in range(7)]
    bars[1] = _bar(high=125.0, low=99.0)
    result, reason = simulate_trade(entry_price=100.0, holding_bars=bars)
    assert result == pytest.approx(0.20)
    assert reason == "TAKE_PROFIT"


def test_stop_has_priority_when_both_barriers_hit_in_same_daily_bar() -> None:
    bars = [_bar() for _ in range(7)]
    bars[3] = _bar(high=125.0, low=85.0)
    result, reason = simulate_trade(entry_price=100.0, holding_bars=bars)
    assert result == pytest.approx(-0.10)
    assert reason == "STOP"


def test_gap_through_stop_exits_at_open() -> None:
    bars = [_bar() for _ in range(7)]
    bars[0] = _bar(opened=85.0, high=91.0, low=80.0, close=88.0)
    result, reason = simulate_trade(entry_price=100.0, holding_bars=bars)
    assert result == pytest.approx(-0.15)
    assert reason == "STOP_GAP"


def test_time_exit_uses_open_after_seven_holding_bars() -> None:
    bars = [_bar() for _ in range(7)]
    bars[-1]["time_exit_open"] = 110.0
    result, reason = simulate_trade(entry_price=100.0, holding_bars=bars)
    assert result == pytest.approx(0.10)
    assert reason == "TIME_EXIT"


@pytest.mark.parametrize(("cost", "expected"), [(50, 0.095), (90, 0.091)])
def test_round_trip_cost_is_subtracted_once(cost: int, expected: float) -> None:
    assert apply_round_trip_cost(0.10, cost) == pytest.approx(expected)


def test_net_loss_is_capped_at_one_hundred_percent() -> None:
    assert apply_round_trip_cost(-1.5, 90) == -1.0


def test_metrics_use_asset_trades_and_compounded_cohort_nav() -> None:
    metrics = calculate_metrics(
        trade_returns=[0.10, -0.05, 0.20, -0.10],
        cohort_returns=[0.025, 0.05],
    )
    assert metrics["net_profit_factor"] == pytest.approx(2.0)
    assert metrics["completed_asset_trades"] == 4
    assert metrics["completed_cohorts"] == 2
    assert metrics["ending_nav_multiple"] == pytest.approx(1.07625)
    assert metrics["max_drawdown"] == pytest.approx(0.0)


@pytest.mark.parametrize("delta", [82_800, 86_400, 90_000])
def test_feature_and_execution_windows_accept_daily_dst_boundaries(delta: int) -> None:
    timestamps = np.asarray(
        [1_700_000_000, 1_700_000_000 + delta, 1_700_000_000 + delta + 86_400],
        dtype=np.int64,
    )

    assert _has_daily_window(timestamps, 0, 3)


def test_feature_and_execution_windows_reject_large_daily_gaps() -> None:
    timestamps = np.asarray(
        [1_700_000_000, 1_700_000_000 + 86_400, 1_700_000_000 + 259_200],
        dtype=np.int64,
    )

    assert not _has_daily_window(timestamps, 0, 3)



def test_minimum_history_reads_the_registered_adr094_key() -> None:
    _validate_minimum_history_registration(
        {"data": {"minimum_history_days_per_altcoin": 730}}
    )


def test_minimum_history_rejects_missing_or_changed_registration() -> None:
    with pytest.raises(ValueError, match="minimum_history_missing"):
        _validate_minimum_history_registration(
            {"data": {"minimum_history_days_per_symbol": 730}}
        )
    with pytest.raises(ValueError, match="minimum_history_changed"):
        _validate_minimum_history_registration(
            {"data": {"minimum_history_days_per_altcoin": 365}}
        )
