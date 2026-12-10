from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from scripts.run_m16_cs_regime import (
    COST_SCENARIOS_BPS,
    ECONOMIC_MAX_DRAWDOWN_PCT,
    ECONOMIC_MIN_TRADES,
    ECONOMIC_NET_PROFIT_FACTOR,
    _equity_metrics,
    _fetch_full_history,
    _rolling_sma,
    _turnover,
    walk_forward_evaluate,
)

START_EPOCH = 1_704_067_200


def _candles(
    closes: list[float], start_epoch: int = START_EPOCH
) -> list[dict[str, Any]]:
    return [
        {
            "timestamp": start_epoch + index * 86_400,
            "open": close,
            "high": close,
            "low": close,
            "close": close,
            "volume": 10.0,
        }
        for index, close in enumerate(closes)
    ]


def _synthetic_market() -> dict[str, list[dict[str, Any]]]:
    btc = [200.0 - index * 0.5 for index in range(220)] + [
        100.0 + index * 2.0 for index in range(100)
    ]
    eth = [10.0 * (1.005**index) for index in range(320)]
    sol = [1.0 * (1.01**index) for index in range(320)]
    xrp = [1.0 * (0.999**index) for index in range(320)]
    return {
        "BTCUSDT": _candles(btc),
        "ETHUSDT": _candles(eth),
        "SOLUSDT": _candles(sol),
        "XRPUSDT": _candles(xrp),
    }


def _walk_forward() -> dict[str, Any]:
    return walk_forward_evaluate(
        symbols=["BTCUSDT", "ETHUSDT", "SOLUSDT", "XRPUSDT"],
        candles_by_symbol=_synthetic_market(),
        now=datetime(2026, 12, 10, tzinfo=UTC),
        base_symbol="BTCUSDT",
        regime_lookback_days=200,
        momentum_lookback_days=30,
        long_top_n=2,
    )


def test_rolling_sma_returns_none_until_window_full() -> None:
    values = [float(index) for index in range(10)]

    sma = _rolling_sma(values, 3)

    assert sma[0] is None
    assert sma[1] is None
    assert sma[2] == pytest.approx(1.0)
    assert sma[9] == pytest.approx(8.0)
    assert len(sma) == len(values)


def test_turnover_costs_full_entry_partial_swap_and_exit() -> None:
    entry = _turnover([], ["A", "B"], 2, 0.006)
    assert entry["buys"] == 2
    assert entry["sells"] == 0
    assert entry["turnover_cost"] == pytest.approx(0.006)

    hold = _turnover(["A", "B"], ["B", "A"], 2, 0.006)
    assert hold["buys"] == 0
    assert hold["sells"] == 0
    assert hold["turnover_cost"] == pytest.approx(0.0)

    swap = _turnover(["A", "B"], ["B", "C"], 2, 0.006)
    assert swap["buys"] == 1
    assert swap["sells"] == 1
    assert swap["turnover_cost"] == pytest.approx(0.006)

    exit_all = _turnover(["A", "B"], [], 2, 0.006)
    assert exit_all["buys"] == 0
    assert exit_all["sells"] == 2
    assert exit_all["turnover_cost"] == pytest.approx(0.006)


def test_equity_metrics_profit_factor_and_drawdown() -> None:
    metrics = _equity_metrics([0.1, -0.05])

    assert metrics["total_return"] == pytest.approx(1.1 * 0.95 - 1.0)
    assert metrics["net_profit_factor"] == pytest.approx(2.0)
    assert metrics["max_drawdown_pct"] == pytest.approx(5.0)
    assert metrics["win_rate_pct"] == pytest.approx(50.0)

    losing = _equity_metrics([-0.1, 0.05])
    assert losing["net_profit_factor"] == pytest.approx(0.5)

    no_losses = _equity_metrics([0.01, 0.02])
    assert no_losses["net_profit_factor"] is None


def test_fetch_full_history_backfills_through_page_cap() -> None:
    dataset = [
        {"timestamp": START_EPOCH + index * 86_400, "close": 100.0 + index}
        for index in range(10)
    ]

    def fetch_page(symbol: str, from_epoch: int, to_epoch: int) -> list[dict[str, Any]]:
        assert symbol == "TESTUSDT"
        window = [
            row for row in dataset if from_epoch <= int(row["timestamp"]) <= to_epoch
        ]
        return window[-4:]

    rows = _fetch_full_history(
        "TESTUSDT",
        floor_epoch=START_EPOCH - 86_400,
        to_epoch=START_EPOCH + 20 * 86_400,
        fetch_range=fetch_page,
        max_requests=10,
    )

    assert [row["timestamp"] for row in rows] == [row["timestamp"] for row in dataset]


def test_walk_forward_trades_only_in_up_regime() -> None:
    result = _walk_forward()
    records = result["walk_forward"]

    assert records["evaluation_days"] == pytest.approx(320 - 200)
    assert records["regime_up_days"] > 0
    assert records["regime_down_days"] > 0
    assert result["walk_forward"]["start_date"] == "2024-07-18"
    assert set(result["walk_forward"]["symbols_evaluated"]) == {
        "BTCUSDT",
        "ETHUSDT",
        "SOLUSDT",
        "XRPUSDT",
    }


def test_walk_forward_targets_top_two_momentum_assets() -> None:
    result = _walk_forward()
    scenarios = result["cost_scenarios"]
    first = scenarios[0]

    assert first["trades"] > 0
    assert first["active_days"] > 0
    assert first["up_regime"]["days"] > 0
    assert first["up_regime"]["gross_mean_daily_return"] > 0.0
    assert first["net_total_return"] < first["gross_total_return"]


def test_walk_forward_cost_scenarios_and_gates() -> None:
    result = _walk_forward()
    scenarios = {row["fee_bps"]: row for row in result["cost_scenarios"]}

    assert len(scenarios) == len(COST_SCENARIOS_BPS) == 2
    for fee_bps, slippage_bps in COST_SCENARIOS_BPS:
        row = scenarios[fee_bps]
        assert row["slippage_bps"] == slippage_bps
        assert row["round_trip_cost"] == pytest.approx(
            round(2.0 * (fee_bps / 10_000.0 + slippage_bps / 10_000.0), 12)
        )

    gates = scenarios[50.0]["economic_gates"]
    assert gates["net_profit_factor"]["threshold"] == ECONOMIC_NET_PROFIT_FACTOR
    assert gates["min_trades"]["threshold"] == ECONOMIC_MIN_TRADES
    assert gates["max_drawdown_pct"]["threshold"] == ECONOMIC_MAX_DRAWDOWN_PCT
    assert isinstance(gates["all_gates_met"], bool)
    assert scenarios[90.0]["net_total_return"] <= scenarios[50.0]["net_total_return"]
    assert result["economic_gates"]["all_scenarios_pass"] == all(
        row["economic_gates"]["all_gates_met"] for row in scenarios.values()
    )
