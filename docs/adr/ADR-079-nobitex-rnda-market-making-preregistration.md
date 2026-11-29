# ADR-079: Select and preregister Nobitex Spot RND-A passive market making

**Date:** 2026-11-29  
**Status:** ACCEPTED / PREREGISTERED_LOCKED_NOT_EXECUTED  
**Branch:** `research/nobitex-hf-strategy`  
**Trial ID:** `NOBITEX-RNDA-L2-MAKER-01`

## Context

The Owner authorized comprehensive R&D constrained to Nobitex Spot, public/free resources and GitHub Actions. Cross-exchange arbitrage and external venue price inputs are prohibited. Holdout/Post-Hack must remain sealed; main must remain frozen; no paper or real orders are allowed.

The prior ADR-069 RND-A/B/C entries were proposals, not registered trial identities. The Owner's 2026-11-29 directive delegates route selection to the project lead. RND-A is selected because passive inventory-aware quoting is a materially different economic mechanism from previously tested OHLCV directional signals and M8.3 OBI/Microprice directional entries.

M8.3 remains a valid NO-GO for its tested directional feature/holding/cost grid. It does not evaluate passive order placement or queue-aware fills. Prior V4-AM maker-fee proxy was not a passive queue simulation and is not evidence either way.

## Decision

Select one new trial candidate:

`NOBITEX-RNDA-L2-MAKER-01` — a fixed, long-only, inventory-aware, passive Limit strategy on Nobitex Spot BTCUSDT.

The candidate is preregistered, hash-pinned and **not executed**. No capture, fit, backtest, paper order or real order is performed by this decision record.

## Evidence and feasibility

- Nobitex provides public REST orderbook and public WebSocket orderbook/candle channels. AliX already has a public Nobitex BTCUSDT orderbook/trade capture collector with source timestamps, publisher offsets and explicit gap records.
- Nobitex L2 is aggregated by price and provides no individual order ID or exact queue position. Any backtest must conservatively start behind visible queue volume and may only count fill volume supported by verified aggressor trades.
- Published base maker-fee assumption for USDT markets is approximately 10 bps per side, subject to tier verification at evaluation time. Cost scenarios 50/90 bps include this baseline fee to avoid double counting.
- Academic and public code evidence emphasizes a fill-probability/adverse-selection trade-off. None of that other-venue data is allowed as an AliX market input.
- The current 25.68h M8.2 corpus is not accepted as RND-A confirmatory data. M1.6 BTCIRT is also ineligible.

## Frozen contract

The exact configuration is `config/research/nobitex_spot_l2_maker_01.json`; the full protocol is `docs/research/preregistration/NOBITEX_RNDA_PREREGISTRATION.md`.

- Venue/symbol: Nobitex Spot / BTCUSDT only.
- Data: unauthenticated public Nobitex REST/WS only; no other venue, no private endpoints, no paid feed.
- Prospective data floor: 7 calendar days, at least 72 accepted active hours, 84 × 110-minute segments nominally separated by 10 minutes.
- Policy: one simulated passive quote at a time; when flat, bid at best bid; after any fill, cancel residual bid and offer inventory at best ask to return flat; long-only, no leverage, maximum inventory 5% NAV.
- Queue: back of visible queue ×1.25; cancellations do not reduce queue ahead; only verified aggressor trade volume can consume queue; unknown trade direction fails closed.
- Latency: 250ms arrival and cancel; 1s maximum book age; 5s quote TTL; marketable-at-arrival quotes rejected.
- Cost: maker fee baseline 10bps/side; total round-trip friction scenarios 50 and 90bps including the fee; minimum quoted spread is scenario cost + 10bps.
- Split: first 20% chronological calibration only, remaining 80% into four chronological folds.
- Gates in both cost scenarios: NetPF ≥1.10, at least 100 completed flat-to-flat out-of-sample cycles, MaxDD ≤15%, and at least 3/4 stable folds (each stable fold ≥20 cycles, positive net PnL and PF >1).
- Insufficient data/cycles or any hard-gate failure yields blocked/NO-GO. No parameter sweep or threshold relaxation is permitted.

## Governance and safety

`GLOBAL_N=UNKNOWN` and `GLOBAL_DSR=NOT_COMPUTABLE` remain. No Champion promotion is possible, even if the economic screening gates later pass, until the complete historical trial inventory is reconciled.

The preregistration guard validates configuration invariants and the frozen main tree SHA in GitHub Actions. The expected main Tree SHA remains:

`5761c6c34143f8e6924f53a4e745c48932a5f791`

Required safety state:

- `Champion=null`
- `order_permission=false`
- `trading_authorization=NO-GO`
- `paper_orders=false`
- `real_orders=false`
- `private_api_calls=0`
- `holdout_access=false`
- `posthack_access=false`

No source strategy or live-order module from third-party repositories is copied into AliX.

## Consequences

- AliX has one new locked candidate identity; folds and cost scenarios do not create new candidates.
- RND-B, RND-C, Donchian retry, FVG/ICT sweep and any indicator sweep remain unselected.
- This ADR is not an economic finding. A successful validation workflow confirms only preregistration consistency and repository safety.
- The next engineering stage, if performed, must use a separate GitHub Actions workflow for public Nobitex-only data capture and then a hash-pinned deterministic evaluation workflow.