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

## Appendix A — R&D source review and evidence qualification (2026-11-29)

This appendix records the public-source review that motivated the candidate selection. These sources are methodological references, not authorized AliX market-data inputs. No prices, books, trades, quotes, or signals from another venue may enter the AliX experiment.

### A1. Nobitex software ecosystem

- [Nobitex official API documentation](https://github.com/nobitex/docs-api) is the authoritative contract reference for REST and public WebSocket market channels. It is not an alpha strategy.
- [heppycat/nobitex (nobitex-peach)](https://github.com/heppycat/nobitex) is a Python API v2 SDK exposing public orderbook, trades, OHLC and WebSocket interfaces, alongside authenticated account, order, margin and withdrawal capabilities. It is useful for endpoint/payload comparison only. No dependency or authenticated capability is adopted by this trial.
- [avangardistic/Nobitex-Quant-System](https://github.com/avangardistic/Nobitex-Quant-System) contains a deterministic backtest engine, commission/spread/slippage cost models, execution calibration, trade reports and correctness tests. Its README examples prominently use BTCIRT and explicitly state that historical results do not guarantee future returns. We borrow only architectural lessons; its strategies and live-trading code are not evidence of profitability and are not copied.
- [hrft/nobitex_trading](https://github.com/hrft/nobitex_trading) is a Nobitex USDT signal/scanner project using Fibonacci/support-resistance and EMA/RSI/MACD/Bollinger-style indicators with fee/slippage calculations. No independently reproducible OOS trade ledger or reliable PF/MaxDD evidence was established. A file named Nobitex_API_Token.txt appears in its repository tree; its contents were not opened or reused, and the repository is not trusted as a credential source.
- [mahdi7985-glitch/Nobitex-signal-bot](https://github.com/mahdi7985-glitch/Nobitex-signal-bot) combines common technical indicators, volume, ATR risk sizing, AI-assisted filtering and paper simulation. Its README describes an evolving personal research project, not an independently verified performance record.
- [hadiazt/nobitex.js](https://github.com/hadiazt/nobitex.js) is a typed TypeScript SDK for Nobitex API coverage; it is a connector reference, not a trading edge.
- Freqtrade's [current supported-exchange notes](https://www.freqtrade.io/en/stable/exchanges/) do not list Nobitex among its documented supported venues. A generic Freqtrade strategy is therefore not a ready-to-run Nobitex integration; an independently audited connector/custom adapter would be required. The AliX Freqtrade CI smoke test validates runtime/strategy loading and synthetic mechanics only; it does not certify a Nobitex exchange adapter.

**Repository conclusion:** the most useful reusable ideas are API contract discipline, explicit cost engines, deterministic replay, trade-level reports, anti-lookahead/correctness tests and paper/live separation. No public repository inspected supplies independently verified, transferable Nobitex Spot profitability. No third-party order-placement, withdrawal or API-secret code is copied.

### A2. TradingView and DEV strategy evidence

Reported values below are author- or publisher-reported backtests. They are not independent AliX results and do not transfer to Nobitex Spot without a separate frozen test.

- [CPIPS23 Sniper v3 BTC/ETH](https://www.tradingview.com/script/oyZnEdXA-CPIPS23-Sniper-v3-BTC-ETH/) states for Jan 2024–Dec 2025: BTC 4H PF 1.48, win rate 45%, MaxDD 2.31%, 86 trades; ETH 30m PF 1.31, MaxDD 1.21%, 123 trades. The source script is protected/closed-source. The BTC claim is below AliX's 100-trade minimum, and neither result includes independently inspectable source/trade files in the public page.
- [Gaussian Channel Strategy](https://www.tradingview.com/script/erJi1tWf-Gaussian-Channel-Strategy/) is an open-source Pine strategy built from a multi-pole Gaussian filter and filtered-true-range bands. The page explicitly says commission and slippage are not preset and no stop-loss/take-profit is included by default. The commonly repeated CAGR 50% / MaxDD 36.5% claim was not verified from that linked strategy page and is not accepted as a validated result.
- [MACD ReLoaded independent DEV retest](https://dev.to/moonthetrain/tradingview-macd-reloaded-strategy-best-settings-backtest-ggd), updated November 18, 2026, reports BTCUSD H4 on Exness tick data with spread, commission and swap: PF 1.30 over 223 trades; the long-only variant PF 1.45 over 111 trades with MaxDD about USD 19,537 per BTC unit. The same article reports long-only PF 0.92 for 2026 through November 3, and notes that its multiple-comparison adjustment did not validate the initial unadjusted p-value. This is Exness CFD/Swap data, not Nobitex Spot.
- [TradingView Turtles/Donchian retest](https://dev.to/moonthetrain/tradingview-turtles-strategy-does-it-still-work-4hhf), updated November 28, 2026, reports BTCUSD PF 1.08 on H4 and 1.43 on D1 over 148 D1 trades for 2024–2026, using Exness data; the article says the positive results were driven by longs while shorts lost, and its longer-history long-only checks mostly lagged buy-and-hold. The daily result is therefore not evidence of a robust, transferable Spot edge. AliX's own Donchian family has already failed economic gates, so this is not reopened.
- The owner-provided claims for Trend Filter + MACD Cross (PF 2.04 / MaxDD 5.2%) and 4H Breakout + Trailing Stop (PF 1.32 / MaxDD 3.59%) were not matched to a public raw trade ledger with identifiable venue, sample size, dates and costs in this review. They remain unverified and are not treated as successful strategies.

For the newer ICT-style families, Tickfloor's [FVG test](https://tickfloor.com/research/claims/fair-value-gap) reports that its tested FVG rule underperformed its benchmark after costs and did not survive its broad multiple-testing correction. Its [TJR/ICT sweep + FVG test](https://tickfloor.com/research/claims/tjr-liquidity-sweep-fair-value-gap) reports 24 trades across 23 crypto pairs at approximately -0.878R/trade after costs, with one target, 19 stops and four expiries; its wider 270-test grid reported no survivors after Benjamini-Hochberg correction. These are secondary in-sample studies and do not prove every possible FVG/sweep definition fails; they do argue against accepting discretionary ICT claims without a precisely frozen rule.

### A3. Why passive market making is the selected next hypothesis

The choice is based on hypothesis separation, not a claim that market making is already profitable:

1. M8.3 tested directional long entries driven by OBI/Microprice. It was NO-GO for its preregistered signal/holding/cost grid. It did not simulate passive quote queue priority, passive fill probability or inventory cycles.
2. Passive spread capture tests a different mechanism: provide liquidity with non-marketable Limit orders and evaluate completed inventory cycles. It can be studied using Nobitex public BTCUSDT orderbook and trade events without any external venue's market data.
3. The queue/adverse-selection problem is central, not optional. The [Market Maker's Dilemma study](https://ssrn.com/abstract=5074873) reports a negative relationship between maker fill likelihood and post-fill returns on a live Binance Bitcoin-perpetual experiment. The [event-driven market-making backtester](https://github.com/lucaspaulien/crypto-market-making) documents how queue position, latency, adverse selection and fees can erase apparent spread profits; its dataset is Binance USD-M and is not an AliX input. Both are methodology-only references.
4. Nobitex L2 is aggregated by price and does not expose our exact individual queue position. The preregistered model therefore assumes back-of-visible-queue ×1.25, does not credit cancellations with reducing queue ahead, requires verified aggressor-side trade volume for fills, and includes 250ms arrival/cancel latency.
5. The 10bps maker fee per-side value remains a published working assumption, not a user-account-verified rate. The applicable official fee tier must be checked from public fee information at evaluation time; any higher rate replaces the assumption. The 50/90bps scenarios are all-in stress costs, not a promise that the strategy can earn a spread above them.
6. Existing M8.2 data is only about 25.68 hours and does not satisfy the preregistered 72 accepted active hours / 7 calendar-day prospective capture floor. M1.6 is BTCIRT rather than BTCUSDT. Neither is admitted as RND-A confirmatory input.

**Decision:** retain only NOBITEX-RNDA-L2-MAKER-01 as the selected new hypothesis. The candidate remains PREREGISTERED_LOCKED_NOT_EXECUTED; no capture, fill simulation, backtest, paper order or real order was authorized or performed by this evidence review. Champion=null, order_permission=false, trading_authorization=NO-GO, GLOBAL_N=UNKNOWN, GLOBAL_DSR=NOT_COMPUTABLE, and sealed Holdout/Post-Hack remain unchanged.


## Appendix B — Owner-authorized simulation NAV amendment (2026-11-30)

The original preregistration intentionally left the simulator's initial NAV unset. On 2026-11-30, the Owner explicitly authorized a fixed **1,000.0 USDT simulation assumption** for the offline RND-A replay. The value is recorded in evaluation.initial_nav_usdt in the hash-pinned configuration and in the Persian preregistration protocol.

This is a model-sizing assumption only. It is **not** a claim about the Owner's Nobitex account balance, real capital, or actual NAV, and no private account access is permitted to verify it. At the frozen sizing fractions, the assumption implies a 5.0 USDT quote-size ceiling (0.5% NAV) and 50.0 USDT maximum inventory (5% NAV). No other strategy, cost, sample, or acceptance rule is amended. All existing NO-GO and no-order controls remain unchanged.
