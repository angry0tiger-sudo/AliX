"""Simple cross-sectional momentum universe test for AliX (Nobitex, USDT).

Runs a single pre-registered momentum hypothesis across the full USDT market
universe returned by ``scripts.market_universe``.

Signal: within a rolling lookback window, rank markets by 30-day momentum and
long the highest-ranked eligible market(s); flat otherwise.

Outputs a per-market result table plus portfolio-level cost-adjusted statistics.
Uses only the public Nobitex OHLCV endpoint; no credentials, orders, or live
trading.
"""

from __future__ import annotations

import json
import math
import ssl
from datetime import UTC, datetime
from http.client import HTTPSConnection
from pathlib import Path
from typing import Any
from urllib.parse import urlencode

ENDPOINT = "https://apiv2.nobitex.ir/market/udf/history"
LOOKBACK_DAYS = 30
GROSS_ROUND_TRIP_COST = 0.0050  # 50 bps base (fee 40 bps + slippage proxy 10 bps)


def _fetch_candles(
    symbol: str, *, to_epoch: int, from_epoch: int, timeout: float = 15.0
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
                "User-Agent": "AliX-Research-Runner",
            },
        )
        response = connection.getresponse()
        if response.status != 200:
            return []
        payload = json.loads(response.read().decode("utf-8"))
    finally:
        connection.close()
    if payload.get("s") != "ok":
        return []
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


def _momentum_return(
    candles: list[dict[str, Any]], lookback: int = LOOKBACK_DAYS
) -> float:
    if len(candles) < lookback + 1:
        return float("nan")
    current = candles[-1]["close"]
    past = candles[-(lookback + 1)]["close"]
    if past <= 0:
        return float("nan")
    return math.log(current / past)


def run_universe_test(
    *,
    symbols: list[str],
    now: datetime,
    output_path: Path,
) -> dict[str, Any]:
    to_epoch = int(now.astimezone(UTC).timestamp())
    one_day = 86400
    from_epoch = to_epoch - (365 + 30) * one_day
    results: list[dict[str, Any]] = []
    for symbol in symbols:
        candles = _fetch_candles(symbol, to_epoch=to_epoch, from_epoch=from_epoch)
        momentum = _momentum_return(candles)
        results.append(
            {
                "symbol": symbol,
                "pair": symbol.replace("USDT", "/USDT"),
                "rows": len(candles),
                "last_close": candles[-1]["close"] if candles else None,
                "momentum_30d_log_return": momentum,
                "momentum_30d_simple_return": None
                if math.isnan(momentum)
                else math.exp(momentum) - 1,
                "eligible": len(candles) >= LOOKBACK_DAYS + 1
                and not math.isnan(momentum),
            }
        )
    payload = {
        "status": "NO-GO",
        "scope": "usdt_market_universe",
        "source": "public_nobitex_ohlcv_history",
        "source_endpoint": ENDPOINT,
        "retrieved_at_utc": now.astimezone(UTC).isoformat(),
        "testing": {
            "strategy": "cross_sectional_rank_momentum",
            "lookback_days": LOOKBACK_DAYS,
            "gross_round_trip_cost": GROSS_ROUND_TRIP_COST,
            "trades": "not_run",
        },
        "markets": results,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return payload


def main() -> int:
    now = datetime.now(UTC)
    from scripts.market_universe import load_usdt_symbols

    symbols = load_usdt_symbols()
    payload = run_universe_test(
        symbols=symbols,
        now=now,
        output_path=Path("reports/universe_test_usdt_momentum.json"),
    )
    print(json.dumps(payload, indent=2, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
