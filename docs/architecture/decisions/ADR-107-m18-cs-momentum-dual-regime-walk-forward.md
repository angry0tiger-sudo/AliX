# ADR-107: M18 walk-forward evaluation — Dual Regime (BTC + Market Breadth)

- Status: EVALUATION RECORDED (NO-GO; drawdown gate not met)
- Date: 2026-12-10
- Scope: research evaluation only; no live trading, no order placement, no economic acceptance
- Parent decision: ADR-106 (M18 pre-registration), ADR-105 (M17 walk-forward), ADR-104 (M17 pre-registration)
- Trigger: owner directive 2026-12-10 — test whether adding a breadth filter cuts drawdown and lifts NetPF above 1.10

## Context

- ADR-105 showed that M17's lower turnover made the strategy net-profitable at both cost
  scenarios (+83.12% / +14.52%) and passed the trades gate, but NetPF stayed below 1.10
  (1.0959 / 1.0761) and MaxDD stayed near 91–94%.
- The M17 drawdown came from periods where BTC was above its SMA200 while the broad alt
  market declined. ADR-106 pre-registered a second regime filter: the mean 90-day log
  momentum of the whole 31-market universe must be strictly positive, and both filters
  must agree before any position is opened.
- This ADR records the walk-forward evaluation of the locked ADR-106 pre-registration. No
  parameter was changed after seeing the results.

## Method

- Runner: `scripts/run_m18_cs_dual_regime.py --walk-forward` (the only supported mode).
- Data: public Nobitex UDF daily candles, paginated backfill to 2018-10-01. Universe: the
  same 31 USDT markets in `config/markets/nobitex_usdt_markets.json` with >= 300 daily
  rows (BTCUSDT included), plus `BTCUSDT` as the regime base. Observed coverage:
  1,067–2,972 daily rows per market. No IRT pairs, no credentials.
- Regime: UP iff `BTCUSDT close > SMA200` AND the arithmetic mean of 90-day log momentum
  across all universe symbols with at least 90 prior daily closes at that timestamp is
  strictly positive. Symbols without enough history are excluded from that day's mean; if
  no symbol is eligible the breadth filter is false. Any failure means flat (liquidate
  all, including positions younger than the minimum holding period).
- Signal and positions: 90-day log momentum, top 3, equal weight, long-only, gross
  leverage <= 1.0, minimum holding 30 days.
- Costs: turnover-aware one-way charging, `(fee_bps + slippage_bps)/10000` per entry or
  exit leg; a full three-name replacement costs one round trip (0.012 at 50 bps, 0.020 at
  90 bps). Dual-regime liquidation is charged on the transition day.
- Metrics: daily net returns compounded; NetPF = sum(positive daily net) /
  |sum(negative daily net)|; MaxDD on the compounded net curve; trades = new entries.
- Window: 2019-04-25 to 2026-12-08, 2,772 evaluation days.
- Artifact: `reports/m18_cs_dual_regime_walk_forward.json`.

## Regime-filter diagnostics

| Measure | Days |
|---|---:|
| BTC filter UP (close > SMA200) | 1,639 |
| Breadth filter UP (mean 90d momentum > 0) | 1,275 |
| Both UP (strategy may trade) | 1,139 |
| BTC only UP (blocked by breadth) | 500 |
| Breadth only UP (blocked by BTC) | 136 |
| Both DOWN | 997 |

The breadth filter removed 500 days on which M17 would have been invested, and the BTC
filter still blocks the 136 breadth-only days. Net exposure fell from 1,639 to 1,139
active days (-30.5%).

## Results

Full path (all evaluation days, including flat periods and regime-flip costs):

| Scenario | Trades | Avg holding | Gross return | Net return | NetPF | MaxDD | Net win rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| 50 bps fee / 10 bps slip | 151 | 21.4 days | +735.64% | +350.99% | 1.1569 | 76.91% | 22.0% |
| 90 bps fee / 10 bps slip | 151 | 21.4 days | +735.64% | +198.36% | 1.1333 | 83.00% | 22.0% |

Gross context (identical for both scenarios): gross profit factor 1.1937, gross max
drawdown 69.16%, gross win rate 54.0% on dual-UP days.

UP-regime conditional performance (1,139 dual-UP days, all with positions):

| Cost | Net compounded in UP days | Net mean daily | Net win rate | Gross compounded | Gross mean daily |
|---|---:|---:|---:|---:|---:|
| None (gross) | +735.64% | +0.3152% | 54.0% | +735.64% | +0.3152% |
| 50 bps / 10 bps | +460.09% | +0.2802% | 53.5% | — | — |
| 90 bps / 10 bps | +328.42% | +0.2569% | 53.5% | — | — |

Holding and path diagnostics (from the same replay):

- 151 entries and 151 exits; 43 top-3 rotation exits with a mean holding of 41.4 days,
  108 dual-regime-failure exits with a mean holding of 13.5 days.
- Closed-position median holding is 10 days (min 1, max 144); the median is pulled down
  by regime exits, while positions that survive do so for about six weeks on average.
- The net equity peak remains 2021-05-06; the deepest drawdown trough is 2026-11-11, so
  the drawdown was not recovered inside the window.
- Worst net days: -24.78% (2024-03-03), -24.49% (2021-05-17), -20.10% (2019-06-25),
  -18.82% (2021-01-09), -18.52% (2024-04-11).
- Compounded calendar-year net returns at 50 bps: 2019 +82.0% (partial), 2020 -7.2%,
  2021 +336.2%, 2022 0.0% (flat all year), 2023 +41.9%, 2024 +11.7%, 2025 -56.5%,
  2026 -11.3% (to 2026-12-08). At 90 bps the same path is 2019 +79.9%, 2020 -14.0%,
  2021 +297.4%, 2022 0.0%, 2023 +33.9%, 2024 +3.6%, 2025 -59.7%, 2026 -13.1%.
- The breadth filter materially improved 2024 (M17: -22.6% at 50 bps; M18: +11.7%) and
  roughly tripled the gross return, but it did not avoid the 2021 momentum crash or the
  2025 alt drawdown.

## Key question

**Did the dual filter cut MaxDD and lift NetPF above 1.10?**

- **NetPF: yes.** Both scenarios now clear the 1.10 gate: 1.1569 at 50 bps and 1.1333 at
  90 bps (M17: 1.0959 / 1.0761). The filter improved the quality of active days.
- **MaxDD: too little.** It fell by 13.80 percentage points at 50 bps (90.71% -> 76.91%)
  and 10.53 points at 90 bps (93.53% -> 83.00%), but remains 3.1–3.3x the 25% cap.
- **Why the drawdown survives:** the breadth filter is a slow, market-wide average. Both
  filters can still be UP just before and during violent alt crashes (May 2021, March
  2024), and in 2025 the regime stayed UP long enough to lose more than half the book. A
  daily close-based filter with a 90-day lookback cannot act as a stop-loss.
- The remaining problem is position-level path risk, not active-day selection. The gross
  drawdown of 69.16% alone shows this: even with zero costs the strategy would fail the
  25% drawdown gate.

## Economic gate assessment

| Gate | Threshold | 50 bps | 90 bps |
|---|---|---:|---:|
| Net profit factor | >= 1.10 | 1.1569 — PASS | 1.1333 — PASS |
| Trades | >= 50 | 151 — PASS | 151 — PASS |
| Max drawdown | <= 25% | 76.91% — FAIL | 83.00% — FAIL |

- `all_gates_met = false` in both scenarios; `all_scenarios_pass = false`.
- `status = NO-GO`; `economic_acceptance = NO-GO`; `trading_authorization = NO-GO`.

## Final verdict

- M18-CS-DR is **NO-GO** on the multi-year walk-forward. The dual regime filter achieved
  its profitability objective (NetPF now passes at both cost scenarios and net returns rose
  to +350.99% / +198.36%), but the drawdown gate fails by a wide margin.
- The owner's hypothesis is partially confirmed: breadth adds real information and improves
  both the return and the drawdown relative to M17. It is not sufficient to make the
  strategy economically acceptable, because the dominant failure mode is the depth and
  duration of alt drawdowns while the regime is still nominally UP.
- Do not promote the strategy and do not authorize trading.
- Do not tune M18 after the fact. Any next variant — volatility targeting, portfolio
  stop-loss, crash protection, position-level stops, or de-risking on drawdown — must be
  pre-registered as a new strategy/ADR before evaluation.

## Consequences

- M18 is retained as a research candidate only; M16 and M17 remain NO-GO as recorded.
- The locked parameters, gates and cost scenarios in ADR-106 are unchanged; this ADR only
  records their evaluation.
- Zero budget, no credentials, no orders, no live trading, no IRT pairs, no arbitrage
  remain in force.

## Verification

- Independent replay cross-check: 2,772 daily records reproduced with 0 mismatches for
  dual regime, per-filter flags, breadth value, targets, buys, sells and gross return; 151
  entries/exits and 1,139 dual-UP days reproduced; no sale on a dual-UP day occurred before
  the 30-day minimum.
- Scenario metrics independently recomputed from the daily records: net return, NetPF,
  MaxDD and win rate match the artifact exactly.
- Mock-only tests: `tests/unit/test_m18_dual_regime.py` (12 tests); all pass without real
  data. Includes breadth math, young-listing exclusion, BTC-only and breadth-only blocking,
  min-holding, cost weighting, backfill and gate tests.
- Reproduce: `python -m scripts.run_m18_cs_dual_regime --walk-forward --output reports/m18_cs_dual_regime_walk_forward.json`.
- CI: quality, freqtrade-runtime-smoke and postgres-integration all green on commit
  `7a71b20`; local ruff check/format, mypy, bandit, xenon (rank <= B) pass on the runner.
- Data source: Nobitex public OHLCV history API, daily resolution, no credentials.
