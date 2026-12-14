# ADR-105: M17 walk-forward evaluation — Low-Turnover Cross-Sectional Momentum

- Status: EVALUATION RECORDED (NO-GO; economic gates not met)
- Date: 2026-12-10
- Scope: research evaluation only; no live trading, no order placement, no economic acceptance
- Parent decision: ADR-104 (M17 pre-registration), ADR-103 (M16 walk-forward), ADR-101 and ADR-100 (context)
- Trigger: owner directive 2026-12-10 — test whether lower turnover converts the gross edge into net profit

## Context

- ADR-103 showed the M16 gross momentum edge (+1,583.3%) was destroyed by costs: 531
  entries, about 3 active days per entry, net -31.26% at 50 bps and -91.94% at 90 bps.
- The owner's diagnosis was high turnover. ADR-104 pre-registered `M17-CS-LT` with a
  90-day momentum lookback, top-3 selection, a 30-day minimum holding period, and a
  drawdown gate relaxed from 20% to 25%. The NetPF gate (>= 1.10) and trades gate (>= 50)
  were unchanged.
- This ADR records the walk-forward evaluation of that locked pre-registration. No
  parameter was tuned after seeing the results.

## Method

- Runner: `scripts/run_m17_cs_low_turnover.py --walk-forward` (the only supported mode).
- Data: public Nobitex UDF daily candles, paginated backfill to 2018-10-01
  (`https://apiv2.nobitex.ir/market/udf/history`). Universe: the same 31 USDT markets in
  `config/markets/nobitex_usdt_markets.json` with >= 300 daily rows, plus `BTCUSDT`.
  Observed coverage: 1,067–2,972 daily rows per market. No IRT pairs, no credentials.
- Daily loop: regime is UP iff `BTCUSDT close > SMA200`. When UP, rank eligible markets by
  90-day log momentum, keep the top 3, and replace a holding only after it has been held
  >= 30 days and has dropped out of the top 3. New entries fill free slots in rank order.
  When DOWN, all positions are liquidated regardless of age. The gross return of a day is
  the equal-weighted mean of `close_{t+1} / close_t - 1` over the positions held at `t`.
- Costs: turnover-aware one-way charging: `(fee_bps + slippage_bps)/10000` per entry or
  exit leg; a full three-name replacement costs one round trip (0.012 at 50 bps, 0.020 at
  90 bps). Regime-flip liquidation is charged on the transition day.
- Metrics: daily net returns compounded; NetPF = sum(positive daily net) /
  |sum(negative daily net)|; MaxDD on the compounded net curve; trades = new entries.
- Window: 2019-04-25 to 2026-12-08, 2,772 evaluation days (1,639 UP, 1,133 DOWN).
- Artifact: `reports/m17_cs_low_turnover_walk_forward.json`.

## Results

Full path (all evaluation days, including flat periods and regime-flip costs):

| Scenario | Trades | Avg holding | Gross return | Net return | NetPF | MaxDD | Net win rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| 50 bps fee / 10 bps slip | 173 | 27.4 days | +269.03% | +83.12% | 1.0959 | 90.71% | 30.2% |
| 90 bps fee / 10 bps slip | 173 | 27.4 days | +269.03% | +14.52% | 1.0761 | 93.53% | 30.1% |

Gross context (identical for both scenarios): gross profit factor 1.1264, gross max
drawdown 84.04%, gross win rate 51.9% on UP days. The lower-turnover gross edge is
positive but still carries an 84% drawdown.

UP-regime conditional performance (1,639 UP days, all with positions):

| Cost | Net compounded in UP days | Net mean daily | Net win rate | Gross compounded | Gross mean daily |
|---|---:|---:|---:|---:|---:|
| None (gross) | +269.03% | +0.1872% | 51.9% | +269.03% | +0.1872% |
| 50 bps / 10 bps | +119.35% | +0.1557% | 51.1% | — | — |
| 90 bps / 10 bps | +54.82% | +0.1347% | 50.9% | — | — |

Holding and path diagnostics (from the same replay):

- 173 entries and 173 exits; 83 exits were top-3 rotations with a mean holding of 40.7
  days, 90 exits were regime DOWN liquidations with a mean holding of 15.1 days (77 of
  them younger than 30 days, which the pre-registration explicitly allows).
- Closed-position median holding is 30 days (min 1, max 182); 44.5% of closed positions
  were closed early by a regime flip.
- There were 30 UP-to-DOWN regime flips over the window.
- The net equity peak is 2021-05-06; the deepest drawdown trough is 2026-11-11, i.e. the
  drawdown was never recovered inside the window.
- Worst net days: -24.49% (2021-05-17), -23.58% (2024-03-03), -21.99% (2021-01-09),
  -20.10% (2019-06-25), -18.49% (2020-12-21).
- Compounded calendar-year net returns at 50 bps: 2019 +38.4% (partial), 2020 +18.8%,
  2021 +350.0%, 2022 0.0% (flat all year), 2023 +5.6%, 2024 -22.6%, 2025 -65.3%,
  2026 -12.7% (to 2026-12-08). The strategy gave back most of the 2021 gain in 2024–2026.

## Key question

**Did lower turnover convert the gross edge into net profit?**

- **Directionally, yes.** Net compounded return moved from -31.26% / -91.94% in M16 to
  +83.12% / +14.52% in M17 at 50 / 90 bps. Entries fell 67% (531 -> 173), and net
  profit factor rose from 1.0863 / 1.0170 to 1.0959 / 1.0761.
- **But not enough to pass.** NetPF still misses the pre-registered 1.10 threshold at both
  scenarios (by 0.0041 at 50 bps and 0.0239 at 90 bps), and MaxDD is roughly 3.6x the
  pre-registered 25% cap. The improvement is real but economically insufficient.
- **Cause of the remaining drawdown:** the strategy is fully invested on every UP day, and
  BTC can stay above its SMA200 while alt positions crash (momentum crashes and regime lag).
  March 2020, May 2021, and the 2024–2026 alt drawdown all hit the book while the regime
  filter was still UP. The 2021 peak was followed by a drawdown that had not recovered by
  the end of the window.

## Economic gate assessment

| Gate | Threshold | 50 bps | 90 bps |
|---|---|---:|---:|
| Net profit factor | >= 1.10 | 1.0959 — FAIL | 1.0761 — FAIL |
| Trades | >= 50 | 173 — PASS | 173 — PASS |
| Max drawdown | <= 25% | 90.71% — FAIL | 93.53% — FAIL |

- `all_gates_met = false` in both scenarios; `all_scenarios_pass = false`.
- `status = NO-GO`; `economic_acceptance = NO-GO`; `trading_authorization = NO-GO`.

## Final verdict

- M17-CS-LT is **NO-GO** on the multi-year walk-forward. Lower turnover made the net path
  positive, but the strategy fails the NetPF and drawdown gates by a wide margin.
- The owner's hypothesis is partially confirmed: turnover was a major cost driver, and
  reducing it flipped the net compounded return from negative to positive. It was not the
  only problem: the residual gross drawdown is 84%, far above any acceptable risk limit,
  and costs still consume about two thirds of the gross edge at 50 bps (and most of it at
  90 bps).
- Do not promote the strategy and do not authorize trading.
- Do not tune M17 after the fact. Any further variant (volatility targeting, crash
  protection, rank buffers, stop-losses, etc.) requires a new pre-registration and a new
  ADR before evaluation.

## Consequences

- M17 is retained as a research candidate only; M16 remains NO-GO as recorded in ADR-103.
- The locked parameters, gates and cost scenarios in ADR-104 are unchanged; this ADR only
  records their evaluation.
- Zero budget, no credentials, no orders, no live trading, no IRT pairs, no arbitrage
  remain in force.

## Verification

- Independent replay cross-check: 2,772 daily records reproduced with 0 mismatches for
  regime, targets, buys, sells and gross return; 173 entries/exits and 1,639 UP days
  reproduced; no sale on an UP day occurred before the 30-day minimum; all 90 regime-flip
  liquidations are the documented exception (77 younger than 30 days).
- Scenario metrics independently recomputed from the daily records: net return, NetPF,
  MaxDD and win rate match the artifact exactly.
- Mock-only tests: `tests/unit/test_m17_low_turnover.py` (8 tests); all pass without real
  data. Pre-registration lock test included.
- Reproduce: `python -m scripts.run_m17_cs_low_turnover --walk-forward --output reports/m17_cs_low_turnover_walk_forward.json`.
- CI: quality, freqtrade-runtime-smoke and postgres-integration all green on commit
  `08e343e`; local ruff check/format, mypy, bandit, xenon (rank <= B) pass on the runner.
- Data source: Nobitex public OHLCV history API, daily resolution, no credentials.
