# ADR-110: M20 pre-registration â€” All-Time Drawdown Control and Intraday Stop-Loss

- Status: PRE-REGISTERED (evaluation recorded in ADR-111: NO-GO)
- Date: 2026-12-11
- Scope: research pre-registration only; no live trading, no order placement, no economic acceptance
- Parent decision: ADR-108/ADR-109 (M19 active risk), ADR-106/ADR-107 (M18 dual regime), ADR-105 (M17)
- Trigger: owner directive 2026-12-10 â€” replace the campaign-scoped drawdown control with an all-time control and replace the close-based trailing stop with a daily-low intraday stop

## Context

- M19 (ADR-109) reduced MaxDD from 76.91% / 83.00% to 65.98% / 69.24% and kept NetPF
  above 1.10 (1.1489 / 1.1106), but failed the 25% drawdown gate by 2.6â€“2.8x.
- The M19 diagnostics identified two structural causes: a close-based 20% stop realised an
  average 23.27% loss from the peak (maximum 33.95%) because overnight gaps jump through
  the trigger, and the campaign-scoped peak reset let successive campaign losses compound
  into a 65.98% all-time drawdown.
- The owner directive is explicit: keep the M18 dual regime, the 90-day momentum top-3
  signal, the 30-day minimum holding and inverse-vol sizing, but make the drawdown control
  **all-time** with **no campaign reset**, and make the stop trigger on the **daily low**
  with the exit filled at the **stop price**, not at the close.
- This ADR locks the M20 hypothesis and every mechanic before the real walk-forward run.
  No parameter is selected after seeing the result.

## Decision (locked parameters)

- Strategy id: `M20-CS-GR`.
- Universe: the same 31 USDT-quoted Nobitex markets in
  `config/markets/nobitex_usdt_markets.json` (BTCUSDT included), each with at least 300
  daily public candles. No IRT pairs.
- Regime: unchanged from M18/M19. UP iff `BTCUSDT close > SMA200` **and** the mean 90-day
  log momentum across all eligible universe symbols is strictly positive. A DOWN day
  liquidates the book.
- Signal and positions: 90-day log momentum, top 3, long-only, gross leverage <= 1.0,
  minimum holding 30 days. The intraday stop overrides the minimum holding.
- Sizing: inverse 30-day volatility weights over the held positions,
  `weight_i = (1/vol_i) / sum_j(1/vol_j)`, established when the holding set changes and
  drifting with returns between changes; no daily rebalancing. A 1e-6 daily floor is only
  a division guard; equal weights are the fallback if volatility is unavailable.

### Intraday stop-loss (precise interpretation)

- Peak: highest daily close since entry, including the entry-day close.
- Stop price: `peak * (1 - 0.20)`.
- Trigger: `daily_low < stop_price` â€” strictly below the stop. A low exactly at the stop
  price does not trigger.
- Execution: the position is closed **during the day at the stop price**, not at the
  daily close. This is the owner's explicit instruction and is locked before evaluation.
  Gap-through fills are not modelled: the model assumes the stop price is obtained, with
  only the pre-registered one-way cost charged. This assumption is deliberately
  optimistic relative to a real stop-market order and will be stated in ADR-111.
- The stop is checked on the next daily bar for positions held at the decision close. A
  new entry at close `t` is first exposed to the stop on day `t+1`.
- A stopped symbol cannot be re-entered at the next decision, which is the same calendar
  day as the intraday stop. It becomes eligible again at the following decision, with the
  peak reset to the new entry close.
- The stop overrides the 30-day minimum holding period.

### All-time drawdown control (precise interpretation)

- The measure is the current drawdown of **net portfolio equity** from the **all-time**
  equity peak: `drawdown_t = 1 - equity_t / peak_equity_t`, where `peak_equity_t` is the
  maximum net equity since the start of the window.
- The peak **never resets** â€” not on a dual-regime DOWN, not on a pause, not on a new
  campaign. `campaign_reset = none`.
- If drawdown > 15%, the strategy enters the paused state. If paused and drawdown < 10%,
  it resumes. The resume threshold is strictly below 10%.
- While paused the book is frozen: no new entries, no rotation sells, no rebalancing.
  Existing positions remain invested and the intraday stops stay active.
- A dual-regime DOWN liquidates the book but **keeps the all-time peak and the pause
  state**. It does not clear the pause and does not reset the peak.
- **Known one-way-ratchet property:** because the peak never resets and a cash book cannot
  recover, a pause entered after every position has stopped is permanent until the window
  ends. This is a direct consequence of the locked "no reset" rule, not a post-hoc choice.
  It is recorded here so the evaluation is interpreted correctly even if the strategy
  stops trading early.

### Turnover cost model

- One-way cost fraction = `(fee_bps + slippage_bps) / 10000`.
- On a holding-set change, cost = `one_way * sum_i(abs(w_new_i - w_old_i))`, with old
  weights drifted to the decision close and new weights the inverse-vol targets.
- A stop exit costs `one_way * position_weight_at_the_start_of_the_period`.
- Full entry costs 1.0 one-way, full liquidation costs 1.0 one-way, and a one-for-one
  equal-weight replacement costs 2/3 one-way, matching M16â€“M19.
- Weight drift between set changes is not charged; there is no daily rebalancing.

### Gates and costs

- Economic gates: Net Profit Factor >= 1.10, trades (new entries) >= 50, MaxDD <= 25%.
- Cost scenarios: fee 50 bps and 90 bps, slippage 10 bps in both.
- Constraints: Nobitex, USDT quote, zero budget, no credentials, no orders, no live
  trading, no arbitrage, no IRT pairs.

## Rationale

- The owner's hypothesis is that the M19 failures were caused by the close-based stop and
  the campaign reset. M20 isolates exactly those two changes: everything else is held at
  the M18/M19 values.
- The all-time rule is intentionally stricter than M19. It is expected to reduce MaxDD,
  but it can also stop the strategy permanently after the first 15% breach. That trade-off
  is the object of the evaluation, not a reason to soften the rule.
- The intraday stop is expected to reduce the average realised stop loss from ~23% toward
  ~20%, but the fill-at-stop assumption is optimistic for gap days. The result must be
  read with that limitation.

## Evaluation plan

- Runner: `scripts/run_m20_cs_global_risk.py --walk-forward` (the only supported mode).
- Data: public Nobitex UDF daily candles, paginated backfill to 2018-10-01; no
  credentials. The same 31-market universe and >= 300-row eligibility as M18/M19.
- Replay: daily close-to-close decisions; each record's period is the decision close to
  the next close. The intraday stop is evaluated on the next bar's low and filled at the
  stop price. The drawdown control is evaluated at the decision close on the all-time net
  equity path. The replay is scenario-specific because the control depends on the net
  equity path.
- Metrics: daily net returns compounded; NetPF = sum(positive daily net) /
  |sum(negative daily net)|; MaxDD on the compounded net curve; trades = new entries.
- Artifacts: `reports/m20_cs_global_risk_walk_forward.json` and ADR-111.
- Mock-only unit tests, no real data in CI. Independent replay verification against the
  artifact before the verdict is recorded.

## Consequences

- M20 is a pre-registered research candidate only. Trading authorization and economic
  acceptance remain NO-GO until ADR-111 records the walk-forward evaluation.
- If the all-time control halts the strategy permanently, the trade-count gate will fail
  even if the drawdown gate is met; that outcome is a legitimate NO-GO and must not be
  tuned away after the fact.
- Any deviation from the locked mechanics requires a new ADR before evaluation.
- M16, M17, M18 and M19 remain NO-GO; this ADR does not alter their records.

## Verification

- Pre-registration file: `config/m20/cs_momentum_global_risk_preregistration.json`.
- Runner: `scripts/run_m20_cs_global_risk.py` with a required `--walk-forward` mode.
- Tests: `tests/unit/test_m20_global_risk.py`, mock data only.
- Data source for evaluation: Nobitex public OHLCV history API, daily resolution.
## Follow-up

- Evaluated in ADR-111: **NO-GO**. The all-time 15% / 10% control and the 20% daily-low
  intraday stop met the MaxDD gate (20.60% / 21.00%, within the 25% cap) and kept NetPF
  above 1.10 (2.1849 / 2.1600), but produced only 1 entry / 1 stop exit (min 50) across
  2,772 evaluation days. The strategy paused permanently on 2019-06-26 after the lone BTC
  position stopped out on 2019-06-25 (-20% gross, filled at the stop price), leaving a
  cash book under a never-reset all-time peak (20.60% / 21.00% drawdown) that can never
  fall below the 10% resume threshold. This is the pre-registered one-way-ratchet outcome,
  not a post-hoc finding. Trading authorization and economic acceptance remain NO-GO.
