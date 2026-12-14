# ADR-108: M19 pre-registration — Active Risk Overlay on the Dual-Regime Momentum Strategy

- Status: PRE-REGISTERED (evaluated in ADR-109; verdict NO-GO)
- Date: 2026-12-10
- Scope: research pre-registration only; no live trading, no order placement, no economic acceptance
- Parent decision: ADR-106 (M18 pre-registration), ADR-107 (M18 walk-forward), ADR-105 (M17 walk-forward)
- Evaluation record: ADR-109 (to be written after the walk-forward run)

## Context

- ADR-107 showed that M18's dual regime filter passed the NetPF gate at both cost
  scenarios (1.1569 / 1.1333) and improved net returns to +350.99% / +198.36%, but MaxDD
  remained 76.91% / 83.00% against a 25% cap. The gross drawdown alone was 69.16%, so the
  remaining failure is position path risk, not active-day selection.
- The owner directive adds three active risk mechanisms: a trailing stop-loss, volatility
  targeting, and a portfolio drawdown control.
- This ADR locks the M19 hypothesis and the precise interpretation of every mechanism
  before any evaluation. No parameter is chosen after seeing results.

## Decision (locked parameters)

- Strategy id: `M19-CS-AR`.
- Universe, dual regime filters, momentum signal and minimum holding are unchanged from
  M18: 31 USDT markets, `BTCUSDT close > SMA200`, positive mean 90-day breadth across
  eligible universe symbols, top 3 by 90-day log momentum, minimum holding 30 days.
- Position sizing: inverse-volatility weights over the held positions. Volatility is the
  population standard deviation of the last 30 daily log returns at the decision close.
  Weight `i = (1/vol_i) / sum_j(1/vol_j)`. Weights are established when the holding set
  changes and drift with returns between changes; there is no daily rebalancing. A 1e-6
  daily floor is used only as a division guard. If volatility cannot be computed for a
  selected symbol (not expected, because selection already requires 90 closes), equal
  weights are used as a fallback.

### Trailing stop-loss

- Peak: highest daily close since entry, including the entry day.
- Trigger: `close < peak * (1 - 0.20)` — strictly more than 20% below the peak. At exactly
  -20% the position is not stopped.
- Execution: at the close of the trigger day; the normal exit cost is charged.
- The stop overrides the 30-day minimum holding period.
- A stopped symbol cannot be re-entered on the same day. It is eligible again from the
  next day at a regular rebalance, with the peak reset to the new entry close.

### Drawdown control (precise interpretation)

- The measure is the current drawdown of net portfolio equity from the campaign peak,
  `drawdown_t = 1 - equity_t / peak_equity`.
- A campaign starts at the window start or when the dual regime turns UP, and ends when
  the dual regime turns DOWN.
- If drawdown > 15%, the strategy enters the paused state. If paused and drawdown < 10%,
  it resumes. The 10% resume threshold is strictly below 10%.
- While paused the book is frozen: no new entries, no rotation sells, no rebalancing.
  Existing positions remain invested and trailing stops stay active.
- **Interpretation note:** a full cash pause would freeze the equity and make the
  "<10% to resume" condition mathematically unreachable. Freezing the book is therefore
  the only interpretation that preserves the stated hysteresis. This is locked before
  evaluation and is not a post-hoc choice.
- When the dual regime turns DOWN, the book is liquidated, the campaign ends and the peak
  is reset to the post-liquidation equity; the paused state clears. If all positions are
  stopped out during a pause, the strategy stays in cash and paused until the campaign
  resets on the next dual-regime DOWN.

### Turnover cost model

- One-way cost fraction = `(fee_bps + slippage_bps) / 10000`.
- On any holding-set change, cost fraction = `one_way * sum_i(abs(w_new_i - w_old_i))`,
  where old weights are drifted to the decision close and new weights are the inverse-vol
  targets. Full entry costs 1.0 one-way, full liquidation costs 1.0 one-way, and a
  one-for-one equal-weight replacement costs 2/3 one-way — identical to the M16–M18
  convention in the equal-weight case.
- Weight drift between set changes is not charged, consistent with prior phases. There is
  no daily rebalancing cost because there is no daily rebalancing.

### Gates and costs

- Economic gates: Net Profit Factor >= 1.10, trades (new entries) >= 50, MaxDD <= 25%.
- Cost scenarios: fee 50 bps and 90 bps, slippage 10 bps in both.
- Constraints: Nobitex, USDT quote, zero budget, no credentials, no orders, no live
  trading, no arbitrage, no IRT pairs.

## Consequences

- M19 is a pre-registered research candidate only; trading authorization and economic
  acceptance remain NO-GO until the walk-forward evaluation in ADR-109.
- The drawdown control is scenario-specific because it depends on the net equity path;
  the 50 bps and 90 bps runs may diverge in their pause periods and trade counts.
- Any deviation from the locked mechanics requires a new ADR before evaluation.
- M16, M17 and M18 remain NO-GO; this ADR does not alter their records.

## Verification

- Pre-registration file: `config/m19/cs_momentum_active_risk_preregistration.json`.
- Runner (to be created): `scripts/run_m19_cs_active_risk.py` with a `--walk-forward`
  mode; mock-only unit tests, no real data in CI.
- Data source for evaluation: Nobitex public OHLCV history API, daily resolution.

## Follow-up

- Evaluated in ADR-109: **NO-GO**. The overlay cut MaxDD from 76.91% / 83.00% to
  65.98% / 69.24% and kept NetPF above 1.10 (1.1489 / 1.1106), but the drawdown gate
  fails by a wide margin. Close-based triggers, the campaign-scoped peak reset and the
  pause-then-cash path are the recorded causes. Parameters and gates are unchanged.
