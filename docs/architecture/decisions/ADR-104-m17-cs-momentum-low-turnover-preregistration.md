# ADR-104: M17 pre-registration — Low-Turnover Cross-Sectional Momentum with BTC Regime Filter

- Status: PRE-REGISTERED (evaluated in ADR-105; verdict NO-GO)
- Date: 2026-12-10
- Scope: research pre-registration only; no live trading, no order placement, no economic acceptance
- Parent decision: ADR-101 (M16 pre-registration), ADR-103 (M16 walk-forward), ADR-100 (USDT market universe)
- Evaluation record: ADR-105 (to be written after the walk-forward run)

## Context

- ADR-103 showed that M16's gross momentum edge (+1,583.3% over the walk-forward window)
  was destroyed by transaction costs: 531 entries, average holding about 3 active days,
  net -31.26% at 50 bps and -91.94% at 90 bps.
- The owner's diagnosis is high turnover. M17 pre-registers a lower-turnover variant:
  a longer momentum lookback, a wider selection, and a minimum holding period.
- The pre-registered gates are relaxed only for drawdown (20% -> 25%) because the longer
  holding period increases path exposure; the Net Profit Factor gate stays at 1.10 and
  the trade-count gate stays at 50.
- The owner directive locks the following exactly; this ADR does not re-open them.

## Decision (locked parameters)

- Strategy id: `M17-CS-LT`.
- Universe: the same 31 USDT-quoted markets in
  `config/markets/nobitex_usdt_markets.json` (>= 300 daily rows). No IRT pairs.
- Regime filter: long only when `BTCUSDT` close > SMA200; DOWN means flat (liquidate all,
  including positions younger than the minimum holding period).
- Signal: 90-day log momentum (instead of 30 days), rank descending, select the top 3
  (instead of top 2). Long-only, gross leverage capped at 1.0.
- Sizing: equal weight across held positions.
- Minimum holding period: 30 days. After entry, a position is not sold for 30 days even
  if it drops out of the top 3. Once the position has been held >= 30 days and is no
  longer in the top 3, it may be replaced. A position still in the top 3 is kept with no
  forced sale.
- Economic gates: Net Profit Factor >= 1.10, trades >= 50, max drawdown <= 25%.
- Cost scenarios: fee 50 bps and 90 bps, slippage 10 bps in both; a full two-leg
  replacement costs one round trip (0.012 and 0.020 of notional respectively).
- Constraints: Nobitex, USDT quote, zero budget, no credentials, no orders, no live
  trading, no arbitrage.

## Consequences

- The variant is a pre-registered research candidate only; trading authorization and
  economic acceptance remain NO-GO until the walk-forward evaluation in ADR-105.
- Implementation must match the locked parameters; any deviation requires a new ADR.
- No change to the M16 record; M16 remains NO-GO.

## Verification

- Pre-registration file: `config/m17/cs_momentum_low_turnover_preregistration.json`.
- Runner (to be created): `scripts/run_m17_cs_low_turnover.py` with a `--walk-forward`
  mode; mock-only unit tests, no real data in CI.
- Data source for evaluation: Nobitex public OHLCV history API, daily resolution.

## Follow-up

- Evaluated in ADR-105: **NO-GO**. Lower turnover made the net path positive (+83.12% at
  50 bps, +14.52% at 90 bps) but NetPF (1.0959 / 1.0761) missed the 1.10 gate and MaxDD
  (90.71% / 93.53%) was far above the 25% gate. The locked parameters and gates in this
  ADR are unchanged; ADR-105 only records the evaluation.

