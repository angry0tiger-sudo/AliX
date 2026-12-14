# ADR-103: M16 walk-forward evaluation — Cross-Sectional Momentum with BTC Regime Filter

- Status: EVALUATION RECORDED (NO-GO; economic gates not met)
- Date: 2026-12-10
- Scope: research evaluation only; no live trading, no order placement, no economic acceptance
- Parent decision: ADR-101 (M16 pre-registration), ADR-102 (single-snapshot evaluation), ADR-100 (USDT market universe)
- Trigger: owner directive 2026-12-10 — evaluate M16 over multi-year history to test profitability in UP regimes

## Context

- ADR-102 evaluated one snapshot: the regime was DOWN, so the strategy stayed flat and the
  economic gates (NetPF, trades, MaxDD) could not be computed.
- The owner directed a walk-forward replay over the full available public history: each day
  check the BTC SMA200 regime, and when UP select the top-2 markets by 30-day momentum and
  realise the next-day return. Gates must be computed for the whole period for the two
  pre-registered cost scenarios (50 bps and 90 bps fee, 10 bps slippage).
- The pre-registered gates and cost assumptions are unchanged; this ADR is an evaluation
  extension, not a re-registration.

## Method

- Runner: `scripts/run_m16_cs_regime.py --walk-forward` (new mode; single-snapshot remains
  the default).
- Data: public Nobitex UDF daily candles, paginated backfill to 2018-10-01
  (`https://apiv2.nobitex.ir/market/udf/history`). Universe: the 31 USDT-quoted markets in
  `config/markets/nobitex_usdt_markets.json` with >= 300 daily rows, plus `BTCUSDT`.
  Observed coverage: 1,067–2,972 daily rows per market. No IRT pairs, no credentials.
- Daily loop: for each `BTCUSDT` daily close `t` with 200 prior closes, regime is UP iff
  `close > SMA200`. When UP, rank all eligible markets by 30-day simple momentum
  (`close_t / close_{t-30} - 1`, row-based), go long the top-2 equal weight, and take the
  realised gross return as the mean of `close_{t+1} / close_t - 1` over the selected set.
  When DOWN, the book is flat.
- Costs: turnover-aware one-way charging. One-way cost = `(fee_bps + slippage_bps)/10000`
  per entry or exit leg; a full two-name replacement therefore costs one pre-registered
  round trip (0.012 at 50 bps, 0.020 at 90 bps). Liquidation on a regime flip is charged on
  the transition day.
- Metrics: daily net returns compounded into an equity curve; profit factor
  = sum(positive daily net) / |sum(negative daily net)|; max drawdown on the compounded
  curve; trades = new position entries (each eventually closed).
- Window: 2019-04-25 to 2026-12-08, 2,772 evaluation days (1,639 UP, 1,133 DOWN).
- Artifact: `reports/m16_cs_regime_walk_forward.json`.

## Results

Full path (all evaluation days, including flat periods and regime-flip costs):

| Scenario | Trades | Gross return | Net return | NetPF | MaxDD | Net win rate |
|---|---:|---:|---:|---:|---:|---:|
| 50 bps fee / 10 bps slip | 531 | +1,583.3% | -31.26% | 1.0863 | 96.74% | 28.1% |
| 90 bps fee / 10 bps slip | 531 | +1,583.3% | -91.94% | 1.0170 | 99.21% | 27.2% |

Gross context (identical for both scenarios): gross profit factor 1.2007, gross max
drawdown 88.49%. The gross momentum edge alone already violates the 20% drawdown gate.

UP-regime conditional performance (1,639 UP days; 1,609 with positions):

| Cost | Net compounded in UP days | Net mean daily | Net win rate | Gross compounded | Gross mean daily |
|---|---:|---:|---:|---:|---:|
| None (gross) | +1,583.3% | +0.3574% | 49.8% | +1,583.3% | +0.3574% |
| 50 bps / 10 bps | -17.66% | +0.1740% | 47.5% | — | — |
| 90 bps / 10 bps | -89.11% | +0.0517% | 46.0% | — | — |

## Key question

**Did the strategy make positive returns during UP regimes?**

- **Gross: yes.** The top-2 momentum book compounded +1,583.3% over UP days, with a
  +0.3574% mean daily gross return and a 49.8% gross win rate — but with an 88.49% gross
  max drawdown.
- **Net of pre-registered costs: no.** Within UP days the compounded net return is
  -17.66% at 50 bps and -89.11% at 90 bps. The arithmetic mean net return stays slightly
  positive (+0.1740% and +0.0517% per day), but compounding is negative due to volatility
  drag at high daily variance.
- **Cause:** the strategy rebalances frequently (531 entries; average holding about
  3 active days) and the average round-trip cost (1.2% at 50 bps) is large relative to the
  daily gross edge (0.357%). The gross edge is real but too small for this cost model.

## Economic gate assessment

| Gate | Threshold | 50 bps | 90 bps |
|---|---|---:|---:|
| Net profit factor | >= 1.10 | 1.0863 — FAIL | 1.0170 — FAIL |
| Trades | >= 50 | 531 — PASS | 531 — PASS |
| Max drawdown | <= 20% | 96.74% — FAIL | 99.21% — FAIL |

- `all_gates_met = false` in both scenarios; `all_scenarios_pass = false`.
- `status = NO-GO`; `economic_acceptance = NO-GO`; `trading_authorization = NO-GO`.

## Final verdict

- M16-CS-R-G is **NO-GO** on the multi-year walk-forward. It is gross-profitable but not
  net-profitable, and its drawdown is far above the gate.
- The regime filter behaves as designed (flat in DOWN regimes) and avoids the uniformly
  negative M15 exposure, but it does not make daily top-2 momentum viable on Nobitex at
  50/90 bps costs.
- Do not promote the strategy and do not authorize trading.

## Consequences

- The strategy is retained as a research candidate only.
- Future work, if any, should pre-register lower-turnover variants (e.g., weekly
  rebalancing, hysteresis/rank buffers) or stronger signals; no such variant is authorized
  by this ADR.
- No changes to ADR-101 gates, cost scenarios, or the USDT-only universe.
- Zero budget, no credentials, no orders, no live trading, no arbitrage remain in force.

## Verification

- Walk-forward mode implemented in `scripts/run_m16_cs_regime.py` (daily replay, turnover
  costs, metrics, gates).
- Mock-only tests: `tests/unit/test_m16_walk_forward.py` (7 tests) plus the existing
  `tests/unit/test_m16_cs_regime.py` (5 tests); all pass without real data.
- Reproduce: `python -m scripts.run_m16_cs_regime --walk-forward --output reports/m16_cs_regime_walk_forward.json`.
- Local checks: ruff check/format, mypy, bandit, xenon (rank <= B) pass on the runner.
- Data source: Nobitex public OHLCV history API, daily resolution, no credentials.
