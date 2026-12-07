# ADR-094 — M14 Cross-Sectional Momentum on Nobitex Altcoins

- **Status:** PREREGISTERED_LOCKED — pending acquisition, Standard CI and economic evaluation
- **Decision date:** 2026-12-07
- **Branch:** \`research/nobitex-hf-strategy\`
- **Prere​​gistration:** \`config/m14/cross_sectional_momentum_preregistration.json\`
- **Trial ID:** \`NOBITEX-M14-5ALT-RIDGE-TOP2-7D-01\`
- **Supersedes:** None. M14 is a separate new trial; M13 remains CLOSED_NO_GO and M7 remains CLOSED_NO_GO.

## 1. Decision and research question

Authorize one PRE-HACK, public-Nobitex-only experiment testing whether a simple cross-sectional Ridge model can rank five fixed USDT altcoins by their next seven-day return. BTCUSDT is a benchmark only and is never eligible for a model target or portfolio position.

M13's TTM-R2 dynamic-risk variant remains closed as NO-GO. M14 changes the asset universe and forecasting problem; it does not reopen or tune M13.

The hypothesis is that a simple pooled Ridge model using seven-day momentum, thirty-day realized volatility and seven-day quote-notional liquidity can identify two relatively strong altcoins over the next seven days. The result is exploratory PRE-HACK evidence, not a holdout confirmation.

## 2. Fixed universe and data authority

### Tradable universe

Exactly these five Nobitex Spot USDT pairs are registered:

- ETHUSDT
- ADAUSDT
- XRPUSDT
- DOGEUSDT
- LINKUSDT

BTCUSDT is excluded from selection and holdings. It is used only as a benchmark, sourced from the already committed immutable file:

- Path: \`data/nobitex/prehack/nobitex-btcusdt-1h.csv\`
- Required SHA-256: \`0aa13607d1da68c4720919f233635bb33d34048e5bd67d3ecc2ce9bb7c2b462e\`

### Source and immutable time boundary

All five altcoin daily OHLCV series must come only from the public Nobitex endpoint:

- \`GET https://apiv2.nobitex.ir/market/udf/history\`
- \`resolution=D\`
- No credentials or private endpoint.

The acquisition window is frozen to the existing PRE-HACK boundary:

- Start request: \`2021-10-31T20:30:00Z\` (\`1635712200\`)
- End request: \`2025-06-17T20:30:00Z\` (\`1750192200\`)

No candle after the PRE-HACK cutoff may be requested, persisted or read. The new capture is restricted to the five altcoins; BTC is not recaptured. Per-symbol CSV files, SHA-256 sidecars and one aggregate manifest are retained under \`data/nobitex/prehack/m14/\` in an append-only Git commit. The workflow fails closed if that destination is already populated.

Nobitex's published UDF documentation identifies \`D\` as the daily resolution and states a maximum of 500 candles per response. The acquisition therefore uses bounded overlapping requests smaller than this limit, deduplicates identical boundary candles and rejects conflicting duplicates. A native gap is recorded, never interpolated or backfilled.

For each fixed asset, the final manifest must disclose actual earliest/latest timestamps, row count, history span, missing daily intervals and the CSV SHA-256. The two-year test is measured independently for every altcoin. If any history is shorter than 730 days, the shortfall is reported; the evaluator may use only the actual fixed-universe common history. It must not drop or replace an asset. If the common panel cannot meet the locked training protocol, the result is BLOCKED_DATA and economic metrics are N/A.

## 3. Locked features, model and target

The model is \`StandardScaler + Ridge(alpha=1.0)\`, fitted as a pooled panel over the five altcoins only and refitted at each seven-day rebalance. Scaling parameters are fitted on that rebalance's training rows only.

| Feature | Fixed definition |
|---|---|
| Seven-day momentum | \`close[t] / close[t-7] - 1\` |
| Thirty-day realized volatility | Sample standard deviation of the last 30 daily log returns, annualized by \`sqrt(365)\` |
| Seven-day liquidity | \`log1p(sum(close * base_volume))\` across the last seven daily candles, i.e. quote-notional USDT turnover |

The target is the seven-day simple return from the next daily candle open to the open eight daily timestamps after the feature candle: \`open[t+8] / open[t+1] - 1\`.

At decision timestamp \`t\`, only training samples whose forward-label exit timestamp is no later than \`t\` may be used. This imposes the registered eight-day label-maturity embargo and prevents overlapping future labels from entering the current fit.

## 4. Locked portfolio and execution

At each seven-day decision timestamp, rank all five assets by finite predicted return and buy exactly the two highest-scoring symbols. Predictions do not need to be positive. Ties are resolved by ascending symbol. Each selected asset receives 50% of portfolio NAV.

The model sees the completed daily candle. Entry is at the next daily candle open. The holding window consists of seven daily bars. A position exits at the first 10% stop, 20% take-profit, or the scheduled time exit at the open after the seventh holding bar.

Execution is deliberately conservative:
- An opening gap through the stop exits at the opening price.
- When stop and target both appear touched in one daily bar, the stop is assumed to occur first.
- A stop fills at its stop price; a target fills at its target price.
- If neither is touched, the position exits at the scheduled time-exit open.

No weekly cohorts may overlap. If either selected asset lacks a complete contiguous seven-day execution path, the entire cohort is skipped. Costs are round-trip 50 bps and 90 bps; the full scenario cost is subtracted once from each completed trade return.

## 5. Walk-forward protocol and economic gates

The OOS window begins at the first seven-day rebalance at least 365 calendar days after the first common valid feature timestamp. The model is refitted at every rebalance using only matured labels. The OOS window is reported in four chronological contiguous folds; fold deletion is prohibited. Folds are diagnostic and do not add gates beyond the three owner-specified economic gates.

Each cost scenario must independently pass:

- \`NetPF >= 1.10\`
- \`Completed asset trades >= 50\`
- \`MaxDD <= 15%\`

Overall acceptance requires all three gates at both 50 and 90 bps. NetPF is computed from completed asset-level net simple returns. MaxDD is measured on the compounded OOS portfolio NAV, where each weekly cohort return is the equal-weight average of the two net trade returns.

## 6. Execution controls and safety

All fitting, data acquisition and evaluation are authorized only inside GitHub Actions. Local execution is not authorized. The workflow must:
- run Standard CI before any public data acquisition or M14 fitting;
- use only Nobitex public GET history for the five altcoins;
- use the existing BTC PRE-HACK CSV only as benchmark;
- reject any timestamp after the fixed cutoff;
- never read Holdout or Post-hack files;
- perform no private API call, order submission, paper order or paid service;
- leave \`main\` unchanged.

The strategy is research-only regardless of economic result:

- \`Champion = null\`
- \`order_permission = false\`
- \`trading_authorization = NO-GO\`
- \`private_api_calls = 0\`
- \`real_order_attempts = 0\`
- \`paper_orders = 0\`
- \`holdout_access = false\`
- \`posthack_access = false\`
- \`main_branch_modified = false\`

## 7. Pre-outcome change control

The registered universe, features, Ridge alpha, target, weekly cadence, ranking, equal weights, barrier levels, execution rules, costs, folds and economic gates are frozen before M14 evaluation. Any change requires a new preregistration and trial identity before observing M14 results. A data shortfall must be reported; it is not permission to change the universe or search another source.
