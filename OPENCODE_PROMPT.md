# M16 research request

Answer with a single Markdown report. **Use at most 12 tool calls**, then stop
exploring and write the report. Do not ask questions. Do not edit files.

## Mission

- AliX owner directive (2026-12-09): the research architecture must support **ALL
  USDT-quoted Nobitex markets**, not only BTCUSDT; IRT-quoted pairs are forbidden.
- Phase M15 ran a preliminary cross-sectional momentum over the full USDT universe
  and observed negative 30-day momentum for all eligible markets.
- Phase M16 pre-registration (`config/m16/cs_momentum_regime_preregistration.json`,
  ADR-101) adds a macro regime filter: long-only top-2 cross-sectional momentum,
  gated by BTC above its own 200-day SMA.

## Inputs

- Market universe: `config/markets/nobitex_usdt_markets.json`
- Pre-registration: `config/m16/cs_momentum_regime_preregistration.json`
- Strategy runner: `scripts/run_m16_cs_regime.py`
- Evaluation artifact: `reports/m16_cs_regime_run.json`
- Decisions: `docs/architecture/decisions/ADR-100-nobitex-usdt-market-universe.md`,
  `ADR-101-cs-momentum-regime-preregistration.md`,
  `ADR-102-m16-cs-momentum-regime-evaluation.md`

## Constraints (non-negotiable)

1. Nobitex only, USDT pairs. No other quote currency, no other exchange. No IRT.
2. No arbitrage. Zero budget. No paid APIs/datasets. No live trading, no keys, no orders.

## Deliverable

### 1. M16 hypothesis and pre-registration summary
### 2. Regime filter logic
### 3. Run results (summarize `reports/m16_cs_regime_run.json`)
### 4. Economic gate assessment (NetPF >= 1.10, Trades >= 50, MaxDD <= 20%; cost scenarios 50 bps and 90 bps)
### 5. Final verdict

Your reply must start with the heading `# M16`.
