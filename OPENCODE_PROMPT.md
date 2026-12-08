# M15 research request

Answer with a single Markdown report. **Use at most 8 tool calls**, then stop
exploring and write the report. Do not ask questions. Do not edit files.

## Project

AliX is a research-only, Freqtrade-based crypto system for **Nobitex** (Iranian
exchange, IRT quotes). The owner says 14 research paths, **M0 through M14**,
have already failed. The repository documents phases 0-10 and dozens of
`research/*` branches: ML-core rebuilds, meta-labeling, regime detection, RL
agents, TCN/transformer variants, cost and threshold sweeps, execution and risk
experiments. Only M14 has an explicit written record.

## Explore at most this

- `docs/knowledge_base/OPEN_TASKS.md`
- `docs/knowledge_base/PROJECT_RULES.md`
- `git log --oneline -n 120`
- `git branch -r`

If something is not documented, say it is inferred. Do not crawl the tree.

## Constraints (non-negotiable)

1. Nobitex only, IRT pairs. No other exchange.
2. No arbitrage: no cross-exchange, triangular, funding carry, or latency.
3. Zero budget: free data and free CPU-only compute. No paid APIs/datasets.
4. No live trading, no keys, no order placement.
5. Offline/historical validation only.

## Deliverable

### 1. Failure taxonomy
At most 14 bullets, one per prior path. Each: core idea -> why it failed ->
reusable lesson. Group by failure mode (leakage, weak signal, cost drag,
overfitting, non-stationarity, data scarcity, execution mismatch).

### 2. Exactly three new paths
Each must be genuinely different from the prior paths and from each other.
"Same model, new hyperparameter" does not count. Prefer simple and statistically
defensible over complex.

For each path include, with concrete numbers:

- ID and title
- One-sentence falsifiable hypothesis
- Why it is new (which prior path it is not)
- Market and timeframe: which Nobitex pairs, which bar size, why
- Data: exact free sources, fields, history depth, known gaps
- Features: explicit enumerable list
- Label: exact definition, horizon, leakage prevention
- Signal and position rule: entry, exit, holding period, sizing, max leverage
- Cost model: Nobitex fees, spread/slippage, minimum gross edge to break even
- Validation: walk-forward windows, purge/embargo, OOS split, trial count, and
  the multiple-testing correction (e.g. deflated Sharpe)
- Pre-registered success thresholds, decided before the run
- Kill criteria
- Effort: person-days, compute, CPU-only feasibility
- Main risk

### 3. Ranking
Rank the three by expected value / effort and name the first one to run. If none
is worth running under zero budget, say so instead of inventing optimism.

## Style

Concrete, numeric, 900-1500 words. State assumptions explicitly. No marketing
language. Your reply must start with the heading `# M15`.
