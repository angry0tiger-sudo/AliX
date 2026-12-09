# M15 research request

Answer with a single Markdown report. **Use at most 8 tool calls**, then stop
exploring and write the report. Do not ask questions. Do not edit files.

## Market mandate (binding)

- The AliX research universe is **USDT-quoted Nobitex markets only** (for
  example `BTCUSDT`, `ETHUSDT`, `XRPUSDT`, ...).
- **Do not use IRT-quoted pairs (for example `BTCIRT`, `ETHIRT`) or any other
  quote currency.** This is a direct owner directive and an architectural
  requirement, not a strategic preference.

## Market list

- Load the authoritative list from `config/markets/nobitex_usdt_markets.json`
  (scope `usdt_market_universe`, exchange `nobitex`).
- Treat that file as the source of truth for which USDT markets are in scope.

## Project

- AliX is a research-only, Freqtrade-based crypto system for **Nobitex**
  (Iranian exchange, USDT quotes for the in-scope universe).
- The owner says 14 research paths, **M0 through M14**, have already failed.

## Explore at most this

- `docs/knowledge_base/OPEN_TASKS.md`
- `docs/knowledge_base/PROJECT_RULES.md`
- `git log --oneline -n 120`
- `git branch -r`

If something is not documented, say it is inferred. Do not crawl the tree.

## Constraints (non-negotiable)

1. Nobitex only, USDT pairs. No other quote currency, no other exchange.
2. No arbitrage: no cross-exchange, triangular, funding carry, or latency.
3. Zero budget: free data and free CPU-only compute. No paid APIs/datasets.
4. No live trading, no keys, no order placement.
5. Offline/historical validation only.

## Deliverable

### 1. Failure taxonomy
At most 14 bullets, one per prior path. Each: core idea -> why it failed ->
reusable lesson.

### 2. Exactly three new paths
Each must be genuinely new versus prior paths and each other.

For each path include: ID/title, one-sentence falsifiable hypothesis, why new,
market and timeframe (USDT pairs), data, features, label, signal and position
rule, cost model, validation protocol, pre-registered success thresholds, kill
criteria, effort, main risk.

### 3. Ranking
Rank the three by expected value / effort; name the first to run; or state
clearly that none is worth running under zero budget.

## Style

Concrete, numeric, 900-1500 words. Your reply must start with the heading `# M15`.
