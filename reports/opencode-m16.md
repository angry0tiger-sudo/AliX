

✗ Read  failed [path=/home/runner/work/AliX/AliX/config/markets/nobitex_usdt_markets.json]
Error: The read tool was called with invalid arguments: SchemaError(Missing key
  at ["filePath"]).
Please rewrite the input so it satisfies the expected schema.
✗ Read  failed [path=/home/runner/work/AliX/AliX/config/m16/cs_momentum_regime_preregistration.json]
Error: The read tool was called with invalid arguments: SchemaError(Missing key
  at ["filePath"]).
Please rewrite the input so it satisfies the expected schema.
✗ Read  failed [path=/home/runner/work/AliX/AliX/reports/m16_cs_regime_run.json]
Error: The read tool was called with invalid arguments: SchemaError(Missing key
  at ["filePath"]).
Please rewrite the input so it satisfies the expected schema.
✗ Read  failed [path=/home/runner/work/AliX/AliX/scripts/run_m16_cs_regime.py]
Error: The read tool was called with invalid arguments: SchemaError(Missing key
  at ["filePath"]).
Please rewrite the input so it satisfies the expected schema.
→ Read config/markets/nobitex_usdt_markets.json
→ Read config/m16/cs_momentum_regime_preregistration.json
→ Read reports/m16_cs_regime_run.json
→ Read scripts/run_m16_cs_regime.py
Let me retry with the correct parameter format.
✗ Read  failed [path=/home/runner/work/AliX/AliX/docs/architecture/decisions/ADR-100-nobitex-usdt-market-universe.md]
Error: The read tool was called with invalid arguments: SchemaError(Missing key
  at ["filePath"]).
Please rewrite the input so it satisfies the expected schema.
✗ Read  failed [path=/home/runner/work/AliX/AliX/docs/architecture/decisions/ADR-101-cs-momentum-regime-preregistration.md]
Error: The read tool was called with invalid arguments: SchemaError(Missing key
  at ["filePath"]).
Please rewrite the input so it satisfies the expected schema.
✗ Read  failed [path=/home/runner/work/AliX/AliX/docs/architecture/decisions/ADR-102-m16-cs-momentum-regime-evaluation.md]
Error: The read tool was called with invalid arguments: SchemaError(Missing key
  at ["filePath"]).
Please rewrite the input so it satisfies the expected schema.
Now let me read the ADRs.
✱ Glob "docs/architecture/decisions/*" 9 matches
✗ Read  failed [path=/home/runner/work/AliX/AliX/docs/architecture/decisions/ADR-102-m16-cs-momentum-regime-evaluation.md]
Error: The read tool was called with invalid arguments: SchemaError(Missing key
  at ["filePath"]).
Please rewrite the input so it satisfies the expected schema.
✗ Read  failed [path=/home/runner/work/AliX/AliX/docs/architecture/decisions/ADR-101-cs-momentum-regime-preregistration.md]
Error: The read tool was called with invalid arguments: SchemaError(Missing key
  at ["filePath"]).
Please rewrite the input so it satisfies the expected schema.
✗ Read  failed [path=/home/runner/work/AliX/AliX/docs/architecture/decisions/ADR-100-nobitex-usdt-market-universe.md]
Error: The read tool was called with invalid arguments: SchemaError(Missing key
  at ["filePath"]).
Please rewrite the input so it satisfies the expected schema.
✗ Read  failed [path=docs/architecture/decisions/ADR-102-m16-cs-momentum-regime-evaluation.md]
Error: The read tool was called with invalid arguments: SchemaError(Missing key
  at ["filePath"]).
Please rewrite the input so it satisfies the expected schema.
The read tool seems to fail on these paths. Let me use bash to read the ADRs.

$ cat "/home/runner/work/AliX/AliX/docs/architecture/decisions/ADR-102-m16-cs-momentum-regime-evaluation.md" "/home/runner/work/AliX/AliX/docs/architecture/decisions/ADR-101-cs-momentum-regime-preregistration.md" "/home/runner/work/AliX/AliX/docs/architecture/decisions/ADR-100-nobitex-usdt-market-universe.md"
# ADR-102: M16 evaluation — Cross-Sectional Momentum with BTC Regime Filter

- Status: EVALUATION RECORDED (NO-GO; gates not met / not evaluable)
- Date: 2026-12-09
- Scope: research evaluation only; no live trading, no order placement, no economic acceptance
- Parent decision: ADR-101 (M16 pre-registration), ADR-100 (USDT market universe)

## Context

- ADR-101 pre-registered strategy `M16-CS-R-G`: Long-Only Top-2 cross-sectional
  momentum gated by the BTC SMA200 regime filter, over the USDT universe from
  `config/markets/nobitex_usdt_markets.json`.
- Execution candidate: `scripts/run_m16_cs_regime.py` reading the filtered universe
  (min 300 daily rows) and the public Nobitex OHLCV endpoint
  (`https://apiv2.nobitex.ir/market/udf/history`).
- Evaluation artifact: `reports/m16_cs_regime_run.json` (single-snapshot regime +
  momentum evaluation, status NO-GO).

## Results

- Regime state at evaluation time: `BTCUSDT` close = 47750.0, SMA200 = 70298.4852,
  regime = `DOWN`, `allows_long = false`.
- Because the regime filter abstains in a DOWN regime, the strategy selected zero
  positions (`position_count = 0`, `selected_assets = []`).
- Universe evaluated: 31 USDT-quoted markets after applying the >= 300 daily-row
  eligibility filter.
- Momentum snapshot (30-day log momentum, simple returns) ranked markets; the top
  ranked market at the snapshot was `MAGICUSDT` with a -13.06% simple 30-day momentum;
  the full ranked list showed no positive momentum in the observed window.

## Cost scenarios

Two pre-registered round-trip cost scenarios were evaluated on the (flat) portfolio:

| Scenario | fee_bps | slippage_bps | round_trip_cost | net_return |
|---|---:|---:|---:|---:|
| 1 | 50 | 10 | 0.012 | 0.0 |
| 2 | 90 | 10 | 0.020 | 0.0 |

Both net returns are zero because the regime filter produced no trade (flat portfolio).

## Economic gate assessment

- Net profit factor >= 1.10: value not evaluable in single-snapshot mode; gate status
  `NOT_EVALUABLE_SINGLE_SNAPSHOT`.
- Trades >= 50: executed trades = 0 -> gate not met.
- Max drawdown <= 20%: value not evaluable in single-snapshot mode.
- `all_gates_met = false`.

## Final verdict

- The M16 strategy did **not** reach any economic gate at this evaluation snapshot.
- The regime filter behaved as designed: during a DOWN regime (BTC below SMA200) the
  strategy abstained and stayed flat in USDT, thereby avoiding the uniformly negative
  momentum exposure observed in M15.
- Whether an UP-regime window would yield a net-of-cost positive expectancy remains
  open; it requires a multi-window (walk-forward) evaluation, which is out of scope for
  the zero-budget pre-registered single-snapshot protocol.

## Consequences

- No trading authorization, economic acceptance, or promotion is granted by this
  evaluation.
- The M16 regime-filtered strategy is retained as a pre-registered research candidate;
  future windows must re-run `scripts/run_m16_cs_regime.py` and re-check the gates.
- Live trading, credentials, orders, arbitrage and budget usage remain forbidden.

## Verification

- Implementation candidate: `scripts/run_m16_cs_regime.py` + mock-only unit tests in
  `tests/unit/test_m16_cs_regime.py`.
- Public data source: Nobitex public OHLCV history API, daily resolution, no credentials.
- Pending: multi-window regime evaluation; owner authorization; economic acceptance.
# ADR-101: M16 pre-registration — Cross-Sectional Momentum with BTC Regime Filter

- Status: PROPOSED (NEEDS_LOCAL_REVIEW / NEEDS_OWNER_AUTHORIZATION)
- Date: 2026-12-09
- Scope: research pre-registration only; no live trading, no order placement, no economic acceptance
- Parent decision: ADR-100 (Nobitex USDT market universe and research scope)

## Context

- ADR-100 (2026-12-09) established the architectural requirement that AliX research
  operates on **all** Nobitex **USDT-quoted** markets, sourced from
  `config/markets/nobitex_usdt_markets.json`, with `scripts/market_universe.py` as
  the parameterised market loader.
- Phase M15 ran the preliminary cross-sectional momentum experiment
  (`scripts/run_universe_test.py`) over the full USDT universe. All 32 probed markets
  were `eligible` but the 30-day momentum window observed negative simple returns for
  every market, indicating a down-window regime rather than a strategy failure.
- The owner issued the M16 directive: combine the cross-sectional momentum strategy
  with a **macro regime filter** (BTC above its own 200-day SMA) so capital stays in
  USDT (flat) when the regime is down.

## Decision

- Pre-register strategy `M16-CS-R-G` (cross-sectional momentum, Long-Only Top-2, with
  BTC SMA200 regime filter).
- Asset universe: the USDT-quoted markets from `config/markets/nobitex_usdt_markets.json`
  with at least 300 daily public candles.
- Regime filter: long only when `BTCUSDT` close is above its own 200-day SMA
  (`UP`); flat (capital in USDT) when below (`DOWN`).
- Signal: within each 30-day momentum window, rank assets by 30-day log momentum and
  long the top 2 (equal weight, long-only, gross leverage capped at 1.0).
- Economic gates: net profit factor >= 1.10, at least 50 trades, max drawdown <= 20%.
- Cost scenarios: round trip cost sweep with fees of 50 bps and 90 bps (slippage proxy
  10 bps per leg).
- Trading authorization remains NO-GO; economic acceptance remains NO-GO;
  promotion status remains `BLOCKED_NO_ECONOMIC_GATE`.

## Consequences

- The regime filter removes the flat-market exposure path that produced uniformly
  negative momentum in the M15 window; position sizing becomes conditional.
- Single-snapshot evaluation (one regime state, one momentum window) is insufficient
  for the economic gates (profit factor, trade count, drawdown); a multi-window
  evaluation is required before any GO/NO-GO judgement.
- No live exchange calls, credentials, or fills are used by this pre-registration or its
  evaluation script.

## Verification

- Implementation candidate: `scripts/run_m16_cs_regime.py` with mock-only unit tests in
  `tests/unit/test_m16_cs_regime.py`.
- Public data source: Nobitex public OHLCV history API
  (`https://apiv2.nobitex.ir/market/udf/history`), daily resolution, no credentials.
- Pending: live regime-window evaluation, owner authorization, economic acceptance.
# ADR-100: Nobitex USDT market universe and research scope

- Status: PROPOSED (NEEDS_LOCAL_REVIEW / NEEDS_OWNER_AUTHORIZATION)
- Date: 2026-12-09
- Scope: architecture only; no live trading, no order placement, no economic acceptance
- Owner mandate (2026-12-09): AliX must support trading on **all** Nobitex USDT-quoted markets, not only BTCUSDT.

## Context

- AliX's prior research paths M1-M14 were anchored to single markets with IRT (Rial) quotes (e.g., BTCIRT, ETHIRT) or synthetic markets, and the owner has now issued a binding directive: the architecture must be able to operate on **all USDT-quoted markets** on Nobitex, not only BTCUSDT.
- The M15 OpenCode research report (retained at `reports/opencode-m15.md`) used IRT-quoted pairs (BTCIRT, ETHIRT) and was flagged for correction: the directive forbids IRT pairs going forward.

## Decision

- The research market universe is defined by the file `config/markets/nobitex_usdt_markets.json` (scope `usdt_market_universe`, exchange `nobitex`, status `NEEDS_LOCAL_REVIEW`).
- The universe contains all currently probed USDT-quoted markets with acceptable historical coverage (daily resolution, public Nobitex OHLCV endpoint `/market/udf/history`).
- The universe is consumed as a **parameter** through `scripts/market_universe.py` (module), which loads the JSON and filters by eligibility (coverage, liquidity proxy, etc.). It must not be hard-coded into strategy code.
- The preliminary exploratory experiment lives in `scripts/run_universe_test.py` and applies a single simple, pre-registered signal (cross-sectional momentum rank) across the USDT universe.

## Consequences

- All strategy/research code must read symbols from the market universe / whitelist instead of hard-coding BTCUSDT or IRT pairs.
- Trading authorization remains NO-GO; economic acceptance remains NO-GO; promotion status remains `BLOCKED_NO_ECONOMIC_GATE`.
- `minimum_order_size` and `price_precision` per market remain order-book verified values that require a local verification pass; they are recorded as `null` pending that pass.
- No live exchange calls, credentials, or fills are used by this decision or its scripts.

## Verification

- Public data source: Nobitex public OHLCV history API (`/market/udf/history`), symbol resolution probe, daily candles, no credentials.
- Pending: local order-book verification for tick size / min order size; owner authorization for live trading.

$ jq '{candidate_count: (.candidates | length), eligible_count: ([.candidates[] | select(.eligible == true)] | length), ineligible: [.candidates[] | select(.eligible == false)]}' reports/m16_cs_regime_run.json && jq -r '.regime.regime, .regime.allows_long, .portfolio.position_count, .economic_gates.gate_status, .economic_gates.all_gates_met, .status, .economic_acceptance, .trading_authorization' reports/m16_cs_regime_run.json
{
  "candidate_count": 31,
  "eligible_count": 31,
  "ineligible": []
}
DOWN
false
0
NOT_EVALUABLE_SINGLE_SNAPSHOT
false
NO-GO
NO-GO
NO-GO

# M16

## 1. M16 hypothesis and pre-registration summary

- **Owner directive (2026-12-09):** the AliX research architecture must support **ALL USDT-quoted Nobitex markets**, not only BTCUSDT; IRT-quoted pairs are forbidden.
- **ADR-100** fixed the target universe: `config/markets/nobitex_usdt_markets.json` (Nobitex, USDT-quoted), consumed via `scripts/market_universe.py`.
- **ADR-101** pre-registered strategy **`M16-CS-R-G`** (`cross_sectional_momentum_with_regime_filter`): long-only top-2 cross-sectional momentum over the USDT universe (≥ 300 daily public candles), gated by the BTC SMA200 macro regime.
- **Pre-registration parameters:** regime filter (BTCUSDT vs. SMA200, 200-day, long only when `close > SMA200`, flat when DOWN); signal = cross-sectional rank of 30-day log momentum, top 2; sizing = equal weight, long-only, gross leverage capped at 1.0.
- **Economic gates:** net profit factor ≥ 1.10, ≥ 50 trades, max drawdown ≤ 20%.
- **Cost scenarios:** round-trip fee sweep at 50 bps and 90 bps (slippage proxy 10 bps per leg).
- **Authorization status:** trading `NO-GO`, economic acceptance `NO-GO`, promotion `BLOCKED_NO_ECONOMIC_GATE`.

## 2. Regime filter logic

Implemented in `scripts/run_m16_cs_regime.py` (`regime_state`): BTC regime is `UP` only when the latest `BTCUSDT` daily close is strictly greater than its own 200-day SMA; otherwise `DOWN` and the strategy sets `allows_long = false` → `flat_all` (capital stays in USDT). When `allows_long = true`, the top-2 assets by 30-day log momentum are selected.

## 3. Run results

From `reports/m16_cs_regime_run.json` (single-snapshot run, schema `alix.m16.cs-momentum-regime-run.v1`, status `NO-GO`):

- Regime at evaluation snapshot: `BTCUSDT` close = **47750.0**, SMA200 = **70298.4852** → regime **`DOWN`**, `allows_long = false`.
- Consequently the strategy selected **zero positions** (`position_count = 0`, `selected_assets = []`), gross return = 0.0.
- Universe evaluated: **31 USDT-quoted Nobitex markets** after the ≥ 300 daily-row filter; all 31 candidates `eligible = true`.
- Momentum snapshot: top-ranked market `MAGICUSDT` (rank 1) with 30-day simple momentum ≈ **-13.0%** (log return ≈ -0.14); the ranked list showed **no positive momentum** in the observed window.

## 4. Economic gate assessment

- **Net profit factor ≥ 1.10:** value **not evaluable** in single-snapshot mode (`net_profit_factor_evaluable = false`, value `null`) → gate not verifiable.
- **Trades ≥ 50:** executed trades = **0** → gate **not met**.
- **Max drawdown ≤ 20%:** value **not evaluable** (`max_drawdown_evaluable = false`, value `null`).
- **Cost scenarios:** flat portfolio → net return = **0.0** under both scenarios: 50 bps fee / 10 bps slippage (round-trip cost 0.012) and 90 bps fee / 10 bps slippage (round-trip cost 0.020).
- **Overall:** `all_gates_met = false`, gate status `NOT_EVALUABLE_SINGLE_SNAPSHOT`.

## 5. Final verdict

- The M16 regime-filtered strategy **did not pass any economic gate** at this evaluation snapshot; final status **NO-GO**.
- The regime filter behaved as designed: in the observed **DOWN** regime (BTC < SMA200) it abstained and stayed flat, thereby avoiding the uniformly negative momentum exposure seen in M15.
- Whether an **UP-regime** window would produce net-of-cost positive expectancy remains **open** and requires a multi-window (walk-forward) evaluation, which is out of scope for the zero-budget pre-registered single-snapshot protocol.

**Constraints compliance:** Nobitex only, USDT quote only, no IRT, no arbitrage, zero budget, no live trading, no orders, no keys — all respected by the M16 path.
