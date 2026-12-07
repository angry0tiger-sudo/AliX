# ADR-090: M12 BTCUSDT 4h Donchian + Mean-Reversion Ensemble — Economic Results and NO-GO Closure

**Date:** 2026-12-07  
**Status:** CLOSED / NO-GO — ECONOMIC GATES NOT PASSED  
**Branch:** research/nobitex-hf-strategy  
**Trial ID:** M12-ENSEMBLE-DONCHIAN-MEANREVERSION-BTCUSDT-4H-01  
**Preregistration:** config/m12/ensemble_strategies_preregistration.json  
**Preregistration SHA-256:** 6286232ddc4371bc547b8890021398941e6f25ebf7f65644c1bcf97d0c3d4b48  
**Evaluated code SHA:** 39126dd74bf3a91f2a105984a453410641b014bf  
**Standard CI run:** 47843221529 — SUCCESS  
**Evaluation run:** 47843221133 — SUCCESS  
**Evaluation artifact:** alix-m12-ensemble-47843221133 (ID 16070558184)  
**Artifact digest:** sha256:8e14f08c2032e9edf97fe1cc13cb206e89550178db3f77f412dfe17e02ed92f6  
**Report JSON SHA-256:** ed7b51e0c5f0ef6ccdeeba2df8aa18cc5a73eda91712da0f2d670c8a6dabe489

## 1. Decision

The preregistered M12 Donchian + Mean-Reversion ensemble is CLOSED as NO-GO. It did not meet any of the three economic acceptance gates at either registered round-trip cost.

The economic result is distinct from engineering execution status: Standard CI and the M12 evaluation workflow both completed successfully on the exact evaluated commit, but successful software execution does not constitute strategy acceptance.

M12 does not reopen M10, M10.1 or M11. No Champion is promoted. This exact M12 trial must not be tuned or re-labelled after observing these results.

## 2. Registered hypothesis executed

This evaluation used the exact locked M12 contract from ADR-089 and its configuration:

- Trend component: Donchian breakout period 20, close strictly above the prior 20 completed 4h highs, gated by Wilder ATR(14) strictly greater than trailing SMA50 of ATR(14).
- Mean-reversion component: Bollinger Bands period 20, 2 population standard deviations (ddof=0), Wilder RSI(14), and ADX(14) strictly below 25; entry requires the candle low to touch or cross the lower band and RSI strictly below 30.
- Ensemble resolution: a single BUY vote allocates one 50% NAV unit; simultaneous BUY votes allocate two units (100% NAV); Donchian bearish 10-bar exit-channel signal opposing a mean-reversion BUY produces no entry. No short position is opened.
- Shared risk: stop at entry minus 2 × signal-bar ATR(14), target at entry plus 3 × signal-bar ATR(14), adverse-first stop handling if both barriers are touched, and module exits at the next 4h open.
- Long-only spot, leverage 1, one composite position at a time, no pyramiding.

The M11 indicator rules were recalculated on the M12 4h candle series. M11's failed 1h signals were not used as M12 input.

## 3. Data integrity and evaluation scope

Only the existing public pre-hack Nobitex BTCUSDT OHLCV source was used:

- CSV: data/nobitex/prehack/nobitex-btcusdt-1h.csv
- Manifest: data/nobitex/prehack/nobitex-btcusdt-1h.manifest.json
- CSV SHA-256: 0aa13607d1da68c4720919f233635bb33d34048e5bd67d3ecc2ce9bb7c2b462e
- Manifest SHA-256: b50fea25f30d282c2eafcb262751367e11d6490eda0d463de5926b660eaf1a26
- Source rows: 31,801 native 1h bars, from 2021-10-31T20:30:00Z to 2025-06-17T20:30:00Z.
- Transformation: four consecutive non-overlapping 1h rows per 4h candle, anchored at the first source row; open first, high maximum, low minimum, close last, volume sum; output timestamp is the final source timestamp plus one hour.
- The incomplete final group is dropped. No gap repair, interpolation, forward-fill or additional data capture is performed.
- Result: 7,950 complete 4h candles; 1,590 initial warm-up rows; 6,360 OOS rows divided into four contiguous chronological folds.

The data is public historical OHLCV, not account order or fill truth. Its endpoint is June 17, 2025, and it cannot establish current live performance.

## 4. Aggregate economic results

Initial NAV was 1,000 USDT. The two inclusive round-trip cost scenarios were 50 bps (25 bps per side) and 90 bps (45 bps per side). Results below are taken directly from the uploaded M12 workflow report.

| Metric | 50 bps round trip | 90 bps round trip | Acceptance gate |
|---|---:|---:|---:|
| NetPF | 0.8431204468 | 0.6464754673 | >= 1.10 |
| MaxDD | 17.8710223639% | 28.4819677912% | <= 15% |
| Completed trades | 98 | 98 | >= 100 |
| Net PnL | -117.650765 USDT | -274.358713 USDT | Informational |
| Final NAV | 882.349235 USDT | 725.641287 USDT | Informational |
| Stable folds | 2 / 4 | 0 / 4 | Diagnostic only |
| Scenario verdict | NO-GO | NO-GO | All three gates required |

All three economic gates failed in each cost scenario:
- NetPF was below 1.10 at 50 and 90 bps.
- Completed trades were 98, two below the minimum of 100, at both costs.
- MaxDD exceeded 15% at both costs.

The higher cost scenario materially worsened both NetPF and drawdown. It also left the candidate with a lower terminal NAV.

## 5. Walk-forward fold results

### 50 bps round-trip cost

| Fold | OOS window (UTC) | Trades | NetPF | MaxDD | Net PnL (USDT) | Ending NAV (USDT) | Stable |
|---|---|---:|---:|---:|---:|---:|---|
| F1 | 2022-07-24 00:30 to 2023-04-14 20:30 | 22 | 0.995446 | 7.735629% | -0.805684 | 999.194316 | No |
| F2 | 2023-04-15 00:30 to 2024-01-04 20:30 | 28 | 1.036180 | 7.771720% | +6.692184 | 1005.886500 | Yes |
| F3 | 2024-01-05 00:30 to 2024-09-25 20:30 | 21 | 1.054707 | 7.631447% | +7.122827 | 1013.009327 | Yes |
| F4 | 2024-09-26 00:30 to 2025-06-17 20:30 | 27 | 0.493270 | 17.261842% | -130.660093 | 882.349235 | No |

Stable folds: F2 and F3 only (2/4). Although both were modestly positive, their fold NetPF values were only 1.0362 and 1.0547, and they did not offset the loss in F4.

### 90 bps round-trip cost

| Fold | OOS window (UTC) | Trades | NetPF | MaxDD | Net PnL (USDT) | Ending NAV (USDT) | Stable |
|---|---|---:|---:|---:|---:|---:|---|
| F1 | 2022-07-24 00:30 to 2023-04-14 20:30 | 22 | 0.776409 | 9.726584% | -43.766991 | 956.233009 | No |
| F2 | 2023-04-15 00:30 to 2024-01-04 20:30 | 28 | 0.767639 | 9.219418% | -45.978610 | 910.254399 | No |
| F3 | 2024-01-05 00:30 to 2024-09-25 20:30 | 21 | 0.768984 | 9.444196% | -31.230661 | 879.023738 | No |
| F4 | 2024-09-26 00:30 to 2025-06-17 20:30 | 27 | 0.379664 | 20.153906% | -153.382451 | 725.641287 | No |

Stable folds: none (0/4). Every fold was net negative at 90 bps.

Stable fold means at least 20 trades, positive net PnL and fold NetPF greater than 1. This is diagnostic only and is not an additional Owner acceptance gate.

## 6. Interpretation and limitations

The ensemble did not demonstrate an acceptable post-cost edge on the registered dataset. At 50 bps, the aggregate was negative despite two mildly positive middle folds; the final fold's loss dominated. At 90 bps, every fold was negative. The trade count also failed the minimum in both scenarios.

This result does not prove that Donchian and mean-reversion strategies can never complement each other. It does establish that this exact preregistered M12 specification did not pass the specified historical economic gates. No claim of diversification, statistical independence or out-of-sample profitability is justified by these results.

The replay uses OHLCV bars and cannot reveal the true intrabar price path. Gap barriers are filled at the bar open, and stop is prioritized when both stop and target are touched within the same candle. The cost levels are fixed stress assumptions rather than verified account-level realized fees or slippage. These limitations do not change the registered gate verdict.

## 7. CI and workflow evidence

- Standard CI run 47843221529 completed SUCCESS on commit 39126dd74bf3a91f2a105984a453410641b014bf.
- All required Standard CI jobs completed successfully: quality (including strict Mypy, Ruff, security, dependency, architecture, complexity, mock-only unit tests, synthetic E2E and safety checks), PostgreSQL integration, Freqtrade runtime smoke, and Four-Arm bare-environment preflight. Unrelated real-data research and diagnostic jobs were skipped.
- M12 evaluation run 47843221133 completed SUCCESS on the exact same commit SHA. The workflow verified the Standard CI result for that exact SHA before evaluating the locked historical input.
- Evaluation artifact ID: 16070558184; name: alix-m12-ensemble-47843221133; artifact digest: sha256:8e14f08c2032e9edf97fe1cc13cb206e89550178db3f77f412dfe17e02ed92f6.
- Extracted report JSON SHA-256: ed7b51e0c5f0ef6ccdeeba2df8aa18cc5a73eda91712da0f2d670c8a6dabe489.

## 8. Governance and safety state

The report confirms the following state:

- Champion = null
- order_permission = false
- trading_authorization = NO-GO
- private_api_calls = 0
- paper_orders = 0
- real_order_attempts = 0
- holdout_access = false
- posthack_access = false
- new_capture = false
- paid_services_or_data = false
- exchange_network_calls = 0
- main_branch_modified = false

No exchange order was submitted. No new market data was captured. No Holdout or Post-hack data was accessed. All M12 changes remained on research/nobitex-hf-strategy.

## 9. Consequence

M12 is closed as NO-GO. The exact candidate must not be reopened through threshold adjustment, cost relaxation, fold selection or retrospective rule changes. Any future ensemble experiment requires a new trial identity, separate preregistration and a fresh untouched evaluation protocol.

ADR-089 remains the historical record of the locked hypothesis; this ADR-090 is the economic closure record. No Champion is accepted and no trading authorization is granted.
