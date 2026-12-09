from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

import pytest

from scripts.run_m16_cs_regime import (
    COST_SCENARIOS_BPS,
    evaluate_universe,
    round_trip_cost,
)


def _candles(
    closes: list[float], start_epoch: int = 1_704_067_200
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


def _fetch(market_candles: dict[str, list[dict[str, Any]]]) -> Any:
    def fetch(symbol: str) -> list[dict[str, Any]]:
        if symbol not in market_candles:
            raise KeyError(symbol)
        return market_candles[symbol]

    return fetch


def _evaluate(
    market_candles: dict[str, list[dict[str, Any]]], *, symbols: list[str]
) -> dict[str, Any]:
    return evaluate_universe(
        symbols=symbols,
        fetch_candles=_fetch(market_candles),
        now=datetime(2026, 12, 9, tzinfo=UTC),
        base_symbol="BTCUSDT",
        regime_lookback_days=200,
        momentum_lookback_days=30,
        long_top_n=2,
    )


def test_regime_up_selects_top_two_by_momentum() -> None:
    market_candles = {
        "BTCUSDT": _candles([100.0 + index * 0.5 for index in range(240)]),
        "ETHUSDT": _candles([10.0 + index * 0.2 for index in range(60)]),
        "XRPUSDT": _candles([1.0 + (index % 7) * 0.01 for index in range(60)]),
    }

    result = _evaluate(market_candles, symbols=["BTCUSDT", "ETHUSDT", "XRPUSDT"])

    assert result["regime"]["regime"] == "UP"
    assert result["regime"]["allows_long"] is True
    assert [item["symbol"] for item in result["selected_assets"]] == [
        "ETHUSDT",
        "BTCUSDT",
    ]
    assert result["portfolio"]["position_count"] == 2


def test_regime_down_flats_portfolio() -> None:
    market_candles = {
        "BTCUSDT": _candles([200.0 - index * 0.5 for index in range(240)]),
        "ETHUSDT": _candles([10.0 + index * 0.2 for index in range(60)]),
    }

    result = _evaluate(market_candles, symbols=["BTCUSDT", "ETHUSDT"])

    assert result["regime"]["regime"] == "DOWN"
    assert result["regime"]["allows_long"] is False
    assert result["portfolio"]["position_count"] == 0
    assert result["portfolio"]["gross_return"] == 0.0
    assert result["selected_assets"] == []


def test_momentum_insufficient_data_is_not_eligible() -> None:
    market_candles = {
        "BTCUSDT": _candles([100.0 + index * 0.5 for index in range(240)]),
        "ETHUSDT": _candles([10.0 + index * 0.2 for index in range(5)]),
    }

    result = _evaluate(market_candles, symbols=["BTCUSDT", "ETHUSDT"])

    by_symbol = {item["symbol"]: item for item in result["candidates"]}
    assert by_symbol["ETHUSDT"]["eligible"] is False
    assert by_symbol["ETHUSDT"]["momentum_30d_simple_return"] is None
    assert result["portfolio"]["position_count"] == 1


def test_cost_scenarios_compute_net_return_after_round_trip() -> None:
    market_candles = {
        "BTCUSDT": _candles([100.0 + index * 0.5 for index in range(240)]),
        "ETHUSDT": _candles([10.0 + index * 0.2 for index in range(60)]),
    }
    result = _evaluate(market_candles, symbols=["BTCUSDT", "ETHUSDT"])

    scenarios = {
        item["fee_bps"]: item for item in result["portfolio"]["cost_scenarios"]
    }
    first_scenario = scenarios[50.0]
    assert first_scenario["slippage_bps"] == 10.0
    assert first_scenario["round_trip_cost"] == pytest.approx(0.012)
    assert first_scenario["net_return"] == pytest.approx(
        result["portfolio"]["gross_return"] - 0.012
    )
    second_scenario = scenarios[90.0]
    assert second_scenario["round_trip_cost"] == pytest.approx(0.02)


def test_round_trip_cost_is_two_legs_fee_plus_slippage() -> None:
    assert round_trip_cost(50.0, 10.0) == pytest.approx(0.012)
    assert round_trip_cost(90.0, 10.0) == pytest.approx(0.02)
    assert len(COST_SCENARIOS_BPS) == 2
