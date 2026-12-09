# ADR-100: Nobitex USDT market universe and research scope

- Status: PROPOSED (NEEDS_LOCAL_REVIEW / NEEDS_OWNER_AUTHORIZATION)
- Date: 2026-12-09
- Scope: architecture only; no live trading, no order placement, no economic acceptance
- Owner mandate (2026-12-09): AliX must support trading on **all** Nobitex USDT-quoted markets, not only BTCUSDT.

## Context

- AliX's prior research paths M1-M14 were anchored to single markets with IRT (Rial) quotes (e.g., BTCIRT, ETHIRT) or synthetic markets, and the owner has now issued a binding directive: the architecture must be able to operate on **all USDT-quoted markets** on Nobitex, not only BTCUSDT.
- The M15 OpenCode research report (retained at `reports/opencode-m15.md`) used IRT-quoted pairs (BTCIRT, ETHIRT) and was flagged for correction: the directive forbids IRT pairs going forward.

## Decision

- The research market universe is defined by the file `config/markets/nobitex_usdt_markets.json` (scope `usdt_market_universe`, exchange `nobitex`, status `NEEDS_LOCAL_REVIEW`).
- The universe contains all currently probed USDT-quoted markets with acceptable historical coverage (daily resolution, public Nobitex OHLCV endpoint `/market/udf/history`).
- The universe is consumed as a **parameter** through `scripts/market_universe.py` (module), which loads the JSON and filters by eligibility (coverage, liquidity proxy, etc.). It must not be hard-coded into strategy code.
- The preliminary exploratory experiment lives in `scripts/run_universe_test.py` and applies a single simple, pre-registered signal (cross-sectional momentum rank) across the USDT universe.

## Consequences

- All strategy/research code must read symbols from the market universe / whitelist instead of hard-coding BTCUSDT or IRT pairs.
- Trading authorization remains NO-GO; economic acceptance remains NO-GO; promotion status remains `BLOCKED_NO_ECONOMIC_GATE`.
- `minimum_order_size` and `price_precision` per market remain order-book verified values that require a local verification pass; they are recorded as `null` pending that pass.
- No live exchange calls, credentials, or fills are used by this decision or its scripts.

## Verification

- Public data source: Nobitex public OHLCV history API (`/market/udf/history`), symbol resolution probe, daily candles, no credentials.
- Pending: local order-book verification for tick size / min order size; owner authorization for live trading.
