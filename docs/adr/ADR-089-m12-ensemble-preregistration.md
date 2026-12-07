# ADR-089: M12 BTCUSDT 4h Donchian + Mean-Reversion Ensemble — Preregistration

**Date:** 2026-12-07  
**Status:** ACCEPTED / PREREGISTERED_LOCKED_NOT_YET_EVALUATED  
**Branch:** research/nobitex-hf-strategy  
**Trial ID:** M12-ENSEMBLE-DONCHIAN-MEANREVERSION-BTCUSDT-4H-01  
**Configuration:** config/m12/ensemble_strategies_preregistration.json  
**Configuration SHA-256:** 6286232ddc4371bc547b8890021398941e6f25ebf7f65644c1bcf97d0c3d4b48

## 1. Context and decision

M10 and M10.1 Donchian candidates were closed as economic NO-GO, and M11's exact 1h Bollinger/RSI/ADX candidate was closed as NO-GO in ADR-088. The Owner has authorized M12 as a new, preregistered ensemble hypothesis. M12 does not reopen or retune any prior candidate. It combines the fixed entry definitions from M10 and M11 and evaluates the combined rule as a new strategy on a common 4h BTCUSDT bar grid.

The hypothesis is that Donchian trend participation and range-bound Bollinger/RSI/ADX entries may cover different market states. This is only a hypothesis. Combining two previously unsuccessful candidates does not itself establish diversification, statistical independence, or positive expected value.

## 2. Frozen hypothesis and signal rules

Register exactly one candidate: M12-ENSEMBLE-DONCHIAN-MEANREVERSION-BTCUSDT-4H-01.

### Strategy 1 — Trend (M10 Donchian)

- **Entry channel:** 20 completed 4h bars, excluding the signal bar. A completed bar is a BUY signal only when its close is strictly greater than the highest high of the preceding 20 completed 4h bars.
- **Volatility filter:** Wilder ATR(14) on 4h bars must be strictly greater than the trailing 50-value simple moving average of ATR(14), including the current valid ATR value.
- **Signal execution:** a BUY generated at the close of bar t enters at the open of bar t+1.
- **Opposing / bearish state:** the M10 Donchian exit channel is the lowest low of the preceding 10 completed 4h bars, excluding the current bar. A close strictly below that channel is treated as a SELL intent for conflict resolution and as the exit signal for an active Donchian component. It never opens a short position.
- **Active component exit:** after a Donchian-originated entry, a close below the 10-bar exit channel exits the composite position at the next 4h open, unless a stop/target is reached first.

### Strategy 2 — Mean reversion (M11 indicator definitions, applied to 4h)

- **Bollinger Bands:** 20-close simple moving average and population standard deviation (ddof=0) multiplied by 2.
- **RSI:** Wilder RSI(14), seeded by the simple average of the first 14 valid close changes; a flat series returns 50.
- **ADX:** standard Wilder directional movement and RMA, period 14; zero directional movement produces DX=0.
- **Entry:** a completed 4h candle is a BUY signal when its low is less than or equal to the lower Bollinger Band, RSI(14) is strictly below 30, and ADX(14) is strictly below 25. Entry is at the next 4h open.
- **Active component exit:** after a mean-reversion-originated entry, a completed 4h close at or above the Bollinger middle line, or RSI(14) strictly above 70, exits the composite position at the next 4h open, unless a stop/target is reached first.

M11's indicator definitions are reused, but the M11 1h signal stream and its failed economic result are not reused as inputs. All M11 indicators and signals are recalculated on the common M12 4h candles.

## 3. Ensemble resolution and position sizing

At each completed 4h close while flat, resolve signals in this order:

| Trend state | Mean-reversion state | Action | Size |
|---|---|---|---:|
| BUY | BUY | Buy | 2 base units |
| BUY | NEUTRAL | Buy | 1 base unit |
| NEUTRAL | BUY | Buy | 1 base unit |
| SELL | BUY | No trade; conflict | 0 |
| SELL | NEUTRAL | No trade | 0 |
| NEUTRAL | NEUTRAL | No trade | 0 |
| BUY and SELL on same bar | Any | No trade; conflict | 0 |

The strategy modules produce no independent short entries. The only SELL state used for conflict resolution is the M10 bearish 10-bar exit-channel signal. A mean-reversion BUY simultaneous with that bearish trend signal is a conflict and produces no entry. Signals are never netted and M12 never shorts.

One base unit allocates 50% of current NAV to a fully funded spot position, including the entry-side fee. Two simultaneous BUY votes allocate 100% of current NAV, exactly twice one base unit. This caps notional at 100% of NAV and requires no leverage. One composite position episode is counted as one completed trade, even when both modules voted BUY. No pyramiding, scaling-in or additional entries are allowed while a position is open. If both modules were active at entry, the first active module-specific exit signal closes the entire composite position.

## 4. Shared risk and execution

- **Stop loss:** entry price minus 2 × Wilder ATR(14) measured on the completed signal bar.
- **Take profit:** entry price plus 3 × Wilder ATR(14) measured on the completed signal bar.
- Both barriers become active from the entry bar. A gap through a barrier fills at the bar open; otherwise an intrabar touch fills at the barrier price. If stop and target are both touched in one OHLC bar, the adverse-first convention fills the stop.
- Stop/target checks precede close-based component exits. Component exits are evaluated on completed bars and fill at the next 4h open.
- If both components contributed to entry, either active component's exit closes the whole composite position.
- Any position still open at the fold boundary is liquidated at the final OOS bar close.
- Long-only spot, leverage 1, one open position maximum. No pyramiding or short orders.

## 5. Data and timeframe contract

Only the locked existing source is permitted:

- CSV: data/nobitex/prehack/nobitex-btcusdt-1h.csv
- Manifest: data/nobitex/prehack/nobitex-btcusdt-1h.manifest.json
- CSV SHA-256: 0aa13607d1da68c4720919f233635bb33d34048e5bd67d3ecc2ce9bb7c2b462e
- Manifest SHA-256: b50fea25f30d282c2eafcb262751367e11d6490eda0d463de5926b660eaf1a26
- Source rows: 31,801; 2021-10-31T20:30:00Z through 2025-06-17T20:30:00Z; PRE_HACK_NOBITEX_ONLY; zero missing 1h intervals.

The repository does not contain a separate native 4h file. M12 therefore uses the exact deterministic 4h aggregation already specified and implemented for M10: consecutive non-overlapping groups of four hourly rows anchored at the first source row; open=first, high=max, low=min, close=last, volume=sum; timestamp=last source timestamp plus one hour. The incomplete final group is dropped. The expected output is exactly 7,950 complete 4h bars. No gap repair, interpolation, forward-fill, resampling from another exchange, or new capture is permitted. Volume is not a signal or sizing input.

The selected 4h timeframe is an Owner-directed experimental choice, not a claim that 4h is theoretically optimal. The historical source is public market OHLCV, not account order/fill truth, and ends in June 2025; it cannot establish current live performance.

## 6. Walk-forward protocol, costs and metrics

- First 20% of the 7,950 4h bars is warm-up only; the remaining 80% is divided into four contiguous, equal, non-overlapping chronological OOS folds.
- Each fold starts flat; positions do not cross fold boundaries. Ending equity compounds into the next fold.
- No parameter fitting, calibration, search, threshold tuning or post-result modification.
- Register 50 bps and 90 bps inclusive round-trip costs, applied as equal 25/45 bps entry and exit charges. No extra fee or slippage is stacked on top.
- NetPF is aggregate positive net trade PnL divided by the absolute aggregate negative net trade PnL; undefined values fail closed.
- Trades counts completed composite OOS position episodes; fold-end liquidations count as trades.
- MaxDD is peak-to-trough drawdown on mark-to-market total portfolio equity, including entry and estimated exit costs.
- A stable fold is diagnostic only: at least 20 completed trades, positive net PnL and fold NetPF > 1. Report the count out of four; it is not an additional Owner acceptance gate.

Both cost scenarios must independently pass all three economic gates:

1. NetPF >= 1.10.
2. Completed OOS trades >= 100.
3. MaxDD <= 15%.

An undefined or insufficient metric fails closed. A failure at either cost closes this exact M12 candidate as NO-GO. A green CI or successful execution workflow is engineering evidence only, not economic acceptance.

## 7. Integrity, workflow and safety

The implementation must verify the exact preregistration SHA-256, source CSV SHA-256 and source manifest contract before replay. Synthetic-only tests must cover the ensemble truth table, signal conflicts, sizing multipliers, deterministic 4h grouping and barrier priority. The M12 evaluation workflow must require Standard CI success for the exact commit SHA before running the historical replay.

M12 is research-only. The evaluation must not call an exchange endpoint and must preserve:

- new_capture=false
- paid_services_or_data=false
- network_market_data_fetch_during_evaluation=false
- private_api_calls=0
- paper_orders=0
- real_order_attempts=0
- holdout_access=false
- posthack_access=false
- Champion=null
- order_permission=false
- trading_authorization=NO-GO
- main_branch_modification=false

All M12 work belongs only on research/nobitex-hf-strategy. The protected main branch remains frozen.

## 8. Consequence

This ADR locks exactly one M12 ensemble hypothesis and its data, aggregation, signal, sizing, execution, split, cost and economic contracts. It is not an economic result and cannot promote a Champion. No parameter tuning, cost relaxation or retroactive rule change is permitted after results are observed. The next steps are implementation, synthetic-only testing, exact-SHA Standard CI, and only then the registered 50/90 bps historical evaluation.
