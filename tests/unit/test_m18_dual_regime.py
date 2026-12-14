from __future__ import annotations

import json
import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from scripts.run_m18_cs_dual_regime import (
    BREADTH_LOOKBACK_DAYS,
    COST_SCENARIOS_BPS,
    ECONOMIC_MAX_DRAWDOWN_PCT,
    ECONOMIC_MIN_TRADES,
    ECONOMIC_NET_PROFIT_FACTOR,
    MIN_HOLDING_DAYS,
    _breadth_value,
    _fetch_full_history,
    _rebalance,
    _scenario_returns,
    _walk_forward_records,
    walk_forward_evaluate,
)

START_EPOCH = 1_704_067_200
ROOT = Path(__file__).resolve().parents[2]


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


def _btc_closes() -> list[float]:
    return [300.0 - index * 0.5 for index in range(200)] + [
        200.0 + index for index in range(120)
    ]


def _synthetic_market(*, alts_rising: bool) -> dict[str, list[dict[str, Any]]]:
    factors = (
        (1.010, 1.012, 1.008, 1.006) if alts_rising else (0.990, 0.988, 0.992, 0.994)
    )
    names = ("AUSDT", "BUSDT", "CUSDT", "DUSDT")
    market: dict[str, list[dict[str, Any]]] = {"BTCUSDT": _candles(_btc_closes())}
    for name, factor in zip(names, factors):
        market[name] = _candles([10.0 * (factor**index) for index in range(320)])
    return market


def _walk_forward(*, alts_rising: bool = True) -> dict[str, Any]:
    return walk_forward_evaluate(
        symbols=["BTCUSDT", "AUSDT", "BUSDT", "CUSDT", "DUSDT"],
        candles_by_symbol=_synthetic_market(alts_rising=alts_rising),
        now=datetime(2026, 12, 10, tzinfo=UTC),
        base_symbol="BTCUSDT",
        regime_lookback_days=200,
        momentum_lookback_days=90,
        breadth_lookback_days=90,
        long_top_n=3,
        min_holding_days=30,
    )


def _records(*, alts_rising: bool) -> list[dict[str, Any]]:
    market = _synthetic_market(alts_rising=alts_rising)
    panel = {
        symbol: {
            "timestamps": [int(row["timestamp"]) for row in candles],
            "closes": [float(row["close"]) for row in candles],
            "index": {
                int(row["timestamp"]): position for position, row in enumerate(candles)
            },
        }
        for symbol, candles in market.items()
    }
    return _walk_forward_records(
        panel,
        base_symbol="BTCUSDT",
        regime_lookback_days=200,
        momentum_lookback_days=90,
        breadth_lookback_days=90,
        long_top_n=3,
        min_holding_days=30,
    )


def test_preregistration_locks_m18_parameters() -> None:
    doc = json.loads(
        (ROOT / "config/m18/cs_momentum_dual_regime_preregistration.json").read_text(
            encoding="utf-8"
        )
    )
    pre = doc["pre_registration"]
    filters = pre["regime_filters"]

    assert doc["scope"] == "cs_momentum_dual_regime"
    assert pre["strategy_id"] == "M18-CS-DR"
    assert filters["btc"]["base_symbol"] == "BTCUSDT"
    assert filters["btc"]["indicator"] == "SMA200"
    assert filters["btc"]["lookback_days"] == 200
    assert filters["btc"]["condition"] == "close > SMA200"
    assert filters["breadth"]["type"] == "mean_90d_log_momentum"
    assert filters["breadth"]["lookback_days"] == 90
    assert filters["breadth"]["universe"] == "all_31_usdt_markets"
    assert filters["breadth"]["condition"] == "mean_log_momentum > 0"
    assert filters["breadth"]["no_eligible_symbols"] == "filter_false"
    assert filters["combination"] == "logical_and"
    assert filters["action_when_false"] == "flat_all"
    assert pre["entry_condition"] == "btc_filter_up_and_breadth_filter_up"
    assert pre["signal"]["lookback_days"] == 90
    assert pre["signal"]["selection"] == "top_3"
    assert pre["position_rule"]["min_holding_days"] == 30
    assert pre["position_rule"]["min_holding_exception"] == (
        "dual_regime_false_liquidates_all"
    )
    assert pre["economic_gates"]["net_profit_factor"] == 1.10
    assert pre["economic_gates"]["min_trades"] == 50
    assert pre["economic_gates"]["max_drawdown_pct"] == 25.0
    assert pre["cost_scenarios"]["fee_bps"] == [50, 90]
    assert pre["cost_scenarios"]["slippage_bps"] == [10, 10]
    assert doc["trading_authorization"] == "NO-GO"


def test_universe_is_usdt_only_with_31_markets() -> None:
    doc = json.loads(
        (ROOT / "config/markets/nobitex_usdt_markets.json").read_text(encoding="utf-8")
    )
    markets = doc["markets"]

    assert len(markets) == 31
    assert all(entry["quote_currency"] == "USDT" for entry in markets)
    assert all("IRT" not in str(entry["quote_currency"]) for entry in markets)
    assert any(entry["symbol"] == "BTCUSDT" for entry in markets)


def test_breadth_is_mean_log_momentum_of_eligible_symbols() -> None:
    market = {
        "AUSDT": _candles([100.0] * 90 + [110.0]),
        "BUSDT": _candles([100.0] * 90 + [90.0]),
        "CUSDT": _candles([100.0] * 90 + [120.0]),
        # Young listing: only 50 rows, must be excluded from the mean.
        "DUSDT": _candles(
            [100.0] * 49 + [130.0], start_epoch=START_EPOCH + 41 * 86_400
        ),
    }
    panel = {
        symbol: {
            "timestamps": [int(row["timestamp"]) for row in candles],
            "closes": [float(row["close"]) for row in candles],
            "index": {
                int(row["timestamp"]): position for position, row in enumerate(candles)
            },
        }
        for symbol, candles in market.items()
    }
    timestamp = START_EPOCH + 90 * 86_400

    value = _breadth_value(panel, timestamp, 90)

    expected = (math.log(110 / 100) + math.log(90 / 100) + math.log(120 / 100)) / 3
    assert value is not None
    assert value == pytest.approx(expected)
    assert value > 0.0


def test_breadth_negative_and_unavailable_cases() -> None:
    market = {
        "AUSDT": _candles([100.0] * 90 + [90.0]),
        "BUSDT": _candles([100.0] * 90 + [95.0]),
    }
    panel = {
        symbol: {
            "timestamps": [int(row["timestamp"]) for row in candles],
            "closes": [float(row["close"]) for row in candles],
            "index": {
                int(row["timestamp"]): position for position, row in enumerate(candles)
            },
        }
        for symbol, candles in market.items()
    }
    timestamp = START_EPOCH + 90 * 86_400

    value = _breadth_value(panel, timestamp, 90)
    assert value is not None
    assert value == pytest.approx((math.log(0.9) + math.log(0.95)) / 2)
    assert value < 0.0
    # No symbol has a full 90-row lookback at the first candle.
    assert _breadth_value(panel, START_EPOCH, 90) is None


def test_dual_filter_requires_btc_up_and_breadth_up() -> None:
    rising = _records(alts_rising=True)
    declining = _records(alts_rising=False)

    assert len(rising) == 120
    # Breadth is positive for all evaluation days, but BTC is below SMA200 early.
    assert all(record["breadth_up"] for record in rising)
    assert any(not record["btc_up"] for record in rising)
    assert rising[0]["regime"] == "DOWN"
    assert rising[-1]["regime"] == "UP"
    assert rising[-1]["btc_up"] and rising[-1]["breadth_up"]

    # BTC eventually turns up, but negative breadth keeps the dual regime DOWN.
    assert all(not record["breadth_up"] for record in declining)
    assert any(record["btc_up"] for record in declining)
    assert all(record["regime"] == "DOWN" for record in declining)
    assert all(record["targets"] == [] for record in declining)
    assert sum(record["buys"] for record in declining) == 0


def test_rebalance_respects_minimum_holding_period() -> None:
    holdings = {"AUSDT": 0, "BUSDT": 0, "CUSDT": 0}
    ranked = ["DUSDT", "AUSDT", "BUSDT", "EUSDT"]

    young = _rebalance(holdings, ranked, index=10, long_top_n=3, min_holding_days=30)
    assert young["sold"] == []
    assert young["bought"] == []
    assert set(young["holdings"]) == {"AUSDT", "BUSDT", "CUSDT"}

    mature = _rebalance(holdings, ranked, index=30, long_top_n=3, min_holding_days=30)
    assert mature["sold"] == ["CUSDT"]
    assert mature["bought"] == ["DUSDT"]
    assert set(mature["holdings"]) == {"AUSDT", "BUSDT", "DUSDT"}


def test_rebalance_fills_free_slots_and_keeps_top_holdings() -> None:
    holdings = {"AUSDT": 0}
    result = _rebalance(
        holdings,
        ["AUSDT", "BUSDT", "CUSDT", "DUSDT"],
        index=100,
        long_top_n=3,
        min_holding_days=30,
    )

    assert result["sold"] == []
    assert result["bought"] == ["BUSDT", "CUSDT"]
    assert set(result["holdings"]) == {"AUSDT", "BUSDT", "CUSDT"}


def test_scenario_cost_weights_one_way_legs() -> None:
    records: list[dict[str, Any]] = [
        {
            "regime": "UP",
            "targets": ["AUSDT", "BUSDT", "CUSDT"],
            "previous_count": 0,
            "target_count": 3,
            "buys": 3,
            "sells": 0,
            "gross_return": 0.009,
        },
        {
            "regime": "UP",
            "targets": ["AUSDT", "BUSDT", "DUSDT"],
            "previous_count": 3,
            "target_count": 3,
            "buys": 1,
            "sells": 1,
            "gross_return": 0.003,
        },
        {
            "regime": "DOWN",
            "targets": [],
            "previous_count": 3,
            "target_count": 0,
            "buys": 0,
            "sells": 3,
            "gross_return": 0.0,
        },
    ]

    path = _scenario_returns(records, one_way_cost=0.006)

    assert path["net_returns"] == pytest.approx(
        [0.009 - 0.006, 0.003 - 0.004, 0.0 - 0.006]
    )
    assert path["entries"] == 4
    assert path["exits"] == 4
    assert path["position_days"] == 6
    assert path["active_days"] == 2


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


def test_walk_forward_flat_in_down_regime_and_trades_in_up_regime() -> None:
    result = _walk_forward(alts_rising=True)
    scope = result["walk_forward"]

    assert scope["evaluation_days"] == 320 - 200
    assert 0 < scope["regime_up_days"] < scope["evaluation_days"]
    assert scope["regime_down_days"] > 0
    assert scope["start_date"] == "2024-07-18"
    filters = scope["regime_filters"]
    assert filters["breadth_up_days"] == scope["evaluation_days"]
    assert filters["both_up_days"] == scope["regime_up_days"]
    assert filters["btc_only_up_days"] == 0
    assert filters["btc_up_days"] == scope["regime_up_days"]
    scenarios = result["cost_scenarios"]
    assert len(scenarios) == 2
    assert scenarios[0]["trades"] > 0
    assert scenarios[0]["active_days"] > 0


def test_negative_breadth_blocks_every_trade() -> None:
    result = _walk_forward(alts_rising=False)
    scope = result["walk_forward"]

    assert scope["regime_up_days"] == 0
    assert scope["regime_down_days"] == scope["evaluation_days"]
    assert scope["regime_filters"]["btc_up_days"] > 0
    assert scope["regime_filters"]["both_up_days"] == 0
    assert all(row["trades"] == 0 for row in result["cost_scenarios"])
    assert result["status"] == "NO-GO"


def test_walk_forward_cost_scenarios_and_gates() -> None:
    result = _walk_forward(alts_rising=True)
    scenarios = {row["fee_bps"]: row for row in result["cost_scenarios"]}

    assert len(scenarios) == len(COST_SCENARIOS_BPS) == 2
    for fee_bps, slippage_bps in COST_SCENARIOS_BPS:
        row = scenarios[fee_bps]
        assert row["slippage_bps"] == slippage_bps
        assert row["round_trip_cost"] == pytest.approx(
            round(2.0 * (fee_bps / 10_000.0 + slippage_bps / 10_000.0), 12)
        )
        assert row["net_total_return"] < row["gross_total_return"]
        assert row["avg_holding_days"] > 0.0

    gates = scenarios[50.0]["economic_gates"]
    assert gates["net_profit_factor"]["threshold"] == ECONOMIC_NET_PROFIT_FACTOR
    assert gates["min_trades"]["threshold"] == ECONOMIC_MIN_TRADES
    assert gates["max_drawdown_pct"]["threshold"] == ECONOMIC_MAX_DRAWDOWN_PCT
    assert isinstance(gates["all_gates_met"], bool)
    assert MIN_HOLDING_DAYS == 30
    assert BREADTH_LOOKBACK_DAYS == 90
    assert result["economic_gates"]["all_scenarios_pass"] == all(
        row["economic_gates"]["all_gates_met"] for row in scenarios.values()
    )
