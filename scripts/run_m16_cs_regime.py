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

This runner performs a single-snapshot regime + momentum evaluation. It is not a
full backtest and cannot satisfy the economic gates (net profit factor, trade count,
drawdown); those gates are reported as not evaluable in single-snapshot mode.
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
    args = parser.parse_args()

    now = datetime.now(UTC)
    to_epoch = int(now.timestamp())
    window_days = max(args.regime_lookback_days, args.momentum_lookback_days) + 60
    from_epoch = to_epoch - window_days * SECONDS_PER_DAY
    from scripts.market_universe import filter_markets, load_market_universe

    universe_doc = load_market_universe()
    symbols = [
        str(entry["symbol"])
        for entry in filter_markets(universe_doc, min_data_rows=300)
    ]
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
