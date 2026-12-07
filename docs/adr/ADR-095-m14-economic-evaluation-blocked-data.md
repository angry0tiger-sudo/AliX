# ADR-095 — M14 Economic Evaluation Gate: BLOCKED_DATA

- **Decision date:** 2026-12-07
- **Status:** **BLOCKED_DATA — economic evaluation not executed**
- **Branch:** \`research/nobitex-hf-strategy\`
- **Current implementation audited:** \`95f51cf30ddb30f79b461ace87333a114db99baa\`
- **Prere​​gistration:** [ADR-094](ADR-094-m14-cross-sectional-momentum-preregistration.md)
- **Trial ID:** \`NOBITEX-M14-5ALT-RIDGE-TOP2-7D-01\`
- **Latest Standard CI:** [Run #2880](https://github.com/angry0tiger-sudo/AliX/actions/runs/47892297990) — **SUCCESS**
- **Latest attempted M14 acquisition:** [Run #4](https://github.com/angry0tiger-sudo/AliX/actions/runs/47887384665) — acquisition job skipped because its reusable Standard CI failed
- **Initial M14 evaluation attempt:** [Run #1](https://github.com/angry0tiger-sudo/AliX/actions/runs/47884558172) — evaluation job skipped because its reusable Standard CI failed

## 1. Decision

The M14 implementation and Standard CI quality gates are now green on the current research branch. However, the registered daily altcoin dataset is **not present in the current branch tree**, and no successful M14 acquisition artifact exists from the attempted acquisition runs.

The economic evaluator therefore has no valid M14 daily input panel. The fixed M14 trial cannot be evaluated under ADR-094 without that panel.

**Decision: BLOCKED_DATA. This is not an empirical economic NO-GO and must not be reported as one.** No valid NetPF, MaxDD or trade count was produced. It is also not evidence that the cross-sectional momentum hypothesis has or has not produced alpha. The trial remains unevaluated; it is not closed as an economic failure.

## 2. Standard CI evidence

The latest branch commit at the time of this audit is:

- Commit: \`95f51cf30ddb30f79b461ace87333a114db99baa\`
- Commit message: \`fix(m14): restore GitHub Actions expression interpolation\`
- Standard CI run: [Run #2880](https://github.com/angry0tiger-sudo/AliX/actions/runs/47892297990)
- Result: \`completed / success\`

All four primary jobs completed successfully:

- \`quality\`
- \`postgres-integration\`
- \`freqtrade-runtime-smoke\`
- \`four-arm-lock-bare-env\`

The Quality job completed all registered checks successfully, including source compilation, Ruff lint, Ruff formatting, strict Mypy, Security scan, runtime dependency resolution, transitive lock verification, dependency audit, architecture contracts, Xenon complexity gate, mock-only unit tests, synthetic Phase 9/Phase 7 contracts and safety/documentation checks.

No further CI code correction was required during this resume. The implementation and workflow fixes already exist in the branch history; this ADR does not rewrite or squash that history.

## 3. M14 data availability audit

ADR-094 requires five immutable Nobitex daily CSV files and their per-symbol manifests under:

\`data/nobitex/prehack/m14/\`

Expected symbols:

- \`ETHUSDT\`
- \`ADAUSDT\`
- \`XRPUSDT\`
- \`DOGEUSDT\`
- \`LINKUSDT\`

The recursive tree of the current branch commit contains no \`data/nobitex/prehack/m14/\` directory, no M14 daily CSVs, no M14 per-symbol manifests, and no aggregate M14 manifest/checksum.

The only five matching altcoin price files present in the branch are the previously retained **M7 hourly** Nobitex datasets:

| Symbol | Existing file | Blob SHA |
|---|---|---|
| ETHUSDT | \`data/nobitex/prehack/m7/ethusdt_1h.csv\` | \`8aab986e77c07dc8b7fcf07486830de97c1b7ed9\` |
| ADAUSDT | \`data/nobitex/prehack/m7/adausdt_1h.csv\` | \`b92616e473ada47adc1eebea310db9b646cf1e5b\` |
| XRPUSDT | \`data/nobitex/prehack/m7/xrpusdt_1h.csv\` | \`7ec6e84efb6b75d0592a5e76e7ddbc5df009ca53\` |
| DOGEUSDT | \`data/nobitex/prehack/m7/dogeusdt_1h.csv\` | \`4de54425e23cfdd44dd809a4d94f7d7ae519f9d6\` |
| LINKUSDT | \`data/nobitex/prehack/m7/linkusdt_1h.csv\` | \`8fb8862aef69482b724e03e4b67053f617d8c97b\` |

These are hourly files, not the daily \`resolution=D\` input required by the locked M14 data-source contract. They must not be relabelled as daily data or silently resampled to satisfy the M14 evaluator. Doing so would change the registered input protocol and invalidate the trial identity.

The GitHub Actions artifact inventory contains no M14 daily acquisition or M14 evaluation result artifact.

## 4. Acquisition and evaluation execution history

The four M14 acquisition attempts did not produce the dataset:

| Acquisition attempt | Run ID | Result |
|---|---:|---|
| #1 | \`47884558137\` | Standard CI Quality failed; \`acquire\` skipped |
| #2 | \`47885012432\` | Standard CI Quality failed; \`acquire\` skipped |
| #3 | \`47886736152\` | Standard CI Quality failed; \`acquire\` skipped |
| #4 | \`47887384665\` | Standard CI Quality failed; \`acquire\` skipped |

The initial M14 economic evaluation attempt, Run #1 (\`47884558172\`), also skipped its \`evaluate\` job because the reusable Standard CI Quality job failed. No fitting, walk-forward scoring, cost accounting or portfolio replay was performed.

The later successful CI Run #2880 repaired the CI gate but did not retroactively execute the skipped acquisition job. The current branch remains without the M14 daily data files.

## 5. Economic metrics and gate status

No M14 economic evaluation ran against the registered daily panel. Consequently, all economic metrics are unavailable:

| Cost scenario | NetPF | MaxDD | Completed asset trades | Gate status |
|---:|---:|---:|---:|---|
| 50 bps | N/A | N/A | N/A | NOT EVALUATED — BLOCKED_DATA |
| 90 bps | N/A | N/A | N/A | NOT EVALUATED — BLOCKED_DATA |

Registered thresholds remain unchanged:

- \`NetPF >= 1.10\`
- \`Completed asset trades >= 50\`
- \`MaxDD <= 15%\`
- Both cost scenarios must independently pass all three thresholds.

It is invalid to substitute zero for any unavailable metric, infer metrics from M7 hourly files, or label this data-availability block as a measured strategy loss.

## 6. Scope, safety and change control

During this resume:

- No new market-data capture was performed.
- No M7 hourly file was converted or substituted for M14 daily data.
- No external venue or alternative provider was used.
- No Holdout or Post-hack data was accessed.
- No private API call, paid data/service, paper order or real order was used.
- No trading permission or Champion was created.

Safety state remains:

- \`Champion = null\`
- \`order_permission = false\`
- \`trading_authorization = NO-GO\`
- \`private_api_calls = 0\`
- \`real_order_attempts = 0\`
- \`paper_orders = 0\`
- \`holdout_access = false\`
- \`posthack_access = false\`

The preregistration in ADR-094 remains locked. A future valid evaluation requires the exact five-symbol M14 daily Nobitex panel, each CSV and per-symbol manifest, plus the aggregate manifest and SHA-256 sidecar, to be available at the preregistered path. Any use of hourly-to-daily resampling or a different source requires a superseding preregistration before outcomes are observed.

## 7. Main branch integrity

The current \`main\` ref remains:

- Commit SHA: \`a1c1a658906cd79be62796885e3ed782b66a267d\`
- Required Tree SHA: \`5761c6c34143f8e6924f53a4e745c48932a5f791\`

The M14 work and this ADR are confined to \`research/nobitex-hf-strategy\`. The \`main\` branch has not been modified.

## 8. Final disposition

**M14 status: BLOCKED_DATA — NOT ECONOMICALLY EVALUATED.**

Standard CI is fully green, but there is no M14 daily panel in the repository or a successful acquisition artifact. Therefore no economic PASS/NO-GO verdict can be issued and no claim of a first economic edge is supported. The M14 strategy path is neither accepted nor economically closed by this record.
