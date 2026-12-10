"""Run the M16 cross-sectional momentum strategy with a BTC regime filter.

Long-Only Top-2 cross-sectional momentum gated by a BTC SMA200 regime filter,
evaluated over the AliX Nobitex USDT market universe loaded from
``config/markets/nobitex_usdt_markets.json`` via ``scripts.market_universe``.

Research only: public Nobitex OHLCV history endpoint, no credentials, no orders,
no live trading, zero budget.

The strategy under pre-registration ``M16-CS-R-G`` (see
``config/m16/cs_momentum_regime_preregistration.json``):

- regime filter: long only when ``BTCUSDT`` close is above its own SMA200;
- signal: cross-sectional rank of 30-day log momentum, long top ``long_top_n``;
- position: long-only, equal weight, gross leverage capped at 1.0.

This runner performs a single-snapshot regime + momentum evaluation by default. It
is not a full backtest and cannot satisfy the economic gates (net profit factor,
trade count, drawdown); those gates are reported as not evaluable in single-snapshot
mode. ``--walk-forward`` instead replays the strategy over the full available public
history with daily steps, computes the gates on the realised path, and reports
regime-conditional performance.
"""

from __future__ import annotations

import argparse
import json
import math
import ssl
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from http.client import HTTPSConnection
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

ENDPOINT = "https://apiv2.nobitex.ir/market/udf/history"
SCHEMA_VERSION = "alix.m16.cs-momentum-regime-run.v1"
WALK_FORWARD_SCHEMA_VERSION = "alix.m16.cs-momentum-regime-walk-forward.v1"
HISTORY_FLOOR_UTC = "2018-10-01T00:00:00+00:00"
HISTORY_REQUEST_LIMIT = 40
LOOKBACK_DAYS = 30
REGIME_LOOKBACK_DAYS = 200
LONG_TOP_N = 2
SLIPPAGE_BPS = 10.0
COST_SCENARIOS_BPS: tuple[tuple[float, float], ...] = ((50.0, 10.0), (90.0, 10.0))
ECONOMIC_NET_PROFIT_FACTOR = 1.10
ECONOMIC_MIN_TRADES = 50
ECONOMIC_MAX_DRAWDOWN_PCT = 20.0
SECONDS_PER_DAY = 86_400


def round_trip_cost(fee_bps: float, slippage_bps: float) -> float:
    """Round-trip cost (two legs, fee + slippage each) as a fraction of notional."""
    return round(2.0 * ((fee_bps / 10_000.0) + (slippage_bps / 10_000.0)), 12)


def compute_sma(values: Sequence[float], window: int) -> float:
    """Simple moving average of the last ``window`` values."""
    if window < 1 or len(values) < window:
        raise ValueError("sma_window_invalid")
    window_values = list(values[-window:])
    return sum(window_values) / len(window_values)


def momentum_log_return(
    candles: Sequence[dict[str, Any]], *, lookback_days: int
) -> float:
    """30-day log momentum from the last close vs the close ``lookback_days`` ago."""
    if len(candles) < lookback_days + 1:
        return float("nan")
    current_close = float(candles[-1]["close"])
    past_close = float(candles[-(lookback_days + 1)]["close"])
    if past_close <= 0.0 or current_close <= 0.0:
        return float("nan")
    return math.log(current_close / past_close)


def regime_state(
    *, candles: Sequence[dict[str, Any]], base_symbol: str, lookback_days: int
) -> dict[str, Any]:
    """BTC regime state from its own daily closes vs its SMA."""
    closes = [float(row["close"]) for row in candles]
    sma_value = compute_sma(closes, lookback_days)
    close = closes[-1]
    allows_long = close > sma_value
    return {
        "base_symbol": base_symbol,
        "indicator": "SMA200",
        "lookback_days": lookback_days,
        "sma_200": sma_value,
        "close": close,
        "allows_long": allows_long,
        "regime": "UP" if allows_long else "DOWN",
    }


def _candidate_sort_key(candidate: dict[str, Any]) -> float:
    momentum = candidate.get("momentum_30d_simple_return")
    return float(momentum) if momentum is not None else float("-inf")


def _candidate_from_candles(
    symbol: str,
    candles: Sequence[dict[str, Any]],
    *,
    lookback_days: int,
) -> dict[str, Any]:
    """Build one candidate record from a market's daily candles."""
    log_return = momentum_log_return(candles, lookback_days=lookback_days)
    simple_momentum = None if math.isnan(log_return) else math.exp(log_return) - 1.0
    return {
        "symbol": symbol,
        "pair": symbol[:-4] + "/" + symbol[-4:] if symbol.endswith("USDT") else symbol,
        "close": float(candles[-1]["close"]) if candles else None,
        "momentum_30d_log_return": None if math.isnan(log_return) else log_return,
        "momentum_30d_simple_return": simple_momentum,
        "eligible": simple_momentum is not None,
    }


def _portfolio_cost_scenarios(
    *, gross_return: float, has_positions: bool
) -> list[dict[str, Any]]:
    """Round-trip cost scenarios for the (possibly flat) portfolio."""
    scenarios: list[dict[str, Any]] = []
    for fee_bps, slippage_bps in COST_SCENARIOS_BPS:
        round_trip = round_trip_cost(fee_bps, slippage_bps)
        scenarios.append(
            {
                "fee_bps": fee_bps,
                "slippage_bps": slippage_bps,
                "round_trip_cost": round_trip,
                "net_return": gross_return - round_trip if has_positions else 0.0,
            }
        )
    return scenarios


def _selected_asset_rows(
    selected: Sequence[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Sanitised selected-asset rows for the run artifact."""
    return [
        {
            "symbol": item["symbol"],
            "pair": item["pair"],
            "rank": item["rank"],
            "momentum_30d_log_return": item["momentum_30d_log_return"],
            "momentum_30d_simple_return": item["momentum_30d_simple_return"],
            "close": item["close"],
        }
        for item in selected
    ]


def evaluate_universe(
    *,
    symbols: Sequence[str],
    fetch_candles: Callable[[str], list[dict[str, Any]]],
    now: datetime,
    base_symbol: str = "BTCUSDT",
    regime_lookback_days: int = REGIME_LOOKBACK_DAYS,
    momentum_lookback_days: int = LOOKBACK_DAYS,
    long_top_n: int = LONG_TOP_N,
) -> dict[str, Any]:
    """Evaluate the regime-filtered momentum strategy over a USDT symbol list."""
    regime_candles = fetch_candles(base_symbol)
    regime = regime_state(
        candles=regime_candles,
        base_symbol=base_symbol,
        lookback_days=regime_lookback_days,
    )
    candidates = [
        _candidate_from_candles(
            symbol, fetch_candles(symbol), lookback_days=momentum_lookback_days
        )
        for symbol in symbols
    ]
    eligible = [item for item in candidates if item["eligible"]]
    ranked = sorted(eligible, key=_candidate_sort_key, reverse=True)
    for rank, item in enumerate(ranked, start=1):
        item["rank"] = rank
    allows_long = bool(regime["allows_long"])
    selected = ranked[:long_top_n] if allows_long else []
    gross_return = 0.0
    if selected:
        simples = [float(item["momentum_30d_simple_return"]) for item in selected]
        gross_return = sum(simples) / len(simples)
    cost_scenarios = _portfolio_cost_scenarios(
        gross_return=gross_return, has_positions=bool(selected)
    )
    return {
        "status": "NO-GO",
        "scope": "cs_momentum_regime",
        "schema_version": SCHEMA_VERSION,
        "source": "public_nobitex_ohlcv_history",
        "source_endpoint": ENDPOINT,
        "retrieved_at_utc": now.astimezone(UTC).isoformat(),
        "inputs": {
            "market_universe_source": "config/markets/nobitex_usdt_markets.json",
            "universe_symbols": list(symbols),
            "regime_filter": {
                "base_symbol": base_symbol,
                "indicator": "SMA200",
                "lookback_days": regime_lookback_days,
                "condition": "close_gt_sma",
            },
            "signal": {
                "type": "cross_sectional_momentum_rank",
                "lookback_days": momentum_lookback_days,
                "ranking_metric": "30d_log_momentum",
                "selection": "top_2",
            },
            "position_rule": {
                "long_only": True,
                "max_gross_leverage": 1.0,
                "sizing": "equal_weight_top2",
            },
        },
        "regime": regime,
        "candidates": candidates,
        "selected_assets": _selected_asset_rows(selected),
        "portfolio": {
            "long_only": True,
            "top_n": long_top_n,
            "regime_allows_long": allows_long,
            "position_count": len(selected),
            "gross_return": gross_return,
            "notional_model": "equal_weight",
            "cost_scenarios": cost_scenarios,
        },
        "economic_gates": {
            "net_profit_factor_min": ECONOMIC_NET_PROFIT_FACTOR,
            "min_trades": ECONOMIC_MIN_TRADES,
            "max_drawdown_pct": ECONOMIC_MAX_DRAWDOWN_PCT,
            "net_profit_factor_value": None,
            "max_drawdown_value": None,
            "trades_executed": 0,
            "net_profit_factor_evaluable": False,
            "max_drawdown_evaluable": False,
            "all_gates_met": False,
            "gate_status": "NOT_EVALUABLE_SINGLE_SNAPSHOT",
        },
        "trading_authorization": "NO-GO",
        "economic_acceptance": "NO-GO",
    }


def _series_from_candles(candles: Sequence[dict[str, Any]]) -> dict[str, Any]:
    """Indexed close-price series for one market."""
    timestamps = [int(row["timestamp"]) for row in candles]
    closes = [float(row["close"]) for row in candles]
    return {
        "timestamps": timestamps,
        "closes": closes,
        "index": {stamp: position for position, stamp in enumerate(timestamps)},
    }


def _rolling_sma(values: Sequence[float], window: int) -> list[float | None]:
    """Trailing SMA aligned to ``values``; ``None`` before the window is full."""
    if window < 1:
        raise ValueError("sma_window_invalid")
    result: list[float | None] = [None] * len(values)
    running = 0.0
    for index, value in enumerate(values):
        running += value
        if index >= window:
            running -= values[index - window]
        if index >= window - 1:
            result[index] = running / window
    return result


def _simple_momentum(
    series: dict[str, Any], index: int, lookback_days: int
) -> float | None:
    """Simple return from ``lookback_days`` rows before ``index`` to ``index``."""
    if index < lookback_days:
        return None
    past = float(series["closes"][index - lookback_days])
    current = float(series["closes"][index])
    if past <= 0.0 or current <= 0.0:
        return None
    return current / past - 1.0


def _eligible_rows(
    panel: dict[str, Any], timestamp: int, lookback_days: int
) -> list[dict[str, Any]]:
    """Momentum candidates observable at ``timestamp`` with a realised next-day return."""
    rows: list[dict[str, Any]] = []
    for symbol in sorted(panel):
        series = panel[symbol]
        index = series["index"].get(timestamp)
        if index is None or index + 1 >= len(series["closes"]):
            continue
        momentum = _simple_momentum(series, index, lookback_days)
        if momentum is None:
            continue
        current = float(series["closes"][index])
        following = float(series["closes"][index + 1])
        rows.append(
            {
                "symbol": symbol,
                "momentum_30d_simple_return": momentum,
                "next_day_return": following / current - 1.0,
            }
        )
    rows.sort(key=lambda row: (-row["momentum_30d_simple_return"], row["symbol"]))
    return rows


def _turnover(
    previous: Sequence[str], targets: Sequence[str], top_n: int, one_way_cost: float
) -> dict[str, Any]:
    """Entry/exit slots and cost for rebalancing ``previous`` into ``targets``."""
    previous_set = set(previous)
    target_set = set(targets)
    buys = len(target_set - previous_set)
    sells = len(previous_set - target_set)
    return {
        "buys": buys,
        "sells": sells,
        "turnover_cost": (buys + sells) / float(top_n) * one_way_cost,
    }


def _walk_forward_records(
    panel: dict[str, Any],
    *,
    base_symbol: str,
    regime_lookback_days: int,
    momentum_lookback_days: int,
    long_top_n: int,
) -> list[dict[str, Any]]:
    """Daily walk-forward path: regime, selected targets, realised gross return."""
    base = panel[base_symbol]
    closes = base["closes"]
    timestamps = base["timestamps"]
    sma_values = _rolling_sma(closes, regime_lookback_days)
    records: list[dict[str, Any]] = []
    for index in range(regime_lookback_days - 1, len(closes) - 1):
        sma_value = sma_values[index]
        regime_up = sma_value is not None and closes[index] > sma_value
        timestamp = timestamps[index]
        candidates = (
            _eligible_rows(panel, timestamp, momentum_lookback_days)
            if regime_up
            else []
        )
        selected = candidates[:long_top_n] if len(candidates) >= long_top_n else []
        gross_return = 0.0
        if selected:
            gross_return = sum(float(row["next_day_return"]) for row in selected) / len(
                selected
            )
        records.append(
            {
                "date": datetime.fromtimestamp(timestamp, tz=UTC).date().isoformat(),
                "regime": "UP" if regime_up else "DOWN",
                "targets": [str(row["symbol"]) for row in selected],
                "gross_return": gross_return,
            }
        )
    return records


def _equity_metrics(returns: Sequence[float]) -> dict[str, Any]:
    """Compounded return, profit factor and max drawdown for a daily return path."""
    equity = 1.0
    peak = 1.0
    max_drawdown = 0.0
    positive = 0.0
    negative = 0.0
    wins = 0
    for value in returns:
        equity *= 1.0 + value
        peak = max(peak, equity)
        max_drawdown = max(max_drawdown, (peak - equity) / peak)
        if value > 0.0:
            positive += value
            wins += 1
        elif value < 0.0:
            negative += -value
    return {
        "total_return": equity - 1.0,
        "net_profit_factor": None if negative == 0.0 else positive / negative,
        "max_drawdown_pct": max_drawdown * 100.0,
        "win_rate_pct": (wins / len(returns) * 100.0) if returns else 0.0,
    }


def _scenario_returns(
    records: Sequence[dict[str, Any]], *, one_way_cost: float, long_top_n: int
) -> dict[str, Any]:
    """Gross/net daily paths and trade counts for one cost scenario."""
    net_returns: list[float] = []
    gross_returns: list[float] = []
    up_gross: list[float] = []
    up_net: list[float] = []
    up_active_days = 0
    entries = 0
    exits = 0
    active_days = 0
    previous: list[str] = []
    for record in records:
        targets = [str(symbol) for symbol in record["targets"]]
        turnover = _turnover(previous, targets, long_top_n, one_way_cost)
        net = float(record["gross_return"]) - float(turnover["turnover_cost"])
        entries += int(turnover["buys"])
        exits += int(turnover["sells"])
        net_returns.append(net)
        gross_returns.append(float(record["gross_return"]))
        if targets:
            active_days += 1
        if record["regime"] == "UP":
            up_gross.append(float(record["gross_return"]))
            up_net.append(net)
            if targets:
                up_active_days += 1
        previous = targets
    return {
        "net_returns": net_returns,
        "gross_returns": gross_returns,
        "up_gross": up_gross,
        "up_net": up_net,
        "up_active_days": up_active_days,
        "entries": entries,
        "exits": exits,
        "active_days": active_days,
    }


def _scenario_metrics(
    records: Sequence[dict[str, Any]],
    *,
    fee_bps: float,
    slippage_bps: float,
    long_top_n: int,
) -> dict[str, Any]:
    """Full metrics and gate status for one pre-registered cost scenario."""
    round_trip = round_trip_cost(fee_bps, slippage_bps)
    path = _scenario_returns(
        records, one_way_cost=round_trip / 2.0, long_top_n=long_top_n
    )
    net = _equity_metrics(path["net_returns"])
    gross = _equity_metrics(path["gross_returns"])
    up_net = _equity_metrics(path["up_net"])
    up_gross = _equity_metrics(path["up_gross"])
    up_net_values = path["up_net"]
    up_gross_values = path["up_gross"]
    net_profit_factor = net["net_profit_factor"]
    trades = int(path["entries"])
    gates: dict[str, Any] = {
        "net_profit_factor": {
            "threshold": ECONOMIC_NET_PROFIT_FACTOR,
            "value": net_profit_factor,
            "evaluable": net_profit_factor is not None,
            "met": net_profit_factor is not None
            and net_profit_factor >= ECONOMIC_NET_PROFIT_FACTOR,
        },
        "min_trades": {
            "threshold": ECONOMIC_MIN_TRADES,
            "value": trades,
            "met": trades >= ECONOMIC_MIN_TRADES,
        },
        "max_drawdown_pct": {
            "threshold": ECONOMIC_MAX_DRAWDOWN_PCT,
            "value": net["max_drawdown_pct"],
            "met": net["max_drawdown_pct"] <= ECONOMIC_MAX_DRAWDOWN_PCT,
        },
    }
    gates["all_gates_met"] = bool(
        gates["net_profit_factor"]["met"]
        and gates["min_trades"]["met"]
        and gates["max_drawdown_pct"]["met"]
    )
    return {
        "fee_bps": fee_bps,
        "slippage_bps": slippage_bps,
        "round_trip_cost": round_trip,
        "one_way_cost": round_trip / 2.0,
        "trades": trades,
        "exits": int(path["exits"]),
        "active_days": int(path["active_days"]),
        "gross_total_return": gross["total_return"],
        "gross_net_profit_factor": gross["net_profit_factor"],
        "gross_max_drawdown_pct": gross["max_drawdown_pct"],
        "net_total_return": net["total_return"],
        "net_profit_factor": net_profit_factor,
        "max_drawdown_pct": net["max_drawdown_pct"],
        "win_rate_pct": net["win_rate_pct"],
        "mean_daily_net_return": (
            sum(path["net_returns"]) / len(path["net_returns"])
            if path["net_returns"]
            else 0.0
        ),
        "up_regime": {
            "days": len(up_net_values),
            "days_with_positions": int(path["up_active_days"]),
            "gross_mean_daily_return": (
                sum(up_gross_values) / len(up_gross_values) if up_gross_values else 0.0
            ),
            "gross_compounded_return": up_gross["total_return"],
            "gross_max_drawdown_pct": up_gross["max_drawdown_pct"],
            "gross_win_rate_pct": up_gross["win_rate_pct"],
            "net_mean_daily_return": (
                sum(up_net_values) / len(up_net_values) if up_net_values else 0.0
            ),
            "net_compounded_return": up_net["total_return"],
            "net_win_rate_pct": up_net["win_rate_pct"],
        },
        "economic_gates": gates,
    }


def _walk_forward_inputs(
    *,
    symbols: Sequence[str],
    base_symbol: str,
    regime_lookback_days: int,
    momentum_lookback_days: int,
    history_floor: str,
) -> dict[str, Any]:
    """Input document shared by walk-forward artifacts."""
    return {
        "market_universe_source": "config/markets/nobitex_usdt_markets.json",
        "universe_symbols": list(symbols),
        "regime_filter": {
            "base_symbol": base_symbol,
            "indicator": "SMA200",
            "lookback_days": regime_lookback_days,
            "condition": "close_gt_sma",
        },
        "signal": {
            "type": "cross_sectional_momentum_rank",
            "lookback_days": momentum_lookback_days,
            "ranking_metric": "30d_log_momentum",
            "selection": "top_2",
        },
        "position_rule": {
            "long_only": True,
            "max_gross_leverage": 1.0,
            "sizing": "equal_weight_top2",
        },
        "history_floor_utc": history_floor,
        "money_management": "fully_invested_when_up_flat_when_down",
    }


def _walk_forward_scope(
    *,
    records: Sequence[dict[str, Any]],
    panel: dict[str, Any],
    candles_by_symbol: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    """Window and inventory block for walk-forward artifacts."""
    up_days = sum(1 for record in records if record["regime"] == "UP")
    return {
        "mode": "daily",
        "start_date": records[0]["date"] if records else None,
        "end_date": records[-1]["date"] if records else None,
        "evaluation_days": len(records),
        "regime_up_days": up_days,
        "regime_down_days": len(records) - up_days,
        "symbols_evaluated": sorted(panel),
        "rows_loaded": {
            symbol: len(candles_by_symbol[symbol]) for symbol in sorted(panel)
        },
        "cost_model": "turnover_aware_one_way_cost_on_buys_and_sells",
    }


def walk_forward_evaluate(
    *,
    symbols: Sequence[str],
    candles_by_symbol: dict[str, list[dict[str, Any]]],
    now: datetime,
    base_symbol: str = "BTCUSDT",
    regime_lookback_days: int = REGIME_LOOKBACK_DAYS,
    momentum_lookback_days: int = LOOKBACK_DAYS,
    long_top_n: int = LONG_TOP_N,
    history_floor: str = HISTORY_FLOOR_UTC,
) -> dict[str, Any]:
    """Replay the regime-filtered momentum strategy over the full daily history."""
    panel = {
        symbol: _series_from_candles(candles)
        for symbol, candles in candles_by_symbol.items()
        if candles
    }
    if base_symbol not in panel:
        raise ValueError("base_symbol_missing")
    records = _walk_forward_records(
        panel,
        base_symbol=base_symbol,
        regime_lookback_days=regime_lookback_days,
        momentum_lookback_days=momentum_lookback_days,
        long_top_n=long_top_n,
    )
    scenarios = [
        _scenario_metrics(
            records, fee_bps=fee_bps, slippage_bps=slippage_bps, long_top_n=long_top_n
        )
        for fee_bps, slippage_bps in COST_SCENARIOS_BPS
    ]
    all_scenarios_pass = all(
        bool(row["economic_gates"]["all_gates_met"]) for row in scenarios
    )
    verdict = "GO" if all_scenarios_pass else "NO-GO"
    return {
        "status": verdict,
        "scope": "cs_momentum_regime_walk_forward",
        "schema_version": WALK_FORWARD_SCHEMA_VERSION,
        "source": "public_nobitex_ohlcv_history",
        "source_endpoint": ENDPOINT,
        "retrieved_at_utc": now.astimezone(UTC).isoformat(),
        "trading_authorization": verdict,
        "economic_acceptance": verdict,
        "inputs": _walk_forward_inputs(
            symbols=symbols,
            base_symbol=base_symbol,
            regime_lookback_days=regime_lookback_days,
            momentum_lookback_days=momentum_lookback_days,
            history_floor=history_floor,
        ),
        "walk_forward": _walk_forward_scope(
            records=records, panel=panel, candles_by_symbol=candles_by_symbol
        ),
        "cost_scenarios": scenarios,
        "economic_gates": {
            "net_profit_factor_min": ECONOMIC_NET_PROFIT_FACTOR,
            "min_trades": ECONOMIC_MIN_TRADES,
            "max_drawdown_pct": ECONOMIC_MAX_DRAWDOWN_PCT,
            "all_scenarios_pass": all_scenarios_pass,
        },
    }


def _default_fetch_range(
    symbol: str, from_epoch: int, to_epoch: int
) -> list[dict[str, Any]]:
    return _fetch_candles(symbol, from_epoch=from_epoch, to_epoch=to_epoch)


def _fetch_full_history(
    symbol: str,
    *,
    floor_epoch: int,
    to_epoch: int,
    fetch_range: Callable[[str, int, int], list[dict[str, Any]]] | None = None,
    max_requests: int = HISTORY_REQUEST_LIMIT,
) -> list[dict[str, Any]]:
    """Backfill daily candles in <=500-row pages until the history floor is reached."""
    fetch = fetch_range or _default_fetch_range
    rows: list[dict[str, Any]] = []
    seen: set[int] = set()
    end = to_epoch
    for _ in range(max_requests):
        chunk = fetch(symbol, floor_epoch, end)
        fresh = [row for row in chunk if int(row["timestamp"]) not in seen]
        if not fresh:
            break
        rows.extend(fresh)
        seen.update(int(row["timestamp"]) for row in fresh)
        first = min(int(row["timestamp"]) for row in fresh)
        if first <= floor_epoch + SECONDS_PER_DAY:
            break
        end = first - 1
    rows.sort(key=lambda row: int(row["timestamp"]))
    return rows


def _parse_udf_payload(payload: dict[str, Any]) -> list[dict[str, Any]]:
    """Convert a Nobitex UDF history payload into candle rows."""
    timestamps = payload.get("t") or []
    opens = payload.get("o") or []
    highs = payload.get("h") or []
    lows = payload.get("l") or []
    closes = payload.get("c") or []
    volumes = payload.get("v") or []
    rows: list[dict[str, Any]] = []
    for index, stamp in enumerate(timestamps):
        rows.append(
            {
                "timestamp": int(stamp),
                "open": float(opens[index]),
                "high": float(highs[index]),
                "low": float(lows[index]),
                "close": float(closes[index]),
                "volume": float(volumes[index]),
            }
        )
    return rows


def _fetch_candles(
    symbol: str, *, from_epoch: int, to_epoch: int, timeout: float = 15.0
) -> list[dict[str, Any]]:
    params = {
        "symbol": symbol,
        "resolution": "D",
        "from": str(from_epoch),
        "to": str(to_epoch),
    }
    path = "/market/udf/history?" + urlencode(params)
    connection = HTTPSConnection(
        "apiv2.nobitex.ir",
        timeout=timeout,
        context=ssl.create_default_context(),
    )
    try:
        connection.request(
            "GET",
            path,
            headers={
                "Accept": "application/json",
                "User-Agent": "AliX-M16-Research-Runner",
            },
        )
        response = connection.getresponse()
        if response.status != 200:
            return []
        payload = json.loads(response.read().decode("utf-8"))
    finally:
        connection.close()
    if not isinstance(payload, dict) or payload.get("s") != "ok":
        return []
    return _parse_udf_payload(payload)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--base-symbol", default="BTCUSDT")
    parser.add_argument(
        "--regime-lookback-days", type=int, default=REGIME_LOOKBACK_DAYS
    )
    parser.add_argument("--momentum-lookback-days", type=int, default=LOOKBACK_DAYS)
    parser.add_argument("--long-top-n", type=int, default=LONG_TOP_N)
    parser.add_argument(
        "--walk-forward",
        action="store_true",
        help="replay the strategy over the full available daily history",
    )
    parser.add_argument(
        "--history-floor",
        default=HISTORY_FLOOR_UTC,
        help="earliest UTC timestamp to request when backfilling history",
    )
    args = parser.parse_args()

    now = datetime.now(UTC)
    to_epoch = int(now.timestamp())
    from scripts.market_universe import filter_markets, load_market_universe

    universe_doc = load_market_universe()
    symbols = [
        str(entry["symbol"])
        for entry in filter_markets(universe_doc, min_data_rows=300)
    ]
    if args.walk_forward:
        floor = datetime.fromisoformat(args.history_floor)
        if floor.tzinfo is None:
            floor = floor.replace(tzinfo=UTC)
        floor_epoch = int(floor.timestamp())
        requested = list(dict.fromkeys([*symbols, args.base_symbol]))
        candles_by_symbol = {
            symbol: _fetch_full_history(
                symbol, floor_epoch=floor_epoch, to_epoch=to_epoch
            )
            for symbol in requested
        }
        payload = walk_forward_evaluate(
            symbols=symbols,
            candles_by_symbol=candles_by_symbol,
            now=now,
            base_symbol=args.base_symbol,
            regime_lookback_days=args.regime_lookback_days,
            momentum_lookback_days=args.momentum_lookback_days,
            long_top_n=args.long_top_n,
            history_floor=floor.astimezone(UTC).isoformat(),
        )
    else:
        window_days = max(args.regime_lookback_days, args.momentum_lookback_days) + 60
        from_epoch = to_epoch - window_days * SECONDS_PER_DAY
        payload = evaluate_universe(
            symbols=symbols,
            fetch_candles=lambda symbol: _fetch_candles(
                symbol, from_epoch=from_epoch, to_epoch=to_epoch
            ),
            now=now,
            base_symbol=args.base_symbol,
            regime_lookback_days=args.regime_lookback_days,
            momentum_lookback_days=args.momentum_lookback_days,
            long_top_n=args.long_top_n,
        )
    output = json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(output, encoding="utf-8")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
