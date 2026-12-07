# ADR-096 — M14 Daily Acquisition and Evaluation: BLOCKED_WORKFLOW_STARTUP

- **Decision date:** 2026-12-07
- **Status:** **BLOCKED_WORKFLOW_STARTUP — acquisition and economic evaluation not executed**
- **Branch:** \`research/nobitex-hf-strategy\`
- **Latest audited branch HEAD before this ADR:** \`695f8de1d99433c34b5fa3672bfe0c354ceff57d\`
- **New workflow:** \`.github/workflows/m14-daily-acquisition.yml\`
- **Fetcher:** \`scripts/fetch_m14_nobitex_daily.py\`
- **Economic evaluator:** \`scripts/run_m14_cross_sectional.py\`
- **Trial ID:** \`NOBITEX-M14-5ALT-RIDGE-TOP2-7D-01\`
- **Latest successful code CI carried forward:** [Run #2880](https://github.com/angry0tiger-sudo/AliX/actions/runs/47892297990), SHA \`95f51cf30ddb30f79b461ace87333a114db99baa\`
- **New trigger-commit CI:** [Run #47900391953](https://github.com/angry0tiger-sudo/AliX/actions/runs/47900391953) — \`startup_failure\`, no jobs created
- **Older documentation CI:** [Run #2881](https://github.com/angry0tiger-sudo/AliX/actions/runs/47899667986) — still queued, no jobs created at audit time

## 1. Decision

A dedicated, non-scheduled M14 daily acquisition workflow has been added to the research branch. The workflow reuses the already implemented fixed-universe Nobitex public UDF fetcher, validates CSV hashes and manifests, uploads an immutable artifact, and commits the acquired files to the research branch only after successful validation.

However, GitHub Actions did not start the acquisition workflow during this execution window. One push-triggered Standard CI run ended in \`startup_failure\` before any job was created. A separate Standard CI run remained queued without jobs. The GitHub Actions workflow registry did not return a workflow record for the new workflow path, and the known existing acquisition workflow did not produce a new run for the fallback marker push.

The acquisition was therefore **not executed**. No daily CSV, per-symbol manifest, aggregate manifest, or M14 data artifact was created. The economic evaluator was not triggered.

**Decision: BLOCKED_WORKFLOW_STARTUP. This is neither an economic PASS nor an economic NO-GO.** No NetPF, MaxDD or trade count exists for either cost scenario.

## 2. New workflow implementation

The following new file is present on the research branch:

\`.github/workflows/m14-daily-acquisition.yml\`

Its triggers are limited to:
- \`workflow_dispatch\`
- a push to \`research/nobitex-hf-strategy\` that changes \`docs/research/M14_DAILY_ACQUISITION_TRIGGER.txt\`

There is no \`schedule\` trigger.

The workflow:
- Calls the reusable Standard CI workflow and requires it to succeed before the acquisition job starts.
- Checks out the exact triggering commit.
- Executes \`python -m scripts.fetch_m14_nobitex_daily\`.
- Uses only Nobitex public UDF \`GET /market/udf/history\` with \`resolution=D\`.
- Uses the locked five-symbol universe: ETHUSDT, ADAUSDT, XRPUSDT, DOGEUSDT and LINKUSDT.
- Uses the fixed PRE-HACK request boundary from ADR-094: 2021-10-31 20:30 UTC through 2025-06-17 20:30 UTC.
- Refuses to overwrite a populated M14 immutable destination.
- Checks each CSV, row count, symbol manifest, CSV SHA-256, aggregate manifest and aggregate SHA-256 sidecar.
- Reports histories shorter than 730 days and native gaps without fabricating or padding candles.
- Uploads an artifact and commits validated data only on successful completion.

The workflow expressions for \`github.sha\` and \`github.run_id\` were corrected before the final trigger attempt. The current branch contains the corrected file.

## 3. Trigger and execution evidence

The following commits were pushed to the research branch:

| Commit | Purpose |
|---|---|
| \`ed5a3b5b6aa30ed8d6d5bc0b862dd108488de85f\` | Add the new M14 daily acquisition workflow |
| \`b2b4f87a2bc05d67d0e2654fb8cff978fdc33f1e\` | Initial one-time acquisition trigger |
| \`ceaf4ba95ac5c4d271ce58a2289781ff12691905\` | Correct GitHub Actions expressions and retrigger |
| \`695f8de1d99433c34b5fa3672bfe0c354ceff57d\` | Push-trigger fallback through the previously registered M14 acquisition marker |

Evidence:
- Standard CI Run #47900391953 on \`b2b4f87\` completed with \`startup_failure\`; GitHub returned no jobs for the run.
- Re-running failed jobs for Run #47900391953 was rejected with HTTP 403, \`workflow run cannot be retried\`.
- Standard CI Run #2881 on \`19bb514\` remained \`queued\`, with no jobs created.
- The GitHub Actions workflow lookup for \`.github/workflows/m14-daily-acquisition.yml\` returned 404; the existing \`m14-data-acquisition.yml\` workflow remained listed as active, but the latest fallback push did not create a new acquisition run.
- No acquisition or evaluation run was present for the final trigger commit at audit time.

These are GitHub Actions startup/dispatch outcomes, not failures from Nobitex or from the M14 Python fetcher. No evidence shows that the fetcher made a network request.

## 4. Data availability

The required destination remains absent:

\`data/nobitex/prehack/m14/\`

The current branch tree contains no:
- \`ethusdt_1d.csv\`, \`adausdt_1d.csv\`, \`xrpusdt_1d.csv\`, \`dogeusdt_1d.csv\`, \`linkusdt_1d.csv\`
- per-symbol \`.manifest.json\` files
- \`m14_data_manifest.json\`
- \`m14_data_manifest.json.sha256\`
- successful M14 daily acquisition artifact

The existing M7 hourly files were not converted or substituted. No data was fetched locally or through another provider.

## 5. Economic evaluation

The registered economic thresholds remain unchanged:

- \`NetPF >= 1.10\`
- \`Completed asset trades >= 50\`
- \`MaxDD <= 15%\`
- Both 50 bps and 90 bps must independently pass all three gates.

No M14 daily panel was acquired, so the evaluator was not run and metrics remain unavailable:

| Cost scenario | NetPF | MaxDD | Completed asset trades | Status |
|---:|---:|---:|---:|---|
| 50 bps | N/A | N/A | N/A | NOT RUN — BLOCKED_WORKFLOW_STARTUP |
| 90 bps | N/A | N/A | N/A | NOT RUN — BLOCKED_WORKFLOW_STARTUP |

This is not evidence that the cross-sectional strategy has failed economically. It is also not evidence of a first economic edge. M14 remains unevaluated.

## 6. Safety controls

During this attempt:
- No payment, paid data, or paid service was used.
- No external market-data venue was used.
- No private Nobitex API, credential or account endpoint was used.
- No Holdout or Post-hack data was accessed.
- No paper order or real order was submitted.
- No new BTC data was captured.
- No hourly data was relabelled or substituted for the preregistered daily input.

Safety state remains:

- \`Champion = null\`
- \`order_permission = false\`
- \`trading_authorization = NO-GO\`
- \`private_api_calls = 0\`
- \`real_order_attempts = 0\`
- \`paper_orders = 0\`
- \`holdout_access = false\`
- \`posthack_access = false\`

## 7. Main branch integrity

At the end of this attempt, \`main\` remains:

- Commit SHA: \`a1c1a658906cd79be62796885e3ed782b66a267d\`
- Required Tree SHA: \`5761c6c34143f8e6924f53a4e745c48932a5f791\`

All new files and trigger markers are confined to \`research/nobitex-hf-strategy\`.

## 8. Final disposition

**M14 status: BLOCKED_WORKFLOW_STARTUP — NO DAILY DATA ACQUISITION AND NO ECONOMIC EVALUATION.**

The new acquisition workflow and corrected trigger configuration are recorded on the research branch, but GitHub Actions did not start the acquisition job. Until a successful Actions run produces and commits the five Nobitex daily CSVs and manifests, the M14 evaluation workflow must remain untriggered. No economic verdict is authorized by this record.
