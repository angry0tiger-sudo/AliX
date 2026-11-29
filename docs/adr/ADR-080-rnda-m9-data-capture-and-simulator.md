# ADR-080: M9 RND-A public capture and fail-closed maker simulator

**Date:** 2026-11-29  
**Status:** CAPTURE_PENDING_EXACT_SHA_CI / PROXY_ONLY_DIAGNOSTICS / CONFIRMATORY_ECONOMICS_BLOCKED_BY_TRADE_SIDE_SEMANTICS  
**Branch:** \`research/nobitex-hf-strategy\`  
**Trial ID:** \`NOBITEX-RNDA-L2-MAKER-01\`  
**Supersedes:** none; this record implements, but does not alter, ADR-079.

## Context and decision

The Owner approved execution of M9 engineering for the locked RND-A candidate. This ADR records the public capture infrastructure, deterministic offline queue simulator, the 2026-11-30 simulation-NAV amendment, and the remaining trade-side semantics restriction.

The 84-segment public-data workflow is configured as a strictly sequential GitHub Actions run. The prior attempts are recorded separately:

- Earlier workflow run #1: [run #1](https://github.com/angry0tiger-sudo/AliX/actions/runs/46300776984), source commit a689fafd740c76fc13ec8cb0fc8634262ec78cca.
- Latest pre-handoff retry #20: [run #20](https://github.com/angry0tiger-sudo/AliX/actions/runs/46308033001), source commit 20b2172fe5a9aa376e4e458c57c70181730e3933. Its dedicated M9 tests and Python compilation passed, but preflight stopped because exact-SHA Standard CI was not green; all 84 segment jobs were skipped and no segment artifacts were produced.
- Standard CI #2797: [run #2797](https://github.com/angry0tiger-sudo/AliX/actions/runs/46308032820) passed Ruff lint, Ruff format, strict Mypy, security, dependency and architecture checks, then failed only at Xenon. The exact rank-C blocks were _safety_reasons, _validate_capture_coverage, and QueueReplay._try_submit_quote; the configured Xenon maximum remains B.
- This change decomposes those three functions without changing their predicates or reason codes. It also removes 15 literal backslashes from GitHub Actions expressions in the reusable segment workflow, repairing input/output interpolation, and adds a branch-guarded workflow_dispatch trigger.
- The parent workflow still declares exactly 84 sequential segment jobs, followed by its existing aggregate and offline-simulation job. A push of the commit tagged [M9-START-CAPTURE] starts preflight; segment 1 remains blocked until Standard CI reports SUCCESS for that exact commit SHA.
## Trade-side semantics: PROXY_ONLY, NOT VERIFIED

Official Nobitex public WebSocket and REST market-data references expose `type=buy/sell`, but do not explicitly define the field as the taker/aggressor side. The sample value and enumerated values do not establish which participant initiated a matched trade.

Following the Owner's 2026-11-29 directive, the implementation now uses the explicit provisional mapping `buy -> BUY_AGGRESSOR` and `sell -> SELL_AGGRESSOR` **only as a diagnostic proxy**. The pinned file `config/research/nobitex_trade_side_verification.json` records `status=PROXY_ONLY`, retains `type_to_aggressor=null`, and stores the assumption separately under `proxy_type_to_aggressor`. The inverse mapping remains plausible; the official semantics are not verified.

The simulator accepts this proxy only through a separate, explicit diagnostic path. Every resulting report is labeled `PROXY_ONLY_DIAGNOSTIC`, records `trade_side_semantics_verified=false`, is marked ineligible for ADR-079 confirmatory gates, and forces the overall verdict to `PROXY_ONLY_DIAGNOSTIC_NO_GO` regardless of the raw numerical screening gates. The strict `load_verified_trade_mapping` path still rejects the proxy. No future-price inference is permitted.

A future status change to `VERIFIED` still requires an authoritative explicit definition, an evidence URL and excerpt, a verified mapping, and a separately reviewed hash-pinned verifier update. Data collection does not imply that this gate has passed.
## Capture workflow

The parent workflow contains 84 strictly sequential reusable segment jobs. Each segment:

- captures 110 minutes for Nobitex Spot BTCUSDT only;
- waits at least 600 seconds after the previous segment's recorded finish;
- uses unauthenticated public orderbook REST/WS and public WebSocket trades only;
- suppresses REST trade-history seeding so the trade ledger contains WebSocket observations only;
- records exchange and capture timestamps, publisher offsets, gap/reconnect/error records, and per-file SHA-256 hashes;
- records public BTCUSDT amount step, price tick and minimum USDT order notional from the public \`/v2/options\` endpoint;
- retains rejected or incomplete segments with an explicit rejection reason instead of silently deleting or repairing them.

The aggregator requires all 84 hash-valid segment manifests, at least 72 accepted active hours, day and night coverage, a 7-day observation window, stable public market precision metadata, measured inter-segment gaps, and preserved publisher offsets and gap records. It emits raw-observation and accepted-only files separately. No interpolation or forward fill is allowed.

The target capture window is 84 × 110 minutes plus 83 × 10-minute gaps, nominally 167 hours 50 minutes. The workflow is active, but at this time no completed capture dataset or accepted-hour total exists.

## Simulator implementation

The offline-only \`scripts/simulate_maker_fills.py\` implements the ADR-079 queue contract:

- visible queue ahead is the displayed size multiplied by 1.25;
- book cancellations do not reduce queue ahead;
- only a verified opposing aggressor print at the exact resting quote price consumes queue;
- partial fills are supported;
- order arrival and cancel acknowledgement latency are each 250 ms;
- quote TTL is 5 seconds and book age is capped at 1 second;
- marketable-at-arrival quotes are rejected rather than converted to taker executions;
- the strategy is single-sided, long-only, and cycles passively from flat to inventory and back to flat;
- incomplete final inventory is not a completed cycle;
- public amount/price precision and minimum notional are applied when quoting.

The simulator is a deterministic file replay. It contains no exchange connection, order submission, paper-order module, or live execution path. It validates dataset and source hashes before evaluation. If the trade-side mapping is `PROXY_ONLY`, it may produce diagnostic numbers only; those numbers are categorically ineligible for ADR-079 confirmatory gate passage and can never authorize promotion.

## Owner-approved fixed simulation NAV (2026-11-30)

Following the Owner's explicit directive, the preregistered configuration now records evaluation.initial_nav_usdt=1000.0, with companion markers identifying it as an owner-approved simulation assumption and recording the approval date. The Persian preregistration and ADR-079 amendment carry the same value.

This is an offline replay sizing parameter, **not** an actual Nobitex account balance, real capital, or verified account NAV. The frozen 0.5% quote fraction therefore means a 5.0 USDT quote ceiling, while the 5% inventory fraction means a 50.0 USDT inventory ceiling. Runtime overrides that disagree with the registered NAV remain fail-closed. The former INITIAL_NAV_NOT_PREREGISTERED blocker is resolved for the offline simulator; trade-side semantics remain PROXY_ONLY and unverified.


## Current disposition

No accepted 84-segment dataset exists as of this revision, so no market replay has been run. The diagnostic proxy is configured but is not source-verified. A separate, independent blocker remains: the preregistered configuration still has no `initial_nav_usdt` value. No 50 bps or 90 bps performance metrics are available:

| Metric | 50 bps | 90 bps |
|---|---:|---:|
| NetPF | \`null\` | \`null\` |
| MaxDD | \`null\` | \`null\` |
| Completed OOS cycles | \`null\` | \`null\` |
| Economic gate verdict | \`DATA_BLOCKED\` | \`DATA_BLOCKED\` |

These nulls mean **not evaluated**, not zero and not a measured loss. No ADR-079 economic gate can be judged from capture-workflow validation or synthetic unit tests.

## CI remediation and data collection status

The latest Standard CI failure was exactly the three Xenon rank-C functions described above. Ruff lint, Ruff formatting, strict typing, security, dependency validation, and architecture checks all passed on #2797. This revision decomposes those functions while preserving all safety predicates and the configured Xenon thresholds. The M9 test and compile gates had already passed on Capture #20; the new capture preflight repeats them on the new exact SHA.

The parent workflow's push trigger starts a fresh 84-segment run for this commit, while its preflight waits up to 30 minutes for Standard CI SUCCESS on that exact SHA. The 84 segment jobs remain strictly sequential; each captures 110 minutes and waits at least 10 minutes after the preceding segment. The nominal elapsed capture duration is 167 hours 50 minutes. After segment 84, the existing aggregate_dataset job downloads artifacts, validates hashes, builds the aggregate dataset, and runs the offline simulator or emits an explicit DATA_BLOCKED report. A one-time seven-day automation is scheduled to verify the result and ensure no post-processing step is silently missed, without duplicating capture.

The initial NAV blocker is resolved only for offline simulation using the Owner's declared 1,000.0 USDT assumption. Trade-side semantics remain PROXY_ONLY and source-unverified, so even successful numeric replay outputs remain diagnostic and categorically ineligible for ADR-079 confirmatory acceptance.


## Safety and governance

The following remain unchanged:

- \`Champion=null\`
- \`order_permission=false\`
- \`trading_authorization=NO-GO\`
- \`paper_orders=false\`
- \`real_orders=false\`
- \`private_api_calls=0\`
- \`holdout_access=false\`
- \`posthack_access=false\`
- \`GLOBAL_N=UNKNOWN\`
- \`GLOBAL_DSR=NOT_COMPUTABLE\`

No external venue prices, paid data, secrets, private endpoints, or orders were used. The workflow uses free GitHub Actions and public Nobitex market-data endpoints only.

The protected \`main\` branch was not modified. Its HEAD remains \`a1c1a658906cd79be62796885e3ed782b66a267d\`; the required tree SHA remains \`5761c6c34143f8e6924f53a4e745c48932a5f791\`.

## Consequences and next allowed work

The 84-segment capture may continue strictly under the above source and safety restrictions. Captured material remains research data only. A diagnostic replay may run once the aggregator accepts the complete hash-pinned corpus, using the owner-approved 1,000.0 USDT simulation NAV. Confirmatory economic acceptance remains blocked until aggressor-side semantics are authoritatively verified; proxy-only numerical outputs cannot qualify for ADR-079 gates.

Even a future screening-gate pass does not authorize Champion promotion or paper/real orders; trial accounting and all prior governance gates remain in force.
