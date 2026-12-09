# ADR-101: M16 pre-registration — Cross-Sectional Momentum with BTC Regime Filter

- Status: PROPOSED (NEEDS_LOCAL_REVIEW / NEEDS_OWNER_AUTHORIZATION)
- Date: 2026-12-09
- Scope: research pre-registration only; no live trading, no order placement, no economic acceptance
- Parent decision: ADR-100 (Nobitex USDT market universe and research scope)

## Context

- ADR-100 (2026-12-09) established the architectural requirement that AliX research
  operates on **all** Nobitex **USDT-quoted** markets, sourced from
  `config/markets/nobitex_usdt_markets.json`, with `scripts/market_universe.py` as
  the parameterised market loader.
- Phase M15 ran the preliminary cross-sectional momentum experiment
  (`scripts/run_universe_test.py`) over the full USDT universe. All 32 probed markets
  were `eligible` but the 30-day momentum window observed negative simple returns for
  every market, indicating a down-window regime rather than a strategy failure.
- The owner issued the M16 directive: combine the cross-sectional momentum strategy
  with a **macro regime filter** (BTC above its own 200-day SMA) so capital stays in
  USDT (flat) when the regime is down.

## Decision

- Pre-register strategy `M16-CS-R-G` (cross-sectional momentum, Long-Only Top-2, with
  BTC SMA200 regime filter).
- Asset universe: the USDT-quoted markets from `config/markets/nobitex_usdt_markets.json`
  with at least 300 daily public candles.
- Regime filter: long only when `BTCUSDT` close is above its own 200-day SMA
  (`UP`); flat (capital in USDT) when below (`DOWN`).
- Signal: within each 30-day momentum window, rank assets by 30-day log momentum and
  long the top 2 (equal weight, long-only, gross leverage capped at 1.0).
- Economic gates: net profit factor >= 1.10, at least 50 trades, max drawdown <= 20%.
- Cost scenarios: round trip cost sweep with fees of 50 bps and 90 bps (slippage proxy
  10 bps per leg).
- Trading authorization remains NO-GO; economic acceptance remains NO-GO;
  promotion status remains `BLOCKED_NO_ECONOMIC_GATE`.

## Consequences

- The regime filter removes the flat-market exposure path that produced uniformly
  negative momentum in the M15 window; position sizing becomes conditional.
- Single-snapshot evaluation (one regime state, one momentum window) is insufficient
  for the economic gates (profit factor, trade count, drawdown); a multi-window
  evaluation is required before any GO/NO-GO judgement.
- No live exchange calls, credentials, or fills are used by this pre-registration or its
  evaluation script.

## Verification

- Implementation candidate: `scripts/run_m16_cs_regime.py` with mock-only unit tests in
  `tests/unit/test_m16_cs_regime.py`.
- Public data source: Nobitex public OHLCV history API
  (`https://apiv2.nobitex.ir/market/udf/history`), daily resolution, no credentials.
- Pending: live regime-window evaluation, owner authorization, economic acceptance.
