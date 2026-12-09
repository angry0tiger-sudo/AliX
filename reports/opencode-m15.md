

✗ Read  failed [path=/home/runner/work/AliX/AliX/docs/knowledge_base/OPEN_TASKS.md]
Error: The read tool was called with invalid arguments: SchemaError(Missing key
  at ["filePath"]).
Please rewrite the input so it satisfies the expected schema.
✗ Read  failed [path=/home/runner/work/AliX/AliX/docs/knowledge_base/PROJECT_RULES.md]
Error: The read tool was called with invalid arguments: SchemaError(Missing key
  at ["filePath"]).
Please rewrite the input so it satisfies the expected schema.

$ git branch -r
origin/chore/enable-v4d-audit-dispatch
  origin/chore/expose-ai-training-workflow
  origin/chore/expose-shadow-validation-workflow
  origin/feat/deap-sample-gates-timeframe-coverage
  origin/feat/phase-10-reporting-scheduler-public-research
  origin/feat/phase-9-e2e-final-preparation
  origin/feat/technical-only-model-approval-shadow
  origin/fix/main-mypy-errors
  origin/fix/shadow-hmm-approval-nesting
  origin/fix/stage-b-feature-availability
  origin/fix/stage-b-pythonpath
  origin/main
  origin/ops/phase-10-public-data-run-2026-10-23
  origin/release/nobitex-mvp
  origin/research/adaptive-autonomous-ai
  origin/research/ai-core-rebuild
  origin/research/alternative-data-pivot
  origin/research/autonomous-meta-strategy
  origin/research/checkpoint-sweep-diagnostic
  origin/research/crash-recovery-mechanism
  origin/research/fourarm-runtime-fix-staging
  origin/research/imitation-learning-agent
  origin/research/meta-label-economic-experiments
  origin/research/ml-core-ai-ensemble
  origin/research/ml-core-ai6-rl-nobitex
  origin/research/ml-core-ai6-rl-risk
  origin/research/ml-core-deap-evolution
  origin/research/ml-core-rebuild
  origin/research/ml-core-ttm-r2-risk-eval
  origin/research/ml-core-v4aa-counterfactual
  origin/research/ml-core-v4ab-cost-frequency
  origin/research/ml-core-v4ac-cost-optimization
  origin/research/ml-core-v4ad-threshold-optimization
  origin/research/ml-core-v4ae-trailing-optimization
  origin/research/ml-core-v4af-meta-final
  origin/research/ml-core-v4ah-advanced-ai
  origin/research/ml-core-v4ai-maker-strategy
  origin/research/ml-core-v4an-30m-regime
  origin/research/ml-core-v4an-regime-adaptive
  origin/research/ml-core-v4ao-donchian
  origin/research/ml-core-v4ap-diagnostic-sweep
  origin/research/ml-core-v4aq-ai6
  origin/research/ml-core-v4d-label-semantics
  origin/research/ml-core-v4e-hierarchical-target
  origin/research/ml-core-v4f-feature-engineering
  origin/research/ml-core-v4g-trend-calibration
  origin/research/ml-core-v4h-tuning-geometry
  origin/research/ml-core-v4i-economic-evaluation
  origin/research/ml-core-v4j-cost-isolation
  origin/research/ml-core-v4k-trade-management
  origin/research/ml-core-v4l-confidence-sweep
  origin/research/ml-core-v4m-tp-sl-sweep
  origin/research/ml-core-v4n-trailing-stop
  origin/research/ml-core-v4o-time-exit
  origin/research/ml-core-v4p-feature-target-rebuild
  origin/research/ml-core-v4r-economic-architecture
  origin/research/ml-core-v4s-threshold-calibration
  origin/research/ml-core-v4t-economic-score
  origin/research/ml-core-v4v-binary-paradigm
  origin/research/ml-core-v4x-meta-labeling
  origin/research/ml-core-v4y-primary-signal
  origin/research/nobitex-hf-strategy
  origin/research/nobitex-history-coverage
  origin/research/opencode-ci
  origin/research/oracle-teacher-lstm
  origin/research/phase-b-gap-aware-walk-forward
  origin/research/proxy-liquidity-test
  origin/research/rl-trading-agent
  origin/research/self-evolving-ai
  origin/research/stage-b-triple-barrier-orderbook
  origin/staging

$ git log --oneline -n 120
f931f44 ci(opencode): switch to the Flint 40B Free model
80fa793 docs(research): record OpenCode M15 R&D output
5accbb0 research(m15): bound the OpenCode exploration and require a report
f65e9ac docs(research): record OpenCode M15 R&D output
abcddab feat(research): trigger OpenCode R&D from TRIGGER_OPENCODE
d2fbce9 ci(opencode): publish the smoke-test answer as a notice
6d47ca1 ci(opencode): switch to the free opencode/deepseek-v4.1-flash-free model
711a9d7 ci(opencode): trim smoke diagnostics to a concise failure annotation
7bf4702 ci(opencode): use deepseek/deepseek-flash, the flash model the CLI catalog exposes
e9ce051 ci(opencode): add model catalog and debug log diagnostics
ab16eb8 ci(opencode): report the tail and error lines of the smoke log
7f92d7f ci(opencode): include redacted server log in smoke annotations
ff9feb7 ci(opencode): surface smoke-test errors as annotations
ec8c85a ci(opencode): run a push smoke test and keep comment triggers
d841cb4 fix(ci): bump vulnerable pins flagged by pip-audit
e58f443 ci: use deepseek/deepseek-v4-flash for the opencode workflow
aa120c1 ci: add OpenCode GitHub Actions workflow
411df53 chore(ci): remove temporary M14 daily acquisition workflow registration
e98d6ee chore(ci): temporarily register M14 daily acquisition workflow for dispatch
d382aae chore(ci): remove temporary M14 daily acquisition workflow registration
2e6a887 chore(ci): temporarily register M14 daily acquisition workflow
a1c1a65 chore(ci): remove temporary M5.2 dispatch workflow
e6dfe54 chore(ci): temporarily expose M5.2 evaluation dispatch
d7e1f8e chore(ci): remove temporary M5.2 dispatch workflow
5a4cce4 chore(ci): temporarily expose M5.2 evaluation dispatch
cd9b13d chore(ci): remove temporary main-branch capture dispatch workflow
7cb283e chore(ci): temporarily expose manual microstructure capture dispatch
ea51c17 chore: remove temporary Regime M smoke workflow from frozen main
5c34581 chore: fix temporary Regime M smoke workflow checkout interpolation
40f6e94 chore: temporarily expose Regime M public-feed feasibility smoke
9d34eaa chore: remove temporary Regime T dispatch workflow from frozen main
4e9523e chore: temporarily expose cache-free Regime T workflow for Research dispatch
b044ec4 chore: remove temporary Regime T dispatch workflow from frozen main
486dd3d chore: align temporary Regime T dispatch workflow with cache-free research version
0e2bf22 chore: temporarily expose Regime T workflow for Research dispatch
cb71689 chore: remove temporary G4.6 volume ablation workflow from main
91b1c40 chore: temporarily expose G4.6 volume ablation workflow for dispatch
42283cd chore: remove temporary evaluation workflow from main
ec75a9a chore: temporarily expose Regime R evaluation workflow for dispatch
44bcaea ci: expose V4-D audit workflow dispatch
c8bca5f Merge pull request #40: coverage and mypy fixes
3a8a0f9 test: avoid mypy state-narrowing false reachability
5f251aa test: avoid mypy unreachable assertion after simulated trade close
4b0f4c2 test: resolve strict typing issues in RL coverage tests
13eb6a5 test: correct OHLCV invalid-low case and type invalid action fixtures
121068c style: format RL coverage tests for Ruff
44f9ae9 test: correct assertions in RL environment coverage suite
999842a test: cover RL trading environment and fixed cost accounting
ba29594 fix: resolve remaining RL environment mypy dependencies and typing
5b521f0 Merge pull request #37 from angry0tiger-sudo/fix/main-mypy-errors
5e68b52 fix: restore RL research modules and resolve mypy return type
2b8822c Restore research-only RL runner scope
7a8d378 Add two-stage high-volatility training curriculum
53bf925 ci: expose manual model shadow validation workflow
0ade6b1 ci: expose manual shadow validation workflow on default branch
b4cef1c ci: expose manual AI artifact training workflow
57103cf Merge Phase 10 reporting and public research workflows
71f81de Fix inclusive historical range and emit valid PNG byte signatures
150b8ba Apply final Ruff formatting to walk-forward helper functions
6208330 Separate fold aggregation from walk-forward orchestration
3f7ebf7 Apply exact Ruff formatting to Phase 10 refactors
2606b8d Refactor Phase 10 components to satisfy existing complexity gate
25e2e91 Apply Ruff top-level definition spacing
47447da Harden public API transport and remove dynamic SQL query construction
5dfe14e Align public market fixture with typed candle contract
15c01d8 Add strict types to public OHLCV and reporting source adapters
4a39916 Make scripts an explicit package for strict Mypy
395a290 Apply repository Ruff formatting to Phase 10 implementation
75ebbd4 Remove unused import from public market data tests
fcb4112 Fix report PNG coordinate list syntax
1c07ce5 Phase 10: add restart-safe reporting and public market research
7893c87 Merge Phase 9 checkpoint: synthetic E2E and PostgreSQL verification
e5d9884 Record Phase 9 synthetic E2E and PostgreSQL CI evidence
4c91681 Run Phase 9 E2E runner as a Python module
2379dcd Format extracted Phase 9 validation helpers
cda69af Refactor Phase 9 validation and ledger complexity
c374bc0 Fix remaining Phase 9 PostgreSQL test formatting
935c0fc Apply strict Ruff formatting to Phase 9 tests and runner
ca3b351 Add synthetic Phase 9 E2E and PostgreSQL verification
b2ed573 Merge pull request #10 from angry0tiger-sudo/feat/phase-8-multitenant-control-plane
c36cdcb Record Phase 8 implementation CI evidence and acceptance limits
b59123c Refactor worker registration complexity without changing guards
03a1933 Format test HTTP opener monkeypatch
5e73549 Fix remaining strict typing issues in mock runtime tests
aefb7af Fix strict typing in Phase 8 tests
a0c8b00 Fix Ruff formatting in Phase 8 runtime tests
d1f5e22 Fix strict typing in isolated runtime tests
075045a Require explicit account enablement and harden tenant worker slot reuse
a9b697e Require explicit account enablement and harden Worker slot reuse
e327efd Apply Ruff formatting to the worker slot guard
e598bd1 Fix worker slot reuse and expand isolated runtime coverage
1402dc1 Pin httpx2 for isolated Control Plane test client
689cbd6 Apply Ruff formatting to extracted runtime helpers
eee2987 Refactor complex runtime paths without weakening quality gates
6db5636 Exclude the local secrets directory from the Docker build context
f367b34 Align the psycopg extras pin with the reproducible dependency lock
236fa6d Format local transport allowlist regression assertions
6834f6b Constrain local HTTP transports and add negative URL tests
dcff4fe Make Control Plane boundaries pass strict typing without weakening mypy
66ca6e6 Format account and tenant disable regression assertions
25a65f7 Format lifecycle disable and race regression tests
53f4914 Enforce account and tenant disable with fenced Worker acknowledgements
30ce833 Fix spacing between appended Phase 8 startup tests
b6b89ef Add local Compose validation and Control Plane startup safety tests
a142f42 Fix final Ruff spacing in Phase 8 regression tests
2a7b0a8 Harden Phase 8 tenant binding and make local image reproducible
bdb41db Apply Ruff formatting to Phase 8 Control Plane and isolation tests
b15e78d Fix Phase 8 lint issues and keep Worker token out of process arguments
6d0b5c4 Phase 8: local-first control plane and isolated worker runtime
900eeef Merge pull request #9 from angry0tiger-sudo/feat/phase-7-risk-engine
3563d16 docs(phase-7): record verified CI evidence
489ad18 Fix Ruff formatting in independent risk gate
592cdfb refactor: split risk validation paths to meet complexity gate
5c911bf fix: satisfy strict typing in risk store and tests
c3096e5 fix: apply complete Ruff format diffs without dropping hunk lines
8fa0cbf style: apply Ruff formatting to Phase 7 risk files
f67c1f9 ci: include formatter diffs in quality failures
2e4686b fix(risk): remove unused supervisor import
10f3866 refactor(risk): split validation paths and expand fault coverage
cbd74cc feat(risk): add fail-closed Phase 7 risk plane

✗ Read  failed [path=/home/runner/work/AliX/AliX/docs/knowledge_base/OPEN_TASKS.md]
Error: The read tool was called with invalid arguments: SchemaError(Missing key
  at ["filePath"]).
Please rewrite the input so it satisfies the expected schema.
✗ Read  failed [path=/home/runner/work/AliX/AliX/docs/knowledge_base/PROJECT_RULES.md]
Error: The read tool was called with invalid arguments: SchemaError(Missing key
  at ["filePath"]).
Please rewrite the input so it satisfies the expected schema.
The read tool is misbehaving; I'll use bash to inspect the docs instead.

$ cat docs/knowledge_base/OPEN_TASKS.md
# Phase 1 Open Tasks and Deployment Verification

# Current repository checkpoint — 2026-10-22

- Verified main HEAD before Phase 7 work: 5873ba52ab827109a0be450670e971796295fa8e (Phase 6 merge commit).
- Phase 5 PR #6 was subsequently merged at that SHA. Main push CI run #380 / ID 39733266520 passed on the exact main SHA; this evidence is for Phase 5 only.
- Phase 6 tracking issue: https://github.com/angry0tiger-sudo/AliX/issues/7. Work branch: feat/phase-6-external-data-nlp.
- Phase 6 tested implementation SHA: `52bc49012a945bf6c3bb411b6a4d3933a9a69aa4`. Push CI [#402 / ID 39809700265](https://github.com/angry0tiger-sudo/AliX/actions/runs/39809700265) and PR CI [#403 / ID 39809712528](https://github.com/angry0tiger-sudo/AliX/actions/runs/39809712528) both passed with Quality and Runtime green. Quality evidence: 131 unit tests passed, 91.18% coverage, 4 Phase 1 safety contracts passed, pip-audit found no known vulnerabilities. Report-sync SHA `416b46ebdbb59eb0f095fc7636368ca6b36de462` also passed Push CI [#404 / ID 39810335179](https://github.com/angry0tiger-sudo/AliX/actions/runs/39810335179) and PR CI [#405 / ID 39810343496](https://github.com/angry0tiger-sudo/AliX/actions/runs/39810343496); both Quality and Runtime jobs green. PR #8 was subsequently merged by the owner at 5873ba52ab827109a0be450670e971796295fa8e; merge confirmed in live GitHub PR metadata.
- Phase 6 remains mock-only. Live provider rights, approved model/dataset revisions, owner-authorized historical news snapshots, calibration/ablation and durable stores remain open. Champion null; promotion blocked; economic acceptance and trading authorization NO-GO.


# Phase 8 checkpoint — local-first Control Plane (implementation candidate)

- Owner-approved branch: feat/phase-8-multitenant-control-plane.
- Base main SHA: 900eeef90b4e7c1d0e5652fad22f932a2aad9978.
- Owner Directive: docs/governance/owner-directives/2026-10-22-phase-8.md.
- ADR: docs/architecture/decisions/ADR-0008-phase-8-local-single-user-control-plane.md.
- Scope: local token mode, PostgreSQL Control Plane schema, per-Worker SQLite, scoped Worker heartbeat, transactional runtime outbox, and isolated non-trading Compose Worker.
- Status: in progress; do not claim completion until Push and PR CI pass on exact candidate SHAs.
- No Freqtrade Worker, real exchange key, exchange/provider request, live/dry-run/paper session, order operation or host-network change is authorized.
- Trading authorization remains NO-GO; order_permission remains false.

# Phase 4 checkpoint — merged; economics remain blocked

- Phase 4 PR #4 was merged by the owner on 2026-10-22; merge commit and current main at Phase 5 start: `f553daa742e09c66c054f4566a22491fcfaa80a7`.
- Final pre-merge exact-head CI: [run #333 / ID 39725145516](https://github.com/angry0tiger-sudo/AliX/actions/runs/39725145516), on `3987dbc3084c456dd8cf8eb5709bee6f480dc18a`; both quality and runtime smoke passed. The Phase 4 synthetic artifact was explicitly mechanics-only.
- Canonical MRD/Roadmap remain under `docs/knowledge_base/`; earlier architecture/roadmap copies are retained.
- Phase 4 economic acceptance: **NO-GO**. Champion remains null and promotion is blocked; no trading is authorized.

# Phase 5 tracking checkpoint — owner-authorized, offline only

- Owner directive: `docs/governance/owner-directives/2026-10-22-phase-5.md`.
- Architecture decision: `docs/architecture/decisions/ADR-0005-phase-5-plan-b.md`; isolated MRD section 4.6 Plan B services; no DeepAlpha imports or Freqtrade core patches.
- Tracking issue: https://github.com/angry0tiger-sudo/AliX/issues/5.
- Branch: `feat/phase-5-triple-barrier-meta-labeling`; base at Phase 5 start: `f553daa742e09c66c054f4566a22491fcfaa80a7`.
- Tested code SHA: `59ab355a04c9b9e6452bb4767b81d4c0fab7f3a2`; [CI run #369 / ID 39729707614](https://github.com/angry0tiger-sudo/AliX/actions/runs/39729707614) passed both quality and runtime smoke.
- Evidence: 111 unit tests passed, 91.38% coverage against 90% required, 4 Phase 1 safety contracts passed; compile/Ruff/strict Mypy/Bandit/dependency lock/pip-audit/import-linter/Xenon/docs validation all passed. Runtime smoke used pinned Freqtrade 2026.7 with closed configuration and no exchange connection.
- Latest exact-code synthetic artifact: [ID 12404705949](https://github.com/angry0tiger-sudo/AliX/actions/runs/39729707614/artifacts/12404705949). It records 1,400 synthetic candles, a VALID shared Data Quality Gate fingerprint, 800 OOF primary predictions, 800 Triple-Barrier events, and 3 evaluated meta folds; JSON model reload max score difference was 0.0.
- Synthetic mechanics only: the historical-rate score baseline beat Meta-Label Brier/log-loss in all evaluated folds, and the filtered proposal mean net return was more negative than the unfiltered mean in all evaluated folds. These values are not market evidence.
- Historical dataset/source/license/hash is not approved; economic acceptance criteria are not pre-registered. Economic acceptance remains **NO-GO**. Champion null; `promotion_status=BLOCKED_NO_ECONOMIC_GATE`; trading authorization NO-GO.
- Closure update (2026-10-22): PR #6 was subsequently merged into main at ce360a770586e76dc5a0f7b2421a371322e6d738. Historical synthetic metrics remain mechanics-only and are not market-performance evidence.
- No exchange/provider requests, downloads, order writes, notifications, paper/live/dry-run sessions, or host networking changes are authorized or performed.

# Phase 3 contract/CI checkpoint

- Implementation candidate SHA: `a3c5a7e2748e47021b3f8eb52f5f694ef9d75517`.
- [Push CI 39717114585](https://github.com/angry0tiger-sudo/AliX/actions/runs/39717114585) and
  [PR CI 39717119556](https://github.com/angry0tiger-sudo/AliX/actions/runs/39717119556): success.
- Evidence: 91 unit tests passed; 92.62% coverage; 4 Phase 1 safety/dependency
  contracts passed; Mypy, Ruff, Bandit, pip-audit, import-linter, Xenon and
  Freqtrade safe-config smoke passed.
- Scope includes versioned quality contracts, fail-closed connectivity status
  and failover diagnostics, strategy-level OHLCV gating, and the local system
  test runbook. No live data/provider or host networking was exercised.
- Remaining gates: owner-run local system tests; current provider schemas and
  licence/rate-limit review; live egress/DNS/TLS authentication review; future
  FreqAI inference wiring; reconciliation before route switch/retry; owner review.
- Report/acceptance follow-up SHA `101c67dbcba5b773616e6664425e96c05c0b1c43`:
  push CI [39717394080](https://github.com/angry0tiger-sudo/AliX/actions/runs/39717394080)
  and PR CI [39717398121](https://github.com/angry0tiger-sudo/AliX/actions/runs/39717398121)
  both completed successfully.
- These checks establish the contract/CI foundation only; no live data provider,
  order write, Bale send or host-network activation was exercised.



## Phase 2 contract/CI checkpoint

- Contract implementation commit `8743469f5f072ea482e5d016859ebd7e8d32a92c`
  passed push CI run [39669097682](https://github.com/angry0tiger-sudo/AliX/actions/runs/39669097682)
  and pull-request CI run [39669102977](https://github.com/angry0tiger-sudo/AliX/actions/runs/39669102977).
- Evidence: 70 unit tests passed, 92.30% coverage, 4 separate Phase 1 safety/
  dependency contract tests passed; strict Mypy, security, dependency, architecture,
  complexity, and Freqtrade safe-config gates passed.
- The PR's docs/template-updated SHA must pass its own workflow before this
  checkpoint is considered current for that exact SHA.
- The gates for live schema/market verification, authorized read-only account
  reads, Freqtrade boundary compatibility, reconciliation/recovery, and
  Novaryn license/provenance remain open.



## Phase 2 — Spot/USDT contract integration (in progress)

- AliX Phase 2 has started from the owner-approved Phase 1 HEAD.
- The current implementation remains mock-only: typed order/balance snapshots,
  partial-fill classification, precision/minimum/maximum validation, read retry
  policy, and pagination checks are contract helpers, not a live Nobitex client.
- Do not enable any order-write path or claim market metadata is verified from
  fixtures. No order submission/cancellation or live API call is permitted in CI.
- Open Phase 2 gates: validate current official API payloads and USDT markets in
  an authorized read-only environment; exercise fills/fees/status/limits and rate
  limits; test restart reconciliation and unknown submission outcomes; prove
  the single Freqtrade -> adapter -> Nobitex execution boundary without
  modifying Freqtrade core; resolve source license/provenance.



## Novaryn source and adapter provenance
- Reference repository: https://github.com/angry0tiger-sudo/Novaryn
- Inspected commit: `54e66ad40b5a7e422002619f7dad9378ecdf09f9`.
- Status: source contract and selected deterministic behaviors are mapped into `integrations/nobitex/adapter.py`; no full source-module copy was made.
- Remaining blocker: obtain and record authoritative source license/provenance and compatibility approval before any further literal code reuse.
- The adapter has no default HTTP transport and no order-write path. `submit_order` always raises `LiveExecutionDisabled`.

## Local/authorized Nobitex market verification
- Status: NEEDS AUTHORIZED RUNTIME REVIEW.
- Sample data: `config/environments/market-whitelist.sample.json`.
- Structural contract: `config/environments/market-whitelist.schema.json`.
- The sample contains no markets and is not an approved trading whitelist.
- The read-only market-stats and USDT symbol resolution behavior are unit-tested with injected fakes only.
- Before any later phase enables an actual market, verify current official market metadata, symbol/precision/limits, quote/base currency, trading availability, and credentials from an authorized environment. Record the evidence and review timestamp.
- GitHub CI does not call the live Nobitex API.

## Bale reporting integration
- Bale client: BaleIO pinned to immutable commit `66be3000af6e62332e1764f227aed64847a0d9ba`.
- Default chat ID: `832112407`; override using `BALE_CHAT_ID`.
- Bot token remains a runtime secret in `BALE_BOT_TOKEN`; `ALIx_REPORTING_ENABLED=false` remains the default.
- Status: mock transport, allowlist, error handling and cleanup are covered by unit tests. No real Bale message has been sent.
- Remaining deployment gate: authorize a real-token send to the intended allowlisted chat and record the result without logging credentials.

## VPN / proxy / tunnel operations
- Status: route selection/failover is unit-tested using injected health and activation callbacks.
- No OS networking changes, VPN process starts, proxy activation or tunnel creation has happened in CI.
- Remaining deployment gate: verify the approved clients and recovery behavior in an authorized target environment before enabling any activation callback that mutates host/network state.

## Freqtrade runtime
- Version baseline: `freqtrade==2026.7`, aligned with Novaryn's documented integration contract.
- Runtime smoke test installs Freqtrade, runs its version command and loads the strategy while checking dry-run/stopped/zero-trade/empty-credential defaults. It does not contact an exchange.
- Remaining deployment gate: verify the complete Novaryn-compatible exchange boundary, candles/balances/open-order reads and order reconciliation/recovery before considering any production runtime.

## Provider/model/data licensing
- Status: OPEN pending authoritative source evidence.
- Record provider/model name, immutable version, license, permitted commercial use, redistribution constraints and source URL before adding external model/data artifacts.
- Package availability does not by itself imply license approval.

## Dependency reproducibility
- Direct dependencies are pinned in `requirements.txt`; the transitive lock is committed in `requirements.lock`.
- CI performs a clean resolver dry run, regenerates the lock constrained by the committed pins, diffs it, and audits the locked dependency set.
- Continue upgrading only through passing CI. Do not bypass failed audits with blanket exclusions.

## Starter Kit integrity
- The original archive remains unchanged at repository root.
- `artifacts-manifest/starter-kit.json` pins both Git blob SHA-1 and SHA-256.
- The validator recomputes both checksums, verifies ZIP integrity and required embedded documents, and validates the market whitelist sample against its JSON Schema.


# Phase 10 checkpoint: scheduler, reporting contracts and public market research

- Tracking issue: https://github.com/angry0tiger-sudo/AliX/issues/13.
- Base main SHA: `7893c87a8eea7fc10cf91b7cac3d891797b1f9e5`.
- Owner Directive: `docs/governance/owner-directives/2026-10-23-phase-10.md`.
- ADR: `docs/architecture/decisions/ADR-0010-phase-10-reporting-scheduler-public-research.md`.
- Status: IN PROGRESS / NO-GO pending exact-head CI and review of market-data artifacts.
- Public Nobitex OHLCV retrieval is a manual GitHub Actions workflow. CSV/manifest/research report remain workflow artifacts, not source-controlled market history.
- Scheduler state is persisted by schedule slot with a lease, bounded retry/backoff and run history; SQLite is one-host only and PostgreSQL is the shared-store option.
- Freqtrade and synthetic-ledger adapters are read-only. The Phase 9 ledger remains SYNTHETIC_ONLY / NOT_RECONCILED. An account snapshot and reconciled decision/order linkage are not yet provided.
- The current AliX strategy scaffolds remain signal-free. Walk-forward output is a fixed-horizon research rule, not a full Freqtrade/RiskGate execution test.
- `Champion=null`, `order_permission=false`, promotion blocked and trading authorization NO-GO remain mandatory. Phase 10 PR must not be merged without separate explicit owner authorization.

$ cat docs/knowledge_base/PROJECT_RULES.md
# AliX Project Rules

> دستورات مالک همواره بالاتر از اسناد است، تحویل فازها باید End-to-End باشد و هیچ فازی نباید نیمه‌کاره رها شود.

## Authority and change control
- The project owner is the final authority for product and architecture decisions. Record material directives in `docs/governance/owner-directives/` with impact, affected documents, tests, and resulting commit.
- This document does not override platform safety, law, or security controls.
- Do not silently reinterpret a direct owner instruction. If it conflicts with a safety boundary or an immutable technical constraint, document the exact conflict and the smallest safe alternative.

## Delivery gates
- A phase is complete only when its acceptance criteria are documented, implemented, tested, and evidenced by a green CI run on the exact candidate commit.
- No partial phase is to be represented as complete. Open blockers must remain visible in the phase report.
- Never claim a test or workflow passed without reading its actual result.

## Trading and external services
- All CI, development, integration, and demonstration tests MUST use mocks, fixtures, backtests, or paper/dry-run mode.
- No live orders, real exchange credentials, or live external-service writes are permitted from GitHub Actions.
- Never commit tokens, passwords, private keys, account identifiers, or real .env files.
- Default exchange connectivity and order execution must fail closed when configuration, market metadata, risk approval, or data quality is missing.
- Do not invent exchange market pairs or claim the Novaryn adapter is compatible until its canonical URL, pinned commit, license, and contract tests are verified.

## Dependency and data governance
- Pin direct dependencies and record the Python/runtime compatibility matrix. Revalidate licenses and upstream compatibility before release.
- Register every external data provider, model, dataset, and API with license/terms, rate limits, retention, and fallback behavior.
- Model outputs are proposals, never risk approvals. Hard risk limits and kill switches remain independent of model confidence.

## Review evidence
- Each phase report records commit SHA, acceptance criteria, CI run URL/status, test evidence, known limitations, dependency/model hashes where relevant, and explicit GO/NO-GO.


## Phase 10 reporting and public market research
- The manual Nobitex workflow may read only documented public OHLCV and public-price GET endpoints without credentials; source data and SHA256 manifest are retained as Actions artifacts.
- Public price history is not account, balance, order, fill, or fee-tier truth.
- The observation workflow always abstains and is not a Freqtrade/Paper order lifecycle.
- Reporting is READY only when trade, decision and account snapshots are linked and explicitly reconciled. Otherwise it must be DEGRADED with uncertified financial metrics.
- Scheduler idempotency is per scheduled slot. Exactly-once external delivery is not claimed.

# M15

Scope note: this report draws only on `docs/knowledge_base/OPEN_TASKS.md`, `docs/knowledge_base/PROJECT_RULES.md`, `git log -n 120`, and `git branch -r`. Untraceable items are marked inferred.

## 1. Failure taxonomy

Grouped by failure mode; bullets are core idea -> why it failed -> reusable lesson.

- Leakage: Triple-barrier meta-labeling (Phase 5): future-anchored barrier labels on synthetic mechanics. Failed on synthetic-only data. Lesson: purge/embargo before any label use.
- Weak signal: Transformer/TCN core rebuilds: deep sequence models on short IRT candles. Failed: no stable cross-section to learn. Lesson: simple rank baselines first.
- Weak signal: Imitation learning / oracle-teacher LSTM: teacher trades unavailable at zero budget. Failed: no supervision source. Lesson: self-labels need strong priors.
- Cost drag: Meta-label economic experiments: filtered proposals had worse mean net return than unfiltered. Lesson: cost-aware evaluation is the product, not an add-on.
- Cost drag: Cost isolation / trade-management sweeps: assumed slippage/fee realism. Failed: assumed-vs-realized gap. Lesson: measure from free endpoints.
- Overfitting: Hyperparameter/checkpoint/TP-SL/confidence sweeps: multiplicity without correction. Lesson: pre-register and use deflated Sharpe.
- Overfitting: RL agents (rl-trading-agent, ai6-rl branches): sparse reward/horizon mismatch plus overfitting. Lesson: fixed-horizon economics first.
- Non-stationarity: Regime-adaptive branches (M4an, M4an-30m): in-sample regime labels. Failed: optimism. Lesson: OOS regime validation.
- Data scarcity: Alternative-data / HF / history-coverage branches: free-source ceilings. Lesson: measure coverage before labeling.
- Execution mismatch: Stage-B triple-barrier orderbook / execution experiments: no free order-book source. Lesson: simulate from OHLCV only.

That is 10 grouped bullets covering prior paths; Phase 5/8/10 NO-GO mechanics are documented, branch-level attribution is inferred.

## 2. Three new paths

### M15-R1 — Cross-sectional rank momentum (CS-R)

- ID/title: M15-R1 — Cross-sectional rank momentum.
- Hypothesis: A cross-sectional percentile-rank momentum signal on BTCIRT/ETHIRT 1h bars will yield positive cost-adjusted out-of-sample net Sharpe.
- Why new: prior paths used absolute-return labels or learned regimes; cohort rank normalization is a new combination (inferred overlap risk with M4p/M4y).
- Market/tf: BTCIRT + ETHIRT, 1h; rationale: deepest IRT books.
- Data: free public Nobitex OHLCV via Phase 10 workflow artifact / public candles endpoint; depth to be measured at run; gaps: weekend/holiday candles, no order book, price endpoint not fee/fill truth.
- Features: mom_30, vol_30, vol_z_30, mom_rank_cohort, vol_rank_cohort (explicit list).
- Label: forward 30-bar return from t+1 close; rank within cohort; long if rank > 0.5 (pre-registered).
- Signal/position: enter at close of t when rank > 0.5; exit at t+30 close; fixed sizing; max leverage 1.0.
- Cost model: round trip = 2*fee + 2*slippage; assumptions fee = 0.1% taker-equivalent, slippage proxy = 5bp; break-even gross edge = 0.30% (assumption, remeasured at run).
- Validation: 3 folds, purge 60, embargo 30; OOS final 20%; <=3 trials; MTC deflated Sharpe; pre-registered success: OOS net SR > 0, PF > 1.25, adjusted DSR > 0 at alpha 0.10.
- Kill: OOS net <= 0 after cost, PF <= 1.0, trades < 60, adjusted p > 0.10 -> stop.
- Effort: 3 person-days; CPU-only rank features + logistic regression, hours.
- Main risk: slippage proxy invalid on thin IRT names.

### M15-R2 — Break-even economic simulation

- Hypothesis: A fixed simple momentum rule simulated end-to-end from free Nobitex OHLCV plus inferred fee/slippage yields a minimum gross edge; below it, abstain.
- Why new: prior cost paths isolated components; no single break-even number from pure OHLCV + public stats (inferred).
- Market/tf: BTCIRT + ETHIRT, 15m.
- Data: free public sources; depth TBD; gaps as R1.
- Features: ret_20, atr_20.
- Label: fixed 20-bar forward return; exit at t+20.
- Signal/position: long-only momentum, enter close t, exit t+20; fixed sizing; max leverage 1.0.
- Cost model: end-to-end net PnL; break-even gross edge from round trip (2*fee + slippage); flagged assumptions fee = 0.1%, slip = 5bp -> ~0.30%.
- Validation: single pre-registered hypothesis; OOS final 25%; DSR for single test; success: OOS net > 0 after cost, >=30 trades, adjusted DSR > 0.
- Kill: OOS net <= 0 after cost -> NO-GO.
- Effort: 2 person-days; trivial compute.
- Main risk: trivial signal makes this a cost measurement, not strategy measurement.

### M15-R3 — Regime-independent volatility-scaled fixed horizon

- Hypothesis: A volatility-scaled fixed-horizon signal survives embargoed walk-forward and bootstrap without overfitting.
- Why new: regime paths learned/selected regimes on same history; this uses fixed pre-registered thresholds (inferred).
- Market/tf: BTCIRT + ETHIRT, 1h.
- Data: same as R1.
- Features: atr_14, med_30, z_dev_h.
- Label: forward return over pre-registered h = 20 bars; long if z_dev_h > threshold (pre-registered, assumed 1.0).
- Signal/position: enter on cross above threshold at close; exit at t+20; fixed sizing; max leverage 1.0.
- Cost model: as R1.
- Validation: 2 folds, purge 40, embargo 20; temporal block bootstrap (30-bar blocks); OOS final 20%; <=2 trials; MTC + deflated Sharpe; success: OOS net SR > 0, bootstrap 95% CI of mean net return > 0, adjusted DSR > 0.
- Kill: bootstrap CI upper <= 0, OOS net <= 0 after cost, trades < 40.
- Effort: 3 person-days.
- Main risk: bootstrap block size too small for low-N IRT samples.

## 3. Ranking

Ranked by expected value / effort: M15-R2 (2 person-days) > M15-R1 (3) > M15-R3 (3). First to run: M15-R2.

## 4. Assumptions and verdict

Assumptions: fee tiers, slippage proxy, leverage, pair choice and thresholds are pre-registered before runs and flagged as such. Inferred (not documented): overlap of the new paths with prior branches.

Under the zero-budget constraint, only M15-R2 is clearly worth running now; if it returns OOS net <= 0 after cost, stop the program rather than launching R1 or R3.
