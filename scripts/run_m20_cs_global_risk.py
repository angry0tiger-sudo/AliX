"""Run the M20 global-risk cross-sectional momentum strategy (walk-forward).

M20 pre-registration ``M20-CS-GR`` (see
``config/m20/cs_momentum_global_risk_preregistration.json`` and ADR-110):

- regime: long only when ``BTCUSDT`` close > SMA200 AND the mean 90-day log
  momentum across all eligible universe markets is positive;
- signal: 90-day log momentum, top 3, minimum holding 30 days;
- intraday stop-loss: close a position at ``peak * (1 - 0.20)`` when the
  daily **low** breaches that stop, not at the daily close. The peak is the
  highest daily close since entry (entry day included). A stopped symbol is
  blocked from re-entry on the same calendar day;
- volatility targeting: inverse 30-day volatility weights over the held
  positions, established when the holding set changes and drifting between
  changes;
- all-time drawdown control: when the net portfolio drawdown from the
  **all-time** equity peak exceeds 15%, freeze the book (no entries,
  rotations or rebalancing) while stops stay active, and resume only when
  the drawdown falls below 10%. The peak never resets, not even when the
  dual regime turns DOWN; a DOWN day liquidates the book but keeps the peak
  and the pause state.

The replay is scenario-specific because drawdown control depends on the net
equity path; the 50 bps and 90 bps runs may pause on different days.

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
SCHEMA_VERSION = "alix.m20.cs-momentum-global-risk-walk-forward.v1"
HISTORY_FLOOR_UTC = "2018-10-01T00:00:00+00:00"
HISTORY_REQUEST_LIMIT = 40
LOOKBACK_DAYS = 90
BREADTH_LOOKBACK_DAYS = 90
REGIME_LOOKBACK_DAYS = 200
VOL_LOOKBACK_DAYS = 30
VOL_FLOOR = 1e-6
LONG_TOP_N = 3
MIN_HOLDING_DAYS = 30
STOP_LOSS_PCT = 0.20
DD_TRIGGER_PCT = 0.15
DD_RESUME_PCT = 0.10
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
    """Indexed OHLC series for one market."""
    timestamps = [int(row["timestamp"]) for row in candles]
    closes = [float(row["close"]) for row in candles]
    lows = [float(row["low"]) for row in candles]
    return {
        "timestamps": timestamps,
        "closes": closes,
        "lows": lows,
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


def _daily_volatility(
    series: dict[str, Any], index: int | None, window: int
) -> float | None:
    """Population stdev of the last ``window`` daily log returns."""
    if window < 1:
        raise ValueError("vol_window_invalid")
    if index is None or index < window:
        return None
    closes = series["closes"]
    returns = [
        math.log(float(closes[position]) / float(closes[position - 1]))
        for position in range(index - window + 1, index + 1)
    ]
    mean = sum(returns) / window
    variance = sum((value - mean) ** 2 for value in returns) / window
    return math.sqrt(variance)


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


def _inverse_vol_weights(vols: Sequence[float], floor: float) -> list[float]:
    """Inverse-volatility weights normalized to one."""
    if not vols:
        return []
    inverse = [1.0 / max(vol, floor) for vol in vols]
    total = sum(inverse)
    if total <= 0.0:
        return [1.0 / len(vols)] * len(vols)
    return [value / total for value in inverse]


def _target_weights(
    symbols: Sequence[str],
    panel: dict[str, Any],
    timestamp: int,
    lookback_days: int,
    floor: float,
) -> dict[str, float]:
    """Inverse-volatility target weights for ``symbols`` at ``timestamp``."""
    if not symbols:
        return {}
    vols: list[float] = []
    for symbol in symbols:
        series = panel[symbol]
        index = series["index"].get(timestamp)
        vol = (
            _daily_volatility(series, index, lookback_days)
            if index is not None
            else None
        )
        if vol is None:
            equal = 1.0 / len(symbols)
            return {symbol: equal for symbol in symbols}
        vols.append(vol)
    weights = _inverse_vol_weights(vols, floor)
    return {symbol: weight for symbol, weight in zip(symbols, weights, strict=True)}


def _turnover_fraction(
    old_weights: dict[str, float], new_weights: dict[str, float]
) -> float:
    """One-way notional turnover between two weight vectors."""
    names = set(old_weights) | set(new_weights)
    return sum(
        abs(new_weights.get(symbol, 0.0) - old_weights.get(symbol, 0.0))
        for symbol in names
    )


def _next_pause_state(
    paused: bool, drawdown: float, *, trigger: float, resume: float
) -> bool:
    """Drawdown-control hysteresis: pause above ``trigger``, resume below ``resume``."""
    if paused:
        return drawdown >= resume
    return drawdown > trigger


def _drift_weights(
    weights: dict[str, float],
    holdings: dict[str, int],
    next_returns: dict[str, float],
    gross_return: float,
) -> dict[str, float]:
    """Drift proportional weights with the realised portfolio return."""
    if gross_return <= -1.0:
        return dict(weights)
    if not holdings:
        return {}
    return {
        symbol: weights.get(symbol, 0.0)
        * (1.0 + next_returns.get(symbol, 0.0))
        / (1.0 + gross_return)
        for symbol in holdings
    }


def _next_bar(
    panel: dict[str, Any], symbol: str, timestamp: int, next_timestamp: int
) -> dict[str, float] | None:
    """Next-day low, close and close-to-close return for one symbol."""
    series = panel[symbol]
    current_index = series["index"].get(timestamp)
    next_index = series["index"].get(next_timestamp)
    if current_index is None or next_index is None:
        return None
    current_close = float(series["closes"][current_index])
    if current_close <= 0.0:
        return None
    next_close = float(series["closes"][next_index])
    return {
        "current_close": current_close,
        "next_close": next_close,
        "next_low": float(series["lows"][next_index]),
        "next_return": next_close / current_close - 1.0,
    }


def _intraday_stop_fills(
    holdings: dict[str, int],
    peaks: dict[str, float],
    bars: dict[str, dict[str, float]],
    stop_loss_pct: float,
) -> dict[str, float]:
    """Stop price for held symbols whose next-day low breaches the trailing stop.

    The stop price is ``peak * (1 - stop_loss_pct)``. A symbol is stopped only
    when ``next_low < stop_price`` (strict), so an exact touch is not enough.
    """
    fills: dict[str, float] = {}
    for symbol in sorted(holdings):
        bar = bars.get(symbol)
        peak = peaks.get(symbol)
        if bar is None or peak is None:
            continue
        stop_price = peak * (1.0 - stop_loss_pct)
        if bar["next_low"] < stop_price:
            fills[symbol] = stop_price
    return fills


def _rotation_sells(
    holdings: dict[str, int],
    ranked_symbols: Sequence[str],
    *,
    index: int,
    long_top_n: int,
    min_holding_days: int,
    blocked: set[str],
) -> list[str]:
    """Mature holdings that dropped out of the top set and may be rotated."""
    top_set = set(ranked_symbols[:long_top_n])
    return [
        symbol
        for symbol in sorted(holdings)
        if symbol not in top_set
        and index - holdings[symbol] >= min_holding_days
        and symbol not in blocked
    ]


def _entry_picks(
    holdings: dict[str, int],
    ranked_symbols: Sequence[str],
    *,
    long_top_n: int,
    blocked: set[str],
) -> list[str]:
    """Fill free slots from the ranked list, skipping held and blocked symbols."""
    slots = max(long_top_n - len(holdings), 0)
    picks: list[str] = []
    for symbol in ranked_symbols:
        if slots == 0:
            break
        if symbol in holdings or symbol in blocked:
            continue
        picks.append(symbol)
        slots -= 1
    return picks


def _remove_positions(
    holdings: dict[str, int],
    peaks: dict[str, float],
    weights: dict[str, float],
    symbols: Sequence[str],
) -> None:
    for symbol in symbols:
        holdings.pop(symbol, None)
        peaks.pop(symbol, None)
        weights.pop(symbol, None)


def _add_positions(
    panel: dict[str, Any],
    holdings: dict[str, int],
    peaks: dict[str, float],
    symbols: Sequence[str],
    *,
    entry_index: int,
    timestamp: int,
) -> None:
    for symbol in symbols:
        series = panel[symbol]
        index = series["index"].get(timestamp)
        close = float(series["closes"][index]) if index is not None else 0.0
        holdings[symbol] = entry_index
        peaks[symbol] = close


def _period_returns(
    holdings: dict[str, int],
    bars: dict[str, dict[str, float]],
    stop_fills: dict[str, float],
) -> dict[str, float]:
    """Realised period return per holding: stop-fill return or close-to-close."""
    returns: dict[str, float] = {}
    for symbol in holdings:
        bar = bars.get(symbol)
        if symbol in stop_fills:
            current = bar["current_close"] if bar is not None else 0.0
            returns[symbol] = (
                stop_fills[symbol] / current - 1.0 if current > 0.0 else 0.0
            )
        elif bar is not None:
            returns[symbol] = bar["next_return"]
        else:
            returns[symbol] = 0.0
    return returns


def _period_target_weights(
    old_weights: dict[str, float],
    current_weights: dict[str, float],
    holdings: dict[str, int],
    panel: dict[str, Any],
    timestamp: int,
    vol_lookback_days: int,
    *,
    paused: bool,
    changed: bool,
) -> tuple[dict[str, float], float]:
    """Target weights for the period and the rebalancing turnover."""
    if paused or not changed:
        return dict(current_weights), 0.0
    target = _target_weights(
        sorted(holdings),
        panel,
        timestamp,
        vol_lookback_days,
        VOL_FLOOR,
    )
    return target, _turnover_fraction(old_weights, target)


def _update_peaks_after_period(
    holdings: dict[str, int],
    peaks: dict[str, float],
    bars: dict[str, dict[str, float]],
) -> None:
    """Raise each surviving symbol's peak to the period-end close."""
    for symbol in holdings:
        bar = bars.get(symbol)
        if bar is None:
            continue
        peak = peaks.get(symbol)
        peaks[symbol] = (
            max(peak, bar["next_close"]) if peak is not None else bar["next_close"]
        )


def _holding_bars(
    panel: dict[str, Any],
    holdings: dict[str, int],
    timestamp: int,
    next_timestamp: int,
) -> dict[str, dict[str, float]]:
    """Next-day bars for the symbols held at the decision close."""
    bars: dict[str, dict[str, float]] = {}
    for symbol in sorted(holdings):
        bar = _next_bar(panel, symbol, timestamp, next_timestamp)
        if bar is not None:
            bars[symbol] = bar
    return bars


def _rebalance_book(
    panel: dict[str, Any],
    holdings: dict[str, int],
    peaks: dict[str, float],
    weights: dict[str, float],
    bars: dict[str, dict[str, float]],
    *,
    index: int,
    timestamp: int,
    next_timestamp: int,
    ranked_symbols: Sequence[str],
    paused: bool,
    min_holding_days: int,
    long_top_n: int,
    stop_fills: dict[str, float],
    blocked: set[str],
) -> tuple[list[str], list[str], dict[str, float]]:
    """Apply rotations and entries unless paused; return the pre-trade weights."""
    old_weights = dict(weights)
    rotations: list[str] = []
    bought: list[str] = []
    if paused:
        return rotations, bought, old_weights
    rotations = _rotation_sells(
        holdings,
        ranked_symbols,
        index=index,
        long_top_n=long_top_n,
        min_holding_days=min_holding_days,
        blocked=set(stop_fills),
    )
    _remove_positions(holdings, peaks, weights, rotations)
    bought = _entry_picks(
        holdings,
        ranked_symbols,
        long_top_n=long_top_n,
        blocked=set(stop_fills) | set(blocked),
    )
    _add_positions(
        panel,
        holdings,
        peaks,
        bought,
        entry_index=index,
        timestamp=timestamp,
    )
    for symbol in bought:
        bar = _next_bar(panel, symbol, timestamp, next_timestamp)
        if bar is not None:
            bars[symbol] = bar
    return rotations, bought, old_weights


def _up_day(
    panel: dict[str, Any],
    holdings: dict[str, int],
    peaks: dict[str, float],
    weights: dict[str, float],
    *,
    index: int,
    timestamp: int,
    next_timestamp: int,
    ranked_symbols: Sequence[str],
    equity: float,
    peak_equity: float,
    paused: bool,
    min_holding_days: int,
    vol_lookback_days: int,
    stop_loss_pct: float,
    dd_trigger: float,
    dd_resume: float,
    long_top_n: int,
    blocked: set[str],
) -> dict[str, Any]:
    """Apply intraday stops, all-time drawdown control and rebalancing for one UP day.

    ``blocked`` holds symbols stopped on the current calendar day; they cannot
    be re-entered at this close.
    """
    bars = _holding_bars(panel, holdings, timestamp, next_timestamp)
    stop_fills = _intraday_stop_fills(holdings, peaks, bars, stop_loss_pct)
    drawdown = (peak_equity - equity) / peak_equity if peak_equity > 0.0 else 0.0
    paused = _next_pause_state(paused, drawdown, trigger=dd_trigger, resume=dd_resume)
    rotations, bought, old_weights = _rebalance_book(
        panel,
        holdings,
        peaks,
        weights,
        bars,
        index=index,
        timestamp=timestamp,
        next_timestamp=next_timestamp,
        ranked_symbols=ranked_symbols,
        paused=paused,
        min_holding_days=min_holding_days,
        long_top_n=long_top_n,
        stop_fills=stop_fills,
        blocked=blocked,
    )
    stop_fills.update(_intraday_stop_fills(holdings, peaks, bars, stop_loss_pct))
    target_weights, turnover_rebalance = _period_target_weights(
        old_weights,
        weights,
        holdings,
        panel,
        timestamp,
        vol_lookback_days,
        paused=paused,
        changed=bool(rotations or bought),
    )
    stop_turnover = sum(target_weights.get(symbol, 0.0) for symbol in stop_fills)
    period_returns = _period_returns(holdings, bars, stop_fills)
    gross_return = sum(
        target_weights.get(symbol, 0.0) * period_returns.get(symbol, 0.0)
        for symbol in holdings
    )
    turnover = turnover_rebalance + stop_turnover
    _remove_positions(holdings, peaks, weights, sorted(stop_fills))
    _update_peaks_after_period(holdings, peaks, bars)
    drifted = _drift_weights(target_weights, holdings, period_returns, gross_return)
    weights.clear()
    weights.update(drifted)
    return {
        "bought": bought,
        "rotations": rotations,
        "stops": sorted(stop_fills),
        "gross_return": gross_return,
        "turnover": turnover,
        "paused": paused,
        "drawdown": drawdown,
    }


def _ranked_rows(
    panel: dict[str, Any], timestamp: int, lookback_days: int
) -> tuple[list[str], dict[str, float]]:
    """Momentum-ranked symbols and their next-day returns at ``timestamp``."""
    candidates = _eligible_rows(panel, timestamp, lookback_days)
    ranked = [str(row["symbol"]) for row in candidates]
    next_returns = {
        str(row["symbol"]): float(row["next_day_return"]) for row in candidates
    }
    return ranked, next_returns


def _down_day(
    holdings: dict[str, int],
    peaks: dict[str, float],
    weights: dict[str, float],
    *,
    one_way_cost: float,
    equity: float,
    peak_equity: float,
    paused: bool,
    dd_trigger: float,
    dd_resume: float,
) -> tuple[int, float, float, float, float, float, bool, float]:
    """Liquidate the book on a regime DOWN day without resetting the all-time peak."""
    sells = len(holdings)
    turnover = sum(weights.values())
    holdings.clear()
    peaks.clear()
    weights.clear()
    cost = one_way_cost * turnover
    net_return = -cost
    equity *= 1.0 + net_return
    peak_equity = max(peak_equity, equity)
    drawdown = (peak_equity - equity) / peak_equity if peak_equity > 0.0 else 0.0
    paused = _next_pause_state(paused, drawdown, trigger=dd_trigger, resume=dd_resume)
    return (
        sells,
        turnover,
        cost,
        net_return,
        equity,
        peak_equity,
        paused,
        drawdown,
    )


def _replay_records(
    panel: dict[str, Any],
    *,
    base_symbol: str,
    regime_lookback_days: int,
    momentum_lookback_days: int,
    breadth_lookback_days: int,
    vol_lookback_days: int,
    long_top_n: int,
    min_holding_days: int,
    stop_loss_pct: float,
    dd_trigger: float,
    dd_resume: float,
    one_way_cost: float,
) -> list[dict[str, Any]]:
    """Daily walk-forward replay for one cost scenario, including risk overlays."""
    base = panel[base_symbol]
    closes = base["closes"]
    timestamps = base["timestamps"]
    sma_values = _rolling_sma(closes, regime_lookback_days)
    holdings: dict[str, int] = {}
    peaks: dict[str, float] = {}
    weights: dict[str, float] = {}
    equity = 1.0
    peak_equity = 1.0
    paused = False
    blocked: set[str] = set()
    records: list[dict[str, Any]] = []
    for index in range(regime_lookback_days - 1, len(closes) - 1):
        sma_value = sma_values[index]
        btc_up = sma_value is not None and closes[index] > sma_value
        timestamp = timestamps[index]
        next_timestamp = timestamps[index + 1]
        breadth_value = _breadth_value(panel, timestamp, breadth_lookback_days)
        breadth_up = breadth_value is not None and breadth_value > 0.0
        regime_up = btc_up and breadth_up
        previous_count = len(holdings)
        bought: list[str] = []
        stops: list[str] = []
        drawdown = 0.0
        if regime_up:
            ranked, _next_returns = _ranked_rows(
                panel, timestamp, momentum_lookback_days
            )
            day = _up_day(
                panel,
                holdings,
                peaks,
                weights,
                index=index,
                timestamp=timestamp,
                next_timestamp=next_timestamp,
                ranked_symbols=ranked,
                equity=equity,
                peak_equity=peak_equity,
                paused=paused,
                min_holding_days=min_holding_days,
                vol_lookback_days=vol_lookback_days,
                stop_loss_pct=stop_loss_pct,
                dd_trigger=dd_trigger,
                dd_resume=dd_resume,
                long_top_n=long_top_n,
                blocked=blocked,
            )
            bought = [str(symbol) for symbol in day["bought"]]
            rotations = [str(symbol) for symbol in day["rotations"]]
            stops = [str(symbol) for symbol in day["stops"]]
            gross_return = float(day["gross_return"])
            turnover = float(day["turnover"])
            paused = bool(day["paused"])
            drawdown = float(day["drawdown"])
            sells = len(rotations) + len(stops)
            cost = one_way_cost * turnover
            net_return = gross_return - cost
            equity *= 1.0 + net_return
            peak_equity = max(peak_equity, equity)
            blocked = set(stops)
        else:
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
                holdings,
                peaks,
                weights,
                one_way_cost=one_way_cost,
                equity=equity,
                peak_equity=peak_equity,
                paused=paused,
                dd_trigger=dd_trigger,
                dd_resume=dd_resume,
            )
            blocked = set()
            gross_return = 0.0
        records.append(
            {
                "date": datetime.fromtimestamp(timestamp, tz=UTC).date().isoformat(),
                "regime": "UP" if regime_up else "DOWN",
                "btc_up": btc_up,
                "breadth_up": breadth_up,
                "breadth_value": breadth_value,
                "paused": paused,
                "targets": sorted(holdings),
                "weights": dict(weights),
                "buys": len(bought),
                "sells": sells,
                "stop_exits": len(stops),
                "previous_count": previous_count,
                "target_count": len(holdings),
                "gross_return": gross_return,
                "turnover": turnover,
                "cost": cost,
                "net_return": net_return,
                "equity": equity,
                "peak_equity": peak_equity,
                "drawdown": drawdown,
                "one_way_cost": one_way_cost,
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


def _record_totals(records: Sequence[dict[str, Any]]) -> dict[str, int | float]:
    """Single-pass trade and exposure aggregates over the daily records."""
    entries = 0
    exits = 0
    stops = 0
    paused_days = 0
    active_days = 0
    position_days = 0
    up_days_with_positions = 0
    invested = 0.0
    for record in records:
        entries += int(record["buys"])
        exits += int(record["sells"])
        stops += int(record["stop_exits"])
        if record["paused"]:
            paused_days += 1
        count = int(record["target_count"])
        if count > 0:
            active_days += 1
            position_days += count
            if record["regime"] == "UP":
                up_days_with_positions += 1
        invested += sum(float(value) for value in record["weights"].values())
    return {
        "entries": entries,
        "exits": exits,
        "stops": stops,
        "paused_days": paused_days,
        "active_days": active_days,
        "position_days": position_days,
        "up_days_with_positions": up_days_with_positions,
        "mean_invested": invested / len(records) if records else 0.0,
    }


def _scenario_returns(
    records: Sequence[dict[str, Any]],
) -> tuple[list[float], list[float], list[float], list[float]]:
    """Net/gross daily return series for the full path and the UP regime."""
    net_returns = [float(record["net_return"]) for record in records]
    gross_returns = [float(record["gross_return"]) for record in records]
    up_net = [
        float(record["net_return"]) for record in records if record["regime"] == "UP"
    ]
    up_gross = [
        float(record["gross_return"]) for record in records if record["regime"] == "UP"
    ]
    return net_returns, gross_returns, up_net, up_gross


def _economic_gates(
    net_profit_factor: float | None,
    entries: int,
    max_drawdown_pct: float,
) -> dict[str, Any]:
    """Economic gate status for one cost scenario."""
    pf_met = (
        net_profit_factor is not None
        and net_profit_factor >= ECONOMIC_NET_PROFIT_FACTOR
    )
    trades_met = entries >= ECONOMIC_MIN_TRADES
    drawdown_met = max_drawdown_pct <= ECONOMIC_MAX_DRAWDOWN_PCT
    return {
        "net_profit_factor": {
            "threshold": ECONOMIC_NET_PROFIT_FACTOR,
            "value": net_profit_factor,
            "evaluable": net_profit_factor is not None,
            "met": pf_met,
        },
        "min_trades": {
            "threshold": ECONOMIC_MIN_TRADES,
            "value": entries,
            "met": trades_met,
        },
        "max_drawdown_pct": {
            "threshold": ECONOMIC_MAX_DRAWDOWN_PCT,
            "value": max_drawdown_pct,
            "met": drawdown_met,
        },
        "all_gates_met": bool(pf_met and trades_met and drawdown_met),
    }


def _up_regime_payload(
    up_net: Sequence[float],
    up_gross: Sequence[float],
    net_metrics: dict[str, Any],
    gross_metrics: dict[str, Any],
    *,
    paused_days: int,
    days_with_positions: int,
) -> dict[str, Any]:
    """Conditional performance summary over dual-regime UP days."""
    return {
        "days": len(up_net),
        "days_with_positions": days_with_positions,
        "paused_days": paused_days,
        "gross_mean_daily_return": (sum(up_gross) / len(up_gross) if up_gross else 0.0),
        "gross_compounded_return": gross_metrics["total_return"],
        "gross_max_drawdown_pct": gross_metrics["max_drawdown_pct"],
        "gross_win_rate_pct": gross_metrics["win_rate_pct"],
        "net_mean_daily_return": (sum(up_net) / len(up_net) if up_net else 0.0),
        "net_compounded_return": net_metrics["total_return"],
        "net_win_rate_pct": net_metrics["win_rate_pct"],
    }


def _scenario_metrics(
    records: Sequence[dict[str, Any]],
    *,
    fee_bps: float,
    slippage_bps: float,
) -> dict[str, Any]:
    """Full metrics and gate status for one pre-registered cost scenario."""
    round_trip = round_trip_cost(fee_bps, slippage_bps)
    one_way = round_trip / 2.0
    if any(abs(float(record["one_way_cost"]) - one_way) > 1e-12 for record in records):
        raise ValueError("cost_scenario_mismatch")
    net_returns, gross_returns, up_net, up_gross = _scenario_returns(records)
    net = _equity_metrics(net_returns)
    gross = _equity_metrics(gross_returns)
    up_net_metrics = _equity_metrics(up_net)
    up_gross_metrics = _equity_metrics(up_gross)
    net_profit_factor = net["net_profit_factor"]
    totals = _record_totals(records)
    entries = int(totals["entries"])
    stops = int(totals["stops"])
    paused_days = int(totals["paused_days"])
    position_days = int(totals["position_days"])
    mean_invested = float(totals["mean_invested"])
    gates = _economic_gates(net_profit_factor, entries, net["max_drawdown_pct"])
    return {
        "fee_bps": fee_bps,
        "slippage_bps": slippage_bps,
        "round_trip_cost": round_trip,
        "one_way_cost": one_way,
        "trades": entries,
        "exits": int(totals["exits"]),
        "stop_exits": stops,
        "paused_days": paused_days,
        "mean_invested_weight": mean_invested,
        "active_days": int(totals["active_days"]),
        "position_days": position_days,
        "avg_holding_days": (position_days / entries if entries else 0.0),
        "gross_total_return": gross["total_return"],
        "gross_net_profit_factor": gross["net_profit_factor"],
        "gross_max_drawdown_pct": gross["max_drawdown_pct"],
        "net_total_return": net["total_return"],
        "net_profit_factor": net_profit_factor,
        "max_drawdown_pct": net["max_drawdown_pct"],
        "win_rate_pct": net["win_rate_pct"],
        "mean_daily_net_return": (
            sum(net_returns) / len(net_returns) if net_returns else 0.0
        ),
        "up_regime": _up_regime_payload(
            up_net,
            up_gross,
            up_net_metrics,
            up_gross_metrics,
            paused_days=paused_days,
            days_with_positions=int(totals["up_days_with_positions"]),
        ),
        "risk_overlays": {
            "intraday_stops": True,
            "stop_exits": stops,
            "all_time_drawdown_control": True,
            "peak_reset_on_regime_down": False,
            "paused_days": paused_days,
            "drawdown_control_triggered": paused_days > 0,
            "mean_invested_weight": mean_invested,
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
    vol_lookback_days: int,
    long_top_n: int,
    min_holding_days: int,
    stop_loss_pct: float,
    dd_trigger: float,
    dd_resume: float,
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
            "sizing": "inverse_volatility_normalized_over_held_positions",
            "min_holding_days": min_holding_days,
            "min_holding_exception": "dual_regime_false_liquidates_all",
            "volatility": {
                "lookback_days": vol_lookback_days,
                "measure": "population_standard_deviation_of_daily_log_returns",
                "weight_formula": "inv_vol_over_sum_inv_vol",
                "weight_update": "on_holding_set_change_then_drift",
                "vol_floor_daily": VOL_FLOOR,
            },
        },
        "risk_management": {
            "intraday_stop_loss": {
                "drawdown_from_peak_pct": round(stop_loss_pct * 100.0, 10),
                "peak": "highest_daily_close_since_entry",
                "trigger": "daily_low_lt_peak_times_one_minus_stop",
                "execution": "stop_price_intraday",
                "fill_price": "peak_times_one_minus_stop",
                "same_day_reentry": False,
                "min_holding_override": True,
            },
            "drawdown_control": {
                "measure": "net_equity_drawdown_from_all_time_peak",
                "trigger_drawdown_pct": round(dd_trigger * 100.0, 10),
                "resume_drawdown_pct": round(dd_resume * 100.0, 10),
                "peak_reset": "never",
                "campaign_reset": "none",
                "action_when_paused": "freeze_book_no_entries_no_rotations",
                "stops_remain_active": True,
                "resume_condition": "drawdown_lt_resume",
                "regime_down": "liquidate_all_keep_all_time_peak_and_pause_state",
            },
        },
        "turnover_cost_model": {
            "formula": "one_way_times_sum_abs_weight_changes_on_set_change",
            "daily_weight_drift_cost": 0.0,
        },
        "history_floor_utc": history_floor,
        "money_management": "fully_invested_when_trading_cash_when_flat",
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
        "cost_model": "turnover_aware_one_way_cost_on_weight_changes",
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
    vol_lookback_days: int = VOL_LOOKBACK_DAYS,
    long_top_n: int = LONG_TOP_N,
    min_holding_days: int = MIN_HOLDING_DAYS,
    stop_loss_pct: float = STOP_LOSS_PCT,
    dd_trigger: float = DD_TRIGGER_PCT,
    dd_resume: float = DD_RESUME_PCT,
    history_floor: str = HISTORY_FLOOR_UTC,
) -> dict[str, Any]:
    """Replay the M20 global-risk strategy over the full daily history."""
    if not 0.0 < stop_loss_pct < 1.0:
        raise ValueError("stop_loss_pct_invalid")
    if not 0.0 <= dd_resume < dd_trigger < 1.0:
        raise ValueError("drawdown_thresholds_invalid")
    panel = {
        symbol: _series_from_candles(candles)
        for symbol, candles in candles_by_symbol.items()
        if candles
    }
    if base_symbol not in panel:
        raise ValueError("base_symbol_missing")
    scenario_records = [
        _replay_records(
            panel,
            base_symbol=base_symbol,
            regime_lookback_days=regime_lookback_days,
            momentum_lookback_days=momentum_lookback_days,
            breadth_lookback_days=breadth_lookback_days,
            vol_lookback_days=vol_lookback_days,
            long_top_n=long_top_n,
            min_holding_days=min_holding_days,
            stop_loss_pct=stop_loss_pct,
            dd_trigger=dd_trigger,
            dd_resume=dd_resume,
            one_way_cost=round_trip_cost(fee_bps, slippage_bps) / 2.0,
        )
        for fee_bps, slippage_bps in COST_SCENARIOS_BPS
    ]
    scenarios = [
        _scenario_metrics(records, fee_bps=fee_bps, slippage_bps=slippage_bps)
        for records, (fee_bps, slippage_bps) in zip(
            scenario_records, COST_SCENARIOS_BPS, strict=True
        )
    ]
    all_scenarios_pass = all(
        bool(row["economic_gates"]["all_gates_met"]) for row in scenarios
    )
    verdict = "GO" if all_scenarios_pass else "NO-GO"
    return {
        "status": verdict,
        "scope": "cs_momentum_global_risk",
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
            vol_lookback_days=vol_lookback_days,
            long_top_n=long_top_n,
            min_holding_days=min_holding_days,
            stop_loss_pct=stop_loss_pct,
            dd_trigger=dd_trigger,
            dd_resume=dd_resume,
            history_floor=history_floor,
        ),
        "walk_forward": _walk_forward_scope(
            records=scenario_records[0],
            panel=panel,
            candles_by_symbol=candles_by_symbol,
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
                "User-Agent": "AliX-M20-Research-Runner",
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
    parser.add_argument("--vol-lookback-days", type=int, default=VOL_LOOKBACK_DAYS)
    parser.add_argument("--long-top-n", type=int, default=LONG_TOP_N)
    parser.add_argument("--min-holding-days", type=int, default=MIN_HOLDING_DAYS)
    parser.add_argument("--stop-loss-pct", type=float, default=STOP_LOSS_PCT * 100.0)
    parser.add_argument("--dd-trigger-pct", type=float, default=DD_TRIGGER_PCT * 100.0)
    parser.add_argument("--dd-resume-pct", type=float, default=DD_RESUME_PCT * 100.0)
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
        vol_lookback_days=args.vol_lookback_days,
        long_top_n=args.long_top_n,
        min_holding_days=args.min_holding_days,
        stop_loss_pct=args.stop_loss_pct / 100.0,
        dd_trigger=args.dd_trigger_pct / 100.0,
        dd_resume=args.dd_resume_pct / 100.0,
        history_floor=floor.astimezone(UTC).isoformat(),
    )
    output = json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(output, encoding="utf-8")
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
