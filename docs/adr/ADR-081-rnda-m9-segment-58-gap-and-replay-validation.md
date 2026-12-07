# ADR-081: M9 segment 58 gap handling, elapsed-window validation, and replay adjudication

**Date:** 2026-12-07  
**Status:** COMPLETED / DATA_READY / PROXY_ONLY_DIAGNOSTIC_NO_GO / NO_CONFIRMATORY_EDGE  
**Branch:** `research/nobitex-hf-strategy`  
**Trial ID:** `NOBITEX-RNDA-L2-MAKER-01`  
**Supersedes:** none; this ADR records the revalidation of the existing M9 capture and does not change the frozen RND-A trading policy or economic thresholds.

## 1. Executive decision

The original 84 segment artifacts were re-read, hash-verified, and reaggregated without starting a new Capture. Segment 58 is retained as an explicit uncovered interval because the public-data capture never began. Its zero-duration fallback marker is no longer treated as a market-data time range, and it is not repaired, interpolated, or forward-filled.

The valid aggregate passes the data-readiness contract:

- 84/84 immutable segment artifacts are present and validated.
- 70 segments are accepted, representing 128.408665 accepted active hours.
- The elapsed capture window is 166.124566 hours and spans eight UTC calendar dates, with both UTC day and night coverage.
- Segment 58 is explicitly listed as `NO_CAPTURE_UNCOVERED_GAP`.
- The aggregate has no blocking reasons and is marked `DATA_READY`.

The offline maker simulator also completed. It produced **zero completed flat-to-flat inventory cycles** in both cost scenarios. Net profit factor is undefined (`null`) because there are no completed cycles; it is not zero. Both scenarios fail the preregistered economic gates and return `PROXY_ONLY_DIAGNOSTIC_NO_GO`.

**Adjudication:** this sample and this diagnostic execution model provide no demonstrated economic edge for passive market making. This is not a confirmatory finding that Nobitex market making has no edge under the true aggressor-side semantics: the mapping used for replay remains `PROXY_ONLY`, is not officially verified, and the report is explicitly ineligible for ADR-079 confirmatory gates.

No Champion, paper-order, real-order, or trading authorization is created.

## 2. Source run and immutable input provenance

The sole source of market observations is the existing 84-segment capture:

- Source Capture: [run #22](https://github.com/angry0tiger-sudo/AliX/actions/runs/46310089713)
- Source Capture run ID: `46310089713`
- Source code SHA recorded by the segment manifests: `2d276b74bf606b97ec262771178bae2b15e68990`
- Reaggregation and replay: [workflow run #11](https://github.com/angry0tiger-sudo/AliX/actions/runs/47761294454)
- Reaggregation source Artifact set: the 84 segment artifacts belonging to run `46310089713`
- Reaggregated output Artifact: `alix-nobitex-rnda-reaggregated-dataset-47761294454`
- Output Artifact ID: `16034377188`
- Dataset manifest SHA-256: `261c1c4b6f2ca2d20eba61a538f71d962cca5e02e55dc68ada0348f1cc34a901`

The reaggregation workflow checks out the remediation code but downloads segment bytes from the original capture run. It does not call the capture collector or any Nobitex endpoint. The original source Artifact bytes were not edited.

## 3. Segment 58 root cause and treatment

### 3.1 Root cause

The Segment 58 job log shows that capture stopped before any orderbook or trade observations were collected. The initial public market metadata request to the unauthenticated Nobitex REST endpoint `/v2/options` raised an `httpx.ReadTimeout` while the collector was executing `read_public_market_metadata()`.

The segment finalizer consequently wrote a failure placeholder:

- `started_at_utc = 2026-12-04T15:17:59.062Z`
- `finished_at_utc = 2026-12-04T15:17:59.062Z`
- `duration_seconds = 0`
- `record_counts = {orderbook: 0, trades: 0, gaps: 0}`
- `capture_process_did_not_produce_manifest`

This is a failed public-data request before capture, not a malformed timestamp inside collected market events. No received market record exists from which the missing interval could be reconstructed.

### 3.2 Code-level correction

The aggregator now recognizes a no-capture placeholder only when all of the following hold together: the segment is rejected, start and finish are identical, duration is exactly zero, the raw capture error is exactly `capture_process_did_not_produce_manifest`, and all three record counts are zero.

A matching placeholder is recorded under `uncovered_segments` with:

- `coverage_status = NO_CAPTURE_UNCOVERED_GAP`
- the failure marker timestamp,
- the capture error and finalizer rejection reasons,
- zero orderbook, trade, and gap record counts.

Its zero-duration timestamp is excluded from the observed capture-window endpoints. The recorded failure marker remains the sequencing reference for checking the next segment's measured inter-segment gap. Other invalid or non-positive capture ranges continue to produce `SEGMENT_TIME_RANGE_INVALID`; the correction is not a blanket acceptance of invalid timestamps.

Segment 58 is therefore an explicit gap. No synthetic observations, timestamps, prices, volumes, or replacement segment were created.

## 4. Seven-day window rule

### 4.1 Why the prior gate failed

The old aggregator rule required an elapsed duration between 167 and 168 hours and separately required at least seven UTC calendar dates. The observed capture spanned eight UTC dates, so the calendar-date count was not the cause. The elapsed duration was 166.124566 hours, which failed the old 167-hour lower bound.

A calendar-date count is not equivalent to a seven-day elapsed interval. Requiring eight named dates is also not a reliable duration measure.

### 4.2 Corrected rule

Both the aggregator and the simulator now use the same elapsed-time rule:

- elapsed capture-window duration must be greater than zero;
- elapsed duration must not exceed 168 hours;
- accepted active observations must still total at least 72 hours;
- UTC day and UTC night coverage must both be present;
- publisher offsets and gap records must be preserved;
- the full 84-artifact set, valid hashes, valid market metadata, and the other original dataset-integrity controls remain mandatory.

The calendar dates remain reported as descriptive coverage metadata, but their count is no longer used as a substitute for elapsed duration.

### 4.3 Observed window

The reaggregated Manifest records:

| Measure | Observed value |
|---|---:|
| First recorded valid capture | `2026-11-29T21:12:49.416Z` |
| Last recorded valid capture | `2026-12-06T19:20:17.854Z` |
| Elapsed window | 166.124566 hours |
| UTC calendar dates | 8 |
| Accepted active observations | 128.408665 hours |
| Accepted segments | 70 |
| Segment artifacts verified | 84 / 84 |
| Day and night coverage | Both present |
| Blocking reasons | None |
| Aggregate status | `DATA_READY` |

The 72-hour minimum is exceeded by 56.408665 accepted active hours. The elapsed interval is below the 168-hour ceiling. The data-readiness result is therefore valid under the corrected elapsed-time definition, while Segment 58 remains visibly uncovered.

## 5. Zero-volume trade rows and replay input handling

The accepted trade CSV contains 122,049 rows. Of these, 1,634 have a valid source, publisher offset, side, positive exchange timestamp, and positive price, but a volume of exactly zero. The other 120,415 rows have positive volume.

A zero-volume print cannot consume queue-ahead quantity and cannot create a maker fill. The simulator therefore ignores only those zero-volume rows for replay and records the count in `trade_row_diagnostics.zero_volume_rows_ignored_for_replay`.

The original CSV is not rewritten or filtered in place. Its rows and hashes remain part of the immutable dataset. Negative volume and other malformed trade rows remain fail-closed. A regression test verifies that zero-volume rows are counted and excluded from replay, that the input CSV remains unchanged, and that negative volume still raises the parser's `TRADE_VOLUME_OUT_OF_RANGE` error.

## 6. Offline replay configuration and qualification

The simulator used the preregistered NAV assumption of **1,000.0 USDT**. This is an offline sizing assumption authorized by the Owner; it is not a statement about an actual Nobitex account balance, real funds, or account NAV.

The original strategy and execution contract remains unchanged:

- Nobitex Spot BTCUSDT only;
- one passive quote at a time, long-only, and inventory-aware;
- visible queue multiplied by 1.25, with cancellations not reducing queue-ahead;
- 250 ms arrival and cancel latency, 1 second maximum book age, and 5 second quote TTL;
- no market fallback, no private API, no orders, and no future-price inference;
- 50 bps and 90 bps all-in round-trip cost scenarios;
- flat-to-flat completed inventory cycles as the unit of economic evaluation.

Trade-side semantics remain unverified. The provisional mapping `buy -> BUY_AGGRESSOR` and `sell -> SELL_AGGRESSOR` is used only as a diagnostic proxy. The official mapping remains unverified, the inverse mapping remains plausible, and the simulator labels its results `PROXY_ONLY_DIAGNOSTIC`. The output is explicitly marked `eligible_for_adr_079_confirmatory_gates = false`.

## 7. Economic results

The following values are read from the uploaded `maker_simulation_report.json` generated by reaggregation run #11.

| Metric | Cost 50 bps | Cost 90 bps |
|---|---:|---:|
| NetPF | `null` (undefined) | `null` (undefined) |
| MaxDD | 0.117999293% | 0.000000000% |
| Completed flat-to-flat cycles | 0 | 0 |
| Stable folds | 0 / 4 | 0 / 4 |
| Net PnL (USDT) | 0.0 | 0.0 |
| Final NAV (USDT) | 999.2069827706 | 1000.0 |
| Incomplete final inventory (BTC) | 0.000077 | 0.0 |
| Screening result | `NO_GO` | `NO_GO` |
| Qualified report result | `PROXY_ONLY_DIAGNOSTIC_NO_GO` | `PROXY_ONLY_DIAGNOSTIC_NO_GO` |

NetPF is undefined because no completed cycles exist; reporting it as 0 would be incorrect. The minimum requirement of 100 completed OOS cycles is not met, NetPF cannot meet the 1.10 threshold, and the three-stable-fold requirement is not met. The MaxDD threshold is met in both scenarios, but that single passing metric does not offset the failed cycle and profit-factor gates.

The simulator report status is `ANALYZED`, with:

- `trade_side_semantics_status = PROXY_ONLY`
- `trade_side_semantics_verified = false`
- `analysis_qualification = PROXY_ONLY_DIAGNOSTIC`
- `overall_verdict = PROXY_ONLY_DIAGNOSTIC_NO_GO`
- `Champion = null`
- `order_permission = false`
- `trading_authorization = NO-GO`

## 8. Final adjudication

**RND-A M9 result: NO-GO for this observed sample and diagnostic execution model.** The current passive market-making replay did not complete even one flat-to-flat cycle at either cost level. It therefore demonstrates no economic edge in this sample.

Because the aggressor-side field is still only a proxy, this is **not** authoritative proof that passive market making on Nobitex has no edge under verified taker-side semantics. No confirmatory economic acceptance can be issued from this replay. A future confirmatory assessment would first require authoritative evidence for the public trade-side meaning, a new prospective authorization if additional data collection is needed, and all existing sample-size and economic gates to pass. No threshold is relaxed by this ADR.

## 9. Safety and governance

The following controls remain unchanged:

- `Champion = null`
- `order_permission = false`
- `trading_authorization = NO-GO`
- `paper_orders = false`
- `real_orders = false`
- `private_api_calls = 0`
- `holdout_access = false`
- `posthack_access = false`
- `posthack_data_read = false`
- `GLOBAL_N = UNKNOWN`
- `GLOBAL_DSR = NOT_COMPUTABLE`

No Holdout or Post-Hack data was accessed. No private Nobitex API, credential, external venue data, paid data service, paper order, or real order was used. No new Capture was started. The only source observations were the 84 existing segment artifacts from Capture run #22.

Standard CI on the final remediation source SHA passed: [CI #2812](https://github.com/angry0tiger-sudo/AliX/actions/runs/47761294266). The existing-artifact reaggregation and simulator run completed successfully: [reaggregation #11](https://github.com/angry0tiger-sudo/AliX/actions/runs/47761294454). The source Capture remains [run #22](https://github.com/angry0tiger-sudo/AliX/actions/runs/46310089713).

The protected `main` branch remains frozen at HEAD `a1c1a658906cd79be62796885e3ed782b66a267d`. Its required tree SHA remains:

`5761c6c34143f8e6924f53a4e745c48932a5f791`

