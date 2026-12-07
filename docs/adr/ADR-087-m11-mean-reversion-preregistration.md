# ADR-087: M11 BTCUSDT 1h Range-Bound Mean-Reversion — Preregistration

**Date:** 2026-12-07  
**Status:** ACCEPTED / PREREGISTERED_LOCKED_NOT_YET_EVALUATED  
**Branch:** `research/nobitex-hf-strategy`  
**Trial ID:** `M11-MEAN-REVERSION-BTCUSDT-1H-01`  
**Configuration:** `config/m11/mean_reversion_preregistration.json`  
**Configuration SHA-256:** `b70a1ca390cb5729cfe48588fe8afe2008e07c527a294b23e67f328c867b375a`

## 1. Context and decision

The prior M10 and M10.1 Donchian candidates were closed as economic NO-GO. The Owner authorizes a distinct, range-bound, long-only mean-reversion hypothesis for BTCUSDT. M11 does not reopen or modify either closed Donchian trial.

The objective is to test one fully specified Bollinger Bands + RSI entry, ADX range filter, Bollinger middle / RSI exits and ATR stop. This is a fixed-rule test, not a parameter search.

## 2. Locked hypothesis

Register exactly one candidate: `M11-MEAN-REVERSION-BTCUSDT-1H-01`.

- **Timeframe / market:** native Nobitex Spot BTCUSDT 1h OHLCV, long-only, leverage 1.
- **Bollinger Bands:** 20-close SMA middle line and population standard deviation (`ddof=0`) multiplied by 2.
- **RSI:** Wilder RSI(14).
- **ADX regime filter:** Wilder ADX(14) strictly below 25.
- **Entry:** on a completed 1h bar, the candle low is at or below its lower Bollinger Band, RSI(14) is strictly below 30, and ADX(14) is strictly below 25. Enter at the next 1h bar open.
- **Exit by mean reversion:** a completed candle close at or above the contemporaneous Bollinger middle line triggers exit at the next 1h open.
- **Exit by RSI:** RSI(14) strictly above 70 on a completed candle triggers exit at the next 1h open.
- **Stop loss:** fixed at entry price minus 2 × ATR(14) measured on the entry signal candle. It is active from the entry bar. A gap through the stop fills at that bar's open; otherwise an intrabar low touch fills at the stop price. Stop is checked before close-based exits.
- **Position sizing:** allocate 50% of available NAV to each fully funded spot position, including the entry-side fee. The remaining 50% stays as cash. One position maximum; no pyramiding or short positions.
- **Fold end:** any open position is liquidated at the final close of its OOS fold.

The implementation and configuration freeze these conditions. Bollinger, RSI, ADX and ATR values are calculated only from completed bars; no order is filled before the next bar open, except the already active intrabar stop.

## 3. Literature qualification and timeframe rationale

The 1h horizon is an Owner-selected experimental choice, with relevant but non-conclusive empirical motivation:

- De Nicola (2021), *On the Intraday Behavior of Bitcoin*, reports significant negative first-order autocorrelation on medium-frequency horizons including 1h, 2h and 4h. That is consistent with short-horizon reversal in the studied sample; it does not validate this specific indicator combination, the Nobitex venue, or post-cost profitability. DOI: https://doi.org/10.5195/ledger.2021.213
- Shen, Urquhart and Wang (2022), *Bitcoin intraday time-series momentum*, documents intraday momentum and volatility/volume-dependent predictability. This is an important counterpoint: intraday Bitcoin dynamics are not uniformly mean-reverting. DOI: https://doi.org/10.1111/fire.12290
- Wu and Pinsky (2026), *On the Performance of Lagged Momentum and Reversal Strategies Across Daytime and Overnight Sessions in Bitcoin and Ethereum Cryptocurrencies*, studies hourly data and finds session-dependent reversal results. Its SPA test does not reject the null of no superior model after accounting for the tested combinations. It supports conditional investigation, not a general profitability claim. DOI: https://doi.org/10.3390/jrfm19090692

Accordingly, M11's timeframe and indicators are a testable hypothesis, not a literature-proven edge or an assumption of success.

## 4. Data and walk-forward protocol

Only the existing repository dataset is permitted:

- CSV: `data/nobitex/prehack/nobitex-btcusdt-1h.csv`
- Manifest: `data/nobitex/prehack/nobitex-btcusdt-1h.manifest.json`
- CSV SHA-256: `0aa13607d1da68c4720919f233635bb33d34048e5bd67d3ecc2ce9bb7c2b462e`
- Source rows: 31,801 native 1h bars from 2021-10-31T20:30:00Z through 2025-06-17T20:30:00Z.
- Manifest scope: `PRE_HACK_NOBITEX_ONLY`; zero missing intervals.
- No resampling is performed. No missing bar is filled, interpolated or forward-filled.

The first 20% is warm-up. The remaining 80% is divided into four as-equal-as-possible, contiguous, non-overlapping chronological OOS folds. Each fold starts flat and cannot carry a position into the next fold. Equity may compound from one completed fold to the next.

No fitting, calibration, parameter search or post-result modification is permitted.

## 5. Costs, metrics and acceptance gates

Two inclusive round-trip cost scenarios are registered: 50 bps (25 bps per side) and 90 bps (45 bps per side).

For each scenario, report aggregate NetPF, portfolio MaxDD, completed OOS trades, final NAV, net PnL and fold diagnostics. MaxDD uses mark-to-market total portfolio equity, including the uninvested cash balance and estimated exit-side costs. NetPF is aggregate positive net trade PnL divided by the absolute aggregate negative net trade PnL; it is undefined when there are no net losses. Fold-end liquidations count as completed trades.

All three acceptance gates must pass separately in both cost scenarios:

1. NetPF ≥ 1.10.
2. Completed OOS trades ≥ 100.
3. MaxDD ≤ 15%.

An undefined or insufficient metric fails closed. A failure at either cost closes this exact M11 candidate as NO-GO. A successful CI or successful execution workflow is engineering evidence only, not economic acceptance.

## 6. Implementation and integrity contract

- Evaluation script: `scripts/run_m11_mean_reversion.py`
- Synthetic test module: `tests/unit/test_m11_mean_reversion.py`
- Evaluation workflow: `.github/workflows/m11-mean-reversion-evaluation.yml`
- The script must verify the exact preregistration SHA-256, source CSV SHA-256 and manifest contract before replay.
- The evaluation workflow must require Standard CI success for the exact commit SHA before the historical replay.
- Indicator and execution tests use generated synthetic fixtures only.

## 7. Governance and safety

M11 remains research-only. The evaluation must not call any exchange endpoint and must preserve:

- `new_capture=false`
- `paid_services_or_data=false`
- `network_market_data_fetch_during_evaluation=false`
- `private_api_calls=0`
- `paper_orders=0`
- `real_order_attempts=0`
- `holdout_access=false`
- `posthack_access=false`
- `Champion=null`
- `order_permission=false`
- `trading_authorization=NO-GO`
- `main_branch_modification=false`

All M11 files and commits remain confined to `research/nobitex-hf-strategy`. The protected `main` branch is not to be modified.

## 8. Consequence

This ADR locks exactly one M11 mean-reversion hypothesis. It is not an economic result and cannot promote a Champion. Only a green exact-SHA Standard CI gate followed by the registered historical evaluation can determine its economic outcome. No parameter tuning, cost relaxation or retrospective rule changes are permitted after results are observed.
