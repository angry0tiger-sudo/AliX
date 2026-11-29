# ADR-078: M8.3 BTCUSDT microstructure economic backtest

**Date:** 2026-11-29
**Status:** ACCEPTED / NO-GO
**Source soak:** 46123643705
**Capture source commit:** 4ceb9518fc24bec3e00c490a47fb3788954f88ec
**Aggregate artifact run:** 46262355183
**Aggregate archive SHA-256:** 820cc9f2eb57c6f97ed45bf786e1d9dc39e81eac962fc57f6bc65fc586138435

## Decision

NO-GO: no tested configuration simultaneously met all three economic gates (NetPF >= 1.10, Trades >= 100, MaxDD <= 15%) at either round-trip cost.

**هیچ‌یک از ترکیب‌های OBI/Microprice هر سه دروازه اقتصادی را هم‌زمان پاس نکرد؛ در این نمونه لبه اقتصادی قابل اثبات نیست و مسیر M8 بسته می‌شود.**

## Dataset and integrity

- Source artifact: **alix-m8-2-btcusdt-46123643705-aggregate-analysis**
- Source segments: 14/14
- Captured order-book rows: 125336
- Actual captured duration: 1540.935 minutes
- Scheduled inter-segment gaps: 13
- Complete one-minute candles used: 1510
- Partial minute candles excluded: 27
- Minute bars are formed independently inside each source segment; no trade spans a segment boundary.

## Method

- Long-only; the feature is measured at the close of a one-minute candle.
- Candles use midpoint OHLC; entry and exit use the one-minute midpoint close.
- Features: top-five OBI and queue-weighted Microprice Deviation, using ADR-077 definitions.
- Thresholds: empirical nearest-rank p90 and p95 from only the first 20% of valid candles in chronological order.
- Evaluation: remaining 80%; no calibration candle is traded.
- Holding: exactly 5 or 15 one-minute intervals. Missing minute bars, segment boundaries and recorded order-book gaps invalidate a trade; gap bounds use epoch milliseconds when present and timezone-aware UTC timestamps otherwise.
- Positions do not overlap; a new entry is considered only after the previous exit.
- Costs: 50 and 90 bps round trip, deducted once from each mid-to-mid log return.
- NetPF: positive net trade returns divided by the absolute sum of negative net trade returns; the gate is inclusive at 1.10.
- MaxDD: peak-to-trough drawdown of compounded net trade equity.
- Economic PASS requires all three simultaneously: NetPF >= 1.10, Trades >= 100, and MaxDD <= 15%.
- Grid: 2 features × 2 percentiles × 2 holding periods × 2 cost assumptions = 16 configurations.

## Economic results

| Cost (bps RT) | Feature | Threshold | Hold (min) | Trades | NetPF | MaxDD | Net return (bps) | Economic gates |
|---:|---|---:|---:|---:|---:|---:|---:|---|
| 50 | obi_top5 | p90 | 5 | 24 | 0.000 | 9.680% | -1015.69 | NO |
| 90 | obi_top5 | p90 | 5 | 24 | 0.000 | 17.997% | -1975.69 | NO |
| 50 | obi_top5 | p90 | 15 | 17 | 0.005 | 7.831% | -812.70 | NO |
| 90 | obi_top5 | p90 | 15 | 17 | 0.000 | 13.930% | -1492.70 | NO |
| 50 | obi_top5 | p95 | 5 | 14 | 0.000 | 5.966% | -613.66 | NO |
| 90 | obi_top5 | p95 | 5 | 14 | 0.000 | 11.119% | -1173.66 | NO |
| 50 | obi_top5 | p95 | 15 | 9 | 0.011 | 3.502% | -355.61 | NO |
| 90 | obi_top5 | p95 | 15 | 9 | 0.000 | 6.935% | -715.61 | NO |
| 50 | microprice_edge_bps | p90 | 5 | 50 | 0.000 | 20.905% | -2339.34 | NO |
| 90 | microprice_edge_bps | p90 | 5 | 50 | 0.000 | 35.330% | -4339.34 | NO |
| 50 | microprice_edge_bps | p90 | 15 | 31 | 0.009 | 13.629% | -1461.07 | NO |
| 90 | microprice_edge_bps | p90 | 15 | 31 | 0.000 | 23.766% | -2701.07 | NO |
| 50 | microprice_edge_bps | p95 | 5 | 21 | 0.000 | 9.053% | -946.65 | NO |
| 90 | microprice_edge_bps | p95 | 5 | 21 | 0.000 | 16.427% | -1786.65 | NO |
| 50 | microprice_edge_bps | p95 | 15 | 13 | 0.025 | 5.178% | -530.24 | NO |
| 90 | microprice_edge_bps | p95 | 15 | 13 | 0.000 | 10.011% | -1050.24 | NO |

## Best configuration by cost

| Cost (bps RT) | Feature | Threshold | Hold (min) | Trades | NetPF | MaxDD | Verdict |
|---:|---|---:|---:|---:|---:|---:|---|
| 50 | microprice_edge_bps | p95 | 15 | 13 | 0.025 | 5.178% | NO |
| 90 | microprice_edge_bps | p90 | 5 | 50 | 0.000 | 35.330% | NO |

## Limitations

- This is a chronological calibration/evaluation split within the public M8.2 capture, not an independent reserved Holdout.
- The sample contains 14 discontinuous segments; cross-gap and incomplete holding windows are rejected.
- Prices are midpoint marks. The stated round-trip cost is the only execution-cost deduction; market impact, queue position and extra latency are not independently estimated.
- Selecting from 16 configurations can overfit this short observation window. A PASS is evidence only for this sample and requires separately preregistered validation.
- No fresh capture, Holdout/Post-Hack data, private API, model training, paper order or real order was used.

## Safety invariants

- Champion = null
- order_permission = false
- trading_authorization = NO-GO
- private_api_calls = 0
- real_order_attempts = 0
