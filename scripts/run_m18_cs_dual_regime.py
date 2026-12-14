"""Run the M18 dual-regime cross-sectional momentum strategy (walk-forward).

M18 pre-registration ``M18-CS-DR`` (see
``config/m18/cs_momentum_dual_regime_preregistration.json`` and ADR-106):

- regime filter 1: long only when ``BTCUSDT`` close is above its own SMA200;
- regime filter 2 (breadth): the mean 90-day log momentum across all eligible
  universe markets must be strictly positive;
- entry requires both filters; if either is false the book is flat;
- signal: cross-sectional rank of 90-day log momentum, long the top 3;
- position: long-only, equal weight across held positions, gross leverage <= 1.0;
- minimum holding period: 30 days (no sale for signal rotation before that,
  except a dual-regime failure which liquidates everything).

The runner performs a daily walk-forward replay over the full available public
Nobitex USDT history and computes the pre-registered economic gates for the two
cost scenarios (50 bps and 90 bps fee, 10 bps slippage).

Research only: public Nobitex OHLCV history endpoint, no credentials, no orders,
no live trading, zero budget.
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
SCHEMA_VERSION = "alix.m18.cs-momentum-dual-regime-walk-forward.v1"
HISTORY_FLOOR_UTC = "2018-10-01T00:00:00+00:00"
HISTORY_REQUEST_LIMIT = 40
LOOKBACK_DAYS = 90
BREADTH_LOOKBACK_DAYS = 90
REGIME_LOOKBACK_DAYS = 200
LONG_TOP_N = 3
MIN_HOLDING_DAYS = 30
SLIPPAGE_BPS = 10.0
COST_SCENARIOS_BPS: tuple[tuple[float, float], ...] = ((50.0, 10.0), (90.0, 10.0))
ECONOMIC_NET_PROFIT_FACTOR = 1.10
ECONOMIC_MIN_TRADES = 50
ECONOMIC_MAX_DRAWDOWN_PCT = 25.0
SECONDS_PER_DAY = 86_400


def round_trip_cost(fee_bps: float, slippage_bps: float) -> float:
    """Round-trip cost (two legs, fee + slippage each) as a fraction of notional."""
    return round(2.0 * ((fee_bps / 10_000.0) + (slippage_bps / 10_000.0)), 12)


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


def _log_momentum(
    series: dict[str, Any], index: int, lookback_days: int
) -> float | None:
    """Log return from ``lookback_days`` rows before ``index`` to ``index``."""
    if index < lookback_days:
        return None
    past = float(series["closes"][index - lookback_days])
    current = float(series["closes"][index])
    if past <= 0.0 or current <= 0.0:
        return None
    return math.log(current / past)


def _breadth_value(
    panel: dict[str, Any], timestamp: int, lookback_days: int
) -> float | None:
    """Mean 90-day log momentum across eligible universe markets at ``timestamp``."""
    values: list[float] = []
    for symbol in sorted(panel):
        series = panel[symbol]
        index = series["index"].get(timestamp)
        if index is None:
            continue
        momentum = _log_momentum(series, index, lookback_days)
        if momentum is None:
            continue
        values.append(momentum)
    if not values:
        return None
    return sum(values) / len(values)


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
        log_momentum = _log_momentum(series, index, lookback_days)
        if log_momentum is None:
            continue
        current = float(series["closes"][index])
        following = float(series["closes"][index + 1])
        rows.append(
            {
                "symbol": symbol,
                "momentum_90d_log_return": log_momentum,
                "momentum_90d_simple_return": math.exp(log_momentum) - 1.0,
                "next_day_return": following / current - 1.0,
            }
        )
    rows.sort(key=lambda row: (-row["momentum_90d_log_return"], row["symbol"]))
    return rows


def _rebalance(
    holdings: dict[str, int],
    ranked_symbols: Sequence[str],
    *,
    index: int,
    long_top_n: int,
    min_holding_days: int,
) -> dict[str, Any]:
    """Apply the min-holding rule and fill free slots from the ranked list."""
    top_set = set(ranked_symbols[:long_top_n])
    sold = [
        symbol
        for symbol, entry_index in holdings.items()
        if symbol not in top_set and index - entry_index >= min_holding_days
    ]
    for symbol in sold:
        del holdings[symbol]
    slots = max(long_top_n - len(holdings), 0)
    bought: list[str] = []
    for symbol in ranked_symbols:
        if slots == 0:
            break
        if symbol in holdings:
            continue
        holdings[symbol] = index
        bought.append(symbol)
        slots -= 1
    return {"holdings": holdings, "bought": bought, "sold": sold}


def _up_day(
    panel: dict[str, Any],
    holdings: dict[str, int],
    *,
    index: int,
    timestamp: int,
    momentum_lookback_days: int,
    long_top_n: int,
    min_holding_days: int,
) -> tuple[list[str], list[str], float]:
    """Rebalance inside an UP regime and return bought/sold symbols and gross return."""
    candidates = _eligible_rows(panel, timestamp, momentum_lookback_days)
    ranked = [str(row["symbol"]) for row in candidates]
    rebalance = _rebalance(
        holdings,
        ranked,
        index=index,
        long_top_n=long_top_n,
        min_holding_days=min_holding_days,
    )
    bought = [str(symbol) for symbol in rebalance["bought"]]
    sold = [str(symbol) for symbol in rebalance["sold"]]
    next_returns = {
        str(row["symbol"]): float(row["next_day_return"]) for row in candidates
    }
    held_returns = [
        next_returns[symbol] for symbol in holdings if symbol in next_returns
    ]
    gross_return = sum(held_returns) / len(held_returns) if held_returns else 0.0
    return bought, sold, gross_return


def _walk_forward_records(
    panel: dict[str, Any],
    *,
    base_symbol: str,
    regime_lookback_days: int,
    momentum_lookback_days: int,
    breadth_lookback_days: int,
    long_top_n: int,
    min_holding_days: int,
) -> list[dict[str, Any]]:
    """Daily walk-forward path with dual regime, min-holding and realised returns."""
    base = panel[base_symbol]
    closes = base["closes"]
    timestamps = base["timestamps"]
    sma_values = _rolling_sma(closes, regime_lookback_days)
    holdings: dict[str, int] = {}
    records: list[dict[str, Any]] = []
    for index in range(regime_lookback_days - 1, len(closes) - 1):
        sma_value = sma_values[index]
        btc_up = sma_value is not None and closes[index] > sma_value
        timestamp = timestamps[index]
        breadth_value = _breadth_value(panel, timestamp, breadth_lookback_days)
        breadth_up = breadth_value is not None and breadth_value > 0.0
        regime_up = btc_up and breadth_up
        previous_count = len(holdings)
        if regime_up:
            bought, sold, gross_return = _up_day(
                panel,
                holdings,
                index=index,
                timestamp=timestamp,
                momentum_lookback_days=momentum_lookback_days,
                long_top_n=long_top_n,
                min_holding_days=min_holding_days,
            )
        else:
            bought, sold, gross_return = [], sorted(holdings), 0.0
            holdings = {}
        records.append(
            {
                "date": datetime.fromtimestamp(timestamp, tz=UTC).date().isoformat(),
                "regime": "UP" if regime_up else "DOWN",
                "btc_up": btc_up,
                "breadth_up": breadth_up,
                "breadth_value": breadth_value,
                "targets": sorted(holdings),
                "buys": len(bought),
                "sells": len(sold),
                "previous_count": previous_count,
                "target_count": len(holdings),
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
    records: Sequence[dict[str, Any]], *, one_way_cost: float
) -> dict[str, Any]:
    """Gross/net daily paths, trade counts and holding stats for one cost scenario."""
    net_returns: list[float] = []
    gross_returns: list[float] = []
    up_gross: list[float] = []
    up_net: list[float] = []
    up_active_days = 0
    entries = 0
    exits = 0
    active_days = 0
    position_days = 0
    for record in records:
        sells = int(record["sells"])
        buys = int(record["buys"])
        previous_count = int(record["previous_count"])
        target_count = int(record["target_count"])
        sell_fraction = sells / previous_count if previous_count else 0.0
        buy_fraction = buys / target_count if target_count else 0.0
        net = (
            float(record["gross_return"])
            - (sell_fraction + buy_fraction) * one_way_cost
        )
        net_returns.append(net)
        gross_returns.append(float(record["gross_return"]))
        entries += buys
        exits += sells
        position_days += target_count
        if target_count:
            active_days += 1
        if record["regime"] == "UP":
            up_gross.append(float(record["gross_return"]))
            up_net.append(net)
            if target_count:
                up_active_days += 1
    return {
        "net_returns": net_returns,
        "gross_returns": gross_returns,
        "up_gross": up_gross,
        "up_net": up_net,
        "up_active_days": up_active_days,
        "entries": entries,
        "exits": exits,
        "active_days": active_days,
        "position_days": position_days,
    }


def _scenario_metrics(
    records: Sequence[dict[str, Any]],
    *,
    fee_bps: float,
    slippage_bps: float,
) -> dict[str, Any]:
    """Full metrics and gate status for one pre-registered cost scenario."""
    round_trip = round_trip_cost(fee_bps, slippage_bps)
    path = _scenario_returns(records, one_way_cost=round_trip / 2.0)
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
    entries = int(path["entries"])
    return {
        "fee_bps": fee_bps,
        "slippage_bps": slippage_bps,
        "round_trip_cost": round_trip,
        "one_way_cost": round_trip / 2.0,
        "trades": trades,
        "exits": int(path["exits"]),
        "active_days": int(path["active_days"]),
        "position_days": int(path["position_days"]),
        "avg_holding_days": (path["position_days"] / entries if entries else 0.0),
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
    breadth_lookback_days: int,
    long_top_n: int,
    min_holding_days: int,
    history_floor: str,
) -> dict[str, Any]:
    """Input document for walk-forward artifacts."""
    return {
        "market_universe_source": "config/markets/nobitex_usdt_markets.json",
        "universe_symbols": list(symbols),
        "regime_filters": {
            "btc": {
                "base_symbol": base_symbol,
                "indicator": "SMA200",
                "lookback_days": regime_lookback_days,
                "condition": "close_gt_sma",
            },
            "breadth": {
                "type": "mean_90d_log_momentum",
                "lookback_days": breadth_lookback_days,
                "universe": "all_universe_symbols",
                "eligibility": "at_least_lookback_days_prior_closes",
                "condition": "mean_log_momentum_gt_zero",
                "no_eligible_symbols": "filter_false",
            },
            "combination": "logical_and",
            "action_when_false": "flat_all",
        },
        "signal": {
            "type": "cross_sectional_momentum_rank",
            "lookback_days": momentum_lookback_days,
            "ranking_metric": "90d_log_momentum",
            "selection": "top_3",
        },
        "position_rule": {
            "long_only": True,
            "max_gross_leverage": 1.0,
            "sizing": "equal_weight_held_positions",
            "min_holding_days": min_holding_days,
            "min_holding_exception": "dual_regime_false_liquidates_all",
        },
        "history_floor_utc": history_floor,
        "money_management": "fully_invested_when_both_filters_up_flat_otherwise",
    }


def _regime_filter_counts(records: Sequence[dict[str, Any]]) -> dict[str, int]:
    """Aggregate BTC and breadth filter outcomes over the evaluation days."""
    up_days = sum(1 for record in records if record["regime"] == "UP")
    btc_up_days = sum(1 for record in records if record["btc_up"])
    breadth_up_days = sum(1 for record in records if record["breadth_up"])
    both_down = sum(
        1 for record in records if not record["btc_up"] and not record["breadth_up"]
    )
    return {
        "btc_up_days": btc_up_days,
        "breadth_up_days": breadth_up_days,
        "both_up_days": up_days,
        "btc_only_up_days": btc_up_days - up_days,
        "breadth_only_up_days": breadth_up_days - up_days,
        "both_down_days": both_down,
    }


def _walk_forward_scope(
    *,
    records: Sequence[dict[str, Any]],
    panel: dict[str, Any],
    candles_by_symbol: dict[str, list[dict[str, Any]]],
) -> dict[str, Any]:
    """Window, regime-filter diagnostics and inventory for walk-forward artifacts."""
    counts = _regime_filter_counts(records)
    up_days = counts["both_up_days"]
    return {
        "mode": "daily",
        "start_date": records[0]["date"] if records else None,
        "end_date": records[-1]["date"] if records else None,
        "evaluation_days": len(records),
        "regime_up_days": up_days,
        "regime_down_days": len(records) - up_days,
        "regime_filters": counts,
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
    breadth_lookback_days: int = BREADTH_LOOKBACK_DAYS,
    long_top_n: int = LONG_TOP_N,
    min_holding_days: int = MIN_HOLDING_DAYS,
    history_floor: str = HISTORY_FLOOR_UTC,
) -> dict[str, Any]:
    """Replay the M18 dual-regime strategy over the full daily history."""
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
        breadth_lookback_days=breadth_lookback_days,
        long_top_n=long_top_n,
        min_holding_days=min_holding_days,
    )
    scenarios = [
        _scenario_metrics(records, fee_bps=fee_bps, slippage_bps=slippage_bps)
        for fee_bps, slippage_bps in COST_SCENARIOS_BPS
    ]
    all_scenarios_pass = all(
        bool(row["economic_gates"]["all_gates_met"]) for row in scenarios
    )
    verdict = "GO" if all_scenarios_pass else "NO-GO"
    return {
        "status": verdict,
        "scope": "cs_momentum_dual_regime",
        "schema_version": SCHEMA_VERSION,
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
            breadth_lookback_days=breadth_lookback_days,
            long_top_n=long_top_n,
            min_holding_days=min_holding_days,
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
                "User-Agent": "AliX-M18-Research-Runner",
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


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument(
        "--walk-forward",
        action="store_true",
        required=True,
        help="run the daily walk-forward evaluation (the only supported mode)",
    )
    parser.add_argument("--base-symbol", default="BTCUSDT")
    parser.add_argument(
        "--regime-lookback-days", type=int, default=REGIME_LOOKBACK_DAYS
    )
    parser.add_argument("--momentum-lookback-days", type=int, default=LOOKBACK_DAYS)
    parser.add_argument(
        "--breadth-lookback-days", type=int, default=BREADTH_LOOKBACK_DAYS
    )
    parser.add_argument("--long-top-n", type=int, default=LONG_TOP_N)
    parser.add_argument("--min-holding-days", type=int, default=MIN_HOLDING_DAYS)
    parser.add_argument(
        "--history-floor",
        default=HISTORY_FLOOR_UTC,
        help="earliest UTC timestamp to request when backfilling history",
    )
    args = parser.parse_args()

    now = datetime.now(UTC)
    to_epoch = int(now.timestamp())
    floor = datetime.fromisoformat(args.history_floor)
    if floor.tzinfo is None:
        floor = floor.replace(tzinfo=UTC)
    floor_epoch = int(floor.timestamp())

    from scripts.market_universe import filter_markets, load_market_universe

    universe_doc = load_market_universe()
    symbols = [
        str(entry["symbol"])
        for entry in filter_markets(universe_doc, min_data_rows=300)
    ]
    requested = list(dict.fromkeys([*symbols, args.base_symbol]))
    candles_by_symbol = {
        symbol: _fetch_full_history(symbol, floor_epoch=floor_epoch, to_epoch=to_epoch)
        for symbol in requested
    }
    payload = walk_forward_evaluate(
        symbols=symbols,
        candles_by_symbol=candles_by_symbol,
        now=now,
        base_symbol=args.base_symbol,
        regime_lookback_days=args.regime_lookback_days,
        momentum_lookback_days=args.momentum_lookback_days,
        breadth_lookback_days=args.breadth_lookback_days,
        long_top_n=args.long_top_n,
        min_holding_days=args.min_holding_days,
        history_floor=floor.astimezone(UTC).isoformat(),
    )
    output = json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(output, encoding="utf-8")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
