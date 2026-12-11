# ADR-106: M18 pre-registration — Dual Regime Filter (BTC SMA200 + Market Breadth)

- Status: PRE-REGISTERED (evaluated in ADR-107; verdict NO-GO)
- Date: 2026-12-10
- Scope: research pre-registration only; no live trading, no order placement, no economic acceptance
- Parent decision: ADR-104 (M17 pre-registration), ADR-105 (M17 walk-forward), ADR-103 (M16 walk-forward), ADR-100 (USDT market universe)
- Evaluation record: ADR-107 (to be written after the walk-forward run)

## Context

- ADR-105 showed that lowering turnover made M17 net-profitable at both cost scenarios
  (+83.12% at 50 bps, +14.52% at 90 bps), but the economic gates still failed: NetPF
  1.0959 / 1.0761 against a 1.10 threshold and MaxDD 90.71% / 93.53% against a 25% cap.
- The M17 drawdown was concentrated in periods where BTC stayed above its SMA200 while the
  alt market as a whole declined (for example the 2024–2026 give-back). A single-asset
  regime filter therefore does not capture broad alt-market stress.
- The owner directive adds a second, breadth-based regime filter: trade only when both the
  BTC trend filter and the aggregate alt momentum are positive.
- This ADR locks the M18 hypothesis before any evaluation. It does not re-open M17.

## Decision (locked parameters)

- Strategy id: `M18-CS-DR`.
- Universe: the same 31 USDT-quoted markets in
  `config/markets/nobitex_usdt_markets.json` (>= 300 daily rows). `BTCUSDT` is part of the
  universe. No IRT pairs.
- Regime filter 1 (BTC): long only when `BTCUSDT` close > its own SMA200.
- Regime filter 2 (breadth): the arithmetic mean of the 90-day log momentum
  (`ln(close_t / close_{t-90})`) across all universe symbols that have at least 90 prior
  daily closes at the signal timestamp must be strictly greater than zero. Symbols with
  insufficient history are excluded from that day's mean; if no symbol is eligible the
  filter is false.
- Entry condition: both filters must be true on the same day. If either filter is false,
  the book is flat (liquidate all, including positions younger than the minimum holding
  period). Combination is a logical AND.
- Signal: 90-day log momentum, rank descending, select the top 3. Long-only, gross
  leverage capped at 1.0, equal weight across held positions.
- Minimum holding period: 30 days. After entry, a position is not sold for 30 days even if
  it drops out of the top 3; the only exception is a dual-regime failure, which liquidates
  everything.
- Economic gates: Net Profit Factor >= 1.10, trades >= 50, max drawdown <= 25%.
- Cost scenarios: fee 50 bps and 90 bps, slippage 10 bps in both; a full three-name
  replacement costs one round trip (0.012 and 0.020 of notional respectively).
- Constraints: Nobitex, USDT quote, zero budget, no credentials, no orders, no live
  trading, no arbitrage.

## Consequences

- The variant is a pre-registered research candidate only; trading authorization and
  economic acceptance remain NO-GO until the walk-forward evaluation in ADR-107.
- Implementation must match the locked parameters; any deviation requires a new ADR.
- No change to the M16/M17 records; both remain NO-GO.
- The breadth filter deliberately uses the full 31-symbol universe, including BTCUSDT, as
  directed. It is a market-state measure, not a per-position quality filter.

## Verification

- Pre-registration file: `config/m18/cs_momentum_dual_regime_preregistration.json`.
- Runner (to be created): `scripts/run_m18_cs_dual_regime.py` with a `--walk-forward`
  mode; mock-only unit tests, no real data in CI.
- Data source for evaluation: Nobitex public OHLCV history API, daily resolution.

## Follow-up

- Evaluated in ADR-107: **NO-GO**. The dual filter lifted NetPF above 1.10 at both cost
  scenarios (1.1569 / 1.1333) and cut MaxDD versus M17, but MaxDD remained 76.91% / 83.00%
  against the 25% cap. The locked parameters and gates in this ADR are unchanged; ADR-107
  only records the evaluation.

