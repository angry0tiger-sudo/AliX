# ADR-084: M10 Donchian + ATR Regime Economic Evaluation — NO-GO

**Date:** 2026-12-07  
**Status:** COMPLETED / ECONOMIC_NO_GO / CANDIDATE_CLOSED  
**Branch:** `research/nobitex-hf-strategy`  
**Trial ID:** `M10-DONCHIAN-REGIME-BTCUSDT-4H-01`  
**Preregistration:** [ADR-083](ADR-083-m10-donchian-regime-preregistration.md)  
**Configuration:** `config/m10/donchian_regime_preregistration.json`

## 1. Decision

The preregistered M10 candidate **failed its economic acceptance gates**. The exact candidate `M10-DONCHIAN-REGIME-BTCUSDT-4H-01` is closed as **NO-GO**. No Champion is promoted.

The workflow and the standard CI both completed successfully on the same commit, so the implementation, tests and registered evaluation executed successfully. That engineering success must not be confused with economic acceptance.

The 50 bps scenario passed NetPF by a narrow margin, but failed both the minimum trade-count and maximum drawdown gates. The 90 bps scenario failed all three economic gates. Therefore the owner-defined requirement that all gates pass at both costs was not met.

No post-result parameter change, timeframe change, cost relaxation, threshold adjustment or candidate relabeling is authorized under this trial. The tested M10 path is closed.

## 2. Frozen protocol and provenance

The evaluation used the exact preregistered configuration and fixed candidate:

- **Venue / market:** Nobitex Spot BTCUSDT, long-only, unlevered, one fully funded position at a time.
- **Timeframe:** 4h.
- **Entry:** closed-bar close strictly above the highest high of the previous 20 completed 4h bars, with Wilder ATR(14) strictly greater than the trailing SMA(50) of ATR(14); enter at the following 4h open.
- **Exit:** closed-bar close strictly below the lowest low of the previous 10 completed 4h bars; exit at the following 4h open.
- **Risk geometry:** stop at 2 × ATR(14) and target at 4 × ATR(14), using ATR(14) from the signal bar. If both barriers are touched in the same OHLC bar, stop loss is resolved first. Gap-through exits are filled at the bar open.
- **Walk-forward:** first 20% of observations reserved as warm-up; remaining 80% divided into four equal, contiguous chronological OOS folds. Each fold begins flat and liquidates any open position at its final close.
- **Costs:** 50 bps and 90 bps round trip, applied as 25 bps and 45 bps respectively on each side.

### Source data

- CSV: `data/nobitex/prehack/nobitex-btcusdt-1h.csv`
- Manifest: `data/nobitex/prehack/nobitex-btcusdt-1h.manifest.json`
- Source CSV SHA-256: `0aa13607d1da68c4720919f233635bb33d34048e5bd67d3ecc2ce9bb7c2b462e`
- Source manifest SHA-256: `b50fea25f30d282c2eafcb262751367e11d6490eda0d463de5926b660eaf1a26`
- Preregistration SHA-256: `2511818b7edbc6c635fc98abbcdc611fb497f1c032787c4f53911edc4b0445fd`
- Data scope: existing public Nobitex pre-hack BTCUSDT historical OHLCV only, 31,801 hourly rows from 2021-10-31 20:30:00 UTC through 2025-06-17 20:30:00 UTC.
- Transformation: 7,950 non-overlapping 4h bars, with the final incomplete source tail dropped; no gap filling, interpolation or forward fill.
- OOS volume: 6,360 bars across four equal folds after the 1,590-bar warm-up.

No new capture or market-data request was made. No other exchange data, private endpoint, Holdout or Post-hack data was read. The historical OHLCV dataset is not account order/fill truth and ends in June 2025.

## 3. Aggregate economic results

Initial simulated NAV was 1,000 USDT. NetPF is aggregate positive net trade PnL divided by the absolute aggregate negative net trade PnL. MaxDD is peak-to-trough drawdown on mark-to-market equity after entry and exit costs. Trades counts completed OOS trades, including fold-end liquidations.

| Metric | 50 bps round trip | 90 bps round trip |
|---|---:|---:|
| NetPF | **1.1061709801** | **0.9001854039** |
| MaxDD | **30.9078797183%** | **39.8144702328%** |
| Completed OOS trades | **92** | **92** |
| Stable folds | **3/4** | **1/4** |
| Net PnL | **+195.6244 USDT** | **−172.4916 USDT** |
| Final NAV | **1,195.6244 USDT** | **827.5084 USDT** |
| NetPF ≥ 1.10 | PASS | FAIL |
| Trades ≥ 100 | FAIL | FAIL |
| MaxDD ≤ 15% | FAIL | FAIL |
| Scenario verdict | **NO-GO** | **NO-GO** |

**50 bps interpretation:** NetPF of 1.1062 is only marginally above the registered threshold. The strategy produced 92 trades, eight below the minimum, and 30.91% MaxDD, more than twice the permitted ceiling. The positive ending NAV does not compensate for those hard-gate failures.

**90 bps interpretation:** NetPF fell below 1.0, final NAV fell below the initial NAV, MaxDD rose to 39.81%, and trade count remained below 100. All three gates failed.

The Stable Folds count is diagnostic only under ADR-083 and is not an additional acceptance gate. The 50 bps result had three stable folds, but its fourth fold lost 243.86 USDT with a fold NetPF of 0.6237. The 90 bps result had only one stable fold.

## 4. Fold-level results

### 4.1 Cost scenario: 50 bps round trip

| Fold | OOS window (UTC) | Trades | Fold NetPF | Fold MaxDD | Net PnL (USDT) | Stable |
|---|---|---:|---:|---:|---:|---|
| F1 | 2022-07-24 00:30 — 2023-04-14 20:30 | 21 | 2.2783 | 10.48% | +311.23 | Yes |
| F2 | 2023-04-15 00:30 — 2024-01-04 20:30 | 27 | 1.1005 | 17.33% | +52.62 | Yes |
| F3 | 2024-01-05 00:30 — 2024-09-25 20:30 | 21 | 1.1769 | 20.97% | +75.64 | Yes |
| F4 | 2024-09-26 00:30 — 2025-06-17 20:30 | 23 | 0.6237 | 27.34% | −243.86 | No |

### 4.2 Cost scenario: 90 bps round trip

| Fold | OOS window (UTC) | Trades | Fold NetPF | Fold MaxDD | Net PnL (USDT) | Stable |
|---|---|---:|---:|---:|---:|---|
| F1 | 2022-07-24 00:30 — 2023-04-14 20:30 | 21 | 1.7504 | 11.94% | +205.58 | Yes |
| F2 | 2023-04-15 00:30 — 2024-01-04 20:30 | 27 | 0.8477 | 19.77% | −79.99 | No |
| F3 | 2024-01-05 00:30 — 2024-09-25 20:30 | 21 | 0.9156 | 24.07% | −33.29 | No |
| F4 | 2024-09-26 00:30 — 2025-06-17 20:30 | 23 | 0.5047 | 31.99% | −264.78 | No |

## 5. Acceptance determination

The owner-defined acceptance rule required all three economic gates to pass independently in both cost scenarios:

1. NetPF ≥ 1.10.
2. At least 100 completed OOS trades.
3. MaxDD ≤ 15%.

The candidate did not meet this rule. The 50 bps case passed only NetPF and the 90 bps case passed none. Overall result:

`overall_verdict = NO_GO`  
`candidate_qualification = ECONOMIC_GATES_NOT_PASSED`

The first economic edge has **not** been established. M10 is explicitly closed for this exact configuration and data scope.

## 6. Workflow and artifact evidence

- Standard CI: [Run 47819418497](https://github.com/angry0tiger-sudo/AliX/actions/runs/47819418497) — SUCCESS.
- M10 economic evaluation: [Run 47819418697](https://github.com/angry0tiger-sudo/AliX/actions/runs/47819418697) — SUCCESS.
- Evaluated commit: `ac883b59d026c0274721935c09332321cb69a9c7`.
- Artifact ID: `16059572612`.
- Artifact name: `alix-m10-donchian-regime-47819418697`.
- Artifact digest: `sha256:b87b515ce895d0e0dae3ccb1d0c2f0466270650617c6a29c26e7d1e240aa3170`.
- Report file: `m10_donchian_regime_report.json`.
- Report schema: `alix.m10.donchian-regime-evaluation.v1`.

The synthetic-only M10 correctness tests passed before the historical replay. The successful workflow status confirms the registered program completed; the report above is the economic evidence and its verdict is NO-GO.

## 7. Limitations

- This is a historical bar replay, not an account-level order/fill simulation. OHLCV cannot reveal the intrabar path; simultaneous stop/target touches were resolved conservatively in favour of the stop.
- The 50/90 bps round-trip costs are registered stress assumptions, not verified account-level realized execution costs.
- The source dataset ends on 2025-06-17 and cannot establish current live performance.
- Stable-fold count is descriptive and cannot override aggregate acceptance failures.
- This result closes only the exact M10 candidate defined by ADR-083. It does not prove that every Donchian strategy, timeframe or volatility filter is impossible; any different hypothesis would require a new preregistration before any new evaluation.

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

The protected `main` branch remains untouched. M10 work and this decision record remain isolated to `research/nobitex-hf-strategy`.

## 9. Final disposition

**M10 Donchian + ATR Regime: CLOSED — NO-GO.**

The economic gates were not met at either registered cost. No parameter tuning or threshold relaxation is permitted under this trial. No Champion or trading authorization is created by a successful CI or successful execution workflow.
