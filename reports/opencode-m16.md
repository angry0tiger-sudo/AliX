

→ Read config/m16/cs_momentum_regime_preregistration.json
→ Read reports/m16_cs_regime_run.json
→ Read scripts/run_m16_cs_regime.py
→ Read config/markets/nobitex_usdt_markets.json
→ Read docs/architecture/decisions/ADR-102-m16-cs-momentum-regime-evaluation.md
→ Read docs/architecture/decisions/ADR-101-cs-momentum-regime-preregistration.md
→ Read docs/architecture/decisions/ADR-100-nobitex-usdt-market-universe.md
→ Read reports/opencode-m15.md
I have the core M16 artifacts. Let me grab the M15 context report to complete the picture.
✱ Glob "reports/*" 3 matches
# M16

## 1. M16 hypothesis and pre-registration summary
Owner directive (2026-12-09) requires AliX research support for **all** USDT-quoted Nobitex markets (no IRT). Phase M15's cross-sectional momentum over the full USDT universe produced uniformly negative 30-day momentum. M16 pre-registration (`config/m16/cs_momentum_regime_preregistration.json`, ADR-101, strategy `M16-CS-R-G`) added a macro regime filter: when BTC is above its own SMA200, go long-only on the cross-sectional **top-2** ranked by 30-day log momentum (equal weight, gross leverage ≤ 1.0); when BTC is below its SMA200, stay flat. Gates: NetPF ≥ 1.10, ≥ 50 trades, MaxDD ≤ 20%; cost scenarios at 50 bps and 90 bps fee (+10 bps slippage).

## 2. Regime filter logic
`scripts/run_m16_cs_regime.py` computes BTCUSDT's SMA200 over its daily closes (`close > SMA200` ⇒ regime `UP`/`allows_long`). At the evaluation snapshot: BTCUSDT close = 47,750.0, SMA200 = 70,298.49 → **regime = DOWN, `allows_long = false`** → flat portfolio.

## 3. Run results
From `reports/m16_cs_regime_run.json` (single-snapshot, public Nobitex OHLCV, daily candles, retrieved 2026-12-09T02:03:58Z):
- Universe evaluated: **31 USDT-quoted Nobitex markets** after the ≥300 daily-candle eligibility filter; all eligible.
- Momentum snapshot (30d log/simple, ranked): top-1 was **MAGICUSDT** at −13.06% simple momentum (rank 1); no positive momentum in the observed window.
- Since regime was DOWN, **zero positions selected** (`position_count = 0`, `selected_assets = []`, gross return = 0.0).

## 4. Economic gate assessment
- NetPF ≥ 1.10: **not evaluable** (`net_profit_factor_evaluable: false`, value null) — single-snapshot mode.
- Trades ≥ 50: **failed** — `trades_executed = 0`.
- MaxDD ≤ 20%: **not evaluable** (value null) — single-snapshot mode.
- `all_gates_met = false`; gate status `NOT_EVALUABLE_SINGLE_SNAPSHOT`.
- Cost scenarios on the flat portfolio: 50 bps fee + 10 bps slippage → round-trip 0.012, net return 0.0; 90 bps → round-trip 0.020, net return 0.0.

## 5. Final verdict
**NO-GO.** The M16 regime filter correctly abstained in the DOWN regime and avoided the negative momentum exposure seen in M15, but the single-snapshot design could not evaluate any economic gate. The strategy remains a pre-registered research candidate pending a multi-window (walk-forward) evaluation; trading authorization, economic acceptance, and promotion remain **NO-GO / `BLOCKED_NO_ECONOMIC_GATE`**.
