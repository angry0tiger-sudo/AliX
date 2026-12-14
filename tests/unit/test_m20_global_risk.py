from __future__ import annotations

import json
import math
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest

from scripts.run_m20_cs_global_risk import (
    BREADTH_LOOKBACK_DAYS,
    COST_SCENARIOS_BPS,
    DD_RESUME_PCT,
    DD_TRIGGER_PCT,
    ECONOMIC_MAX_DRAWDOWN_PCT,
    ECONOMIC_MIN_TRADES,
    ECONOMIC_NET_PROFIT_FACTOR,
    MIN_HOLDING_DAYS,
    STOP_LOSS_PCT,
    VOL_LOOKBACK_DAYS,
    _breadth_value,
    _daily_volatility,
    _down_day,
    _entry_picks,
    _fetch_full_history,
    _intraday_stop_fills,
    _inverse_vol_weights,
    _next_bar,
    _next_pause_state,
    _replay_records,
    _rotation_sells,
    _scenario_metrics,
    _series_from_candles,
    _turnover_fraction,
    _up_day,
    walk_forward_evaluate,
)

START_EPOCH = 1_704_067_200
ROOT = Path(__file__).resolve().parents[2]


def _candles(
    closes: list[float],
    start_epoch: int = START_EPOCH,
    lows: list[float] | None = None,
) -> list[dict[str, Any]]:
    lows = lows if lows is not None else closes
    return [
        {
            "timestamp": start_epoch + index * 86_400,
            "open": close,
            "high": max(close, low),
            "low": low,
            "close": close,
            "volume": 10.0,
        }
        for index, (close, low) in enumerate(zip(closes, lows, strict=True))
    ]


def _btc_closes() -> list[float]:
    return [300.0 - index * 0.5 for index in range(200)] + [
        200.0 + index for index in range(120)
    ]


def _synthetic_market() -> dict[str, list[dict[str, Any]]]:
    factors = (1.010, 1.012, 1.008, 1.006)
    names = ("AUSDT", "BUSDT", "CUSDT", "DUSDT")
    market: dict[str, list[dict[str, Any]]] = {"BTCUSDT": _candles(_btc_closes())}
    for name, factor in zip(names, factors, strict=True):
        market[name] = _candles([10.0 * (factor**index) for index in range(320)])
    return market


def _crash_market() -> dict[str, list[dict[str, Any]]]:
    btc = [300.0 - index * 0.5 for index in range(200)] + [
        200.0 + index for index in range(180)
    ]
    market: dict[str, list[dict[str, Any]]] = {"BTCUSDT": _candles(btc)}
    factors = {"AUSDT": 1.020, "BUSDT": 1.022, "CUSDT": 1.018, "DUSDT": 1.016}
    for symbol, factor in factors.items():
        prices = [10.0 * (factor**index) for index in range(260)]
        crashed = prices[-1] * 0.60
        prices.append(crashed)
        prices.extend([crashed] * (380 - len(prices)))
        market[symbol] = _candles(prices)
    return market


def _intraday_gap_market() -> dict[str, list[dict[str, Any]]]:
    """One steadily rising altcoin, then a -15% close with a -25% low."""
    btc = [300.0 - index * 0.5 for index in range(200)] + [
        200.0 + index for index in range(130)
    ]
    prices = [10.0 * (1.01**index) for index in range(320)]
    previous = prices[-1]
    prices.append(previous * 0.85)
    prices.extend([prices[-1]] * 10)
    lows = list(prices)
    lows[320] = previous * 0.75
    return {
        "BTCUSDT": _candles(btc),
        "AUSDT": _candles(prices, lows=lows),
    }


def _panel(market: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    return {symbol: _series_from_candles(candles) for symbol, candles in market.items()}


def _walk_forward() -> dict[str, Any]:
    return walk_forward_evaluate(
        symbols=["BTCUSDT", "AUSDT", "BUSDT", "CUSDT", "DUSDT"],
        candles_by_symbol=_synthetic_market(),
        now=datetime(2026, 12, 10, tzinfo=UTC),
        base_symbol="BTCUSDT",
        regime_lookback_days=200,
        momentum_lookback_days=90,
        breadth_lookback_days=90,
        vol_lookback_days=30,
        long_top_n=3,
        min_holding_days=30,
        stop_loss_pct=0.20,
        dd_trigger=0.15,
        dd_resume=0.10,
    )


def _replay(
    market: dict[str, list[dict[str, Any]]],
    *,
    long_top_n: int = 3,
) -> list[dict[str, Any]]:
    return _replay_records(
        _panel(market),
        base_symbol="BTCUSDT",
        regime_lookback_days=200,
        momentum_lookback_days=90,
        breadth_lookback_days=90,
        vol_lookback_days=30,
        long_top_n=long_top_n,
        min_holding_days=30,
        stop_loss_pct=0.20,
        dd_trigger=0.15,
        dd_resume=0.10,
        one_way_cost=0.006,
    )


def test_preregistration_locks_m20_parameters() -> None:
    doc = json.loads(
        (ROOT / "config/m20/cs_momentum_global_risk_preregistration.json").read_text(
            encoding="utf-8"
        )
    )
    pre = doc["pre_registration"]
    filters = pre["regime_filters"]
    risk = pre["risk_management"]

    assert doc["scope"] == "cs_momentum_global_risk"
    assert pre["strategy_id"] == "M20-CS-GR"
    assert filters["btc"]["base_symbol"] == "BTCUSDT"
    assert filters["btc"]["indicator"] == "SMA200"
    assert filters["breadth"]["type"] == "mean_90d_log_momentum"
    assert filters["breadth"]["condition"] == "mean_log_momentum > 0"
    assert filters["combination"] == "logical_and"
    assert pre["signal"]["lookback_days"] == 90
    assert pre["signal"]["selection"] == "top_3"
    assert pre["position_rule"]["min_holding_days"] == 30
    assert (
        pre["position_rule"]["sizing"]
        == "inverse_volatility_normalized_over_held_positions"
    )
    assert pre["position_rule"]["volatility"]["lookback_days"] == 30
    assert pre["position_rule"]["volatility"]["weight_formula"] == (
        "weight_i = (1 / vol_i) / sum_j(1 / vol_j)"
    )
    stop = risk["intraday_stop_loss"]
    assert stop["drawdown_from_peak_pct"] == 20.0
    assert stop["trigger"] == "daily_low < peak * (1 - 0.20)"
    assert stop["execution"] == "intraday_at_stop_price"
    assert stop["fill_price"] == "peak * (1 - 0.20)"
    assert stop["same_day_reentry"] is False
    assert pre["position_rule"]["stop_loss_overrides_min_holding"] is True
    dd = risk["drawdown_control"]
    assert dd["trigger_drawdown_pct"] == 15.0
    assert dd["resume_drawdown_pct"] == 10.0
    assert dd["measure"] == (
        "current_drawdown_of_net_portfolio_equity_from_all_time_peak"
    )
    assert dd["peak_reset"] == "never"
    assert dd["campaign_reset"] == "none"
    assert dd["action_when_paused"] == (
        "freeze_book_no_new_entries_no_rotation_sells_no_rebalancing"
    )
    assert dd["regime_down_behavior"] == (
        "liquidate_all_but_keep_all_time_peak_and_pause_state"
    )
    cost = pre["turnover_cost_model"]
    assert cost["full_entry_cost_in_one_way_fractions"] == 1.0
    assert cost["full_liquidation_cost_in_one_way_fractions"] == 1.0
    assert pre["economic_gates"]["net_profit_factor"] == 1.10
    assert pre["economic_gates"]["min_trades"] == 50
    assert pre["economic_gates"]["max_drawdown_pct"] == 25.0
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
        "DUSDT": _candles(
            [100.0] * 49 + [130.0], start_epoch=START_EPOCH + 41 * 86_400
        ),
    }
    panel = _panel(market)
    timestamp = START_EPOCH + 90 * 86_400

    value = _breadth_value(panel, timestamp, 90)

    expected = (math.log(1.1) + math.log(0.9) + math.log(1.2)) / 3
    assert value is not None
    assert value == pytest.approx(expected)
    assert value > 0.0


def test_daily_volatility_uses_population_stdev_of_log_returns() -> None:
    pattern = [0.01, -0.01] * 15
    closes = [100.0]
    for value in pattern:
        closes.append(closes[-1] * math.exp(value))
    series = _series_from_candles(_candles(closes))

    vol = _daily_volatility(series, 30, 30)

    assert vol == pytest.approx(0.01)
    assert _daily_volatility(series, 29, 30) is None


def test_inverse_vol_weights_normalize_and_respect_floor() -> None:
    weights = _inverse_vol_weights([0.02, 0.04, 0.04], 1e-6)

    assert weights == pytest.approx([0.5, 0.25, 0.25])
    assert sum(weights) == pytest.approx(1.0)

    floored = _inverse_vol_weights([0.0, 0.04], 1e-6)
    assert sum(floored) == pytest.approx(1.0)
    assert floored[0] > 0.999


def test_intraday_stop_triggers_on_low_not_close() -> None:
    holdings = {"AUSDT": 0}
    peaks = {"AUSDT": 100.0}

    assert (
        _intraday_stop_fills(
            holdings,
            peaks,
            {"AUSDT": {"next_low": 80.0, "next_close": 70.0}},
            0.20,
        )
        == {}
    )
    assert _intraday_stop_fills(
        holdings,
        peaks,
        {"AUSDT": {"next_low": 79.99, "next_close": 95.0}},
        0.20,
    ) == {"AUSDT": 80.0}


def test_next_bar_exposes_low_and_close_to_close_return() -> None:
    panel = _panel(
        {
            "BTCUSDT": _candles([100.0, 100.0]),
            "AUSDT": _candles([100.0, 90.0], lows=[100.0, 70.0]),
        }
    )

    bar = _next_bar(panel, "AUSDT", START_EPOCH, START_EPOCH + 86_400)

    assert bar is not None
    assert bar["next_low"] == 70.0
    assert bar["next_close"] == 90.0
    assert bar["next_return"] == pytest.approx(-0.10)


def test_intraday_stop_fills_at_stop_price_not_at_close() -> None:
    records = _replay(_intraday_gap_market(), long_top_n=1)
    crash_index = 320 - 199
    before = records[crash_index - 1]
    crash = records[crash_index]

    assert before["stop_exits"] == 1
    assert before["gross_return"] == pytest.approx(-0.20)
    assert before["targets"] == []
    assert crash["regime"] == "UP"
    assert crash["paused"] is True
    assert crash["targets"] == []
    assert crash["drawdown"] > 0.15


def test_all_time_peak_and_pause_survive_a_regime_down() -> None:
    (
        sells,
        turnover,
        cost,
        net_return,
        equity,
        peak_equity,
        paused,
        drawdown,
    ) = _down_day(
        {"AUSDT": 0},
        {"AUSDT": 90.0},
        {"AUSDT": 0.5},
        one_way_cost=0.006,
        equity=0.80,
        peak_equity=1.0,
        paused=True,
        dd_trigger=0.15,
        dd_resume=0.10,
    )

    assert sells == 1
    assert turnover == pytest.approx(0.5)
    assert cost == pytest.approx(0.003)
    assert net_return == pytest.approx(-0.003)
    assert equity == pytest.approx(0.7976)
    assert peak_equity == 1.0
    assert paused is True
    assert drawdown == pytest.approx(0.2024)


def test_drawdown_control_hysteresis() -> None:
    assert _next_pause_state(False, 0.15, trigger=0.15, resume=0.10) is False
    assert _next_pause_state(False, 0.1501, trigger=0.15, resume=0.10) is True
    assert _next_pause_state(True, 0.10, trigger=0.15, resume=0.10) is True
    assert _next_pause_state(True, 0.0999, trigger=0.15, resume=0.10) is False


def test_paused_book_still_executes_intraday_stops() -> None:
    panel = _panel(
        {
            "BTCUSDT": _candles([100.0, 100.0]),
            "AUSDT": _candles([100.0, 90.0], lows=[100.0, 70.0]),
        }
    )
    holdings = {"AUSDT": 0}
    peaks = {"AUSDT": 100.0}
    weights = {"AUSDT": 0.5}

    day = _up_day(
        panel,
        holdings,
        peaks,
        weights,
        index=0,
        timestamp=START_EPOCH,
        next_timestamp=START_EPOCH + 86_400,
        ranked_symbols=["AUSDT"],
        equity=0.80,
        peak_equity=1.0,
        paused=True,
        min_holding_days=30,
        vol_lookback_days=30,
        stop_loss_pct=0.20,
        dd_trigger=0.15,
        dd_resume=0.10,
        long_top_n=3,
        blocked=set(),
    )

    assert day["paused"] is True
    assert day["stops"] == ["AUSDT"]
    assert day["bought"] == []
    assert day["rotations"] == []
    assert day["gross_return"] == pytest.approx(-0.10)
    assert day["turnover"] == pytest.approx(0.5)
    assert holdings == {}
    assert weights == {}


def test_turnover_matches_prior_phase_conventions() -> None:
    third = 1.0 / 3.0
    old = {"AUSDT": third, "BUSDT": third, "CUSDT": third}

    assert _turnover_fraction({}, old) == pytest.approx(1.0)
    assert _turnover_fraction(old, {}) == pytest.approx(1.0)
    assert _turnover_fraction(
        old, {"AUSDT": third, "BUSDT": third, "DUSDT": third}
    ) == pytest.approx(2.0 / 3.0)
    assert _turnover_fraction(old, {"AUSDT": 0.5, "BUSDT": 0.5}) == pytest.approx(
        2.0 / 3.0
    )


def test_rotation_and_entry_helpers_respect_min_holding_and_blocks() -> None:
    holdings = {"AUSDT": 0, "BUSDT": 0, "CUSDT": 0}
    ranked = ["DUSDT", "AUSDT", "BUSDT", "EUSDT"]

    assert (
        _rotation_sells(
            holdings,
            ranked,
            index=10,
            long_top_n=3,
            min_holding_days=30,
            blocked=set(),
        )
        == []
    )
    assert _rotation_sells(
        holdings,
        ranked,
        index=30,
        long_top_n=3,
        min_holding_days=30,
        blocked=set(),
    ) == ["CUSDT"]
    assert (
        _rotation_sells(
            holdings,
            ranked,
            index=30,
            long_top_n=3,
            min_holding_days=30,
            blocked={"CUSDT"},
        )
        == []
    )

    picks = _entry_picks(
        {"AUSDT": 0},
        ["AUSDT", "BUSDT", "CUSDT", "DUSDT"],
        long_top_n=3,
        blocked={"BUSDT"},
    )
    assert picks == ["CUSDT", "DUSDT"]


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


def test_rising_market_walk_forward_is_fully_invested_and_not_paused() -> None:
    result = _walk_forward()
    scope = result["walk_forward"]

    assert scope["evaluation_days"] == 320 - 200
    assert 0 < scope["regime_up_days"] < scope["evaluation_days"]
    assert scope["start_date"] == "2024-07-18"
    assert scope["regime_filters"]["breadth_up_days"] == scope["evaluation_days"]
    scenarios = result["cost_scenarios"]
    assert len(scenarios) == 2
    for row in scenarios:
        assert row["trades"] > 0
        assert row["stop_exits"] == 0
        assert row["paused_days"] == 0
        assert 0.0 < row["mean_invested_weight"] <= 1.0
        assert row["risk_overlays"]["all_time_drawdown_control"] is True
        assert row["risk_overlays"]["intraday_stops"] is True
        assert row["risk_overlays"]["drawdown_control_triggered"] is False
        assert row["net_total_return"] < row["gross_total_return"]
    assert result["status"] == "NO-GO"


def test_crash_stops_at_twenty_percent_and_halts_permanently() -> None:
    records = _replay(_crash_market())
    crash_index = 260 - 199
    before = records[crash_index - 1]
    crash = records[crash_index]

    assert before["targets"] == []
    assert before["stop_exits"] == 3
    assert before["sells"] == 3
    assert before["gross_return"] == pytest.approx(-0.20, abs=0.01)
    assert crash["regime"] == "UP"
    assert crash["paused"] is True
    assert crash["targets"] == []
    assert crash["buys"] == 0
    assert crash["equity"] == pytest.approx(before["equity"])
    assert crash["drawdown"] > 0.15

    for record in records[crash_index + 1 :]:
        assert record["paused"] is True
        assert record["targets"] == []
        assert record["buys"] == 0


def test_crash_walk_forward_reports_stops_and_no_campaign_reset() -> None:
    result = walk_forward_evaluate(
        symbols=["BTCUSDT", "AUSDT", "BUSDT", "CUSDT", "DUSDT"],
        candles_by_symbol=_crash_market(),
        now=datetime(2026, 12, 10, tzinfo=UTC),
        base_symbol="BTCUSDT",
        regime_lookback_days=200,
        momentum_lookback_days=90,
        breadth_lookback_days=90,
        vol_lookback_days=30,
        long_top_n=3,
        min_holding_days=30,
        stop_loss_pct=0.20,
        dd_trigger=0.15,
        dd_resume=0.10,
    )

    assert result["status"] == "NO-GO"
    for row in result["cost_scenarios"]:
        assert row["stop_exits"] == 3
        assert row["paused_days"] > 0
        assert row["risk_overlays"]["drawdown_control_triggered"] is True
        # No campaign reset: after the crash the strategy never re-enters.
        assert row["trades"] == 3
        assert row["max_drawdown_pct"] < 25.0
        assert row["economic_gates"]["min_trades"]["met"] is False


def test_scenario_metrics_reject_cost_mismatch() -> None:
    records = _replay(_synthetic_market())

    with pytest.raises(ValueError, match="cost_scenario_mismatch"):
        _scenario_metrics(records, fee_bps=90.0, slippage_bps=10.0)


def test_invalid_risk_thresholds_are_rejected() -> None:
    with pytest.raises(ValueError, match="stop_loss_pct_invalid"):
        walk_forward_evaluate(
            symbols=["BTCUSDT"],
            candles_by_symbol=_synthetic_market(),
            now=datetime(2026, 12, 10, tzinfo=UTC),
            stop_loss_pct=0.0,
        )
    with pytest.raises(ValueError, match="drawdown_thresholds_invalid"):
        walk_forward_evaluate(
            symbols=["BTCUSDT"],
            candles_by_symbol=_synthetic_market(),
            now=datetime(2026, 12, 10, tzinfo=UTC),
            dd_trigger=0.10,
            dd_resume=0.15,
        )


def test_constants_match_preregistration() -> None:
    assert STOP_LOSS_PCT == 0.20
    assert DD_TRIGGER_PCT == 0.15
    assert DD_RESUME_PCT == 0.10
    assert VOL_LOOKBACK_DAYS == 30
    assert BREADTH_LOOKBACK_DAYS == 90
    assert MIN_HOLDING_DAYS == 30
    assert ECONOMIC_NET_PROFIT_FACTOR == 1.10
    assert ECONOMIC_MIN_TRADES == 50
    assert ECONOMIC_MAX_DRAWDOWN_PCT == 25.0
    assert COST_SCENARIOS_BPS == ((50.0, 10.0), (90.0, 10.0))
