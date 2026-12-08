

$ ls -la && echo "---BRANCHES---" && git branch -r && echo "---LOCAL---" && git branch -a
total 356
drwxr-xr-x 18 runner runner   4096 Dec  8 19:49 .
drwxr-xr-x  3 runner runner   4096 Dec  8 19:49 ..
-rw-r--r--  1 runner runner    232 Dec  8 19:49 .dockerignore
-rw-r--r--  1 runner runner    763 Dec  8 19:49 .env.example
drwxr-xr-x  7 runner runner   4096 Dec  8 19:49 .git
drwxr-xr-x  3 runner runner   4096 Dec  8 19:49 .github
-rw-r--r--  1 runner runner    239 Dec  8 19:49 .gitignore
-rw-r--r--  1 runner runner    265 Dec  8 19:49 .importlinter
-rw-r--r--  1 runner runner   1802 Dec  8 19:49 .pre-commit-config.yaml
-rw-r--r--  1 runner runner 213753 Dec  8 19:49 AliX_GitHub_Starter_Kit.zip
-rw-r--r--  1 runner runner    686 Dec  8 19:49 Dockerfile
-rw-r--r--  1 runner runner   4710 Dec  8 19:49 OPENCODE_PROMPT.md
-rw-r--r--  1 runner runner     18 Dec  8 19:49 README.md
-rw-r--r--  1 runner runner      0 Dec  8 19:49 TRIGGER_OPENCODE
drwxr-xr-x  2 runner runner   4096 Dec  8 19:49 artifacts-manifest
-rw-r--r--  1 runner runner    525 Dec  8 19:49 compose.phase9-test.yaml
-rw-r--r--  1 runner runner   2461 Dec  8 19:49 compose.yaml
drwxr-xr-x  4 runner runner   4096 Dec  8 19:49 config
-rw-r--r--  1 runner runner   1134 Dec  8 19:49 config.json
drwxr-xr-x  4 runner runner   4096 Dec  8 19:49 connectivity
drwxr-xr-x  2 runner runner   4096 Dec  8 19:49 contracts
drwxr-xr-x  2 runner runner   4096 Dec  8 19:49 control_plane
drwxr-xr-x  3 runner runner   4096 Dec  8 19:49 deployment
drwxr-xr-x  8 runner runner   4096 Dec  8 19:49 docs
drwxr-xr-x  2 runner runner   4096 Dec  8 19:49 external_data
drwxr-xr-x  6 runner runner   4096 Dec  8 19:49 integrations
-rw-r--r--  1 runner runner    273 Dec  8 19:49 mypy.ini
-rw-r--r--  1 runner runner     99 Dec  8 19:49 opencode.json
-rw-r--r--  1 runner runner     69 Dec  8 19:49 pytest.ini
-rw-r--r--  1 runner runner     46 Dec  8 19:49 raw.log
-rw-r--r--  1 runner runner   3082 Dec  8 19:49 requirements.lock
-rw-r--r--  1 runner runner    942 Dec  8 19:49 requirements.txt
drwxr-xr-x  2 runner runner   4096 Dec  8 19:49 risk
drwxr-xr-x  2 runner runner   4096 Dec  8 19:49 scripts
drwxr-xr-x 10 runner runner   4096 Dec  8 19:49 services
drwxr-xr-x  4 runner runner   4096 Dec  8 19:49 tests
drwxr-xr-x  4 runner runner   4096 Dec  8 19:49 user_data
---BRANCHES---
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
---LOCAL---
* research/opencode-ci
  remotes/origin/chore/enable-v4d-audit-dispatch
  remotes/origin/chore/expose-ai-training-workflow
  remotes/origin/chore/expose-shadow-validation-workflow
  remotes/origin/feat/deap-sample-gates-timeframe-coverage
  remotes/origin/feat/phase-10-reporting-scheduler-public-research
  remotes/origin/feat/phase-9-e2e-final-preparation
  remotes/origin/feat/technical-only-model-approval-shadow
  remotes/origin/fix/main-mypy-errors
  remotes/origin/fix/shadow-hmm-approval-nesting
  remotes/origin/fix/stage-b-feature-availability
  remotes/origin/fix/stage-b-pythonpath
  remotes/origin/main
  remotes/origin/ops/phase-10-public-data-run-2026-10-23
  remotes/origin/release/nobitex-mvp
  remotes/origin/research/adaptive-autonomous-ai
  remotes/origin/research/ai-core-rebuild
  remotes/origin/research/alternative-data-pivot
  remotes/origin/research/autonomous-meta-strategy
  remotes/origin/research/checkpoint-sweep-diagnostic
  remotes/origin/research/crash-recovery-mechanism
  remotes/origin/research/fourarm-runtime-fix-staging
  remotes/origin/research/imitation-learning-agent
  remotes/origin/research/meta-label-economic-experiments
  remotes/origin/research/ml-core-ai-ensemble
  remotes/origin/research/ml-core-ai6-rl-nobitex
  remotes/origin/research/ml-core-ai6-rl-risk
  remotes/origin/research/ml-core-deap-evolution
  remotes/origin/research/ml-core-rebuild
  remotes/origin/research/ml-core-ttm-r2-risk-eval
  remotes/origin/research/ml-core-v4aa-counterfactual
  remotes/origin/research/ml-core-v4ab-cost-frequency
  remotes/origin/research/ml-core-v4ac-cost-optimization
  remotes/origin/research/ml-core-v4ad-threshold-optimization
  remotes/origin/research/ml-core-v4ae-trailing-optimization
  remotes/origin/research/ml-core-v4af-meta-final
  remotes/origin/research/ml-core-v4ah-advanced-ai
  remotes/origin/research/ml-core-v4ai-maker-strategy
  remotes/origin/research/ml-core-v4an-30m-regime
  remotes/origin/research/ml-core-v4an-regime-adaptive
  remotes/origin/research/ml-core-v4ao-donchian
  remotes/origin/research/ml-core-v4ap-diagnostic-sweep
  remotes/origin/research/ml-core-v4aq-ai6
  remotes/origin/research/ml-core-v4d-label-semantics
  remotes/origin/research/ml-core-v4e-hierarchical-target
  remotes/origin/research/ml-core-v4f-feature-engineering
  remotes/origin/research/ml-core-v4g-trend-calibration
  remotes/origin/research/ml-core-v4h-tuning-geometry
  remotes/origin/research/ml-core-v4i-economic-evaluation
  remotes/origin/research/ml-core-v4j-cost-isolation
  remotes/origin/research/ml-core-v4k-trade-management
  remotes/origin/research/ml-core-v4l-confidence-sweep
  remotes/origin/research/ml-core-v4m-tp-sl-sweep
  remotes/origin/research/ml-core-v4n-trailing-stop
  remotes/origin/research/ml-core-v4o-time-exit
  remotes/origin/research/ml-core-v4p-feature-target-rebuild
  remotes/origin/research/ml-core-v4r-economic-architecture
  remotes/origin/research/ml-core-v4s-threshold-calibration
  remotes/origin/research/ml-core-v4t-economic-score
  remotes/origin/research/ml-core-v4v-binary-paradigm
  remotes/origin/research/ml-core-v4x-meta-labeling
  remotes/origin/research/ml-core-v4y-primary-signal
  remotes/origin/research/nobitex-hf-strategy
  remotes/origin/research/nobitex-history-coverage
  remotes/origin/research/opencode-ci
  remotes/origin/research/oracle-teacher-lstm
  remotes/origin/research/phase-b-gap-aware-walk-forward
  remotes/origin/research/proxy-liquidity-test
  remotes/origin/research/rl-trading-agent
  remotes/origin/research/self-evolving-ai
  remotes/origin/research/stage-b-triple-barrier-orderbook
  remotes/origin/staging

$ git log --all --oneline -n 400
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
af593a7 docs(m14): record completed acquisition and economic NO-GO result
92d011f ci(m14): retrigger evaluation after Ruff format correction
ecbc4d9 style(m14): normalize preregistration regression test spacing
62da10b ci(m14): retrigger evaluation after preregistration key fix
5468dfd test(m14): lock ADR-094 history key contract
21b79ed fix(m14): align preregistration history key with ADR-094
ecd801c ci(m14): retrigger evaluation after shell invocation fix
92eb5bd fix(m14): invoke evaluator with a single shell command
17de2ba ci(m14): trigger preregistered cross-sectional economic evaluation
fd3e4c3 data(m14): retain immutable Nobitex daily altcoin panel
4542b7c ci(m14): acquire five daily altcoin histories after green quality gates
d8f9d7a style(m14): normalize daily time test spacing
be3847f test(m14): retain weekly day index across DST and gaps
32e2527 fix(m14): preserve exact weekly cadence across missing daily bars
b8e7b72 feat(m14): expose cumulative daily step indices
9a7c228 refactor(m14): split asset coverage and gap validation
dfc5bd3 ci(m14): retrigger after Ruff formatting correction
57d7fca style(m14): normalize regression test spacing
0e422dd ci(m14): acquire daily panel with 23-25h timestamp tolerance
ff42647 style(m14): format daily interval guard
52bab88 ci(m14): verify accepted daily interval tolerance and gap manifests
1adaab3 test(m14): keep DST daily bars eligible in model windows
43bbe7a test(m14): cover daily tolerance and gap accounting
6ea4a5c test(m14): accept DST daily intervals and record real gaps
879decf fix(m14): evaluate DST-shifted daily bars consistently
b819e3f fix(m14): retain DST-shifted daily candles and record gaps
5f34e01 feat(m14): centralize tolerant daily timestamp policy
3f5a11c ci(m14): retrigger acquisition with timestamp diagnostics
dab3e9c test(m14): cover daily timestamp grid diagnostics
0981297 debug(m14): expose raw daily timestamp grid mismatch
ddd6efb ci(m14): trigger daily altcoin acquisition
6613691 ci(m14): switch daily acquisition to TRIGGER_M14 push
411df53 chore(ci): remove temporary M14 daily acquisition workflow registration
9e2a402 ci(m14): retrigger daily acquisition with workflow registered
e98d6ee chore(ci): temporarily register M14 daily acquisition workflow for dispatch
d382aae chore(ci): remove temporary M14 daily acquisition workflow registration
e156d3e ci(m14): trigger owner-authorized daily acquisition on research
2e6a887 chore(ci): temporarily register M14 daily acquisition workflow
c95028c docs(adr): record M14 daily acquisition blocked by Actions startup
695f8de ci(m14): invoke registered daily Nobitex acquisition fallback
ceaf4ba fix(ci): restore M14 acquisition workflow expressions and retrigger
b2b4f87 ci(m14): trigger one-time daily Nobitex acquisition
ed5a3b5 ci(m14): add dispatchable Nobitex daily acquisition workflow
19bb514 docs(adr): record M14 evaluation blocked by missing daily panel
95f51cf fix(m14): restore GitHub Actions expression interpolation
408e2e3 style(m14): normalize final source validation signatures
c21c00d refactor(m14): split remaining source, manifest and walk-forward complexity blocks
1aa01bd style(m14): apply remaining canonical Ruff formatting
d8eea6c style(m14): normalize both research modules with Ruff formatting
ac3a64a refactor(m14): split data validation and replay into auditable low-complexity helpers
b35c788 style(m14): apply canonical Ruff formatting to drawdown gate
a9d869c fix(m14): retain evaluation report artifact and lock final capture trigger
8bab1bb fix(m14): resolve strict typing for economic gates and blocked report
b6573d4 fix(m14): seal daily API end bound and re-arm CI-gated acquisition
8cf40f0 fix(m14): seal API requests at PRE-HACK cutoff and verify aggregate manifest
c8948fe fix(m14): handle empty common panels and normalize Ruff formatting
ffda613 fix(m14): enforce completed daily cutoff and strict typing
61c27df fix(m14): format research code and arm acquisition only after CI
3b83b57 feat(m14): implement locked cross-sectional replay, mock tests and CI-gated workflows
64cc73f feat(m14): preregister altcoin cross-sectional momentum and daily Nobitex capture
535bc81 docs(adr): record completed M13 replay and economic NO-GO
98ae6fd style(m13): format regression test argv monkeypatch
9f8a0bd style(m13): satisfy Ruff spacing and clarify report summary path
d6b52ae style(m13): format regression assertion and document replay path
844f166 fix(m13): summarize scenario metrics without nested key error
93b8a2a fix(m13): expose repository root for replay imports
50d29fe fix(m13): audit hash-pinned Granite source by exact release version
e0f0272 fix(m13): preserve Granite release version for pinned source build
e531d02 fix(m13): read pinned Granite metadata digest from environment
c189eb3 fix(m13): move TTM runtime to audited CPU torch 2.15
d297b32 docs(adr): record M13 security-gated NO-GO
999a57b fix(m13): pin patched CPU torch and filelock versions
fb4d8a7 ci(m13): audit frozen CPU TTM environment using pinned upstream versions
d6ac17d test(m13): match fail-closed error identifiers
ef7cdb3 refactor(m13): split dynamic entry risk and fold replay helpers
791453c style(m13): apply repository Ruff formatting
b018492 fix(m13): include estimated exit fee in marked equity
714f149 fix(m13): correct fixed baseline allocation constant
49e2357 test(m13): correct terminal forecast eligibility boundary
17d58c0 feat(m13): implement TTM-R2 dynamic risk sizing replay
e069286 docs(m13): verify exact preregistration config hash
f293924 docs(m13): preregister TTM-R2 dynamic risk overlay
195e657 docs(m12): close ensemble candidate NO-GO with economic results
39126dd test(m12): make 4h timestamp assertion mypy-safe
3a1ed85 test(m12): assert independent mean-reversion component signal
8b4771a style(m12): apply repository Ruff formatting
1879af9 feat(m12): implement locked Donchian and mean-reversion ensemble
e117aef docs(m12): preregister Donchian and mean-reversion ensemble
f4759eb docs(m11): record hourly mean reversion NO-GO results [ADR-088]
7d579c8 fix(m11): set indicator warmup guard to required history
d5a1203 style(m11): apply Ruff formatting to extracted replay helpers
c7ad20a style(m11): apply Ruff formatting to fold replay helpers
22116d7 refactor(m11): split fold replay decisions for complexity gate
2086ddd style(m11): order scalar typing test imports
754d25f fix(m11): cast all ADX test scalars explicitly
f2dd3ef fix(m11): make pandas ADX test scalar types explicit
147592b fix(m11): make Wilder arrays and ADX assertions type-explicit
ac94397 style(m11): apply Ruff formatting to script and tests
b778906 fix(m11): correct GitHub Actions expression interpolation
afb86b9 feat(m11): implement preregistered BTCUSDT hourly mean reversion
185d88f docs(m11): preregister BTCUSDT hourly mean reversion [ADR-087]
bcf43bb docs(m10.1): record optimized Donchian ATR NO-GO results [ADR-086]
39f5a10 style(m10.1): satisfy Ruff formatter in manifest guard
6711dfe fix(m10.1): align workflow trial identity with preregistration
ff82e45 feat(m10.1): implement optimized Donchian ATR replay and tests
ae893f5 docs(m10.1): preregister optimized Donchian ATR candidate [ADR-085]
0a45cef docs(m10): record Donchian ATR regime NO-GO results [ADR-084]
ac883b5 style(m10): satisfy Ruff formatter in trade replay helper
4aed9ec refactor(m10): split replay and input validation for complexity gate
b3fd9ea style(m10): apply required Ruff formatting
2cc658d feat(m10): implement locked Donchian ATR regime backtest and tests
cd00693 docs(m10): preregister Donchian ATR regime candidate [ADR-083]
af7d5cf docs(adr): close RND-A M9.1 after zero-cycle replay [ADR-082]
29d37e6 research(m9.1): register conservative trade-side assumption and replay existing data [M9.1-REPLAY-ONLY]
c6f8f2f docs(m9): record segment 58 gap and diagnostic no-go adjudication [ADR-081]
2d9c8f0 fix(m9): align zero-volume regression fixture with formatter [M9-REAGGREGATE-ONLY]
2d276b7 fix(m9): repair capture chain, quality gate and preregister simulation NAV [M9-START-CAPTURE]
20b2172 fix(m9): format simulator and enable proxy-only diagnostics [M9-START-CAPTURE]
b8764e8 fix(m9): resolve strict typing and retry capture [M9-START-CAPTURE]
1abcb5d fix(m9): resolve strict typing
b41abb7 fix(m9): resolve strict typing
61703a5 fix(m9): resolve strict typing
677fba0 fix(m9): apply exact Ruff format output [M9-START-CAPTURE]
0174825 fix(m9): format RND-A capture pipeline [M9-START-CAPTURE]
012a91c style(m9): apply Ruff 0.14 formatting
7df051d style(m9): apply Ruff 0.14 formatting
6d944f9 style(m9): apply Ruff 0.14 formatting
721d5eb style(m9): apply Ruff 0.14 formatting
625d8d1 style(m9): apply Ruff 0.14 formatting
ab33227 docs(m9): record capture status and DATA_BLOCKED evaluation decision
a689faf ci(m9): start 84-segment RND-A BTCUSDT public capture [M9-START-CAPTURE]
74ef87d test(m9): verify immutable segment aggregation and data block gates
51242f5 test(m9): cover passive queue replay and fail-closed gates
704db06 feat(m9): aggregate hash-pinned RND-A capture dataset
872338a feat(m9): add immutable RND-A segment finalizer
2ae09e3 ci(m9): add reusable immutable 110-minute RND-A capture segment
64cf6f9 docs(m9): pin unverified Nobitex trade-side semantics
e06633b feat(m9): add fail-closed deterministic maker fill simulator
ca73d3c feat(m9): add RND-A public capture policy wrapper
f70f3d4 docs(rnd): append Nobitex and TradingView evidence review to ADR-079
c735198 style(rnd): align guard with Ruff formatter output
cc8c33a refactor(rnd): split preregistration guard by invariant
823643a security(rnd): scope B310 suppression to fixed HTTPS call
6d4730f security(rnd): document fixed HTTPS GitHub API request
390f499 fix(rnd): isolate mypy evaluation loop variable
a0f445a fix(rnd): apply strict typing guards to preregistration validator
eebb70d style(rnd): normalize final newline in preregistration guard
30cd9e7 fix(rnd): satisfy strict typing in preregistration guard
fb4d6e6 style(rnd): apply Ruff formatting to preregistration guard
a1dcac7 docs(rnd): register Nobitex passive maker research and preregistration
1548d35 docs(m8): record M8.3 BTCUSDT economic backtest (ADR-078)
5ad5f77 [M8.3-BACKTEST] fix aggregate gaps and enforce full economic gates
8a1b4c6 [M8.3-BACKTEST] apply Ruff formatting to trade metrics helpers
cb9b6df [M8.3-BACKTEST] split trade outcome metrics to satisfy Xenon
c97fd36 [M8.3-BACKTEST] align helper spacing with Ruff formatter
d3f0f0d [M8.3-BACKTEST] apply final Ruff formatting to refactored metrics pipeline
cd86022 [M8.3-BACKTEST] decompose metrics and report pipeline to satisfy Xenon
aa5da35 [M8.3-BACKTEST] apply Ruff formatting to economic backtest
b2c2167 [M8.3-BACKTEST] add gap-aware long-only microstructure economic backtest
4ce4576 docs(m8): record measured M8.2 BTCUSDT results (ADR-077)
58d252f [M8.2-AGGREGATE-ONLY] fix ADR capture source provenance field
8a68a78 [M8.2-AGGREGATE-ONLY] apply Ruff formatting to artifact lookup fix
d016e28 [M8.2-AGGREGATE-ONLY] fix run-scoped artifact lookup and analyze existing capture
4ceb951 style(m8): apply Ruff formatting to complexity refactor
bc6a5d9 refactor(m8): split capture aggregation and TFI into low-complexity helpers
6b1bc22 fix(m8): format secure downloader and pin aggregate job dependency
188e372 fix(m8): remove unused downloader cast import
5dc7c23 fix(m8): use verified HTTPS client for GitHub artifact downloads
ec3b0d8 fix(m8): cast artifact redirect response bytes for strict mypy
a811567 fix(m8): type artifact downloader for strict mypy
5827d50 chore(mrd): remove temporary one-time document publication trigger
43ed3fa fix(m8): correct workflow expressions and satisfy Ruff formatting gate
a6535f3 docs(mrd): publish AliX Master Reference Document v1.3
7bee2d8 feat(m8): start 14-segment BTCUSDT soak with aggregate analysis and ADR-077
2ba398a feat(m8): add reusable 110-minute BTCUSDT soak segment workflow
82e1b2e fix(m8): handle exchange timestamp ties and artifact run metadata
e72032a feat(m8): add M8.2 artifact aggregation and three-feature analysis
c9f441a docs(mrd): finalize readable RTL tables and split M8 correlations
f3a3eb6 chore(mrd): remove temporary publication trigger and marker
1d82284 docs(mrd): publish AliX Master Reference Document v1.3
e73436b docs(mrd): correct AliX v1.3 scope, figures and historical references
521dc55 chore(mrd): remove temporary publication push trigger and marker
3b252ae docs(mrd): publish AliX Master Reference Document v1.3
80a6ee9 chore(mrd): retrigger Word artifact build after table QA fix
8205cd3 docs(mrd): preserve trial, capture and correlation tables in v1.3
d255b0e docs(mrd): stage final AliX Master Reference Document v1.3 publication
2cfc327 docs(m8): normalize ADR-076 markdown header
53b83ae chore(m8.1): remove temporary reanalysis marker
39ef52c chore(m8.1): remove temporary reanalysis push trigger
44d2377 docs(m8): record M8.1 BTCUSDT capture and correlation
347b565 chore(m8.1): reanalyze immutable BTCUSDT capture and fix ADR writer
7fa08d2 chore(m8.1): remove temporary push dispatch trigger
a0b550f chore(m8.1): retrigger BTCUSDT capture after CI fixes
f554fa8 style(m8.1): apply Ruff formatting to BTCUSDT capture tests
24c03e2 fix(m8.1): scope BTCUSDT market to capture step
bb1e20c feat(m8.1): capture public BTCUSDT L2 and analyze OBI
93269ce docs(m8): record final CI and BTCIRT preflight validation
7914657 style(m8): apply Ruff fieldnames formatting
e6ca526 fix(m8): type CSV reader rows explicitly
ef024b4 style(m8): normalize top-level function spacing
ed3d199 style(m8): align refactored analyzer with Ruff
51d4af9 refactor(m8): split validation and sampling into focused functions
faecb51 fix(m8): satisfy strict typing for manifest ids and samples
9f883b9 style(m8): complete Ruff formatter alignment
7cf57c3 fix(m8): include hidden analysis archive artifacts
5a0cccb style(m8): apply repository Ruff formatting
95c878c test(m8): cover target-market fail-closed and run-id normalization
c085c53 fix(m8): remove unused analyzer imports
1b7a0a4 docs(m7): close cross-sectional path and record m8 market-data gate
439ac96 fix(m8): stop before feature computation on market mismatch
e4b3fe0 fix(m8): preserve all explicit orderbook gaps in segment parser
f6d059b fix(m8): initialize segment outputs before parsing
74e9a15 fix(m8): add import for workflow summary
376efa3 fix(m8): initialize segment state and clarify correction
e92ed59 fix(m8): import workflow summary environment
f9817fb feat(m8): add dispatch-only L2 analysis workflow and M1.6 provenance
6efdda9 feat(m8): add fail-closed L2 microstructure correlation analyzer
310ac77 docs(adr): remove duplicated G3.0 result section
272068b docs(m7): finalize ADR-073 and G3.0 trial registry
1b4b164 docs(m7): finalize ADR-073 and G3.0 trial registry
eb09487 chore(m7): remove temporary diagnostic dispatch marker
48ae9b6 chore(m7): remove temporary feature diagnostic runner
c89fe5f docs(m7): finalize ADR-073 with G3.0 economic NO-GO
d1fa26f trigger(m7): evaluate G3.0 after exact-parent CI success
ba8977e fix(m7): accept numpy close arrays in 24h return helper
141f5eb style(m7): normalize unit-test top-level spacing
a4dff82 style(m7): separate new 24h return unit tests
3c279e5 feat(m7): replace unavailable volume feature with 24h log return
84de77c fix(m7): correct Actions token interpolation in diagnostic runner
9545948 fix(m7): run PRE-HACK diagnostic after CI gate without dispatch API
5d60d7e style(m7): trim one excess EOF blank line
4ac7b72 style(m7): restore Ruff module-level definition spacing
cc742e5 style(m7): restore Ruff top-level EOF separation
f23dee6 style(m7): remove excess blank lines in feature diagnostic
08c0984 refactor(m7): split feature diagnostic functions for Xenon B gate
a1b76d2 style(m7): format feature diagnostic and retry Actions dispatch
7ac16b6 fix(m7): correct dispatch token and summary interpolation
68b355c fix(m7): initialize volume rejection counter
7f7a703 feat(m7): add read-only PRE-HACK feature availability diagnostic
5e4dedc docs(registry): record M7 G2.0 blocked candidate identities
1e40ed1 docs(adr): record M7 G2.0 feature-quality NO-GO
c1695b7 trigger(m7): evaluate superseding nine-pair preregistration
9eb7482 prereg(m7): supersede blocked universe with nine aligned pairs
a2620a1 docs(adr): record M7 blocked-data NO-GO evaluation
6e0baa1 chore(m7): evaluate locked trials with qualified prehack dataset
24d1916 chore(m7): mark immutable prehack dataset ready for exact-head CI
5cf8f86 data(m7): retain public Nobitex prehack multi-asset panel
452d12d chore(m7): retry public PRE-HACK acquisition after pinned dependency fix
f99342a fix(m7): install pinned runtime before public data acquisition
aad6970 chore(m7): trigger authorized PRE-HACK public data acquisition
bbd5ac7 fix(ci): correct GitHub expression interpolation in M7 workflows
59dcfe1 ci(m7): dispatch public PRE-HACK data qualification
263321a style(m7): apply Ruff formatting to panel helper refactor
96a0db7 refactor(m7): split panel construction and history validation
b8c4a1b fix(m7): type the locked data qualification manifest
e7253c8 style(m7): normalize top-level spacing after fold evaluator
a0c4c17 fix(m7): compound one continuous NAV across walk-forward folds
7c363c6 style(m7): finish Ruff formatting of walk-forward helpers
8cc5429 fix(m7): restore walk-forward boundary signature
8efd973 style(m7): apply exact Ruff formatting after refactor
4b91242 refactor(m7): split data and walk-forward functions for quality gates
120758b fix(m7): enforce immutable acquisition and capital-bounded returns
9f9e91a fix(m7): correct net PnL accounting and strict typing before evaluation
e58c552 style(m7): apply exact Ruff formatting from CI
1555be4 ci(m7): trigger one-time formatter validation
42fdca3 ci(m7): add public data and evaluation workflows
a0eacef docs(research): restore append-only trial registry and record M7
3ec6412 feat(m7): lock cross-sectional Ridge research and preregistration
09fb8b8 docs(adr): record R&D strategy pivot and proposal tracks
fde2116 docs(adr): record M6 closure and endgame options
47e7bc7 docs(m6): restore registry and record evaluated candidate results
a088d65 docs(m6): record three-class BTCUSDT evaluation NO-GO
51dc612 run(m6): retry evaluation after green CI and checkout fix
3192c80 fix(m6): fetch parent history for sentinel scope verification
ca329c6 run(m6): trigger locked BTCUSDT evaluation after green CI
0c8c333 ci(m6): validate formatter and strict typing snapshot
b6daeb9 style(m6): format three-class evaluator and tests
2d95449 fix(m6): make synthetic fixture typing explicit
891f210 fix(m6): resolve strict typing in evaluator
bf0ce50 ci(m6): validate formatted implementation snapshot
bbd0d3b style(m6): format three-class evaluator and tests
4d4f9fe feat(m6): implement locked three-class BTCUSDT evaluation
9823579 docs(m6): lock three-class target preregistration
b2d3932 docs(adr): reconcile MRD v1.2 and propose next-phase options
9513320 docs(adr): record M5.2 sentiment evaluation NO-GO
a1c1a65 chore(ci): remove temporary M5.2 dispatch workflow
e6dfe54 chore(ci): temporarily expose M5.2 evaluation dispatch
d48b2c1 fix(m5.2): use verified manifest path in evaluation report
98d47f0 fix(m5.2): correct repository path resolver placement
2507b0a fix(m5.2): resolve sentiment snapshot paths from repository root
d7e1f8e chore(ci): remove temporary M5.2 dispatch workflow
5a4cce4 chore(ci): temporarily expose M5.2 evaluation dispatch
82cc499 docs(adr): record M5.2 dispatch blocker and CI evidence
c94924c test(m5): assert paired cohort exposure and clean portfolio marking
070b97b style(m5): format sentiment evaluator and tests
7654925 test(m5): verify interim portfolio marks include round-trip cost
5980aab style(m5): format sentiment evaluator and tests
1f2e4a8 refactor(m5): decompose evaluation orchestration and reporting
9a3a863 style(m5): format sentiment evaluator and tests
9dde0fb refactor(m5): split fold model fitting and portfolio scoring
fe47aeb fix(m5): preserve round-trip cost in portfolio marking
06c0515 style(m5): format sentiment evaluator and tests
9fe92db refactor(m5): decompose data validation folds and portfolio simulation
172cfea fix(m5): satisfy strict types for sklearn and PIT timestamps
7d97c15 style(m5): apply pinned Ruff formatting to tests
2ac7b92 style(m5): apply pinned Ruff formatting to evaluator
c648c4d fix(ci): repair M5.2 workflow GitHub context expressions
480191f fix(ci): correct M5.2 formatter checkout ref
1774d25 ci(m5): autoformat M5.2 source on research pushes
427e6dc fix(m5): remove unused prediction index
17e9246 ci(m5): add dispatch-only source formatter and evaluation workflow
0d9ae80 fix(test): align feature warmup assertions with six and 24 returns
4e9101f fix(m5): validate exact preregistered hourly decision convention
e94fefa test(m5): cover PIT alignment and paired model gates
ecdf1a7 fix(m5): bind evaluator to immutable dataset lock
ec58d89 feat(m5): add locked BTCUSDT sentiment model evaluator
f16e685 data(m5): lock existing BTCUSDT pre-hack hourly dataset
a1cafc9 docs(m5): correct preregistration SHA-256 commitment
19aa42b docs(m5): record sentiment capture and lock M5.2 preregistration
3f5b1c2 chore(ci): keep owner-closed M3 evaluation disabled
b982425 data(m5): persist immutable Alternative.me sentiment snapshot
479eb1a style(m5.1): correct Ruff blank-line spacing
c3ec1ae style(m5.1): apply Ruff format to extracted alignment helpers
5cda6f4 refactor(m5.1): split validation and alignment into low-complexity helpers
566ec1d fix(m5.1): correct fetched_at capture and strict timestamp test typing
aa0d396 style(m5.1): apply Ruff formatting to sentiment pipeline
a2d69c0 feat(m5.1): add immutable sentiment fetch and point-in-time alignment
ac27b87 docs(m5): record BTCUSDT on-chain and sentiment feasibility
da0ef2f docs(m3): close OFI baseline family as owner-approved no-go
a2eb76b docs(registry): append M3.5 OFI evaluation outcomes
2da3185 docs(adr): remove duplicate ADR-060 results file
a8cba67 docs(adr): confirm frozen main tree in ADR-060
19ca817 docs(adr): record M3.5 OFI baseline NO-GO
edde162 docs(adr): record M3.5 OFI baseline evaluation NO-GO
10c01b7 fix(regime-m3): use non-reserved token name for workflow_call
04654f7 fix(regime-m3): pass read-only GitHub token to reusable evaluator
3cf4ff8 ci(regime-m3): gate OFI workflow behind manual research dispatch
50c11d6 refactor(regime-m3): split portfolio NAV cohort bookkeeping
c7d444e style(regime-m3): apply pinned Ruff formatting
111ddd4 fix(regime-m3): enforce segment end and clean OFI mock imports
8cae9fa fix(regime-m3): split OFI stages for strict typing and complexity gates
d9c56fa feat(regime-m3): add locked OFI walk-forward baseline and workflow
d0a303a docs(research): preregister and lock Regime M3 OFI baseline
b02bf47 docs(adr): record M1.6 five-segment final audit
b0274fa fix(deps): preserve existing lock constraints while pinning virtualenv fix
e7b9855 fix(deps): update virtualenv lock to patched release
15353cd fix(deps): pin patched virtualenv for dependency audit
274aadb Refresh M1.6 capture workflow on the default research branch
a826354 Type reconnect regression fixtures explicitly for strict Mypy
ed1a887 Apply exact Ruff formatting to reconnect regression changes
091fb8b Tidy reconnect offset regression test imports
7de82e8 Reset publisher offset baselines after successful WebSocket reconnect
e468a6c docs(adr): record five-run Regime M final audit
cad729d Fix YAML scalar and branch-ref handling in chained soak
a0fe8f7 Add fail-closed chained microstructure soak dispatch
db29818 fix(audit): narrow reconnect counter type after validation
a73d627 refactor(capture): split auto-audit validation into focused helpers
8c113be test(capture): narrow manifest coverage type for strict mypy
47acc71 style(capture): apply canonical Ruff formatting
50410e8 test(capture): fix soak and auto-audit test fixtures
9084a26 feat(capture): add manifest and CSV auto-audit
3fd56d3 feat(capture): configure 350-minute manual soak segments
90edb7a docs(adr): record M1.5 soak audit and M1 no-go
b88d30c test(capture): inject scheduled cadence into manifest test
515faf6 docs(regime-m): record M1.5 soak audit and no-go decision
b764a1c chore(regime-m): bound soak timeout and record workflow activation
cacf035 chore(regime-m): refresh scheduled workflow index on default branch
3ac78b3 docs(regime-m): record M1.5 activation and main freeze verification
c830dae refactor(regime-m): isolate soak coverage metadata construction
c04a947 fix(regime-m): import environment before soak manifest validation
48630af feat(regime-m): add scheduled microstructure soak capture
9e3f985 docs(regime-m): record successful five-minute microstructure pilot evidence
cd9b13d chore(ci): remove temporary main-branch capture dispatch workflow
7cb283e chore(ci): temporarily expose manual microstructure capture dispatch
770342e style(regime-m): apply formatter-required separation before capture state
6c6c218 style(regime-m): apply exact pinned Ruff formatting to capture refactor
1a4510f refactor(regime-m): decompose capture handlers to meet Xenon complexity
3805909 fix(regime-m): narrow trade policy metadata in mock contract
f8b2d71 style(regime-m): apply pinned Ruff formatting to trade integrity tests
48264b4 test(regime-m): preserve identical trades and align capture contract
13981e6 fix(regime-m): use audited REST client and preserve every trade observation
4ea7486 fix(regime-m): satisfy strict typing for capture reconnect and mocks
935a9ee style(regime-m): apply pinned Ruff formatting to capture collector and mocks
19941f1 docs(regime-m): record M2 history limits and M1 capture protocol
e98bded fix(regime-m): write capture summary to GitHub step summary
dff4724 test(regime-m): cover live publisher gaps and invalid message rejection
a8e0644 fix(regime-m): bind capture manifest and reject invalid publisher offsets

$ ls -R docs 2>/dev/null | head -200
docs:
LOCAL_SYSTEM_TEST_RUNBOOK.md
PROJECT_DOCUMENTS.md
architecture
connectivity-local-test-matrix.md
connectivity-test-matrix.md
data-provider-registry.md
governance
knowledge_base
phase-reports
roadmap
runbook

docs/architecture:
AliX_MRD_Dynamic_Risk_FA.md
NOVARYN_REFERENCE.md
decisions

docs/architecture/decisions:
ADR-0005-phase-5-plan-b.md
ADR-0006-phase-6-external-data-nlp.md
ADR-0007-phase-7-risk-engine.md
ADR-0008-phase-8-local-single-user-control-plane.md
ADR-0009-phase-9-synthetic-e2e-and-postgres-validation.md
ADR-0010-phase-10-reporting-scheduler-public-research.md

docs/governance:
owner-directives

docs/governance/owner-directives:
2026-10-22-phase-3.md
2026-10-22-phase-4-knowledge-base-canonical-paths.md
2026-10-22-phase-4.md
2026-10-22-phase-5.md
2026-10-22-phase-6.md
2026-10-22-phase-7.md
2026-10-22-phase-8.md
