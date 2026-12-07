# ADR-096 — M14 Daily Acquisition and Cross-Sectional Evaluation

- **Decision date:** 2026-12-07
- **Status:** **COMPLETED_NO_GO_RESEARCH_ONLY**
- **Branch:** `research/nobitex-hf-strategy`
- **Current audited research HEAD:** `92d011f8d803b904c162b49982b2d0e06d585f91`
- **Trial ID:** `NOBITEX-M14-5ALT-RIDGE-TOP2-7D-01`
- **Preregistration:** ADR-094, unchanged and locked
- **Acquisition workflow:** `.github/workflows/m14-daily-acquisition.yml`
- **Evaluator workflow:** `.github/workflows/m14-cross-sectional-evaluation.yml`
- **Fetcher:** `scripts/fetch_m14_nobitex_daily.py`
- **Timestamp policy:** `scripts/m14_daily_time.py`
- **Economic evaluator:** `scripts/run_m14_cross_sectional.py`

## 1. Final decision

M14 daily acquisition and its preregistered expanding walk-forward evaluation completed successfully on GitHub Actions.

**Economic verdict: NO_GO.** Neither registered cost scenario passes the economic gates. Both scenarios produced more than the minimum number of completed asset trades, but NetPF was below 1.10 and MaxDD was far above 15%.

This is a completed PRE-HACK research result, not a deployment approval or a fresh holdout confirmation. It does not create a Champion and does not authorize paper or real trading.

## 2. Timestamp diagnosis and accepted interval policy

The diagnostic acquisition Run `47906334911` identified the ETHUSDT timestamp pair:

| Field | Value |
|---|---:|
| Prior timestamp | `1647894600` |
| Prior UTC | 2022-03-21 20:30:00 |
| Current timestamp | `1647977400` |
| Current UTC | 2022-03-22 19:30:00 |
| Delta | **82,800 seconds (23 hours)** |

This was a one-hour daily-boundary shift, not a multi-day gap. The former exact-`86400` check incorrectly rejected this adjacent daily candle.

The corrected shared interval policy is:
- Minimum accepted adjacent daily interval: **82,800 seconds (23 hours)**.
- Maximum accepted adjacent daily interval: **90,000 seconds (25 hours)**.
- Positive intervals outside that band are preserved in raw source data and recorded as explicit `daily_gaps` and `missing_daily_intervals`; they are not interpolated, resampled, or silently normalized.
- Duplicate or non-monotonic timestamps remain hard failures.
- Feature, label and execution windows that cross an out-of-tolerance gap are not eligible.
- Weekly decision cadence is calculated from cumulative daily-step indices, including explicit missing-day steps, rather than counting every seventh available row.

The evaluator's minimum-history lookup was also aligned with the actual ADR-094 preregistration key `data.minimum_history_days_per_altcoin` (730 days). Regression tests protect this field contract.

No ADR-094 feature, model, alpha, ranking, cadence, stop/take-profit, holding period, cost, fold, universe, data boundary or economic threshold was changed.

## 3. Implementation and quality evidence

The research branch contains:
- `scripts/m14_daily_time.py` — shared 23–25 hour adjacent-daily interval policy, explicit gap counting and cumulative daily-step indices.
- Updated `scripts/fetch_m14_nobitex_daily.py` — retains 23–25 hour daily candles and records out-of-band gaps.
- Updated `scripts/run_m14_cross_sectional.py` — validates manifest gap records, keeps valid DST-shifted windows eligible, excludes windows spanning larger gaps, uses registered daily-step weekly cadence, and reads the ADR-094 minimum-history key.
- Mock-only regression coverage in `tests/unit/test_m14_daily_time.py`, `tests/unit/test_fetch_m14_nobitex_daily.py` and `tests/unit/test_m14_cross_sectional.py`.
- Acquisition workflow manifest verification updated to recompute the gap records and interval policy from retained CSV timestamps.

The strict project gates were not weakened. Ruff lint/format, strict Mypy, Bandit, dependency resolution and audit, transitive lock, architecture contracts, Xenon complexity, Unit tests with the 90% coverage threshold, synthetic Phase 9/7 tests, safety contracts and documentation checks passed on the final evaluation commit.

- Final evaluation Run: [`47917819764`](https://github.com/angry0tiger-sudo/AliX/actions/runs/47917819764) — **success**
- Evaluation commit: `92d011f8d803b904c162b49982b2d0e06d585f91`
- All four reusable Standard CI jobs in that run completed successfully.
- The evaluation Job also passed the M14 mock-only contracts, immutable panel check, economic evaluation and report-safety validation.

Two intermediate evaluation attempts did not produce an economic result:
- Run `47914728517` exposed a malformed multiline shell invocation in the workflow; the evaluator command was converted to one explicit single-line invocation.
- Run `47916430900` exposed a mismatch between the evaluator's minimum-history key and ADR-094; the evaluator was corrected to use `minimum_history_days_per_altcoin`, with regression coverage.

Only the successful final Run above is used for the economic verdict.

## 4. Immutable daily data acquisition

The successful acquisition Run was [`47912880875`](https://github.com/angry0tiger-sudo/AliX/actions/runs/47912880875). Its Standard CI dependency Run `47912880830` succeeded. The `acquire-daily` Job completed all steps, including source fetch, manifest/hash validation, artifact upload and append-only data commit.

The data commit is:

`fd3e4c335367b43610b35a24bd3d2e83a9a99050`

Commit message: `data(m14): retain immutable Nobitex daily altcoin panel`

Retained directory:

`data/nobitex/prehack/m14/`

The five assets are complete:

| Symbol | Rows | History days | Missing daily intervals | CSV SHA-256 |
|---|---:|---:|---:|---|
| ETHUSDT | 1325 | 1325 | 0 | `5afa4911f23602567b26caac9913b192216834f4d70f49a48d8512222e811671` |
| ADAUSDT | 1325 | 1325 | 0 | `7ac7776dd49d089c7247eebd32c14481497e472bf52390890217405887b71d0a` |
| XRPUSDT | 1325 | 1325 | 0 | `fb0b2d2718dfa79f7445bfd02e9d8fa538b963e31bf01d37a7ae5bab1a5d183b` |
| DOGEUSDT | 1325 | 1325 | 0 | `f553273647235413e61ef117144b296e495f2e481fd1bc81c8002bca971e635b` |
| LINKUSDT | 1325 | 1325 | 0 | `d3900d6ea57bbc0ffcbf2c0d959fa5e31e524b8a06f0aee8d764aa53d8e5b437` |

For all five symbols:
- `minimum_two_year_history_met = true`
- `daily_gaps = []`
- `missing_daily_intervals = 0`
- `request_errors = []`
- Each first candle begins at `1635712200` (2021-10-31 20:30:00 UTC).
- Each last retained candle begins at `1750105800` (2025-06-16 20:30:00 UTC) and closes at the fixed cutoff `1750192200` (2025-06-17 20:30:00 UTC).

Aggregate manifest:
- `capture_status = COMPLETE`
- Aggregate manifest SHA-256: `3089b35becbdc11d6671de6350c4da88bfcecbc28b2530f75f09809a32388d8a`
- SHA-256 sidecar: `m14_data_manifest.json.sha256`, matching the aggregate hash.
- The acquisition artifact was `alix-m14-daily-nobitex-prehack-47912880875`.

The five daily CSVs were fetched only from Nobitex public UDF `GET /market/udf/history`, `resolution=D`, over the registered PRE-HACK boundary. No credentials, private API, paid source, external venue, backfill, interpolation, Holdout/Post-hack data, or new BTC capture was used.

## 5. Economic evaluation results

Final evaluation:
- Run: [`47917819764`](https://github.com/angry0tiger-sudo/AliX/actions/runs/47917819764)
- Evaluated commit: `92d011f8d803b904c162b49982b2d0e06d585f91`
- Trial ID: `NOBITEX-M14-5ALT-RIDGE-TOP2-7D-01`
- Data status: `TWO_YEAR_HISTORY_AVAILABLE`
- Completed cohorts: **131**
- Skipped decisions: one `execution_path_incomplete`; zero `missing_features`; zero `training_not_ready`
- BTC benchmark observations: **131**
- Result artifact: `alix-m14-cross-sectional-results-47917819764`, artifact ID `16105330522`, 98,504 bytes, not expired.

| Cost scenario | NetPF | MaxDD | Completed asset trades | NetPF ≥ 1.10 | Trades ≥ 50 | MaxDD ≤ 15% |
|---:|---:|---:|---:|---|---|---|
| 50 bps | **0.912699** | **64.9643%** | **262** | FAIL | PASS | FAIL |
| 90 bps | **0.803139** | **74.9070%** | **262** | FAIL | PASS | FAIL |

**Overall verdict: `NO_GO`.** Both cost scenarios fail two of the three registered economic gates. The trial is complete and no parameter tuning, asset substitution, fold exclusion or cost alteration is authorized by this result.

## 6. Safety and authorization state

The successful evaluation's report-safety step passed. Safety remains:

- `Champion = null`
- `order_permission = false`
- `trading_authorization = NO-GO`
- `private_api_calls = 0`
- `exchange_network_calls_during_evaluation = 0`
- `real_order_attempts = 0`
- `paper_orders = 0`
- `holdout_access = false`
- `posthack_access = false`
- `main_branch_modified = false`

All data acquisition, fitting and evaluation ran in GitHub Actions. No local strategy execution, paid data, credentials, private endpoints, external venue calls, Holdout/Post-hack reads, paper orders or real orders were used.

## 7. Main branch integrity

Final independent verification:

- `main` HEAD: `411df535b75cd668e80423ea6c64f87b95e5b86b`
- Required `main` Tree SHA: `5761c6c34143f8e6924f53a4e745c48932a5f791`
- Final research HEAD at evaluation: `92d011f8d803b904c162b49982b2d0e06d585f91`

The M14 code, markers, five daily CSVs, manifests and evaluation artifacts remain confined to `research/nobitex-hf-strategy`. The `main` branch was not modified.

## 8. Final disposition

**M14: COMPLETED — ECONOMIC NO-GO (RESEARCH ONLY).**

Acquisition and economic evaluation are complete, data integrity and PRE-HACK boundaries were verified, and the final research result is recorded above. The registered model produced insufficient NetPF and excessive drawdown at both 50 bps and 90 bps. M14 is therefore closed as a research NO-GO under ADR-094's unchanged gates. No Champion is nominated and no trading permission is granted.
