# ADR-088: M11 BTCUSDT 1h Mean-Reversion Economic Evaluation — NO-GO

**Date:** 2026-12-07  
**Status:** COMPLETED / ECONOMIC_NO_GO / CANDIDATE_CLOSED  
**Branch:** `research/nobitex-hf-strategy`  
**Trial ID:** `M11-MEAN-REVERSION-BTCUSDT-1H-01`  
**Preregistration:** [ADR-087](ADR-087-m11-mean-reversion-preregistration.md)  
**Configuration:** `config/m11/mean_reversion_preregistration.json`  
**Configuration SHA-256:** `b70a1ca390cb5729cfe48588fe8afe2008e07c527a294b23e67f328c867b375a`  
**Evaluated code SHA:** `7d579c81ee73f248056b23ef91932dbd25f8d745`

## 1. Final decision

The preregistered M11 mean-reversion candidate **failed all three economic acceptance gates in both registered cost scenarios**. The exact candidate `M11-MEAN-REVERSION-BTCUSDT-1H-01` is closed as **NO-GO**. No Champion is promoted and no trading authorization is created.

At 50 bps round-trip cost, the trial recorded NetPF 0.3485, MaxDD 22.25% and 67 completed OOS trades. At 90 bps, it recorded NetPF 0.1946, MaxDD 31.79% and the same 67 trades. Both scenarios therefore failed the profitability, trade-count and drawdown requirements.

The registered rule did not demonstrate an economic edge on the available Nobitex pre-hack BTCUSDT sample. M11 is closed for this exact configuration and data scope. No post-result tuning, parameter sweep, cost relaxation, threshold modification or candidate relabeling is permitted under this trial.

## 2. Frozen protocol and provenance

M11 was preregistered in ADR-087 before the historical evaluation. The evaluation used exactly the following rule:

- **Venue / market:** Nobitex Spot BTCUSDT, long-only, leverage 1, one position at a time.
- **Timeframe:** native 1h candles, with no resampling.
- **Bollinger Bands:** 20-close SMA middle line and population standard deviation (`ddof=0`) multiplied by 2.
- **RSI:** Wilder RSI(14).
- **Range filter:** Wilder ADX(14) strictly below 25.
- **Entry:** on a completed candle, low less than or equal to the lower Bollinger Band, RSI(14) strictly below 30 and ADX(14) strictly below 25. Entry is at the next 1h candle open.
- **Mean-reversion exit:** completed candle close at or above the contemporaneous Bollinger middle line; fill at the next open.
- **Overbought exit:** completed candle RSI(14) strictly above 70; fill at the next open.
- **Stop loss:** fixed at entry price minus 2 × ATR(14) measured on the entry signal candle. It is active from the entry candle. A gap through the stop fills at the candle open; otherwise an intrabar low touch fills at the stop price. Stop checks precede close-based exits.
- **Position sizing:** allocate 50% of NAV available at entry, including the entry-side fee, to fully funded spot exposure. The remaining 50% remains cash. No pyramiding or short positions.
- **Fold end:** an open position is liquidated at the final close of its OOS fold.

All indicators and signals were computed from completed bars only. No fill was assumed earlier than the next candle open except for the already-active intrabar stop.

### Source data

- CSV: `data/nobitex/prehack/nobitex-btcusdt-1h.csv`
- Manifest: `data/nobitex/prehack/nobitex-btcusdt-1h.manifest.json`
- Source CSV SHA-256: `0aa13607d1da68c4720919f233635bb33d34048e5bd67d3ecc2ce9bb7c2b462e`
- Source manifest SHA-256: `b50fea25f30d282c2eafcb262751367e11d6490eda0d463de5926b660eaf1a26`
- Preregistration SHA-256: `b70a1ca390cb5729cfe48588fe8afe2008e07c527a294b23e67f328c867b375a`
- Scope: existing public Nobitex pre-hack BTCUSDT OHLCV only, 31,801 native hourly rows from 2021-10-31 20:30:00 UTC through 2025-06-17 20:30:00 UTC.
- Manifest scope: `PRE_HACK_NOBITEX_ONLY`; zero missing hourly intervals.
- Warm-up: first 6,360 bars (20%).
- OOS: remaining 25,441 bars divided into four contiguous chronological folds of 6,360, 6,360, 6,360 and 6,361 bars.

No resampling, gap repair, interpolation, forward filling or external market data was used. No new capture or market-data request was made. No private endpoint, Holdout or Post-hack data was accessed. The source is historical OHLCV, not account-level order/fill truth, and ends in June 2025.

## 3. Aggregate economic results

Initial simulated NAV was 1,000 USDT. Position size was 50% of available NAV per entry, with the remaining capital held as cash. MaxDD is peak-to-trough drawdown on mark-to-market total portfolio equity, including cash and estimated exit-side costs. NetPF is aggregate positive net trade PnL divided by the absolute aggregate negative net trade PnL; undefined values fail closed.

| Metric | 50 bps round trip | 90 bps round trip |
|---|---:|---:|
| NetPF | **0.3485200930** | **0.1945754689** |
| MaxDD | **22.2534095660%** | **31.7933858735%** |
| Completed OOS trades | **67** | **67** |
| Net PnL | **−216.8132 USDT** | **−314.6028 USDT** |
| Final NAV | **783.1868 USDT** | **685.3972 USDT** |
| NetPF ≥ 1.10 | FAIL | FAIL |
| Trades ≥ 100 | FAIL | FAIL |
| MaxDD ≤ 15% | FAIL | FAIL |
| Scenario verdict | **NO-GO** | **NO-GO** |

**50 bps interpretation:** NetPF was substantially below 1.0, completed trades were 33 below the minimum, and MaxDD exceeded the limit by 7.25 percentage points. The resulting net loss was 216.81 USDT.

**90 bps interpretation:** Higher costs further reduced NetPF to 0.1946 and raised MaxDD to 31.79%. Trade count remained 67, and final NAV fell to 685.40 USDT.

The candidate failed all three gates at each cost. The first accepted economic edge has **not** been established.

## 4. Fold-level results

All four chronological folds ended with negative net PnL under both cost scenarios.

### 4.1 Cost scenario: 50 bps round trip

| Fold | OOS window (UTC) | Trades | Fold NetPF | Fold MaxDD | Net PnL (USDT) | Ending NAV (USDT) |
|---|---|---:|---:|---:|---:|---:|
| F1 | 2022-07-23 20:30 — 2023-04-14 19:30 | 11 | 0.1932 | 8.20% | −78.09 | 921.91 |
| F2 | 2023-04-14 20:30 — 2024-01-04 19:30 | 20 | 0.2993 | 8.56% | −65.40 | 856.51 |
| F3 | 2024-01-04 20:30 — 2024-09-25 19:30 | 17 | 0.1864 | 7.61% | −65.19 | 791.32 |
| F4 | 2024-09-25 20:30 — 2025-06-17 20:30 | 19 | 0.8700 | 3.74% | −8.13 | 783.19 |

### 4.2 Cost scenario: 90 bps round trip

| Fold | OOS window (UTC) | Trades | Fold NetPF | Fold MaxDD | Net PnL (USDT) | Ending NAV (USDT) |
|---|---|---:|---:|---:|---:|---:|
| F1 | 2022-07-23 20:30 — 2023-04-14 19:30 | 11 | 0.1187 | 10.00% | −97.98 | 902.02 |
| F2 | 2023-04-14 20:30 — 2024-01-04 19:30 | 20 | 0.1530 | 11.41% | −96.70 | 805.32 |
| F3 | 2024-01-04 20:30 — 2024-09-25 19:30 | 17 | 0.0683 | 10.68% | −86.03 | 719.29 |
| F4 | 2024-09-25 20:30 — 2025-06-17 20:30 | 19 | 0.5352 | 5.83% | −33.90 | 685.40 |

## 5. Acceptance determination and interpretation

The registered acceptance rule required all three conditions to pass independently in both cost scenarios:

1. NetPF ≥ 1.10.
2. At least 100 completed OOS trades.
3. MaxDD ≤ 15%.

Neither cost scenario passed any of the three gates. Every fold was net negative, and the total sample generated only 67 completed OOS trades. The higher cost scenario worsened both NetPF and MaxDD without increasing trade count.

The preregistration bundled Bollinger(20,2), RSI14, ADX14<25, a 2×ATR stop and 50% NAV position sizing as one candidate. This evaluation does not isolate the causal contribution of each individual component. No post-result component removal, parameter search, threshold adjustment or cost relaxation is allowed under this trial.

The literature motivation for hourly BTC mean reversion is contextual, not conclusive. De Nicola (2021) reports negative short-horizon autocorrelation; Shen, Urquhart and Wang (2022) document intraday momentum as a counterpoint; Wu and Pinsky (2026) reports session-dependent reversal but its SPA test does not establish a statistically superior selected model. None of these studies proves that the M11 indicator combination is profitable on Nobitex. M11's observed result is NO-GO.

This ADR closes only the exact candidate and scope registered in ADR-087. It does not claim that every mean-reversion strategy is impossible; any fundamentally new research candidate requires a separate preregistration before evaluation. No retuning of this M11 trial is authorized.

## 6. Workflow and artifact evidence

- Standard CI: [Run 47835515889](https://github.com/angry0tiger-sudo/AliX/actions/runs/47835515889) — SUCCESS on the exact evaluated SHA.
- M11 historical evaluation: [Run 47835515964](https://github.com/angry0tiger-sudo/AliX/actions/runs/47835515964) — SUCCESS.
- Evaluated code SHA: `7d579c81ee73f248056b23ef91932dbd25f8d745`.
- Artifact ID: `16067772001`.
- Artifact name: `alix-m11-mean-reversion-47835515964`.
- Artifact digest: `sha256:66cc93c4e1521d33f30093e8c210d868962f8bff0f1fe45b9cd57ff860102379`.
- Report file: `m11_mean_reversion_report.json`.
- Report SHA-256: `0ec8dd5a4cf86b995dc47b436941fd7590087c59fd0aeadf0c99ce27152a0a39`.
- Report schema: `alix.m11.mean-reversion-evaluation.v1`.

The synthetic-only M11 indicator/execution tests passed before the historical replay. The successful workflow status confirms engineering execution; it does not change the report's NO-GO economic result.

## 7. Governance and safety

The workflow report confirms:

- `Champion = null`
- `order_permission = false`
- `trading_authorization = NO-GO`
- `private_api_calls = 0`
- `paper_orders = 0`
- `real_order_attempts = 0`
- `holdout_access = false`
- `posthack_access = false`
- `new_capture = false`
- `paid_services_or_data = false`
- `exchange_network_calls = 0`
- `main_branch_modified = false`

No exchange endpoint was called. No new data was captured and no paid service was used. The protected `main` branch remains untouched; all M11 work and this decision record remain isolated to `research/nobitex-hf-strategy`.

## 8. Final disposition

**M11 BTCUSDT 1h Bollinger/RSI/ADX Mean Reversion: CLOSED — NO-GO.**

The candidate failed all three economic gates at both registered costs. This path did not establish an accepted economic edge. No Champion, paper authorization or live trading permission is created by a successful CI or successful execution workflow.
