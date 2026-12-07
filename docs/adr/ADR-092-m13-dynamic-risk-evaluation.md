# ADR-092: M13 TTM-R2 Dynamic Risk Evaluation — Security-Gated NO-GO

**Status:** CLOSED_NO_GO — blocked before economic evaluation  
**Decision date:** 2026-12-07  
**Related preregistration:** [ADR-091](ADR-091-m13-ttm-r2-dynamic-risk-preregistration.md)  
**Evaluated branch:** `research/nobitex-hf-strategy`  
**Evaluated commit:** `999a57b85d96848d11bd991ce8bc8bfaf8ef6011`

## 1. Decision

M13 is closed as **NO-GO for this registered execution** because its frozen TTM-R2 runtime cannot currently satisfy both the upstream dependency constraints and the mandatory full dependency security audit.

This is a **pre-execution security/dependency block**, not an adverse economic result. The M13 replay did not run. No claim is made that TTM-R2 reduced or increased MaxDD, NetPF, or trading frequency.

The registered 50 bps and 90 bps economic gates in ADR-091 remain untested. All economic metrics below are recorded as **NOT EVALUATED**, never as zero.

## 2. Registered hypothesis and acceptance gates

ADR-091 registered the unchanged M10 Donchian(20/10) + ATR(14/50) entry/exit engine with frozen, zero-shot TTM-R2 used only for risk sizing and stop distance. It prohibits TTM-R2 from generating, filtering, delaying, reversing, or ranking directional entries.

Each cost scenario must independently meet all three gates:

- NetPF >= 1.10
- Completed out-of-sample trades >= 100
- MaxDD <= 15%

The analysis must also compare M13 against the fixed-risk M10 baseline and report MaxDD reduction in percentage points. Neither 50 bps nor 90 bps replay completed in this decision.

## 3. CI and workflow evidence

| Item | Result |
|---|---|
| Standard CI on evaluated SHA | **PASS** |
| Standard CI run | [47857933263](https://github.com/angry0tiger-sudo/AliX/actions/runs/47857933263), run #2853 |
| CI commit | `999a57b85d96848d11bd991ce8bc8bfaf8ef6011` |
| M13 evaluation run | [47857933070](https://github.com/angry0tiger-sudo/AliX/actions/runs/47857933070), run #9 |
| M13 commit | `999a57b85d96848d11bd991ce8bc8bfaf8ef6011` |
| M13 conclusion | **FAIL** at the full frozen dependency audit |
| Failing step | `Audit every frozen TTM runtime dependency without dependency resolution` |
| Exit code | 1 |

The Standard CI run passed the required jobs: quality (including Ruff, Mypy strict, Security scan, dependency lock/audit, architecture contracts, Xenon, and mock-only tests with coverage), Freqtrade runtime smoke, PostgreSQL integration, and the minimal-environment Four-arm contract.

The immediately preceding M13 run, [47855504946](https://github.com/angry0tiger-sudo/AliX/actions/runs/47855504946) (run #8, commit `fb4d8a7160056753c9a6a3ec9333ddf580746379`), had failed its audit on `filelock 4.2.4` and `torch 2.10.0`. The current workflow-only change pinned `filelock==4.3.0` and moved the CPU runtime to `torch==2.11.0`. That removed the filelock findings and cleared the Torch 2.10.0 finding, but revealed an incompatible transitive setuptools constraint and a remaining Torch advisory.

## 4. Security and dependency blocker

The M13 runtime installation completed with:

- `torch==2.11.0+cpu`
- `granite-tsfm==0.3.12`
- `filelock==4.3.0`
- `transformers==5.20.2`
- `pip-audit==2.10.1`

The runtime assertion verified the CPU-only Torch build. `pip check` reported: `No broken requirements found.`

However, the Torch 2.11.0 installation resolved `setuptools==78.1.0` because Torch declares the constraint `setuptools<82`. The full audit of the frozen set of 85 packages then reported **6 known vulnerabilities in 2 packages**:

| Package/version | Advisory | Audit-reported fix |
|---|---|---|
| setuptools 78.1.0 | PYSEC-2025-49 (reported twice by the advisory feed) | 78.1.1 |
| setuptools 78.1.0 | PYSEC-2026-3447 (reported twice by the advisory feed) | 83.0.0 |
| setuptools 78.1.0 | GHSA-xmj3-9gf7-h52w | 84.1.0 |
| torch 2.11.0 | PYSEC-2025-194 | 2.13.0 |

The exact run log is authoritative for the result above. The security gate was not ignored, narrowed, or disabled.

The dependency constraints do not currently provide a verified, audit-clean solution:

1. Granite-TSFM 0.3.12 declares `torch>=2.10,<2.12` and `filelock>=3.20.3`. The current upstream project metadata retains that Torch upper bound. The installed Torch 2.11.0 and filelock 4.3.0 satisfy these Granite constraints.
2. Torch 2.11.0 constrains setuptools to `<82`. The audit's reported setuptools fixes include 83.0.0 and 84.1.0, which cannot satisfy that constraint. Raising setuptools to an audit-cleared version would violate the declared Torch dependency and fail the environment consistency gate.
3. The audit reports 2.13.0 as the fix for the remaining Torch advisory, but Torch 2.13.0 is outside Granite-TSFM 0.3.12's declared `<2.12` range.
4. The current published Granite-TSFM release is 0.3.12 (2026-10-29), and its upstream `pyproject.toml` still declares `torch>=2.10,<2.12`. No later upstream release with a compatible Torch range was available at this evaluation.

Relevant upstream references:

- [Granite-TSFM 0.3.12 release](https://github.com/ibm-granite/granite-tsfm/releases/tag/v0.3.12)
- [Granite-TSFM upstream pyproject.toml](https://github.com/ibm-granite/granite-tsfm/blob/main/pyproject.toml)
- [PyTorch 2.13.0 release metadata](https://pypi.org/project/torch/2.13.0/)

No dependency metadata was falsified, no package was excluded from the audit, and no vulnerability was suppressed to force the replay through.

## 5. Economic results

| Cost scenario | Metric | M10 fixed-risk baseline | M13 TTM dynamic-risk | Status |
|---|---|---:|---:|---|
| 50 bps | NetPF | NOT EVALUATED | NOT EVALUATED | Replay not run |
| 50 bps | MaxDD | NOT EVALUATED | NOT EVALUATED | Replay not run |
| 50 bps | Completed trades | NOT EVALUATED | NOT EVALUATED | Replay not run |
| 50 bps | MaxDD reduction (percentage points) | NOT EVALUATED | NOT EVALUATED | No comparison possible |
| 90 bps | NetPF | NOT EVALUATED | NOT EVALUATED | Replay not run |
| 90 bps | MaxDD | NOT EVALUATED | NOT EVALUATED | Replay not run |
| 90 bps | Completed trades | NOT EVALUATED | NOT EVALUATED | Replay not run |
| 90 bps | MaxDD reduction (percentage points) | NOT EVALUATED | NOT EVALUATED | No comparison possible |

The audit failed before the workflow step that asserts the frozen data/safety contract, before model download, before synthetic-only M13 tests, and before the registered replay. The model checkpoint was not downloaded, no market-data file was loaded by the evaluation job, no new capture was performed, and no report artifact or economic summary was produced.

**Conclusion on the hypothesis:** unanswered. There is no evidence from this execution that dynamic TTM risk sizing reduced MaxDD.

## 6. Safety and scope invariants

The following remained unchanged:

- `Champion = null`
- `order_permission = false`
- `trading_authorization = NO-GO`
- `private_api_calls = 0`
- `real_order_attempts = 0`
- No Holdout or Post-hack access
- No local execution
- No fresh data capture
- No live order path; the evaluation job environment uses `ALIX_DRY_RUN=true` and `ALIX_ALLOW_LIVE_TRADING=false`
- `main` remains frozen and unchanged

The changes in the evaluated implementation commit were confined to `.github/workflows/m13-dynamic-risk-evaluation.yml`. The M13 replay script, registered strategy, source data, and `main` were not modified by the dependency remediation.

## 7. Reopening criteria

Do not rerun M13 by suppressing audit findings, excluding setuptools/Torch from the audit, overriding package metadata, or weakening `pip check`.

A future M13 attempt requires a supported upstream Granite-TSFM release (or an independently reviewed and formally approved replacement implementation) whose declared dependency range admits an audit-cleared CPU Torch version, together with a fully audit-clean frozen runtime. Any dependency or implementation change must be revalidated by Standard CI on the exact commit before model download or historical evaluation. The original ADR-091 data, temporal, cost, and economic gates remain in force unless a new preregistration decision explicitly supersedes them.

## 8. Final disposition

**M13: CLOSED_NO_GO — dependency security gate blocked execution.**  
**Economic outcome: NOT EVALUATED.**  
**MaxDD reduction: NOT EVALUATED.**  
**Champion promotion: PROHIBITED.**  
**Trading authorization: NO-GO.**
