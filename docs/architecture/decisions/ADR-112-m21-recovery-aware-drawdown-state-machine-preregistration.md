# ADR-112: M21 pre-registration - Recovery-aware drawdown state machine (NO EXECUTION)

- Status: DESIGN REVIEW REQUIRED (PRE-REGISTERED DRAFT - NO WALK-FORWARD, NO LIVE, NO PAPER)
- Date: 2026-12-14 (preflight hardening revision)
- Scope: research pre-registration only; no execution before explicit owner approval, compliant data pipeline, and green independent gates
- Parent decision: ADR-110/ADR-111 (M20 NO-GO, one-way-ratchet), ADR-109 (M19 NO-GO)
- Trigger: M20 postmortem - all-time pause became permanent because a cash book cannot recover under a never-reset peak

## Context

M20 (ADR-111) passed MaxDD and NetPF but failed min-trades (1 < 50) because a single BTC stop on 2019-06-25 pushed all-time drawdown above 15%; with a cash book and a never-reset peak the `drawdown < 10%` resume condition was mathematically unreachable. The control was a structural one-way ratchet. M21 must resolve this state contradiction without tuning on observed results.

## Problem statement (the contradiction)

Given: `state == PAUSED_CASH`, `peak_equity` is fixed at the all-time maximum, `equity` is constant in cash, and `resume` requires `drawdown = (peak_equity - equity) / peak_equity < 10%`.
Then: if drawdown at pause-entry is >= 10%, resume is impossible. This is the ratchet M20 demonstrated.

## Locked flaw found during preflight (must be fixed before any execution)

The earlier draft used `recovery_target = pause_anchor_equity * 0.90`. That is mathematically invalid: at pause entry `equity == pause_anchor_equity`, so recovery would be satisfied immediately and could return to NORMAL incorrectly.

M21 therefore separates four independent equity references:

- `all_time_peak_equity`: highest equity over the whole evaluated window; **never resets**; basis for reported all-time MaxDD.
- `campaign_peak_equity`: peak used for campaign drawdown control.
- `campaign_peak_at_pause`: immutable snapshot of `campaign_peak_equity` captured at pause entry.
- `pause_anchor_equity`: post-liquidation/post-cost equity captured at pause entry.

Recovery target (locked formula):

`recovery_target = campaign_peak_at_pause * 0.90`

Example (mock numbers only, not selected from real data): `campaign_peak_at_pause=100`, `pause_anchor_equity=84` => target `90` (NOT `75.6`), therefore recovery is NOT satisfied at pause entry.

## Design principle

Separate three concerns that M20 conflated: (1) position stop (risk exit), (2) portfolio pause (risk-off / no new risk), (3) recovery (explicit, bounded re-risking path). Recovery is a distinct state with its own budget and exit rules; it is NOT "ignore the pause".

## State machine (proposed, design review required)

States: `NORMAL` -> `RISK_OFF_PAUSED` -> `RECOVERY_PROBE` -> (`NORMAL` | `RISK_OFF_PAUSED` | `HALTED`).

1. **NORMAL** (full M20/M18 core active)
   - Entry/rotation/sizing: unchanged from M18/M20 core (dual regime, 90d momentum top-3, inverse-vol, 30d min hold, intraday 20% stop at stop-price).
   - Transition: if portfolio drawdown from `campaign_peak_equity` > 15% -> flatten to cash, capture `pause_anchor_equity` and `campaign_peak_at_pause`, enter `RISK_OFF_PAUSED`.
   - `all_time_peak_equity` never resets.

2. **RISK_OFF_PAUSED** (no new risk)
   - No new entries, no rotations, no rebalancing. Book is cash.
   - Cooldown of `N_cooldown = 5` trading days (minimum).
   - Transition to `RECOVERY_PROBE` only when ALL are true: (a) cooldown elapsed; (b) dual regime is UP; (c) BTCUSDT close > SMA200 (reconfirmed); (d) no active position.
   - Regime DOWN does **not** reset peaks and does **not** clear failed-probe count.

3. **RECOVERY_PROBE** (bounded re-risking)
   - Budget: exactly 1 slot, gross leverage cap = `L_probe = 0.25`.
   - Entry: only #1 ranked symbol by locked momentum signal, only when dual regime is UP; normal intraday stop applies.
   - Success: `equity >= campaign_peak_at_pause * 0.90` and dual regime UP on confirmation bar -> `NORMAL`; set `campaign_peak_equity = max(campaign_peak_equity, equity)`; clear pause refs; **failed_probe_count remains monotonic (not reset)**.
   - Failure: stop hit OR regime DOWN OR equity <= `pause_anchor_equity * (1 - D_probe_fail)` where `D_probe_fail = 20%` -> flatten, increment `failed_probe_count`.
   - After failure: `RISK_OFF_PAUSED` if `failed_probe_count < 2`, else `HALTED`.

4. **HALTED** - terminal for the run; no further orders; report reason.

## All-time risk (unresolved; blocks economic execution)

Resetting campaign peak can reintroduce M19-style deep all-time drawdown. Options (no threshold selected from historical results):

- **Option A (terminal circuit breaker):** an independent all-time drawdown cap triggers HALTED permanently. Simple/safe, but can recreate M20-like ratchet if set too tight.
- **Option B (recoverable bounded):** all-time drawdown forces PAUSED and decays probe budget/slots (bounded), while keeping monotonic failure/step limits. More complex; needs proof it cannot exceed MaxDD gate.
- **Option C (two-level):** campaign control handles local pauses/recovery; a separate pre-registered all-time max-loss cap triggers terminal HALTED. Clear separation, but threshold must be pre-registered (not data-tuned) and gap-risk must be modeled.

Decision required before execution: pick one option with pre-registered numeric thresholds (not data-tuned) and prove by mock tests it cannot silently exceed MaxDD gate logic.

## Realistic gap/stop-fill model (pre-registered for M21)

- Stop trigger: intraday low breaches `peak_since_entry * (1 - stop_pct)`.
- Conservative fill: `fill = min(stop_price, bar_open)` when bar opens below stop (gap-through); else `fill = stop_price`. Slippage/cost applied after fill.
- No same-bar lookahead; entry/exit decisions use only information available at decision time.
- Tie-break (must be implemented/tested before execution): if intraday stop and regime-DOWN occur on the same day, evaluate intraday stop events in timestamp order first; regime-DOWN flatten is evaluated at day close on any remaining exposure only. No same-day re-entry after stop.

## Data/compliance contract (required for any future run)

- Intraday source only: `15m|30m|1h|4h`; direct `D`/`W` fetch forbidden.
- Daily OHLCV derived from intraday UTC candles only (open=first, high=max, low=min, close=last, volume=sum); incomplete day/missing/duplicate/gapped/out-of-order => fail-closed.
- Data cutoff must be <= conservative pre-hack ceiling `2025-06-17T23:59:59Z` (Nobitex incident 2025-06-18) and every candle timestamp must be <= cutoff.
- Dataset SHA256 and artifact SHA256 recorded independently in manifest.
- Runs only via GitHub Actions research workflow; no local execution.

## What is NOT changed / not allowed

- No parameter chosen from holdout. No holdout access. No live/paper trading. No private API.
- No M20/M19/M18 result rewritten.
- Any execution requires: (a) this ADR accepted, (b) compliant intraday data pipeline, (c) dedicated GitHub Actions run with manifest, (d) owner confirmation.

## Pre-registered evaluation plan (for future, NOT executed now)

- Run only via `.github/workflows/research-walk-forward.yml` (workflow_dispatch) with pinned cutoff <= pre-hack ceiling and intraday-only timeframe.
- Gates unchanged: NetPF >= 1.10, trades >= 50, MaxDD <= 25%, both cost scenarios (50/90 bps + 10 slippage).
- Report: artifact SHA256, dataset SHA256, commit SHA, workflow run ID, cutoff, timeframe, window, trade count, per-scenario gates, trading_authorization.
- Pass does NOT grant trading authorization (remains NO-GO until separate explicit owner approval).

## Consequences

- M21 is design-only. No walk-forward has been run. Trading authorization NO-GO.
- Implementation may proceed only as code + mock tests in CI; no evaluation artifact until compliant data path and workflow are used.
- Status: **DESIGN REVIEW REQUIRED / NO ECONOMIC EXECUTION**.
