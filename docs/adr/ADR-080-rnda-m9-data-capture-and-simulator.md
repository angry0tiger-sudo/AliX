# ADR-080: M9 RND-A public capture and fail-closed maker simulator

**Date:** 2026-11-29  
**Status:** CAPTURE_IN_PROGRESS / PROXY_ONLY_DIAGNOSTICS / ECONOMIC_EVALUATION_BLOCKED_BY_NAV  
**Branch:** \`research/nobitex-hf-strategy\`  
**Trial ID:** \`NOBITEX-RNDA-L2-MAKER-01\`  
**Supersedes:** none; this record implements, but does not alter, ADR-079.

## Context and decision

The owner approved execution of M9 engineering for the locked RND-A candidate. This ADR records the capture infrastructure, the deterministic offline queue simulator, and the blockers that prevent an economic evaluation from being run.

The 84-segment public-data workflow is configured as a strictly sequential GitHub Actions run. The earlier dispatch and the latest retry are recorded separately:

- Earlier workflow run: [run #1](https://github.com/angry0tiger-sudo/AliX/actions/runs/46300776984), source commit `a689fafd740c76fc13ec8cb0fc8634262ec78cca`.
- Latest pre-handoff retry: [run #12](https://github.com/angry0tiger-sudo/AliX/actions/runs/46301860157), source commit `b8764e854dff5181374aa65efed46945fe06aed2`.
- Standard CI for the latest retry: [run #2789](https://github.com/angry0tiger-sudo/AliX/actions/runs/46301860001), which failed at Ruff formatting. Ruff lint passed; the strict type-check step was skipped because the preceding format step failed.
- Latest retry passed M9 mock tests and Python compilation, then failed its exact-SHA CI wait. Every segment job was skipped; it produced no segment artifacts and no accepted dataset.
- This revision fixes the single formatting defect. Its commit message carries `[M9-START-CAPTURE]` so the configured push trigger starts one new capture attempt only after the exact-SHA Standard CI preflight succeeds.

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

## Additional preregistration gap: initial NAV absent

The locked \`config/research/nobitex_spot_l2_maker_01.json\` defines quote size as 0.5% of NAV and maximum inventory as 5% of NAV, but contains no \`initial_nav_usdt\` value. The initial state specifies USDT quote currency and zero BTC inventory, which does not define the starting USDT NAV.

The implementation deliberately has no invented default or command-line override. Even if aggressor-side semantics were later verified and the dataset passed every capture gate, the simulator returns \`DATA_BLOCKED: INITIAL_NAV_NOT_PREREGISTERED\` until a separately approved, hash-pinned preregistration amendment specifies the initial NAV. This prevents a hidden sizing choice from changing the locked experiment.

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

The latest confirmed Standard CI failure was not a Mypy failure: Ruff lint passed, and Ruff format identified exactly one formatting-only difference in `scripts/simulate_maker_fills.py`. Strict typing and subsequent quality jobs were skipped by CI dependency ordering. This revision applies Ruff's exact formatting without changing any quality configuration or thresholds. M9 unit tests and bytecode compilation had passed in the failed capture attempt before its exact-commit CI wait.

The revised commit is intended to trigger one new 84-segment workflow run on this research branch. It does not rerun or mutate an older artifact, and the parent workflow still checks that Standard CI is successful on the exact source SHA before segment 1 can start. A full 84-segment collection requires approximately 167 hours 50 minutes of elapsed wall-clock time; the 72-hour requirement is accepted active observation time, not a short single CI job.

The absent initial NAV is intentionally left unresolved. No default, CLI override, or inferred account balance has been introduced. Therefore, even after a valid capture and diagnostic proxy replay, canonical ADR-079 economic acceptance remains unavailable until a separately approved, hash-pinned preregistration amendment supplies the NAV.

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

The 84-segment capture may continue strictly under the above source and safety restrictions. Captured material remains research data only. A replay must remain blocked unless both aggressor-side semantics and the initial NAV preregistration are resolved, and the dataset aggregator accepts the complete hash-pinned corpus.

Even a future screening-gate pass does not authorize Champion promotion or paper/real orders; trial accounting and all prior governance gates remain in force.
