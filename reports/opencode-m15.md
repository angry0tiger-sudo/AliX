

→ Read docs/knowledge_base/OPEN_TASKS.md
→ Read docs/knowledge_base/PROJECT_RULES.md

$ git log --oneline -n 120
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
5873ba5 Merge pull request #8 from angry0tiger-sudo/feat/phase-6-external-data-nlp
b5b2f7c docs(phase-6): close stale status and record report-sync CI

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

$ git log --all --oneline --grep='M14\|M13\|M12\|M11\|M10' -n 40; echo '---FILES---'; git log --all --name-only --pretty=format: -- docs | grep -iE 'm1[0-4]|m0[1-9]' | sort -u | head -40
6613691 ci(m14): switch daily acquisition to TRIGGER_M14 push
411df53 chore(ci): remove temporary M14 daily acquisition workflow registration
e98d6ee chore(ci): temporarily register M14 daily acquisition workflow for dispatch
d382aae chore(ci): remove temporary M14 daily acquisition workflow registration
2e6a887 chore(ci): temporarily register M14 daily acquisition workflow
c95028c docs(adr): record M14 daily acquisition blocked by Actions startup
ceaf4ba fix(ci): restore M14 acquisition workflow expressions and retrigger
19bb514 docs(adr): record M14 evaluation blocked by missing daily panel
535bc81 docs(adr): record completed M13 replay and economic NO-GO
d297b32 docs(adr): record M13 security-gated NO-GO
---FILES---
docs/adr/ADR-083-m10-donchian-regime-preregistration.md
docs/adr/ADR-084-m10-donchian-regime-economic-results.md
docs/adr/ADR-085-m10-1-donchian-optimized-preregistration.md
docs/adr/ADR-086-m10-1-donchian-optimized-economic-results.md
docs/adr/ADR-087-m11-mean-reversion-preregistration.md
docs/adr/ADR-088-m11-mean-reversion-economic-results.md
docs/adr/ADR-089-m12-ensemble-preregistration.md
docs/adr/ADR-090-m12-ensemble-economic-results.md
docs/adr/ADR-091-m13-ttm-r2-dynamic-risk-preregistration.md
docs/adr/ADR-092-m13-dynamic-risk-evaluation.md
docs/adr/ADR-094-m14-cross-sectional-momentum-preregistration.md
docs/adr/ADR-095-m14-economic-evaluation-blocked-data.md
docs/adr/ADR-096-m14-daily-acquisition-blocked.md
docs/research/M14_DAILY_ACQUISITION_TRIGGER.txt
docs/research/M14_DATA_RETRY.txt
docs/research/M14_DATA_RETRY_FINAL.txt
docs/research/M14_DATA_RETRY_LOCKED.txt
docs/research/M14_DATA_TRIGGER.txt
docs/research/M14_EVALUATION_ARM.txt
docs/research/M14_EVALUATION_TRIGGER.txt

✗ Read docs/adr/ADR-094-m14-cross-sectional-momentum-preregistration.md failed
Error: File not found: /home/runner/work/AliX/AliX/docs/adr/ADR-094-m14-cross-sectional-momentum-preregistration.md

$ git log --all --name-only --pretty=format: -- docs/adr | grep -iE '/ADR-.*-m[0-9]' | sort -u
docs/adr/ADR-059-regime-m3-ofi-preregistration.md
docs/adr/ADR-060-regime-m3-ofi-baseline-evaluation.md
docs/adr/ADR-060-regime-m3-ofi-baseline-results.md
docs/adr/ADR-062-m5-sentiment-capture-and-preregistration.md
docs/adr/ADR-063-m5-2-evaluation-execution-blocked-by-dispatch-boundary.md
docs/adr/ADR-064-m5-2-btcusdt-sentiment-no-go.md
docs/adr/ADR-066-m6-triple-barrier-3class-preregistration.md
docs/adr/ADR-067-m6-triple-barrier-3class-evaluation-results.md
docs/adr/ADR-068-final-endgame-decision-after-m6.md
docs/adr/ADR-070-m7-cross-sectional-owner-selection.md
docs/adr/ADR-071-m7-cross-sectional-evaluation-results.md
docs/adr/ADR-072-m7-cross-sectional-feature-quality-no-go.md
docs/adr/ADR-073-m7-feature-availability-diagnostic.md
docs/adr/ADR-074-m7-cross-sectional-lifecycle-closure.md
docs/adr/ADR-075-m8-microstructure-data-market-eligibility.md
docs/adr/ADR-076-m8-1-btcusdt-capture-and-correlation.md
docs/adr/ADR-077-m8-2-btcusdt-public-microstructure-results.md
docs/adr/ADR-078-m8-3-microstructure-economic-backtest.md
docs/adr/ADR-080-rnda-m9-data-capture-and-simulator.md
docs/adr/ADR-081-rnda-m9-segment-58-gap-and-replay-validation.md
docs/adr/ADR-082-nobitex-rnda-m9-1-final-simulator-results.md
docs/adr/ADR-083-m10-donchian-regime-preregistration.md
docs/adr/ADR-084-m10-donchian-regime-economic-results.md
docs/adr/ADR-085-m10-1-donchian-optimized-preregistration.md
docs/adr/ADR-086-m10-1-donchian-optimized-economic-results.md
docs/adr/ADR-087-m11-mean-reversion-preregistration.md
docs/adr/ADR-088-m11-mean-reversion-economic-results.md
docs/adr/ADR-089-m12-ensemble-preregistration.md
docs/adr/ADR-090-m12-ensemble-economic-results.md
docs/adr/ADR-091-m13-ttm-r2-dynamic-risk-preregistration.md
docs/adr/ADR-092-m13-dynamic-risk-evaluation.md
docs/adr/ADR-094-m14-cross-sectional-momentum-preregistration.md
docs/adr/ADR-095-m14-economic-evaluation-blocked-data.md
docs/adr/ADR-096-m14-daily-acquisition-blocked.md

$ git show 19bb514:docs/adr/ADR-094-m14-cross-sectional-momentum-preregistration.md 2>/dev/null | sed -n '1,140p'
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

# M15

## 0. Scope and assumptions

I used only the four permitted sources plus one `git show` of M14's preregistration: `OPEN_TASKS.md`, `PROJECT_RULES.md`, the last 120 commits, and remote branches. M14 is documented (`ADR-094`, blocked by missing daily data). M3 and M5–M13 are inferred from ADR filenames and commit messages visible in git history; M1, M2 and M4 are inferred from branch names (`ml-core-rebuild`, `v4-label-semantics`, `rl-trading-agent`). Treat those as inference, not verified ADR reads.

Standing assumptions: Nobitex spot only; IRT pairs; no shorting, no margin beyond 1x; no paid data; public UDF OHLCV (`GET https://apiv2.nobitex.ir/market/udf/history`, fields `t,o,h,l,c,v`); history bounded to the M14 PRE-HACK window 2021-10-31 → 2025-06-17. Fee assumption: 0.20% per side = 40 bps round trip (Nobitex tier-dependent; verify before running), plus 5 bps/side spread/slippage = **50 bps base round-trip cost**, **90 bps stress**. Thus minimum gross edge is **50 bps** (base) and **90 bps** (stress) per completed trade.

## 1. Failure taxonomy

**Leakage / label construction**

- **M2 — Feature/label rebuild (`v4d`, `v4f`, `v4p`):** redefined targets and features to rescue weak models -> overlapping forward labels and target changes contaminated train/test -> lock label horizon, purge and embargo before searching features.
- **M6 — Triple-barrier 3-class meta-labeling:** barrier labels plus a meta-classifier -> overlapping events and ambiguous first-touch rules leaked future touches into training -> event independence and purging matter more than classifier choice.

**Weak signal / no economic edge**

- **M1 — ML-core supervised baseline:** OHLCV features predicting direction -> OOS edge smaller than costs -> single-asset OHLCV point prediction is close to efficient; demand a mechanism, not another model.
- **M3 — Regime + OFI:** classify regimes from order-flow -> regime labels unstable and the conditional response was never tradeable -> regime detection without a fixed action rule adds parameters, not edge.
- **M7 — Cross-sectional feature quality:** rank altcoins by features -> only a handful of assets, thin history, poor feature availability -> five names are not a cross-section; require many independent bets or a time-series design.
- **M10 — Donchian regime, then M10.1 optimization:** breakout with regime filter -> gross breakout edge below 50–90 bps, optimization moved the peak -> pre-register cost-aware rules, do not sweep parameters.
- **M11 — Mean reversion:** single-asset z-score reversion -> failed net of costs and during trends -> reversion needs a volatility conditioner and an explicit cost budget.
- **M12 — Ensemble:** combine model families -> members were highly correlated and shared the same features -> ensembling correlated weak signals cannot manufacture edge.
- **M13 — TTM-R2 dynamic risk:** sequence model plus dynamic risk sizing -> no stable OOS improvement; model/licensing and compute burden -> bigger models do not fix labels or economics.

**Cost drag / execution mismatch**

- **M4 — RL / imitation agent:** optimize simulated reward -> policy overfit the simulator and ignored realistic fills -> execution and fees must be inside the environment, not added afterwards.
- **M8 — Microstructure (BTCUSDT OFI):** public-feed imbalance and correlation study -> signal decayed, and the data was USDT, not IRT -> free offline microstructure cannot supply the depth and latency needed.
- **M9 — RNDA capture/simulator:** replay captured data -> simulator/replay gap and security-gated NO-GO -> simulator fidelity is a hypothesis to test, not a given.

**Non-stationarity / data scarcity**

- **M5 — Sentiment/external data:** map external sentiment to BTCUSDT -> free, point-in-time, licensed history was unavailable and dispatch was blocked -> external data needs point-in-time licensing and history before it enters a backtest.
- **M14 — Cross-sectional momentum (5 USDT alts, Ridge, 7d):** rank alts by predicted 7-day return -> daily panel acquisition never completed, so `BLOCKED_DATA`; also a five-asset, regime-dependent cross-section -> data availability is a gate; do not freeze a design you cannot feed.

## 2. Three new paths

### M15-A — Tehran calendar/session seasonality on BTCIRT

**Hypothesis:** BTCIRT's mean net return during one pre-registered Tehran-time window (Thursday 20:00 → Friday 12:00) exceeds its return outside that window by at least 50 bps per trade, OOS.

**Why new:** no prior path tests calendar/session effects. This is not ML, regime, trend, reversion, sentiment or cross-sectional momentum; the signal contains no price information.

**Market/timeframe:** BTCIRT, 1-hour bars, 2021-10-31 → 2025-06-17 (~32k bars). One-hour bars are needed to isolate the window; daily bars cannot.

**Data:** Nobitex UDF `resolution=60`, fields above; convert UTC to `Asia/Tehran`. Known gaps: Nobitex maintenance and low-liquidity bars. No external source.

**Features:** `dow` (0–6), `hour` (0–23), `is_friday_window`, `is_weekend`, `log_return_lag1` (control), `realized_vol_20d` (reporting only). No fitted model.

**Label:** return from the open of the first bar in the window to the close of the last bar; 16-hour horizon. Signal is deterministic calendar data, so there is no look-ahead; entry uses the next bar open.

**Signal/position:** long 100% BTCIRT inside the window, flat otherwise; one position, 1x maximum, no leverage. Entry/exit at bar open/close with one-bar execution delay.

**Cost:** 50 bps base, 90 bps stress; break-even gross edge 50/90 bps per trade.

**Validation:** four expanding yearly OOS folds (2022, 2023, 2024, 2025-H1); purge 1 day; no training. Primary trial count = 1, but family correction uses N=15 (M1–M15) with deflated Sharpe; add 1,000 circular-shift permutations of weekday labels. Report OOS Sharpe, NetPF, maxDD and permutation p-value.

**Pre-registered success:** OOS net Sharpe ≥ 0.7, NetPF ≥ 1.10, maxDD ≤ 20%, ≥ 150 trades, permutation p < 0.05, and net Sharpe above BTCIRT buy-and-hold.

**Kill:** OOS Sharpe < 0.3, p > 0.10, < 100 trades, or edge < 50 bps net.

**Effort:** 2–3 person-days; < 10 CPU-minutes; CPU-only feasible.

**Main risk:** calendar effects are weak and multiple-testing-prone; Iranian holiday calendars and Nobitex outages can create spurious seasonality.

### M15-B — Rial-devaluation momentum: USDTIRT as a timing signal for BTCIRT

**Hypothesis:** when the 14-day log return of USDTIRT exceeds +2%, the next 7-day BTCIRT net return is positive and exceeds its unconditional mean by at least 50 bps OOS.

**Why new:** prior paths used BTC price, regimes, sentiment, microstructure or ML. None used the on-exchange IRT/USDT cross-rate as the primary signal. It is not M14 (USDT momentum on alts), M3 (regime OFI) or M5 (external sentiment). It is a single-venue, long-only timing rule, not arbitrage.

**Market/timeframe:** BTCIRT and USDTIRT, daily bars, same 2021-10-31 → 2025-06-17 window (~1,300 days). Daily because devaluation pressure is slow-moving.

**Data:** Nobitex UDF `resolution=D` for BTCIRT and USDTIRT. Check USDTIRT's actual start date; record gaps when the USDT market was halted. No external data.

**Features:** `usdtirt_ret_14d`, `usdtirt_ret_30d`, `implied_btcusd = BTCIRT/USDTIRT` (diagnostic only), `btcirt_mom_7d` (control), `btcirt_vol_30d` (control). Fully enumerable; no text or on-chain data.

**Label:** BTCIRT log return from `open[t+1]` to `open[t+8]`. Use weekly non-overlapping samples only; 7-day label-maturity embargo; fixed threshold means no training leakage. If a logistic/ridge variant is fitted, purge 7 days around each fold.

**Signal/position:** long 100% BTCIRT when the 14-day USDTIRT return > +2%; otherwise flat. Enter at next daily open; reevaluate weekly; exit after seven days or when the signal turns off. One position, 1x maximum.

**Cost:** 50 bps base, 90 bps stress; break-even gross edge 50/90 bps per trade.

**Validation:** OOS starts 2022-10 after a 365-day warmup; four expanding folds; 7-day purge/embargo; N=1 primary, N=15 family deflated Sharpe; block bootstrap with 7-day blocks (1,000 draws).

**Pre-registered success:** OOS net Sharpe ≥ 0.8, NetPF ≥ 1.15, maxDD ≤ 20%, ≥ 40 weekly trades, deflated-Sharpe p < 0.05, and net Sharpe above BTCIRT buy-and-hold.

**Kill:** < 30 trades, signal frequency outside 30–70%, OOS Sharpe < 0.3, or no edge at 90 bps.

**Effort:** 3–4 person-days; < 15 CPU-minutes; CPU-only feasible.

**Main risk:** USDTIRT may be administratively managed, so the signal could proxy for Iranian FX policy rather than tradeable BTC demand; the relationship may be non-stationary.

### M15-C — Defensive low-volatility basket among Nobitex IRT alts

**Hypothesis:** the two lowest 30-day-realized-volatility IRT altcoins, equal-weighted and rebalanced every 28 days, achieve OOS net Sharpe ≥ 0.8 and beat the equal-weight five-coin basket.

**Why new:** M7 and M14 were cross-sectional return prediction/momentum; this is a defensive risk-premium factor with no return forecast and no ML. It is also distinct from M10 trend and M11 single-asset reversion.

**Market/timeframe:** ETHIRT, ADAIRT, XRPIRT, DOGEIRT, LINKIRT, daily bars, 2021-10-31 → 2025-06-17, 28-day rebalance because volatility is slow-moving.

**Data:** Nobitex UDF `resolution=D` for each pair. Require ≥ 730 days of common history and reject/record gaps; never interpolate. If fewer than four assets qualify, return `BLOCKED_DATA`.

**Features:** `realized_vol_30d` (annualized), `median_quote_volume_30d = median(close × base_volume)`, `ret_7d` (control), `days_since_listing`. Enumerable.

**Label:** next 28-day simple return from `open[t+1]` to `open[t+29]`; non-overlapping monthly cohorts; 28-day embargo. Ranking rule uses no future data.

**Signal/position:** at each 28-day boundary rank ascending by 30-day volatility; buy the two lowest at 50% NAV each; skip the cohort if either lacks a complete execution path; flat if fewer than two eligible. Long-only, 1x maximum.

**Cost:** 50 bps base, 90 bps stress; break-even gross edge 50/90 bps per trade.

**Validation:** OOS after 365 days; four expanding yearly folds; 28-day purge; N=1 primary, N=15 family deflated Sharpe; monthly block bootstrap.

**Pre-registered success:** OOS net Sharpe ≥ 0.8, NetPF ≥ 1.10, maxDD ≤ 25%, ≥ 24 rebalances, deflated-Sharpe p < 0.05, and above the equal-weight five-coin basket.

**Kill:** < 4 assets with ≥ 730 days, < 18 rebalances, OOS Sharpe < 0.3, or underperformance versus equal-weight.

**Effort:** 5–7 person-days; < 30 CPU-minutes; CPU-only feasible.

**Main risk:** short altcoin histories and thin IRT liquidity make “low volatility” a proxy for illiquidity or survivorship; delisted coins must be retained, not silently dropped.

## 3. Ranking

1. **M15-B — first to run.** Best expected value per unit effort: one cross-rate signal, one long/flat decision, a plausible mechanism (rial devaluation bidding hard assets), and < 4 person-days.
2. **M15-C — second.** Economically distinct, but data scarcity and thin liquidity can invalidate the factor; run only if at least four IRT alts clear the 730-day gate.
3. **M15-A — last.** Cheapest, but the prior for calendar alpha is weak and the multiple-testing burden is high. It is a diagnostic, not a likely edge.

If BTCIRT/USDTIRT history fails the data gate, and no IRT alt has sufficient history, **none of the three is worth running** under the zero-budget constraints; substituting USDT pairs or another exchange would violate the mandate.
