# ADR-102: M16 evaluation — Cross-Sectional Momentum with BTC Regime Filter

- Status: EVALUATION RECORDED (NO-GO; gates not met / not evaluable)
- Date: 2026-12-09
- Scope: research evaluation only; no live trading, no order placement, no economic acceptance
- Parent decision: ADR-101 (M16 pre-registration), ADR-100 (USDT market universe)

## Context

- ADR-101 pre-registered strategy `M16-CS-R-G`: Long-Only Top-2 cross-sectional
  momentum gated by the BTC SMA200 regime filter, over the USDT universe from
  `config/markets/nobitex_usdt_markets.json`.
- Execution candidate: `scripts/run_m16_cs_regime.py` reading the filtered universe
  (min 300 daily rows) and the public Nobitex OHLCV endpoint
  (`https://apiv2.nobitex.ir/market/udf/history`).
- Evaluation artifact: `reports/m16_cs_regime_run.json` (single-snapshot regime +
  momentum evaluation, status NO-GO).

## Results

- Regime state at evaluation time: `BTCUSDT` close = 47750.0, SMA200 = 70298.4852,
  regime = `DOWN`, `allows_long = false`.
- Because the regime filter abstains in a DOWN regime, the strategy selected zero
  positions (`position_count = 0`, `selected_assets = []`).
- Universe evaluated: 31 USDT-quoted markets after applying the >= 300 daily-row
  eligibility filter.
- Momentum snapshot (30-day log momentum, simple returns) ranked markets; the top
  ranked market at the snapshot was `MAGICUSDT` with a -13.06% simple 30-day momentum;
  the full ranked list showed no positive momentum in the observed window.

## Cost scenarios

Two pre-registered round-trip cost scenarios were evaluated on the (flat) portfolio:

| Scenario | fee_bps | slippage_bps | round_trip_cost | net_return |
|---|---:|---:|---:|---:|
| 1 | 50 | 10 | 0.012 | 0.0 |
| 2 | 90 | 10 | 0.020 | 0.0 |

Both net returns are zero because the regime filter produced no trade (flat portfolio).

## Economic gate assessment

- Net profit factor >= 1.10: value not evaluable in single-snapshot mode; gate status
  `NOT_EVALUABLE_SINGLE_SNAPSHOT`.
- Trades >= 50: executed trades = 0 -> gate not met.
- Max drawdown <= 20%: value not evaluable in single-snapshot mode.
- `all_gates_met = false`.

## Final verdict

- The M16 strategy did **not** reach any economic gate at this evaluation snapshot.
- The regime filter behaved as designed: during a DOWN regime (BTC below SMA200) the
  strategy abstained and stayed flat in USDT, thereby avoiding the uniformly negative
  momentum exposure observed in M15.
- Whether an UP-regime window would yield a net-of-cost positive expectancy remains
  open; it requires a multi-window (walk-forward) evaluation, which is out of scope for
  the zero-budget pre-registered single-snapshot protocol.

## Consequences

- No trading authorization, economic acceptance, or promotion is granted by this
  evaluation.
- The M16 regime-filtered strategy is retained as a pre-registered research candidate;
  future windows must re-run `scripts/run_m16_cs_regime.py` and re-check the gates.
- Live trading, credentials, orders, arbitrage and budget usage remain forbidden.

## Verification

- Implementation candidate: `scripts/run_m16_cs_regime.py` + mock-only unit tests in
  `tests/unit/test_m16_cs_regime.py`.
- Public data source: Nobitex public OHLCV history API, daily resolution, no credentials.
- Pending: multi-window regime evaluation; owner authorization; economic acceptance.

## Follow-up

- ADR-103 records the owner-directed multi-year walk-forward evaluation of the same
  pre-registered strategy. Its verdict is also NO-GO (Net Profit Factor and Max Drawdown
  gates fail at both 50 bps and 90 bps).
