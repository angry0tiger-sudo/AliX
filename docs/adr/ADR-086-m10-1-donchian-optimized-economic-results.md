# ADR-086: M10.1 Optimized Donchian + ATR Economic Evaluation — NO-GO

**Date:** 2026-12-07  
**Status:** COMPLETED / ECONOMIC_NO_GO / CANDIDATE_CLOSED  
**Branch:** `research/nobitex-hf-strategy`  
**Trial ID:** `M10.1-DONCHIAN-OPTIMIZED-BTCUSDT-4H-01`  
**Preregistration:** [ADR-085](ADR-085-m10-1-donchian-optimized-preregistration.md)  
**Configuration:** `config/m10_1/donchian_regime_optimized_preregistration.json`  
**Evaluated commit:** `39f5a108abe714b93c57bb88c1cc24a1e8a654dd`

## 1. Final decision

The preregistered M10.1 candidate **failed its economic acceptance gates** and is closed as **NO-GO**. No Champion is promoted and no trading authorization is created.

The strategy generated 121 completed OOS trades in both cost scenarios, exceeding the minimum trade-count gate of 100. However, aggregate NetPF remained below 1.0 at both costs and maximum drawdown exceeded the 15% ceiling by a wide margin:

- At **50 bps**, NetPF was **0.9146** and MaxDD was **32.26%**.
- At **90 bps**, NetPF was **0.7135** and MaxDD was **48.24%**.

The increased signal frequency did not produce an accepted economic edge. Both cost scenarios failed the same two hard gates (NetPF and MaxDD). Therefore the Owner's pass policy was not met and this exact M10.1 path is closed.

A successful CI and completed historical evaluation confirm engineering execution only. They do not override the NO-GO economic result.

## 2. Frozen protocol and provenance

M10.1 was registered before implementation/evaluation with the following exact rule:

- **Venue / market:** Nobitex Spot BTCUSDT, long-only, leverage 1, one fully funded position at a time.
- **Timeframe:** 4h.
- **Entry:** closed-bar close strictly above the highest high of the prior 15 completed 4h bars, excluding the signal candle, and Wilder ATR(14) strictly greater than the trailing 50-value SMA of ATR(14); enter at the following 4h open.
- **Exit:** closed-bar close strictly below the lowest low of the prior 10 completed 4h bars; exit at the following 4h open.
- **Stop:** 1.5 × ATR(14) from the signal bar, measured from entry price.
- **Target:** 3.0 × ATR(14) from the signal bar, measured from entry price.
- **Intrabar handling:** gap-through barriers fill at the bar open; if stop and target are both touched in one OHLC bar, stop loss is resolved first.
- **Fold end:** force-liquidate at the final OOS bar close.
- **Position sizing:** unchanged from M10: 100% NAV fully funded spot exposure. M10.1 narrows the ATR stop/target distances; it does not introduce fractional NAV risk-budget sizing.

### Source data

- CSV: `data/nobitex/prehack/nobitex-btcusdt-1h.csv`
- Manifest: `data/nobitex/prehack/nobitex-btcusdt-1h.manifest.json`
- Source CSV SHA-256: `0aa13607d1da68c4720919f233635bb33d34048e5bd67d3ecc2ce9bb7c2b462e`
- Source manifest SHA-256: `b50fea25f30d282c2eafcb262751367e11d6490eda0d463de5926b660eaf1a26`
- Preregistration SHA-256: `12a7bda6b164719e6e75913b946b34cb5cf236310deabb862dc1b131b31a1be3`
- Scope: existing public Nobitex pre-hack BTCUSDT historical OHLCV only, 31,801 hourly rows from 2021-10-31 20:30:00 UTC through 2025-06-17 20:30:00 UTC.
- Transformation: 7,950 non-overlapping 4h bars; incomplete final source tail dropped; no gap filling, interpolation or forward fill.
- OOS volume: 6,360 bars across four equal, contiguous chronological folds after the 1,590-bar warm-up.

No new capture or market-data request was made. No other exchange data, private endpoint, Holdout or Post-hack data was read. The dataset is historical OHLCV, not account order/fill truth, and ends in June 2025.

## 3. Aggregate economic results

Initial simulated NAV was 1,000 USDT. NetPF is aggregate positive net trade PnL divided by the absolute aggregate negative net trade PnL. MaxDD is peak-to-trough drawdown on mark-to-market equity after entry and exit costs. Trades counts completed OOS trades, including fold-end liquidations.

| Metric | 50 bps round trip | 90 bps round trip |
|---|---:|---:|
| NetPF | **0.9146040568** | **0.7135153780** |
| MaxDD | **32.2612890705%** | **48.2400917680%** |
| Completed OOS trades | **121** | **121** |
| Stable folds | **1/4** | **0/4** |
| Net PnL | **−157.3520 USDT** | **−480.6681 USDT** |
| Final NAV | **842.6480 USDT** | **519.3319 USDT** |
| NetPF ≥ 1.10 | FAIL | FAIL |
| Trades ≥ 100 | PASS | PASS |
| MaxDD ≤ 15% | FAIL | FAIL |
| Scenario verdict | **NO-GO** | **NO-GO** |

**50 bps interpretation:** The trial passed only the trade-count gate. NetPF was below 1.0, final NAV was 842.65 USDT (a net loss of 157.35 USDT), and MaxDD reached 32.26%.

**90 bps interpretation:** The trial again passed only the trade-count gate. NetPF fell to 0.7135, final NAV fell to 519.33 USDT (a net loss of 480.67 USDT), and MaxDD reached 48.24%.

Stable Folds is diagnostic only and is not an additional acceptance gate. The 50 bps case had one stable fold; the 90 bps case had none.

## 4. Fold-level results

### 4.1 Cost scenario: 50 bps round trip

| Fold | OOS window (UTC) | Trades | Fold NetPF | Fold MaxDD | Net PnL (USDT) | Stable |
|---|---|---:|---:|---:|---:|---|
| F1 | 2022-07-24 00:30 — 2023-04-14 20:30 | 33 | 1.1441 | 17.40% | +69.76 | Yes |
| F2 | 2023-04-15 00:30 — 2024-01-04 20:30 | 32 | 0.9910 | 14.79% | −3.94 | No |
| F3 | 2024-01-05 00:30 — 2024-09-25 20:30 | 24 | 0.8337 | 20.49% | −63.02 | No |
| F4 | 2024-09-26 00:30 — 2025-06-17 20:30 | 32 | 0.7040 | 25.83% | −160.15 | No |

### 4.2 Cost scenario: 90 bps round trip

| Fold | OOS window (UTC) | Trades | Fold NetPF | Fold MaxDD | Net PnL (USDT) | Stable |
|---|---|---:|---:|---:|---:|---|
| F1 | 2022-07-24 00:30 — 2023-04-14 20:30 | 33 | 0.8806 | 22.99% | −62.53 | No |
| F2 | 2023-04-15 00:30 — 2024-01-04 20:30 | 32 | 0.7268 | 18.15% | −115.67 | No |
| F3 | 2024-01-05 00:30 — 2024-09-25 20:30 | 24 | 0.6297 | 24.37% | −119.37 | No |
| F4 | 2024-09-26 00:30 — 2025-06-17 20:30 | 32 | 0.5517 | 31.94% | −183.10 | No |

## 5. Comparison with M10 and interpretation

M10 produced 92 trades in each scenario. M10.1 produced 121, an increase of 29 trades (31.5%), so the shorter entry channel did increase historical trade frequency.

That frequency increase did not improve economic quality:

| Metric | M10 50 bps | M10.1 50 bps | M10 90 bps | M10.1 90 bps |
|---|---:|---:|---:|---:|
| NetPF | 1.1062 | 0.9146 | 0.9002 | 0.7135 |
| MaxDD | 30.91% | 32.26% | 39.81% | 48.24% |
| Trades | 92 | 121 | 92 | 121 |
| Stable folds | 3/4 | 1/4 | 1/4 | 0/4 |

M10.1 crossed the trade-count floor, but NetPF deteriorated and drawdown did not improve. The combined changes (entry channel 20→15, stop 2.0→1.5 ATR and target 4.0→3.0 ATR) were evaluated as one preregistered candidate. Because the three changes were bundled, this experiment does **not** isolate the causal contribution of each individual parameter. No post-result parameter change, sweep, cost relaxation or threshold adjustment is authorized.

The result closes the exact M10.1 candidate and this registered path. It does not prove that every Donchian strategy, timeframe or ATR regime filter is impossible; any fundamentally new research hypothesis would require separate authorization and preregistration. The M10 and M10.1 candidates themselves remain closed.

## 6. Acceptance determination

The registered acceptance rule required all three gates to pass independently in both cost scenarios:

1. NetPF ≥ 1.10.
2. At least 100 completed OOS trades.
3. MaxDD ≤ 15%.

Only the trade-count gate passed. Both scenarios failed NetPF and MaxDD. Final disposition:

`overall_verdict = NO_GO`  
`candidate_qualification = ECONOMIC_GATES_NOT_PASSED`

The first economic edge has **not** been established.

## 7. Workflow and artifact evidence

- Standard CI: [Run 47824567464](https://github.com/angry0tiger-sudo/AliX/actions/runs/47824567464) — SUCCESS on the exact evaluated SHA.
- M10.1 evaluation: [Run 47824567546](https://github.com/angry0tiger-sudo/AliX/actions/runs/47824567546) — SUCCESS.
- Evaluated commit: `39f5a108abe714b93c57bb88c1cc24a1e8a654dd`.
- Preregistration SHA-256: `12a7bda6b164719e6e75913b946b34cb5cf236310deabb862dc1b131b31a1be3`.
- Artifact ID: `16061163885`.
- Artifact name: `alix-m10-1-donchian-optimized-47824567546`.
- Artifact digest: `sha256:42a8e7d9e317dd2204281c8ed6eb558f098b3c6a03fe24e561ba0d6f6746246c`.
- Report file: `m10_1_donchian_optimized_report.json`.
- Report SHA-256: `3e2fea4db88c66bde282d129f749027f263361f5c5e67d6f941ada3bae4059e2`.
- Report schema: `alix.m10_1.donchian-optimized-evaluation.v1`.

The synthetic-only correctness tests completed successfully before the historical replay. The workflow uploaded the report after replay. Workflow success is engineering evidence only; the economic verdict remains NO-GO.

## 8. Governance and safety

The report and workflow confirm:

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

The protected `main` branch remains untouched. M10.1 work and this decision record remain isolated to `research/nobitex-hf-strategy`.

## 9. Final disposition

**M10.1 Optimized Donchian + ATR Regime: CLOSED — NO-GO.**

The higher trade count did not deliver the registered net-profitability and drawdown requirements. No Champion, paper authorization or live trading permission is created by the successful CI or successful execution workflow.
