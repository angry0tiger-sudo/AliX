"""Load the AliX Nobitex USDT market universe and apply eligibility filters.

The market universe is defined by ``config/markets/nobitex_usdt_markets.json``.
This module only reads it; strategies must consume the returned market list as
a parameter (input) rather than hard-coding symbols.

Only the public Nobitex OHLCV endpoint is used for eligibility checks. No
credentials, orders, or live trading are involved.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

CONFIG_PATH = (
    Path(__file__).resolve().parent.parent
    / "config"
    / "markets"
    / "nobitex_usdt_markets.json"
)
SCHEMA_VERSION = "alix.nobitex.usdt-market-universe.v1"


class MarketNotFoundError(RuntimeError):
    """Raised when a requested market is not present in the universe."""


def load_market_universe(path: Path | None = None) -> dict[str, Any]:
    """Return the raw market-universe document."""
    resolved = path or CONFIG_PATH
    with resolved.open("r", encoding="utf-8") as stream:
        doc: dict[str, Any] = json.load(stream)
    if doc.get("exchange") != "nobitex":
        raise ValueError("market_universe_exchange_mismatch")
    if doc.get("scope") != "usdt_market_universe":
        raise ValueError("market_universe_scope_mismatch")
    return doc


def load_usdt_symbols(path: Path | None = None) -> list[str]:
    """Return the sorted list of USDT-quoted symbols in the universe."""
    doc = load_market_universe(path)
    symbols = sorted(
        {
            str(entry["symbol"])
            for entry in doc.get("markets") or []
            if str(entry.get("quote_currency") or "").upper() == "USDT"
        }
    )
    return symbols


def filter_markets(
    doc: dict[str, Any],
    *,
    min_data_rows: int = 300,
) -> list[dict[str, Any]]:
    """Filter universe entries by observed data quality (public OHLCV coverage).

    An entry is kept only if its observed daily candles cover at least
    ``min_data_rows`` observations. Entries with ``data_quality.row_count``
    below the threshold are excluded; gaps are never interpolated.
    """
    kept: list[dict[str, Any]] = []
    for entry in doc.get("markets") or []:
        if str(entry.get("quote_currency") or "").upper() != "USDT":
            continue
        quality = entry.get("data_quality") or {}
        rows = int(quality.get("row_count") or 0)
        if rows < min_data_rows:
            continue
        kept.append(entry)
    return kept


def resolve_symbol(entry: dict[str, Any]) -> str:
    """Return the tradable symbol string for a universe entry."""
    symbol = str(entry.get("symbol") or "").strip()
    if not symbol:
        raise MarketNotFoundError("market_symbol_missing")
    return symbol


def get_market(entry: dict[str, Any], *, path: Path | None = None) -> dict[str, Any]:
    """Return a single market entry by symbol from the universe."""
    markets: list[dict[str, Any]] = list(
        load_market_universe(path).get("markets") or []
    )
    for candidate in markets:
        if str(candidate.get("symbol")) == str(entry.get("symbol")):
            return candidate
    raise MarketNotFoundError(f"market_not_found:{entry.get('symbol')}")


def write_filtered_universe(
    *,
    output_path: Path,
    min_data_rows: int = 300,
) -> dict[str, Any]:
    """Load, filter, and write the filtered USDT universe to ``output_path``."""
    doc = load_market_universe()
    filtered = filter_markets(doc, min_data_rows=min_data_rows)
    payload = {
        "status": "NEEDS_LOCAL_REVIEW",
        "exchange": "nobitex",
        "scope": "usdt_market_universe",
        "source": doc.get("source"),
        "source_endpoint": doc.get("source_endpoint"),
        "retrieved_at_utc": doc.get("retrieved_at_utc"),
        "schema_version": SCHEMA_VERSION,
        "trading_authorization": "NO-GO",
        "economic_acceptance": "NO-GO",
        "markets": filtered,
        "filtered_by": {
            "min_data_rows": min_data_rows,
        },
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(payload, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return payload
