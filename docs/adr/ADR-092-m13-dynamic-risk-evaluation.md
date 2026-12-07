# ADR-092: M13 TTM-R2 Dynamic Risk Evaluation — Economic NO-GO

**Status:** CLOSED_NO_GO — replay completed; registered economic gates failed  
**Decision date:** 2026-12-07  
**Related preregistration:** [ADR-091](ADR-091-m13-ttm-r2-dynamic-risk-preregistration.md)  
**Evaluated branch:** `research/nobitex-hf-strategy`  
**Evaluated implementation SHA:** `98ae6fd0f8beeecff5b46e2f861997b40dd98019`  
**Standard CI:** [Run #2863](https://github.com/angry0tiger-sudo/AliX/actions/runs/47876156623)  
**M13 evaluation:** [Run #18](https://github.com/angry0tiger-sudo/AliX/actions/runs/47876156820)  
**M13 artifact:** [alix-m13-dynamic-risk-47876156820](https://github.com/angry0tiger-sudo/AliX/actions/runs/47876156820/artifacts/16085672134)  
**Artifact ZIP SHA-256:** `84a4d550e7f229d924cbea8b3798bddace281098df8f7bec318a35dfc63d257b`

## 1. Decision

The registered M13 TTM-R2 dynamic-risk treatment **reduced MaxDD versus the same-run M10 fixed-risk baseline at both registered cost levels**, but it **failed the economic acceptance gates at both costs**.

**Final decision: NO-GO.** The registered M13 BTCUSDT 4h TTM-R2 risk-sizing path is closed as an economically unaccepted strategy. This experiment did not discover the first acceptable economic edge and does not authorize promotion, paper trading, or live trading.

The important distinction is:

- Risk-management effect: **observed**. MaxDD improved by 3.4652 percentage points at 50 bps and 4.9532 percentage points at 90 bps.
- Economic acceptance: **failed**. M13 completed only 88 trades in both scenarios, below the required 100; MaxDD remained above the 15% ceiling at both costs; and NetPF failed at 90 bps.

## 2. Registered hypothesis and acceptance gates

ADR-091 preregistered the unchanged M10 Donchian(20/10) + ATR(14/50) entry/exit engine with frozen, zero-shot TTM-R2 used only for position sizing and stop distance. TTM-R2 must not generate, filter, delay, reverse, or rank directional entries.

Each cost scenario must independently meet all three gates:

- NetPF >= 1.10
- Completed out-of-sample trades >= 100
- MaxDD <= 15%

Both 50 bps and 90 bps must pass for overall acceptance. Stable folds are diagnostic only, not an additional acceptance gate. MaxDD reduction versus M10 is measured within the same run and is not, by itself, sufficient for acceptance.

## 3. Execution and CI evidence

| Item | Result |
|---|---|
| Evaluated commit | `98ae6fd0f8beeecff5b46e2f861997b40dd98019` |
| Standard CI | **PASS** — [Run #2863](https://github.com/angry0tiger-sudo/AliX/actions/runs/47876156623) |
| M13 evaluation | **SUCCESS** — [Run #18](https://github.com/angry0tiger-sudo/AliX/actions/runs/47876156820) |
| M13 job steps | 16/16 successful |
| Synthetic-only tests | 28 passed; 4 warnings |
| TTM forecasts generated | 192 |
| Final report | `artifacts/m13/m13_dynamic_risk_report.json` |
| Uploaded artifact | [Artifact ID 16085672134](https://github.com/angry0tiger-sudo/AliX/actions/runs/47876156820/artifacts/16085672134) |

Standard CI #2863 passed all required jobs on the exact evaluated SHA:

- Quality: Ruff lint, Ruff format, Mypy strict, Security scan, dependency-resolution checks, lockfile verification, pip-audit, architecture contracts, Xenon, mock-only unit tests and coverage.
- Freqtrade runtime smoke.
- PostgreSQL integration.
- Four-arm minimal-environment contract.

The M13 workflow passed the exact-SHA CI gate, installed and verified its CPU-only runtime, passed `pip check`, passed the full frozen dependency audit, passed the frozen data/safety contract, loaded the pinned checkpoint on CPU, passed the synthetic inference smoke test and synthetic-only M13 contract tests, completed both registered economic scenarios, wrote the report and uploaded the artifact.

## 4. Runtime, model and security evidence

The final successful M13 runtime used:

| Component | Verified value |
|---|---|
| Python | 3.12 |
| PyTorch | `2.15.0+cpu` |
| Granite TSFM | `0.3.12` |
| filelock | `4.3.3` |
| setuptools | `84.2.1` |
| transformers | `5.20.2` |
| pip-audit | `2.10.1` |
| Frozen dependency audit set | 85 packages |
| Granite source commit | `5991892635904a1ef01d19dd63375fa577524c05` |
| Granite metadata-only patch SHA-256 | `68b59476ac57c36cad8692202c4237a21fb2ab803f7274f27f0af05f954679f4` |
| Granite wheel SHA-256 | `d07d6fabebc72d9d1a88b1df6ca12b2b34f980058434693bc4faada4e782a249` |
| TTM-R2 checkpoint revision | `d6a79570cac0f33d526601cd3a0fc7c80a8f9a2f` |

The successful runtime setup used a hash-checked, metadata-only change to the pinned Granite `pyproject.toml` dependency declaration so the frozen CPU Torch 2.15.0 build could be installed. The source commit and modified file were asserted; the patch was restricted to `pyproject.toml`. No Granite model code was changed.

Evidence from the final run:

- `pip check`: **No broken requirements found.**
- Frozen set: **85 packages**.
- `pip-audit --no-deps --disable-pip` on the complete frozen set: **PASS**.
- Torch build assertion: `2.15.0+cpu`.
- Checkpoint loaded successfully from the pinned public revision.
- Context length: 512; prediction length: 96.
- Model smoke inference used synthetic context before the historical replay.

Earlier preflight runs exposed dependency and workflow integration problems (including vulnerable earlier package pins, source-build version metadata, a local direct-reference parser issue, import-path configuration and report-summary indexing). Those were remediated without disabling audit or weakening quality gates. The final Run #18, not those intermediate failed attempts, is the authoritative economic evaluation.

## 5. Economic results

All values below are from the same successful Run #18 and compare M13 against its M10 fixed-risk baseline on identical source data and fold boundaries.

| Cost | Mode | NetPF | MaxDD | Completed trades | Stable folds | Scenario result |
|---:|---|---:|---:|---:|---:|---|
| 50 bps | M10 fixed-risk | 1.106171 | 30.7347% | 92 | 3/4 | NO-GO |
| 50 bps | M13 TTM dynamic-risk | 1.137361 | 27.2695% | 88 | 2/4 | NO-GO |
| 90 bps | M10 fixed-risk | 0.900185 | 39.5424% | 92 | 1/4 | NO-GO |
| 90 bps | M13 TTM dynamic-risk | 0.932373 | 34.5892% | 88 | 1/4 | NO-GO |

### 5.1 MaxDD comparison

| Cost | M10 MaxDD | M13 MaxDD | Absolute MaxDD reduction | Relative reduction |
|---:|---:|---:|---:|---:|
| 50 bps | 30.7347% | 27.2695% | **3.4652 pp** | **11.2745%** |
| 90 bps | 39.5424% | 34.5892% | **4.9532 pp** | **12.5263%** |

TTM-R2 reduced drawdown in both scenarios. However, the remaining M13 drawdown was still 12.2695 percentage points above the 15% limit at 50 bps and 19.5892 percentage points above it at 90 bps.

### 5.2 Gate-by-gate assessment

| Cost | NetPF >= 1.10 | Trades >= 100 | MaxDD <= 15% | Overall |
|---:|---|---|---|---|
| 50 bps | **PASS** — 1.137361 | **FAIL** — 88 (short by 12) | **FAIL** — 27.2695% | **NO-GO** |
| 90 bps | **FAIL** — 0.932373 | **FAIL** — 88 (short by 12) | **FAIL** — 34.5892% | **NO-GO** |

M13 improved NetPF over the M10 baseline by approximately 0.031190 at 50 bps and 0.032187 at 90 bps, but this was insufficient at 90 bps and did not overcome the trade-count and MaxDD failures at either cost.

The completed trade count decreased from 92 in M10 to 88 in M13 at both cost levels. Stable-fold counts were 2/4 for M13 at 50 bps and 1/4 at 90 bps; these remain diagnostic.

## 6. Answer to the registered hypothesis

**Did dynamic TTM risk sizing reduce MaxDD?** Yes, in both registered scenarios.

**Did it pass the registered economic gates?** No, in either scenario.

**Was the first economic edge discovered?** No. A measurable reduction in drawdown is a risk-management improvement, not an economically accepted strategy when the resulting MaxDD and trade count still fail the preregistered limits.

**Disposition:** Close this registered M13 TTM-R2 BTCUSDT 4h variant as **NO-GO**. No further parameter tuning or selective fold removal is authorized under this trial identity. Any different model, sizing rule, stop logic, data source, cost assumption or threshold requires a new trial identity and preregistration before evaluation.

## 7. Safety and scope invariants

The final M13 report records the following:

| Invariant | Final value |
|---|---:|
| `Champion` | `null` |
| `order_permission` | `false` |
| `trading_authorization` | `NO-GO` |
| `private_api_calls` | 0 |
| `exchange_network_calls` | 0 |
| `real_order_attempts` | 0 |
| `paper_orders` | 0 |
| `holdout_access` | `false` |
| `posthack_access` | `false` |
| `new_capture` | `false` |
| `paid_services_or_data` | `false` |
| `main_branch_modified` | `false` |

The evaluation used the existing frozen data and GitHub Actions only. No Holdout/Post-hack data, new capture, paid data, private exchange API, or order-submission path was used. The runtime environment was dry-run with live trading disabled.

The `main` branch remains frozen at tree SHA `5761c6c34143f8e6924f53a4e745c48932a5f791`; no commit from this work was merged into `main`.

## 8. Final disposition

**M13 TTM-R2 dynamic risk sizing: CLOSED_NO_GO.**  
**MaxDD effect: improved by 3.4652 pp at 50 bps and 4.9532 pp at 90 bps.**  
**Economic gates: failed at both 50 and 90 bps.**  
**First accepted economic edge: NOT FOUND.**  
**Champion promotion: PROHIBITED.**  
**Trading authorization: NO-GO.**
