# ADR-085: M10.1 Donchian + ATR Risk-Management Optimization — Preregistration

**Date:** 2026-12-07  
**Status:** ACCEPTED / PREREGISTERED_LOCKED_NOT_YET_EVALUATED  
**Branch:** `research/nobitex-hf-strategy`  
**Trial ID:** `M10.1-DONCHIAN-OPTIMIZED-BTCUSDT-4H-01`  
**Parent evidence:** [ADR-084](ADR-084-m10-donchian-regime-economic-results.md) — M10 CLOSED / NO-GO

## 1. Context and decision

M10 tested Donchian(20/10) with Wilder ATR(14) > trailing SMA(50), a 2×ATR stop and 4×ATR target on Nobitex Spot BTCUSDT 4h. Its 50 bps NetPF was marginally above 1.10, but it failed the registered trade-count and drawdown gates. At 90 bps it failed all gates. ADR-084 closed that exact candidate as NO-GO.

The Owner authorizes one separately preregistered M10.1 candidate to test whether a shorter entry channel and tighter ATR exits improve trade frequency and drawdown. M10 remains closed; M10.1 is not a continuation that changes or reopens the prior result.

## 2. Locked hypothesis and exact parameter changes

Register exactly one candidate: `M10.1-DONCHIAN-OPTIMIZED-BTCUSDT-4H-01`.

**Hypothesis:** Donchian(15/10), with the same ATR(14) > trailing SMA(50) regime condition and 1.5×ATR / 3×ATR stop/target geometry, may increase entry frequency and reduce drawdown while maintaining positive net economics at both registered cost scenarios.

| Component | M10 (closed) | M10.1 (locked) |
|---|---:|---:|
| Entry Donchian lookback | 20 bars | **15 bars** |
| Exit Donchian lookback | 10 bars | **10 bars (unchanged)** |
| ATR calculation | Wilder ATR(14) | **Wilder ATR(14) (unchanged)** |
| ATR regime | ATR(14) > trailing SMA(50) of ATR(14) | **Same strict condition** |
| Stop loss | 2.0 × signal-bar ATR(14) | **1.5 × signal-bar ATR(14)** |
| Take profit | 4.0 × signal-bar ATR(14) | **3.0 × signal-bar ATR(14)** |
| Timeframe | 4h | **4h (unchanged)** |

The channel is causal: the entry signal compares the closed candle's close against the highest high of the prior 15 completed 4h bars, excluding the signal candle. Entry is at the next 4h open. The Donchian exit remains a closed-bar close strictly below the lowest low of the prior 10 completed 4h bars, with exit at the next open.

Stop and target are fixed from ATR(14) on the signal bar. Gap-through exits fill at the bar open. When both barriers are touched in one OHLC bar, stop loss is resolved first. Fold-end positions are liquidated at the final OOS bar close.

**Position-sizing qualification:** As in M10, the simulation remains fully funded spot with 100% NAV position sizing, leverage 1 and one position at a time. This preregistration changes stop/target distance, not to an independent fractional NAV risk-budget sizing model. The narrower stop is not a guarantee of capped loss in gap conditions.

## 3. Data, split and execution protocol

The evaluation is restricted to the existing repository dataset:

- CSV: `data/nobitex/prehack/nobitex-btcusdt-1h.csv`
- Manifest: `data/nobitex/prehack/nobitex-btcusdt-1h.manifest.json`
- CSV SHA-256: `0aa13607d1da68c4720919f233635bb33d34048e5bd67d3ecc2ce9bb7c2b462e`
- Source rows: 31,801 hourly candles, from 2021-10-31T20:30:00Z through 2025-06-17T20:30:00Z
- Source scope: `PRE_HACK_NOBITEX_ONLY`; 7,950 non-overlapping 4h bars after strict 4-row aggregation, dropping any incomplete tail.
- First 20% (1,590 bars) is warm-up; remaining 6,360 OOS bars are divided into four equal, contiguous chronological folds.
- Each fold starts flat; positions do not cross folds.
- Costs: 50 bps and 90 bps round trip, applied as 25 and 45 bps per side respectively.
- Market: Nobitex Spot BTCUSDT, long-only, unlevered, one fully funded position at a time; initial NAV 1,000 USDT.

No gaps are repaired, no rows interpolated or forward-filled, no external venue prices are used, and no new capture is permitted. OHLCV is not account order/fill truth. The dataset ends on 2025-06-17 and cannot establish current live performance.

## 4. Metrics and economic acceptance gates

The M10 gates are carried forward without alteration and apply independently to **both** cost scenarios:

1. NetPF ≥ 1.10.
2. Completed OOS trades ≥ 100.
3. MaxDD ≤ 15%.

All three must pass at both 50 and 90 bps. Undefined or insufficient metrics fail closed.

Stable fold remains diagnostic only: a fold is stable when it has at least 20 completed trades, positive net PnL and NetPF > 1. It is not an extra acceptance gate.

There is one candidate and one evaluation only. Parameter sweeps, calibration, threshold changes, post-result tuning, cost relaxation and retrospective relabeling are prohibited. The candidate must be closed according to the predeclared gates.

## 5. Frozen implementation and integrity contract

- Preregistration config: `config/m10_1/donchian_regime_optimized_preregistration.json`
- Preregistration SHA-256: `12a7bda6b164719e6e75913b946b34cb5cf236310deabb862dc1b131b31a1be3cbbb9d5d629a292a9159015a152fecd8673326678eb44a87db0c2e0d47b5481dae5f9156cf6c85d32f73477d6d1826ca8b43d457e360b5961c4560026f196331d94ebeb10cc4a611261dc1f25815a7be70b7ed67a1513c6944f93635720dcdfdb467369eca320b7534e0d42e49c7d9bd87abb9f2c463a2fcec3fc3f327277f6d610bebf27420b49ed1fd8a33e4773594092197f61b530c95869d6342eee52e4f1107668921fba37b43ab9fb675a9f91d86305019d7cd817307fe00ff379f513f66b651a8764ab842a4b06be1c3578c15d2962a531e039f40857b7beea29bf2de`
- Evaluation script: `scripts/run_m10_1_donchian_optimized.py`
- Synthetic test module: `tests/unit/test_m10_1_donchian_optimized.py`
- Evaluation workflow: `.github/workflows/m10-1-donchian-optimized-evaluation.yml`

The implementation must verify the exact config SHA-256, exact source CSV SHA-256 and source manifest before replay. The workflow must wait for Standard CI success on the exact evaluated commit SHA before the historical replay. Synthetic tests must use generated fixtures only.

## 6. Governance and safety

M10.1 remains research-only. Required invariants:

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

No exchange endpoint is called. No Holdout or Post-hack data is accessed. The protected `main` branch remains untouched; all M10.1 work is confined to `research/nobitex-hf-strategy`.

## 7. Consequence

This ADR locks exactly one new risk-management hypothesis. It is not an economic result and cannot promote a Champion. Only a successful exact-SHA CI gate followed by the registered historical evaluation can produce the result. If any of the three gates fails in either cost scenario, M10.1 closes as NO-GO. A successful engineering workflow is not evidence of economic edge.
