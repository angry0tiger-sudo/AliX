# M15 — Independent R&D request

You are an independent quantitative researcher contracted to AliX. Your job is
to find *new* research directions that have not been tried before, and to write
a rigorous preregistration for each one.

## Context

- AliX is a research-only trading system. It is **not** authorized to trade.
- Everything you propose must be validated offline / on historical data first.
- The project has a long history of failed research lines. Assume the obvious
  ideas have already been tried and rejected.

## Constraints (non-negotiable)

1. **Nobitex only.** Iranian exchange; quote in IRT (Toman). No other exchange.
2. **No arbitrage** of any kind: no cross-exchange, no triangular, no funding
   rate carry, no latency arbitrage.
3. **Zero budget.** Only free data sources, free compute, free model access.
   No paid APIs, no paid datasets, no paid infrastructure.
4. **No live trading, no order placement, no exchange API keys.**
5. Read-only work: do not modify, create, or delete files. Do not install
   packages. Do not run long computations or backtests.

## Step 1 — Recover the prior record

Explore this repository read-only:

- `README.md`, `docs/knowledge_base/PROJECT_RULES.md`,
  `docs/knowledge_base/OPEN_TASKS.md`,
  `docs/knowledge_base/AliX_MRD_Dynamic_Risk_FA.md`,
  `docs/knowledge_base/AliX_Roadmap_Dynamic_Risk_FA.md`,
  `docs/phase-reports/*`, and `docs/knowledge_base/PHASE_*_ACCEPTANCE.md`.
- `git branch -r` and `git log --all --oneline -n 400` to see prior research
  lines, and `git show <branch>:<path>` when you need a file from a branch.

The owner refers to **14 failed paths, M0 through M14** (ML-core experiments,
label engineering, meta-labeling, regime detection, RL agents, TCN/transformer
variants, cost optimisation, execution/risk sweeps, and similar). The repository
may not contain a single document that enumerates them; if it does not,
reconstruct the list from branch names, commit subjects, and phase reports, and
state clearly which parts are inferred rather than documented.

Produce a compact failure taxonomy: for each recovered path, one line with
(i) the core idea, (ii) the reason it failed or was abandoned, (iii) the
reusable lesson. Group them by failure mode (e.g. label leakage, weak signal,
cost drag, overfitting, non-stationarity, data scarcity, execution mismatch).

## Step 2 — Propose exactly three genuinely new paths

Hard requirement: each path must be **meaningfully different** from every
recovered path and from each other. "Same model, different hyperparameter" does
not count. Prefer simple, cheap, statistically defensible ideas over complex
models.

For each path, write a preregistration with these sections:

- **ID and title**
- **One-sentence hypothesis** (falsifiable)
- **Why it is new** — which prior path it is *not*, and why it should survive
  where they failed
- **Market and timeframe** — which Nobitex pairs, which bar size, why
- **Data** — exact free sources available to AliX, fields, expected history
  depth, known gaps/survivorship issues
- **Features** — a short, explicitly enumerable list; no undefined "magic"
  features
- **Label / target** — exact definition, horizon, and how leakage is prevented
- **Signal and position rule** — entry, exit, holding period, position sizing,
  max leverage (if any), and treatment of missing data
- **Cost model** — Nobitex fee assumptions, spread/slippage, and the minimum
  gross edge required to break even
- **Validation protocol** — walk-forward windows, purge/embargo, out-of-sample
  split, number of trials, and how multiple-testing bias is controlled
  (e.g. deflated Sharpe, White's reality check)
- **Pre-registered success criteria** — numeric thresholds decided *before*
  the run (e.g. OOS Sharpe, hit rate, max drawdown, turnover, net-of-cost
  expectancy over N trades)
- **Kill criteria** — what result makes you abandon the path immediately
- **Effort estimate** — person-days, compute, and whether it can run on a
  free CPU-only setup
- **Main risk** — the single most likely reason this will fail

## Step 3 — Ranking

End with a short section that ranks the three paths by (expected value /
effort), and states which one you would run first and why. If none of the three
is worth running under the zero-budget constraint, say so explicitly instead of
inventing optimism.

## Output rules

- Output plain Markdown to stdout. Do not write files.
- Be concrete and numeric. Avoid marketing language and vague claims.
- If a number depends on data you cannot see, state the assumption explicitly.
- Target 1,200–2,000 words. Quality over volume.
- Do not ask questions; deliver the complete report.
