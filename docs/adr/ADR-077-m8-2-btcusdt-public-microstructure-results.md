# ADR-077: M8.2 BTCUSDT public microstructure study

**Date:** 2026-11-29
**Status:** ACCEPTED / NO-GO
**Soak ID:** 46123643705
**Capture source commit:** 4ceb9518fc24bec3e00c490a47fb3788954f88ec
**Market:** BTCUSDT, public Nobitex Spot feeds only

## Decision

NO-GO: no feature has a statistically significant correlation after the joint 12-test Bonferroni correction.

**ریزساختار بازار در این سطح داده، لبه قابل اثباتی ندارد.**

## Capture and integrity

- Segments: 14 / 14
- Requested capture per segment: 110 minutes
- Target start-to-start cadence: 120 minutes
- Actual captured data: 1540.935 minutes
- Wall-clock interval: 2026-11-28T08:03:59.443+00:00 to 2026-11-29T11:54:56.744+00:00
- Order-book records: 125336
- Trade records: 6427
- Gap records including scheduled inter-segment intervals: 30
- Inter-segment gaps: 13
- Merged orderbook SHA-256: 0f56beba505510b2c4b42edaf0d2cd97f931141b7867426d5a1b559aa15cc5cf
- Merged trades SHA-256: 782f2ec92b98e052a8d937f93ecca9d4d362693aa50564bc07aeb9f2b337e62c
- Merged gaps SHA-256: c939265139073ef0750da61540e5b53063774e9dcd87cfab31adaa1c1ab9b575
- Aggregate manifest SHA-256: 994fbd07a2ea4abe9ec7d3e4839248cb0eb482c24c6f8355cfb8a5be5b55c581
- Analysis archive SHA-256: 820cc9f2eb57c6f97ed45bf786e1d9dc39e81eac962fc57f6bc65fc586138435

## Method

- Forward targets: 5-minute and 15-minute log-mid returns in basis points.
- OBI: normalized imbalance between top-five bid and ask depth.
- Microprice deviation: queue-size-weighted microprice minus bid/ask midpoint, in basis points.
- TFI: trailing 60-second signed-volume imbalance computed from public WebSocket trade rows with type buy/sell.
- Sampling: non-overlapping UTC epoch grid. Stale feature snapshots, future-snapshot lag and windows crossing explicit gaps are excluded.
- Multiple testing: joint Bonferroni correction across 12 tests (3 features × 2 horizons × Pearson/Spearman), family-wise alpha=0.05.

## Correlation results

| Horizon | Feature | N | Pearson r | Pearson raw p | Pearson adjusted p | Spearman rho | Spearman raw p | Spearman adjusted p |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 5m | obi_top5 | 277 | 0.009580890094973296 | 0.8738734381292417 | 1.0 | -0.02525496333711459 | 0.6755871485966054 | 1.0 |
| 5m | microprice_edge_bps | 277 | 0.0825117760657126 | 0.1708755870616856 | 1.0 | 0.1388080086407992 | 0.02083411712877247 | 0.2500094055452696 |
| 5m | trade_flow_imbalance_60s | 277 | -0.03780776648855839 | 0.5309049096488285 | 1.0 | 0.009444625458077092 | 0.8756526592276025 | 1.0 |
| 15m | obi_top5 | 80 | 0.014837638040826998 | 0.8960677366870187 | 1.0 | -0.04210032817627754 | 0.7107903712070169 | 1.0 |
| 15m | microprice_edge_bps | 80 | 0.13479897751670536 | 0.23320117238463212 | 1.0 | 0.1780590717299578 | 0.11406118184514291 | 1.0 |
| 15m | trade_flow_imbalance_60s | 80 | 0.059903023192441354 | 0.5976167875785594 | 1.0 | -0.02818908022304499 | 0.803970427186153 | 1.0 |

## TFI semantics limitation

The official public trade schema documents type as buy or sell but does not explicitly define that field as aggressor/taker side. TFI is therefore a side-based proxy, not a verified aggressor-flow measure. REST seed rows are excluded because the public feed does not supply a stable trade identifier for safe deduplication. Trailing windows with no observed volume are encoded as neutral zero.

## Statistical and operational limitations

- Bonferroni correction controls the 12 stated tests but does not remove serial dependence; effective sample size may be lower than raw N.
- Significant correlation does not prove causality, tradability, or post-cost profitability.
- The capture is discontinuous by design: exact gaps are preserved in gaps.csv and any target window crossing a gap is excluded.
- No Holdout or Post-Hack data was read. No private API, Paper order or real order was used.
- Champion=null; order_permission=false; trading_authorization=NO-GO.

## Official data references

- https://apidocs.nobitex.ir/
- https://github.com/nobitex/docs-api/blob/master/source/includes/_market_data.md
- https://github.com/nobitex/docs-api/blob/master/source/includes/_websocket.md

## Next step

Close M8 with NO-GO. No further microstructure strategy development is supported by this dataset.
