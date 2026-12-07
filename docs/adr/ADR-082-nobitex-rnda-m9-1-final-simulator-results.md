# ADR-082: M9.1 final passive maker replay and RND-A closure

**Date:** 2026-12-07  
**Status:** COMPLETED / PROXY_ONLY_DIAGNOSTIC_NO_GO / CURRENT RND-A PATH CLOSED  
**Branch:** `research/nobitex-hf-strategy`  
**Trial ID:** `NOBITEX-RNDA-L2-MAKER-01`  
**Supersedes:** none; this ADR records the final M9.1 replay on the existing M9 capture and closes the current RND-A candidate path without changing the frozen strategy preregistration or its gates.

## 1. Executive decision

The final offline passive-maker simulation was successfully run in GitHub Actions on the existing, immutable M9 capture artifacts. It used the explicitly owner-authorized, unverified diagnostic mapping:

- `buy -> BUY_AGGRESSOR`
- `sell -> SELL_AGGRESSOR`

The replay produced **zero completed flat-to-flat inventory cycles** at both preregistered all-in round-trip cost scenarios (50 bps and 90 bps). Net profit factor is therefore undefined (`null`), not zero. Stable folds were 0/4 for both scenarios. Both scenarios fail the preregistered economic screening gates.

**Decision: NO-GO. The current RND-A M9 passive-market-making path is closed for this dataset, this execution model, and this diagnostic replay. No economic edge has been demonstrated.**

This is not a source-verified or confirmatory finding that passive market making on Nobitex can never have an edge. Official Nobitex documentation still does not define whether public trade `type=buy/sell` represents the aggressor/taker side or the passive participant side. The selected mapping remains a diagnostic-only assumption, and the simulator correctly marks these results `PROXY_ONLY_DIAGNOSTIC` and ineligible for ADR-079 confirmatory gates. Any future attempt to revisit this strategy family requires new owner authorization, authoritative trade-side semantics evidence, and a new preregistered experiment; this ADR does not reopen or relax any gate.

No Champion, paper-order, real-order, or trading authorization is created.

## 2. Source run, exact CI, and artifact provenance

The execution used only the already-existing 84-segment public Nobitex capture; it did not start a new capture.

- Original source Capture run #22: https://github.com/angry0tiger-sudo/AliX/actions/runs/46310089713
- Original Capture run ID: `46310089713`
- Source code SHA in the original segment manifests: `2d276b74bf606b97ec262771178bae2b15e68990`
- Final Standard CI #2811: https://github.com/angry0tiger-sudo/AliX/actions/runs/47767294792
- Standard CI run ID: `47767294792`, conclusion: `success`
- Final existing-artifact Reaggregation #11: https://github.com/angry0tiger-sudo/AliX/actions/runs/47767294841
- Reaggregation run ID: `47767294841`, conclusion: `success`
- Reaggregation / simulator source SHA: `29d37e60d77eb021b2b5cbb0e36a5c15329ed56e`
- Reaggregated artifact ID: `16037690903`
- Artifact name: `alix-nobitex-rnda-reaggregated-dataset-47767294841`
- Artifact digest: `sha256:0a02834027e750de06f3ab9bf6ae7de5042a4d9d753709f66cb491bdc2236d54`
- Dataset manifest SHA-256: `261c1c4b6f2ca2d20eba61a538f71d962cca5e02e55dc68ada0348f1cc34a901`

The Reaggregation workflow's completed job log confirms that it downloaded the 84 existing immutable segment artifacts, rebuilt the manifest, ran `scripts.simulate_maker_fills`, generated the report, and uploaded the output artifact. The Capture workflow for the M9.1 remediation commit was skipped. No recapture was performed.

## 3. Dataset readiness and coverage

The reaggregated manifest reports `status = DATA_READY`, with no blocking reasons:

| Measure | Observed value |
|---|---:|
| Immutable segment artifacts | 84 / 84 |
| Accepted segments | 70 |
| Accepted active observations | 128.408665 hours |
| Elapsed capture window | 166.124566 hours |
| Accepted orderbook records | 431,584 |
| Accepted trade source rows | 122,049 |
| UTC calendar dates represented | 8 |
| UTC day and night coverage | Both present |
| Uncovered segment | 58 |
| Interpolation / forward fill | Not used |
| Private API calls in capture | 0 |
| External venue market data | Not used |

Segment 58 remains an explicit `NO_CAPTURE_UNCOVERED_GAP`; its missing interval was not filled, interpolated, or synthesized. The data manifest preserves publisher offsets and gap records.

Of the 122,049 accepted trade CSV rows, 120,415 had positive volume and were used in replay. The remaining 1,634 zero-volume rows were ignored for queue consumption and counted in `trade_row_diagnostics`; the original CSV was not rewritten.

## 4. Trade-side semantics and qualification

The official sources already recorded in `config/research/nobitex_trade_side_verification.json` are:

- WebSocket documentation: https://github.com/nobitex/docs-api/blob/master/source/includes/_websocket.md
- REST market-data documentation: https://github.com/nobitex/docs-api/blob/master/source/includes/_market_data.md

They describe the public trade field and its `buy/sell` values, but do not expressly define whether the value denotes the taker/aggressor side or the passive side. The inverse mapping remains plausible.

The M9.1 configuration therefore records `assumption_status = CONSERVATIVE_ASSUMPTION` while keeping the simulator-compatible `status = PROXY_ONLY`, `source_semantics_verified = false`, and `proxy_scope = DIAGNOSTIC_ONLY`. The simulator output confirms:

- `trade_side_semantics_status = PROXY_ONLY`
- `trade_side_semantics_verified = false`
- `analysis_qualification = PROXY_ONLY_DIAGNOSTIC`
- `eligible_for_adr_079_confirmatory_gates = false`

No future-price inference or side heuristic was used.

## 5. Frozen execution and evaluation contract

The replay used the preregistered `NOBITEX-RNDA-L2-MAKER-01` configuration without relaxing thresholds:

- Nobitex Spot BTCUSDT public orderbook and public WebSocket trades only;
- passive, long-only, spot-only, sequential single-sided inventory cycle;
- no leverage, shorting, margin, market fallback, or marketable quote fills;
- one quote at a time; bid while flat, then ask inventory until flat;
- visible queue multiplier: 1.25x; back of visible queue assumed;
- quote TTL: 5,000 ms;
- order arrival latency: 250 ms; cancel latency: 250 ms;
- maximum book age: 1,000 ms;
- initial simulated NAV: 1,000 USDT (research assumption, not account balance);
- chronological calibration fraction: 20%; four chronological OOS folds;
- completed flat-to-flat cycles are the trade unit; incomplete final inventory is not a completed cycle;
- all-in round-trip cost scenarios: 50 bps and 90 bps.

## 6. Economic results

The following values are taken from `maker_simulation_report.json` in Reaggregation #11, Artifact `16037690903`.

| Metric | 50 bps | 90 bps |
|---|---:|---:|
| NetPF | `null` (undefined) | `null` (undefined) |
| MaxDD | 0.11799929303388391% | 0.0% |
| Completed flat-to-flat cycles | **0** | **0** |
| Stable folds | **0 / 4** | **0 / 4** |
| Net PnL (USDT) | 0.0 | 0.0 |
| Positive / negative cycles | 0 / 0 | 0 / 0 |
| Final NAV (USDT) | 999.2069827706 | 1000.0 |
| Incomplete final inventory (BTC) | 0.000077 | 0.0 |
| Screening result | `NO_GO` | `NO_GO` |
| Qualified report result | `PROXY_ONLY_DIAGNOSTIC_NO_GO` | `PROXY_ONLY_DIAGNOSTIC_NO_GO` |

NetPF is undefined because no completed cycles exist; it must not be reported as zero. Each of the four OOS folds in each scenario contains zero completed cycles, has undefined fold NetPF, zero net PnL, and `stable = false`.

The preregistered gate outcomes are identical in both scenarios:

| Gate | 50 bps | 90 bps |
|---|---|---|
| NetPF >= 1.10 | FAIL | FAIL |
| Completed OOS cycles >= 100 | FAIL | FAIL |
| MaxDD <= 15% | PASS | PASS |
| Stable folds >= 3 of 4 | FAIL | FAIL |

MaxDD in the 50 bps case reflects the mark-to-market change while a small final long inventory of 0.000077 BTC remained open; it is not a loss on a completed flat-to-flat cycle. The 90 bps case ended flat. Neither case produced a completed economic cycle.

## 7. Final adjudication

**RND-A M9.1: NO-GO. Current candidate path closed.**

At both 50 bps and 90 bps, the accepted 70-segment sample yielded zero completed passive inventory cycles. There is therefore no completed-cycle evidence from which to establish a positive NetPF, and no stable OOS fold. Passive market making under this observed sample and the preregistered queue/latency/TTL model has no demonstrated economic edge.

Because trade-side semantics remain unverified, the result must not be overstated as a confirmatory proof that all Nobitex passive market-making variants lack an edge. The current RND-A path is closed; no follow-on capture, parameter search, threshold relaxation, or strategy reopening is authorized by this ADR.

## 8. Safety and governance invariants

The final report and preregistration keep the following controls unchanged:

- `Champion = null`
- `order_permission = false`
- `trading_authorization = NO-GO`
- `paper_orders = false`
- `real_orders = false`
- `private_api_calls = 0`
- `holdout_access = false`
- `posthack_access = false`
- `posthack_data_read = false`
- `external_venue_market_data_used = false`
- `GLOBAL_N = UNKNOWN`
- `GLOBAL_DSR = NOT_COMPUTABLE`

No Holdout or Post-Hack data was accessed. No private API call, credential, paid data service, external venue data, paper order, or real order was used. No new Capture was started. All work was executed through GitHub Actions; the local artifact handling was limited to reading the completed workflow report and manifest.

## 9. Main branch freeze

The protected `main` branch was not modified. At the final pre-ADR verification it remained at:

- Main HEAD: `a1c1a658906cd79be62796885e3ed782b66a267d`
- Required frozen tree SHA: `5761c6c34143f8e6924f53a4e745c48932a5f791`

ADR-082 is committed only to `research/nobitex-hf-strategy`. The main branch must remain frozen at the same tree SHA.
