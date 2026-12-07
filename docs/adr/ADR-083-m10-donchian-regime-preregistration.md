# ADR-083: M10 Donchian Breakout with ATR Volatility Regime Filter

**Date:** 2026-12-07  
**Status:** ACCEPTED / PREREGISTERED_LOCKED_NOT_YET_EVALUATED  
**Branch:** `research/nobitex-hf-strategy`  
**Trial ID:** `M10-DONCHIAN-REGIME-BTCUSDT-4H-01`

## Context

The M9.1 RND-A passive market-making path was closed with `PROXY_ONLY_DIAGNOSTIC_NO_GO`: no completed inventory cycles were demonstrated at either registered cost. The Owner selected Option B for a deterministic directional rule rather than another market-making replay.

AliX has an existing Nobitex public-pre-hack BTCUSDT OHLCV dataset. This ADR authorizes only a new, fixed-rule, offline evaluation on that preserved dataset. It does not authorize any new data capture or execution.

Donchian is not a wholly new AliX research family. ADR-069 records the prior V4-AO HMM/Donchian evaluation on Binance ETHUSDT, which failed its historical gates (94 trades, NetPF 0.5988 and MaxDD 22.68% at a 30 bps round-trip proxy). M10 is a distinct, narrowly specified Nobitex BTCUSDT 4h test with a simple ATR regime gate and fixed 2x/4x ATR exits. It must not be presented as an untested strategy family or as a guaranteed improvement over V4-AO.

## Decision and locked hypothesis

Register exactly one candidate:

`M10-DONCHIAN-REGIME-BTCUSDT-4H-01`

**Hypothesis:** A fixed long-only Donchian(20/10) breakout on Nobitex Spot BTCUSDT, entered only when Wilder ATR(14) exceeds its trailing 50-bar simple mean, can achieve positive net performance at both registered round-trip cost scenarios while controlling drawdown.

The frozen implementation contract is in `config/m10/donchian_regime_preregistration.json`. Its critical rules are:

- **Entry:** after a 4h candle closes strictly above the highest high of the previous 20 completed 4h candles, enter at the next 4h candle open only when ATR(14) is strictly greater than the trailing 50-value SMA of ATR(14).
- **Exit:** exit at the next candle open after a close strictly below the lowest low of the previous 10 completed 4h candles.
- **Risk:** stop = entry price minus 2 × ATR(14) at signal; target = entry price plus 4 × ATR(14) at signal. If both barriers are touched in one bar, stop is filled first. Gap-through exits are marked at the bar open.
- **Market:** Nobitex Spot BTCUSDT, long-only, unlevered, one position at a time.
- **Costs:** 50 and 90 bps round trip, applied as equal entry and exit charges. No additional fee assumptions are stacked on top.
- **Acceptance:** independently at each cost, NetPF ≥ 1.10, at least 100 completed OOS trades, and MaxDD ≤ 15%. All three must pass at both costs. Undefined or insufficient metrics fail closed.

### Timeframe evidence qualification

The 4h timeframe is fixed because it is the Owner-selected test horizon. It is **not** registered as scientifically proven to be the optimal or least noisy Donchian timeframe. Bitcoin intraday research documents both momentum and reversal, and De Nicola (2021) reports negative first-order autocorrelation on medium-frequency horizons including 1h, 2h and 4h. A 2026 sampling-design study likewise finds timeframe-dependent behavior and does not establish a universal 4h optimum. The 4h choice is therefore an experimental design decision to be tested on this dataset, not an accepted empirical conclusion.

## Data contract

- Exact input: `data/nobitex/prehack/nobitex-btcusdt-1h.csv`.
- Manifest: `data/nobitex/prehack/nobitex-btcusdt-1h.manifest.json`.
- Expected source SHA-256: `0aa13607d1da68c4720919f233635bb33d34048e5bd67d3ecc2ce9bb7c2b462e`.
- Scope: existing public Nobitex pre-hack market data only, 31,801 hourly rows from 2021-10-31 20:30:00 UTC through 2025-06-17 20:30:00 UTC, marked as having zero missing intervals.
- Resampling: consecutive non-overlapping groups of four 1h rows anchored at the first source row; open first, high maximum, low minimum, close last. Timestamp the 4h candle at the last source timestamp plus one hour. Drop any incomplete trailing group. Do not repair, interpolate or forward-fill.
- Volume is not a signal or sizing input. No external exchange prices are permitted.

The dataset is historical Nobitex public OHLCV, not account order/fill truth. It is pre-hack and ends in June 2025; the evaluation cannot establish current live performance.

## Walk-forward and metric protocol

Use the first 20% of the 4h bars only as chronological warm-up. Divide the remaining 80% into four equal, contiguous, non-overlapping OOS folds. The fixed rule has no fitted parameters, calibration, tuning, threshold search or post-result modification. All indicators use only bars available at or before the signal close. Each fold starts flat and any open position is liquidated at its final close; no position carries into another fold.

NetPF is aggregate positive net trade PnL divided by the absolute aggregate negative net trade PnL; it is undefined when there are no net losses. MaxDD is peak-to-trough drawdown on mark-to-market equity after entry and exit costs. Trades counts completed OOS trades, including forced fold-end liquidations.

A **stable fold** is diagnostic only: at least 20 completed trades, positive net PnL and fold NetPF > 1. Stable-fold count is reported out of four but is not an extra Owner acceptance gate in this ADR.

## Prior evidence and limitations

- ADR-069 records the prior V4-AO Donchian/HMM failure on Binance ETHUSDT. It is relevant cautionary evidence, not a direct same-market result.
- De Nicola (2021), *On the Intraday Behavior of Bitcoin*, reports significant negative first-order return autocorrelation at 1h, 2h and 4h horizons: https://doi.org/10.5195/ledger.2021.213.
- Shen, Urquhart and Wang (2022), *Bitcoin intraday time-series momentum*, studies intraday momentum and finds volatility/volume-dependent predictability; it does not prove a 4h Donchian breakout is profitable: https://doi.org/10.1111/fire.12290.
- Poluri (2026), SSRN working paper, studies Donchian with ATR filters on BTC daily bars but explicitly describes sensitivity to transaction costs and market conditions. It is a working paper and not direct evidence for Nobitex 4h: https://doi.org/10.2139/ssrn.6272239.
- A 2026 timeframe sampling study using Bitget BTC/USDT describes substantial timeframe dependence and greater stability in lower-frequency diagnostic tests; it does not validate this strategy or venue: https://doi.org/10.1016/j.finr.2026.100137.

## Governance and safety

The candidate remains research-only. The evaluation must not call any exchange endpoint. No new capture, paid service, private API, paper order, real order, Holdout or Post-hack access is allowed.

Required state in every report:

- `Champion=null`
- `order_permission=false`
- `trading_authorization=NO-GO`
- `private_api_calls=0`
- `paper_orders=0`
- `real_order_attempts=0`
- `holdout_access=false`
- `posthack_access=false`

The protected `main` branch remains frozen at the existing repository baseline. All M10 work belongs only on `research/nobitex-hf-strategy`.

## Consequences

This ADR locks one deterministic, testable hypothesis and its data, execution, split, cost and economic contracts. It is not an economic result and does not promote a Champion. The next step is implementation, synthetic unit testing, exact-SHA CI validation and only then the registered historical evaluation. A failure at either cost closes this exact M10 candidate; no parameter sweep or retroactive rule change is permitted.
