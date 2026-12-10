# ADR-109: M19 walk-forward evaluation — Active Risk Overlay

- Status: EVALUATION RECORDED (NO-GO; drawdown gate not met)
- Date: 2026-12-10
- Scope: research evaluation only; no live trading, no order placement, no economic acceptance
- Parent decision: ADR-108 (M19 pre-registration), ADR-107 (M18 walk-forward), ADR-105 (M17 walk-forward)
- Trigger: owner directive 2026-12-10 — add a trailing stop-loss, volatility targeting and a portfolio drawdown control to M18

## Context

- ADR-107 showed that M18's dual regime filter passed the NetPF gate at both cost
  scenarios (1.1569 / 1.1333) and lifted net returns to +350.99% / +198.36%, but MaxDD
  remained 76.91% / 83.00% against a 25% cap. The gross drawdown alone was 69.16%, so the
  remaining failure was position path risk, not active-day selection.
- ADR-108 pre-registered three active risk mechanisms on top of M18: a 20% trailing
  stop-loss, 30-day inverse-volatility position sizing, and a 15% / 10% portfolio
  drawdown control. The drawdown control was locked as a **campaign-scoped** measure
  because a full-cash all-time pause would make the "<10% to resume" condition
  mathematically unreachable: the campaign starts at the window start or when the dual
  regime turns UP, the peak resets on a dual-regime DOWN, and a pause freezes the book
  (no entries, rotations or rebalancing) while trailing stops stay active.
- This ADR records the walk-forward evaluation of the locked ADR-108 pre-registration. No
  parameter was changed after seeing the results.

## Method

- Runner: `scripts/run_m19_cs_active_risk.py --walk-forward` (the only supported mode).
- Data: public Nobitex UDF daily candles, paginated backfill to 2018-10-01. Universe: the
  same 31 USDT markets in `config/markets/nobitex_usdt_markets.json` with >= 300 daily
  rows (BTCUSDT included), plus `BTCUSDT` as the regime base. No IRT pairs, no
  credentials.
- Regime: unchanged from M18 — UP iff `BTCUSDT close > SMA200` AND the mean 90-day log
  momentum of the eligible universe is strictly positive; any failure liquidates all.
- Signal and positions: 90-day log momentum, top 3, long-only, gross leverage <= 1.0,
  minimum holding 30 days, except that a stop or a regime failure may close earlier.
- Volatility targeting: inverse 30-day volatility weights over the held positions
  (`weight_i = (1/vol_i) / sum_j(1/vol_j)`), established when the holding set changes,
  drifting with returns between changes; no daily rebalancing; 1e-6 daily floor only as a
  division guard.
- Trailing stop: `close < peak * (1 - 0.20)`, where peak is the highest daily close since
  entry (including the entry day); executed at the trigger close, exit cost charged;
  same-day re-entry blocked; peak resets on re-entry.
- Drawdown control: campaign-scoped net-equity drawdown. Pause when `drawdown > 15%`,
  resume when `drawdown < 10%`. While paused the book is frozen; trailing stops remain
  active. A dual-regime DOWN liquidates the book, ends the campaign, resets the peak to
  the post-liquidation equity and clears the pause.
- Costs: turnover-aware one-way charging, `(fee_bps + slippage_bps)/10000` per unit of
  weight turnover; full entry/liquidation costs 1.0 one-way, a one-for-one replacement
  costs 2/3 one-way in the equal-weight case. The replay is scenario-specific because the
  drawdown control depends on the net equity path.
- Metrics: daily net returns compounded; NetPF = sum(positive daily net) /
  |sum(negative daily net)|; MaxDD on the compounded net curve; trades = new entries.
- Window: 2019-04-25 to 2026-12-08, 2,772 evaluation days; 1,139 dual-UP and 1,633 DOWN
  days. Filter counts are unchanged from M18: BTC UP 1,639, breadth UP 1,275, both UP
  1,139, BTC-only 500, breadth-only 136, both DOWN 997.
- Artifact: `reports/m19_cs_active_risk_walk_forward.json`.

## Results

Full path (all evaluation days, including flat periods, pauses and regime-flip costs):

| Scenario | Trades | Avg holding | Gross return | Net return | NetPF | MaxDD | Net win rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| 50 bps fee / 10 bps slip | 133 | 14.6 days | +320.58% | +143.20% | 1.1489 | 65.98% | 14.18% |
| 90 bps fee / 10 bps slip | 133 | 14.6 days | +320.58% | +68.52% | 1.1106 | 69.24% | 14.07% |

Gross context (identical for both scenarios): gross profit factor 1.2097, gross max
drawdown 60.67%, gross win rate 34.8% on dual-UP days.

UP-regime conditional performance (1,139 dual-UP days):

| Cost | Net compounded in UP days | Net mean daily | Net win rate | Gross compounded | Gross mean daily |
|---|---:|---:|---:|---:|---:|
| None (gross) | +320.58% | +0.1823% | 34.8% | +320.58% | +0.1823% |
| 50 bps / 10 bps | +186.79% | +0.1486% | 34.5% | — | — |
| 90 bps / 10 bps | +121.92% | +0.1261% | 34.2% | — | — |

Comparison with M18:

| Metric | M18 50 bps | M19 50 bps | M18 90 bps | M19 90 bps |
|---|---:|---:|---:|---:|
| Trades | 151 | 133 | 151 | 133 |
| Net return | +350.99% | +143.20% | +198.36% | +68.52% |
| NetPF | 1.1569 | 1.1489 | 1.1333 | 1.1106 |
| MaxDD | 76.91% | 65.98% | 83.00% | 69.24% |

The overlay improved MaxDD by 10.93 percentage points at 50 bps and 13.76 points at
90 bps, kept NetPF above 1.10 at both costs, but cut net returns by 207.79 and 129.84
points respectively.

## Risk-overlay diagnostics

### Stops and rotations

- 35 trailing-stop exits (27 of them during a paused period); mean holding 24.7 days,
  median 21 days.
- The realised stop trigger was **not** capped at 20%: the drawdown from the peak at the
  trigger close averaged 23.27%, median 22.53%, with a maximum of 33.95%; 7 stops
  triggered more than 25% below peak and 2 more than 30% below peak.
- 16 top-3 rotation exits with a mean holding of 32.4 days; no rotation sale happened
  before the 30-day minimum.
- 82 exits were regime-failure liquidations; average holding across all positions was
  14.6 days, below the 30-day minimum because stops and regime exits are explicit
  exceptions.

### Drawdown control and exposure

- 507 paused days, 44.5% of the 1,139 dual-UP days. Of those, 104 days were paused with
  positions still open and 403 days were paused in cash.
- 14 separate pause episodes. The longest were 2021-01-10 -> 2021-05-17 (128 days),
  2024-01-02 -> 2024-04-11 (101 days) and 2024-12-09 -> 2025-02-06 (60 days).
- Only 4 of the 14 pauses ended through the `<10%` resume condition (all in 2020). The
  other 10 ended only when the dual regime turned DOWN and reset the campaign.
- Mean invested weight over the whole window was 25.1%. On the 736 active days the
  strategy held 3 names on 577 days, 2 names on 51 days and 1 name on 108 days (mean
  2.64); the mean of the largest single weight was 12.3%, with a maximum of 100% during
  the early 2019 BTC-only period.
- The first pause, on 2019-06-26, started at a 20.10% drawdown after the 2019-06-25
  -20.10% day. The 2021 pause, on 2021-01-10, started at a **25.48%** drawdown: the
  portfolio was already past the 25% gate on the day the control activated.
- The 2024-03-03 -24.78% day that dominated M18's path did not occur in M19 because the
  strategy was paused from 2024-01-02 to 2024-04-11 and held no positions. This is a real
  benefit of the overlay.

### Equity path

- The peak preceding the max drawdown was 2021-01-07 (3.0263 at 50 bps; 2.7325 at
  90 bps), and the max-drawdown trough was 2023-03-09 (1.0296 / 0.8406), i.e. -65.98% /
  -69.24%.
- At 50 bps the strategy later made a new all-time peak on 2024-11-30 (3.0750), then
  gave back 20.91% to the end of the window (final equity 2.4320). At 90 bps the 2021
  peak was never recovered; final equity 1.6852 is 38.33% below it.
- Maximum **campaign-scoped** drawdown was 26.4% at 50 bps and 26.96% at 90 bps (both in
  the 2020-06-05 -> 2020-10-28 campaign). The 2020-11-16 -> 2021-05-17 campaign reached
  25.93% / 26.23%. Even the campaign-scoped measure exceeded the 25% gate because a
  single close can jump past the trigger.
- Worst net days at 50 bps: 2019-06-25 -20.10%, 2021-01-09 -17.08%, 2021-05-19 -14.80%,
  2020-11-24 -14.31%, 2020-09-03 -12.16%. At 90 bps the 2021-05-19 day is -15.20% and
  2020-09-03 is -12.26%.
- Compounded calendar-year net returns at 50 bps: 2019 +107.83% (partial), 2020 -3.17%,
  2021 -30.36%, 2022 0.00% (flat all year), 2023 +61.70%, 2024 +8.49%, 2025 -16.12%,
  2026 +17.94% (to 2026-12-08). At 90 bps: 2019 +106.16%, 2020 -11.86%, 2021 -35.36%,
  2022 0.00%, 2023 +53.64%, 2024 +2.52%, 2025 -21.73%, 2026 +16.38%.

## Key question

**Did active risk management bring MaxDD below 25%?**

- **No.** MaxDD is 65.98% at 50 bps and 69.24% at 90 bps, still 2.6–2.8x the cap. The
  overlay reduced the drawdown by 10.93 / 13.76 points versus M18 but did not solve it.
- **NetPF still passes** at both cost scenarios (1.1489 / 1.1106), so the net edge
  survives the overlay; the cost is a much lower return and exposure.
- **The 25% gate was already breached when the drawdown control first activated in 2021.**
  A single -17.08% day on 2021-01-09 moved the campaign drawdown from 10.14% to 25.48%;
  the pause was recorded on 2021-01-10 at that level. The 2019 pause activated at 20.10%.

### Why the drawdown survives

1. **Close-based triggers cannot stop gaps.** The 20% trailing stop realised an average
   loss of 23.3% and a maximum of 34.0% from the peak, and 7 of 35 stops were already
   beyond 25% when they fired. The 15% portfolio trigger has the same problem: on
   2021-01-09 the drawdown jumped 15.3 points in one day, straight through the 15% trigger
   and the 25% gate.
2. **The control is campaign-scoped, while the gate is all-time.** A dual-regime DOWN
   resets the campaign peak and clears the pause. Each campaign's loss was at most 26.4%,
   but successive campaigns accumulated into a 65.98% all-time drawdown from the 2021
   peak. A one-day DOWN on 2021-05-18 cleared the pause; the strategy re-entered on
   2021-05-19 and lost another 14.80% that day.
3. **The pause hysteresis degenerates into cash.** Once positions were stopped out, the
   equity froze and the `<10%` resume condition could not be met; 403 of the 507 paused
   days were in cash, and 10 of 14 pauses ended only through a regime reset. The binary
   pause also missed the 2021 rebound: 2021 net was -30.36% in M19 versus +336.17% in
   M18.
4. **The overlay trades return for an incomplete drawdown reduction.** Mean exposure fell
   to 25.1%, trades to 133 and net return to +143.20% / +68.52%, while MaxDD remained
   far above the cap. The mechanism is directionally useful but not sufficient.

## Economic gate assessment

| Gate | Threshold | 50 bps | 90 bps |
|---|---|---:|---:|
| Net profit factor | >= 1.10 | 1.1489 — PASS | 1.1106 — PASS |
| Trades | >= 50 | 133 — PASS | 133 — PASS |
| Max drawdown | <= 25% | 65.98% — FAIL | 69.24% — FAIL |

- `all_gates_met = false` in both scenarios; `all_scenarios_pass = false`.
- `status = NO-GO`; `economic_acceptance = NO-GO`; `trading_authorization = NO-GO`.

## Final verdict

- M19-CS-AR is **NO-GO**. The active risk overlay reduced MaxDD versus M18 and kept NetPF
  above 1.10 at both cost scenarios, but the drawdown gate fails by a wide margin.
- The owner's hypothesis is partially confirmed: stop-losses, inverse-vol sizing and a
  drawdown pause all add real risk reduction (the 2024-03-03 crash was sidestepped and
  MaxDD fell by 11–14 points), but the design is structurally too slow for a 25% cap in
  this asset class. Close-based 20%/15% triggers, campaign-scoped peak resets and a binary
  freeze cannot contain gap risk or cumulative multi-campaign losses.
- Do not promote the strategy and do not authorize trading.
- Do not tune M19 after the fact. Any next variant must be pre-registered as a new
  strategy/ADR before evaluation. The result specifically argues for an **all-time**
  equity stop (not campaign-scoped), an intraday or daily loss limit that can act before
  a gap is realised, or continuous exposure scaling instead of a binary pause.

## Consequences

- M19 is retained as a research candidate only; M16, M17 and M18 remain NO-GO as recorded.
- The locked parameters, gates and cost scenarios in ADR-108 are unchanged; this ADR only
  records their evaluation.
- Zero budget, no credentials, no orders, no live trading, no IRT pairs and no arbitrage
  remain in force.

## Verification

- Independent replay: 2,772 daily records reproduced with 0 metric mismatches at both
  cost scenarios, including net return, NetPF, MaxDD, win rate, gross return, gross
  profit factor, gross MaxDD, mean invested weight and average holding. Counts 133
  entries/exits, 35 stop exits, 507 paused days, 736 active days and 1,139 dual-UP days
  reproduced exactly.
- Mechanics checks: 0 buys on paused days, 0 turnover on paused days without stops,
  0 turnover on unchanged holding sets, 0 rotation exits before 30 days, 16 rotations,
  35 stops, and the stop classification matched every exit.
- Mock-only tests: `tests/unit/test_m19_active_risk.py` (16 tests); all pass without real
  data. Includes breadth math, young-listing exclusion, inverse-vol weights, stop
  strictness, drawdown hysteresis, freeze behavior, turnover conventions, backfill and
  gate tests.
- Reproduce: `python -m scripts.run_m19_cs_active_risk --walk-forward --output reports/m19_cs_active_risk_walk_forward.json`.
- CI: quality, freqtrade-runtime-smoke and postgres-integration all green on commit
  `2a453e7`; local ruff check/format, mypy, bandit, xenon (rank <= B) pass on the runner.
- Data source: Nobitex public OHLCV history API, daily resolution, no credentials.
