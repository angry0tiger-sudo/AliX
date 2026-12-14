# ADR-111: M20 walk-forward evaluation - All-Time Drawdown Control and Intraday Stop

- Status: EVALUATION RECORDED (NO-GO; min-trades gate not met; one-way-ratchet halt)
- Date: 2026-12-14
- Scope: research evaluation only; no live trading, no order placement, no economic acceptance
- Parent decision: ADR-110 (M20 pre-registration), ADR-109 (M19 walk-forward), ADR-107 (M18 walk-forward)
- Trigger: owner directive 2026-12-10 - replace the M19 campaign-scoped drawdown control with an all-time control and replace the close-based trailing stop with a daily-low intraday stop

## Context

- ADR-109 showed that M19's campaign-scoped 15% / 10% drawdown control plus a 20% close-based trailing stop cut MaxDD from 76.91% / 83.00% (M18) to 65.98% / 69.24% and kept NetPF above 1.10 (1.1489 / 1.1106), but failed the 25% MaxDD gate and remained exposed to close-to-close gap-through on stop days.
- ADR-110 pre-registered M20 as the same M18/M19 dual-regime momentum core (BTCUSDT > SMA200 AND mean 90-day universe momentum > 0; 90-day momentum top 3; 30-day minimum holding; inverse-30-day-vol sizing) with two changed risk controls: a 20% daily-low intraday stop filled at the stop price, and an all-time 15% / 10% drawdown control whose peak never resets (including across regime DOWN). ADR-110 explicitly locked the one-way-ratchet property: a pause entered after every position has stopped is permanent because a cash book cannot recover while the all-time peak never resets.
- This ADR records the walk-forward evaluation of the locked ADR-110 pre-registration. No parameter was changed after seeing the results.

## Method

- Runner: `scripts/run_m20_cs_global_risk.py --walk-forward` (the only supported mode).
- Data: public Nobitex UDF daily candles, paginated backfill to 2018-10-01. Universe: the same 31 USDT markets in `config/markets/nobitex_usdt_markets.json` with >= 300 daily rows (BTCUSDT included), plus `BTCUSDT` as the regime base. No IRT pairs, no credentials.
- Regime: unchanged from M18/M19 - UP iff `BTCUSDT close > SMA200` AND the mean 90-day log momentum of the eligible universe is strictly positive; any failure liquidates all.
- Signal and positions: 90-day log momentum, top 3, long-only, gross leverage <= 1.0, minimum holding 30 days, except that a stop or a regime failure may close earlier.
- Volatility targeting: inverse 30-day volatility weights over held positions (`weight_i = (1/vol_i) / sum_j(1/vol_j)`), established when the holding set changes, drifting with returns between changes; no daily rebalancing; 1e-6 daily floor only as a division guard.
- Intraday stop: `low < peak * (1 - 0.20)`, where peak is the highest daily close since entry (including the entry day). Trigger is the next bar's daily low; fill is at `peak * 0.8` (the stop price) per ADR-110; exit cost is charged; same-day re-entry is blocked; peak resets on re-entry. New entries at close `t` are first exposed on day `t+1`.
- Drawdown control: all-time net-equity drawdown from the window-start peak. Pause when `drawdown > 15%`, resume only when `drawdown < 10%`. The peak never resets, not even on a dual-regime DOWN. While paused the book is frozen (no entries, rotations, rebalancing); intraday stops remain active. A dual-regime DOWN liquidates the book but keeps the peak and the pause state.
- Costs: turnover-aware one-way charging, `(fee_bps + slippage_bps)/10000` per unit of weight turnover; full entry/liquidation costs 1.0 one-way, a one-for-one replacement costs 2/3 one-way in the equal-weight case. The replay is scenario-specific because the drawdown control depends on the net equity path.
- Metrics: daily net returns compounded; NetPF = sum(positive daily net) / |sum(negative daily net)|; MaxDD on the compounded net curve; trades = new entries.
- Window: 2019-04-25 to 2026-12-08, 2,772 evaluation days; 1,139 dual-UP and 1,633 DOWN days.
- Artifact: `reports/m20_cs_global_risk_walk_forward.json` (walk-forward artifact schema `alix.m20.cs-momentum-global-risk-walk-forward.v1`).

## Results

Full path (all evaluation days, including flat periods, pause and regime state):

| Scenario | Trades | Exits | Stop exits | Gross return | Net return | NetPF | MaxDD | Net win rate | Mean invested |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 50 bps fee / 10 bps slip | 1 | 1 | 1 | +110.59% | +107.76% | 2.1849 | 20.60% | 1.26% | 0.0220 |
| 90 bps fee / 10 bps slip | 1 | 1 | 1 | +110.59% | +105.89% | 2.1600 | 21.00% | 1.26% | 0.0220 |

Gross context (identical for both scenarios): gross profit factor 2.2137, gross max drawdown 20.00%.

Economic gates:

| Gate | 50 bps | 90 bps | Threshold | Result |
|---|---:|---:|---:|---:|
| Net Profit Factor | 2.1849 PASS | 2.1600 PASS | >= 1.10 | PASS |
| Min trades (entries) | 1 FAIL | 1 FAIL | >= 50 | FAIL |
| Max drawdown | 20.60% PASS | 21.00% PASS | <= 25% | PASS |
| All gates | NO-GO | NO-GO | all must pass | NO-GO |

## One-way-ratchet diagnosis

The single path event explains the whole result:

- 2019-04-25 (UP): entered BTCUSDT (the only holding). Equity after entry cost 0.9994 / 0.9954.
- 2019-04-25 to 2019-06-24: BTCUSDT held through the UP regime, drifting to a peak equity of 2.6167 (50 bps) / 2.6062 (90 bps) on 2019-06-24; no rotations, no other entries.
- 2019-06-25 (UP, intraday stop): BTCUSDT daily low breached the 20% stop from the close peak. The stop filled at the stop price (`peak * 0.8`), realising -20.00% gross / -20.60% net (50 bps) / -21.00% net (90 bps) including exit cost. Equity fell to 2.0776 / 2.0589; the all-time drawdown at the decision close became 20.60% / 21.00% (> 15% trigger).
- 2019-06-26 onward: the book was cash and the strategy was paused (drawdown 20.60% / 21.00% is above the 10% resume threshold). Because the all-time peak never resets and cash cannot recover equity, the drawdown could never fall below 10%. The pause therefore became permanent for the remaining 2,710 paused days (61 active/position days total; 2,714 paused-day counter in the scenario totals includes the trigger day's pause state as recorded by the runner).

This is exactly the pre-registered one-way-ratchet property from ADR-110, not a parameter accident: the all-time peak is never reset, the cash book has zero return, and the resume condition (`drawdown < 10%`) is mathematically unreachable once the post-stop drawdown sits above 10%.

## Comparison with M18 / M19

| Metric | M18 50 bps | M18 90 bps | M19 50 bps | M19 90 bps | M20 50 bps | M20 90 bps |
|---|---:|---:|---:|---:|---:|---:|
| Trades | 151 | 151 | 133 | 133 | 1 | 1 |
| Net return | +350.99% | +198.36% | +143.20% | +68.52% | +107.76% | +105.89% |
| NetPF | 1.1569 | 1.1333 | 1.1489 | 1.1106 | 2.1849 | 2.1600 |
| MaxDD | 76.91% | 83.00% | 65.98% | 69.24% | 20.60% | 21.00% |
| MaxDD gate (<=25%) | FAIL | FAIL | FAIL | FAIL | PASS | PASS |
| Min trades gate (>=50) | PASS | PASS | PASS | PASS | FAIL | FAIL |
| All gates | NO-GO | NO-GO | NO-GO | NO-GO | NO-GO | NO-GO |

M20 converts the M19 drawdown failure into a trades failure. The MaxDD improvement is real but economically meaningless because it is produced by halting after one trade; the strategy never demonstrates repeatable behaviour under the locked rule.

## Limitations and integrity notes

- The stop fill is fixed at `peak * 0.8` per ADR-110. Real gap-through fills could be worse; this assumption is optimistic for gap days but does not affect the NO-GO verdict (a worse fill would also halt).
- The replay is scenario-specific because drawdown control depends on the net equity path (50 bps and 90 bps pause at the same structural event here, but with different net drawdowns: 20.60% vs 21.00%).
- The artifact `paused_days` field counts 2,714 / 2,714 in the scenario totals while the row-level paused count is 2,710 over 2,772 rows (62 non-paused rows). The structural finding is identical either way: the pause is permanent after 2019-06-26.
- No parameter was tuned after seeing results. The one-way ratchet was pre-registered in ADR-110 as a known property.
- This evaluation uses only public Nobitex daily OHLCV data and mock-tested code paths; no live orders, no credentials, no budget spend.

## Decision

**NO-GO (do not promote, do not paper-trade, do not loosen gates).**

- MaxDD gate: PASS (20.60% / 21.00% <= 25%).
- NetPF gate: PASS (2.1849 / 2.1600 >= 1.10).
- Min-trades gate: FAIL (1 < 50) - decisive.
- Economic acceptance: NO-GO. Trading authorization: NO-GO.

The all-time drawdown control, as locked, is a structural one-way ratchet for this path: it prevents re-entry after a single early stop and therefore cannot be evaluated as a viable portfolio risk control. This is a negative result to keep on record, not a reason to retune M20 post-hoc.

## Consequences

- M16, M17, M18, M19 and M20 remain NO-GO; this ADR does not alter their records.
- M20 must not be promoted, paper-traded, or used for live selection.
- Any follow-up that changes the peak-reset rule, the pause/resume thresholds, the stop trigger/fill model, or the re-entry rule is a new pre-registered candidate (M21+) and requires its own ADR before evaluation.
- `main` remains untouched.

## Artifacts

- Pre-registration: `config/m20/cs_momentum_global_risk_preregistration.json` (ADR-110)
- Runner: `scripts/run_m20_cs_global_risk.py`
- Tests: `tests/unit/test_m20_global_risk.py`
- Walk-forward artifact: `reports/m20_cs_global_risk_walk_forward.json`
- This record: `docs/architecture/decisions/ADR-111-m20-cs-global-risk-walk-forward.md`

## Addendum (2026-12-14 postmortem, no historical rewrite)

This addendum records integrity/correction notes. The NO-GO result and the historical metrics above are unchanged.

- Trade count: **1 entry / 1 exit / 1 stop exit** (both cost scenarios). This is below the locked minimum-trades gate (**50**) and is a decisive gate failure.
- Permanent halt: the strategy entered the all-time drawdown pause on **2019-06-26** (after the 2019-06-25 BTCUSDT intraday stop) and never resumed; the pause persisted to the end of the evaluated window. This is the pre-registered one-way-ratchet property, a **structural design limitation** of M20 (all-time peak never resets + cash book cannot recover), not a post-hoc interpretation.
- Artifact window mismatch (declared): the ADR text above states `2019-04-25 to 2026-12-08, 2,772 evaluation days`, but the recorded JSON artifact reports `end_date=2026-12-12`, `evaluation_days=2776`, `paused_days=2714`, row-level paused rows `2710` over `2772` rows. The structural finding is identical across these windows/counting views (single trade, permanent halt after 2019-06-26, min-trades gate FAIL, MaxDD/NetPF gates as recorded), but the date/count mismatch is an integrity defect and is explicitly acknowledged here.
- Data/timeframe compliance mismatch (declared): the M20 runner fetched public Nobitex OHLCV using `resolution=D` (`market/udf/history`). For future research this is non-compliant with the project instruction requiring intraday-only resolutions (15m/30m/1h/4h) and deriving daily low from allowed intraday candles only; D/W direct fetch is disallowed going forward. M20 historical artifact remains as-is (NO-GO) and is not rewritten.
- Evaluation provenance (this recorded artifact):
  - Evaluation commit (artifact added): `4e233535c6a9abf9cae532cb0ae26a25448beee6` (`docs(research): record M20 global-risk walk-forward evaluation (NO-GO)`, branch `research/opencode-ci`).
  - Implementation commit: `d809bad31db455655544d9479c1ef8e6a52a76d3`.
  - Artifact path: `reports/m20_cs_global_risk_walk_forward.json`.
  - Artifact SHA256: `6c60cb58ecc3369d5b7cf283c4bed4301efa87b9eeddbf465f8d58252ed61f97`.
  - Artifact source endpoint: `https://apiv2.nobitex.ir/market/udf/history` (public OHLCV, as recorded in artifact).
  - Data cutoff (artifact): `2026-12-12` (end_date), retrieved_at_utc `2026-12-14T05:17:24.216632+00:00`.
- Reproducibility/provenance limitation: the walk-forward was executed outside a tracked GitHub Actions research workflow (local execution). This is non-compliant with the current operating instruction ("all tests/evaluations only in GitHub Actions"). M20 is NOT promoted; the result remains NO-GO. Future runs must use the dedicated research workflow with run ID, dataset SHA256, cutoff, and gate evidence.

Status remains **NO-GO**. Trading authorization remains **NO-GO**. No M20 parameter was changed after observing results.


## Preflight hardening follow-up (2026-12-14, no historical rewrite)

- M20 verdict remains **NO-GO**. No historical metric/result was changed.
- Dependency audit blocker (from `a0c8251` context) remains factual: `orjson==3.13.0` is flagged by `PYSEC-2026-4403/4404/4405/4406`; no fixed PyPI release was observed at hardening time (`3.13.0` latest observed). `orjson` is a transitive dependency required by `ccxt==4.5.89` and `freqtrade==2026.7` (per package metadata). No `pip-audit --ignore-vuln`, no downgrade, no `--no-deps`, no site-packages patch was applied.
- CI was hardened structurally: dependency audit is an independent job (`dependency-audit`) while unit tests/coverage still run in `quality`; overall CI still fails when audit fails. No security/quality gate weakened.
- Evidence status for this hardening change: GitHub Actions run IDs/coverage must be taken from the pushed research commit's Actions runs (no local test/audit execution).
