# ADR-112: M21 pre-registration - Recovery-aware drawdown state machine (NO EXECUTION)

- Status: PRE-REGISTERED (DESIGN ONLY - NO WALK-FORWARD, NO LIVE, NO PAPER)
- Date: 2026-12-14
- Scope: research pre-registration only; no execution before explicit owner approval and compliant data pipeline
- Parent decision: ADR-110/ADR-111 (M20 NO-GO, one-way-ratchet), ADR-109 (M19 NO-GO)
- Trigger: M20 postmortem - all-time pause became permanent because a cash book cannot recover under a never-reset peak

## Context

M20 (ADR-111) passed MaxDD and NetPF but failed min-trades (1 < 50) because a single BTC stop on 2019-06-25 pushed all-time drawdown above 15%; with a cash book and a never-reset peak the `drawdown < 10%` resume condition was mathematically unreachable. The control was a structural one-way ratchet. M21 must resolve this state contradiction without tuning on observed results.

## Problem statement (the contradiction)

Given: `state == PAUSED_CASH`, `peak_equity` is fixed at the all-time maximum, `equity` is constant in cash, and `resume` requires `drawdown = (peak_equity - equity) / peak_equity < 10%`.
Then: if drawdown at pause-entry is >= 10%, resume is impossible. This is the ratchet M20 demonstrated.

## Design principle

Separate three concerns that M20 conflated: (1) position stop (risk exit), (2) portfolio pause (risk-off / no new risk), (3) recovery (explicit, bounded re-risking path). Recovery is a distinct state with its own budget and exit rules; it is NOT "ignore the pause".

## State machine (proposed)

States: `NORMAL` -> `RISK_OFF_PAUSED` -> `RECOVERY_PROBE` -> (`NORMAL` | `RISK_OFF_PAUSED` | `HALTED`).

1. **NORMAL** (full M20/M18 core active)
   - Entry/rotation/sizing: unchanged from M18/M20 core (dual regime, 90d momentum top-3, inverse-vol, 30d min hold, intraday 20% stop at stop-price).
   - Transition: if portfolio drawdown from the current campaign peak > 15% -> flatten to cash, record `pause_anchor_equity = equity_at_pause`, enter `RISK_OFF_PAUSED`.
   - Peak for this trigger is the **campaign peak** (resets only on regime-down liquidation or on a completed recovery reset event defined below) - NOT the all-time peak. This is the key structural change: it makes recovery mathematically definable.

2. **RISK_OFF_PAUSED** (no new risk)
   - No new entries, no rotations, no rebalancing. Book is cash (stops moot because flat).
   - A cooldown of `N_cooldown = 5` trading days applies (minimum) to avoid same-shock whipsaw.
   - Transition to `RECOVERY_PROBE` only when ALL are true: (a) cooldown elapsed; (b) dual regime is UP; (c) BTCUSDT close > SMA200 (reconfirmed); (d) no active position. Condition (b/c) uses only information available at the decision close (no lookahead).
   - Transition to `HALTED` only by explicit manual/operator halt or end-of-data (not by time alone). No automatic permanent halt from drawdown.

3. **RECOVERY_PROBE** (bounded re-risking; this solves the contradiction)
   - Purpose: allow measured re-entry so equity can recover relative to a reachable reference, without restoring full risk immediately.
   - Position budget: exactly 1 slot, gross leverage cap = `L_probe = 0.25` (25% of equity) - explicit, fixed, pre-registered.
   - Entry: only the #1 ranked symbol by the locked momentum signal, only when dual regime is UP; normal intraday stop applies.
   - Probe reference equity: `recovery_reference = equity_at_pause` (the equity level when pause began). Recovery target is equity >= `recovery_reference * (1 - R_resume)` where `R_resume = 0.10` is evaluated against the **pause anchor** (i.e. recover to within 10% of the pause-anchor), NOT against the unreachable all-time peak.
   - While in RECOVERY_PROBE the campaign peak is reset to `max(pause_anchor_equity, current_equity)` ONLY for the purpose of the recovery drawdown check (local), preventing a second ratchet.
   - Transitions:
     - to `NORMAL`: when equity >= `pause_anchor_equity * 0.90` (recovered within 10% of pause anchor) AND dual regime UP for 1 confirmation bar -> restore full sizing; set new campaign peak = current equity.
     - to `RISK_OFF_PAUSED`: if probe hits stop-loss OR probe drawdown from `pause_anchor_equity` exceeds `D_probe_fail = 20%` (hard fail) OR dual regime turns DOWN -> flatten, increment `probe_fail_count`.
     - to `HALTED`: if `probe_fail_count >= 2` within the same campaign window (two failed probes = structural edge absent) OR data/window ends. This is an explicit, countable safety bound (not a ratchet).

4. **HALTED** - terminal for the run; no further orders; report reason.

## How this resolves the contradiction

The unreachable condition (`cash drawdown vs never-reset all-time peak < 10%`) is replaced by a reachable condition: recovery is measured against `pause_anchor_equity` (a fixed local reference captured at pause) with a bounded probe. The system can re-risk a small, explicit fraction (25%, 1 slot) to earn back toward the anchor; success restores NORMAL, failure increments a bounded counter. No infinite ratchet, no unlimited averaging down, no silent reset of the all-time record.

## Realistic gap/stop-fill model (pre-registered for M21)

- Stop trigger: intraday low breaches `peak_since_entry * (1 - stop_pct)`.
- Fill model (conservative): `fill = min(stop_price, next_bar_open)` when the bar opens below the stop (gap-through); otherwise `fill = stop_price`. Slippage/cost still applied on top. This is MORE conservative than M20's optimistic stop-price fill.
- Limit/entry fills remain at close (signal bar) with cost; no same-bar lookahead.

## Risk limits (explicit)

- `L_probe = 0.25` max gross in RECOVERY_PROBE; 1 symbol; no leverage.
- `D_probe_fail = 20%` from pause anchor -> probe fails.
- `probe_fail_count_max = 2` -> HALTED.
- Intraday stop 20% remains active in NORMAL and RECOVERY_PROBE.
- Regime DOWN always liquidates and resets to RISK_OFF_PAUSED (not NORMAL).

## What is NOT changed / not allowed

- No parameter chosen from holdout. No holdout access. No live/paper trading. No private API.
- No M20/M19/M18 result rewritten.
- Any execution requires: (a) this ADR accepted, (b) compliant intraday data pipeline (15m/30m/1h/4h only; daily low derived from intraday; no D/W direct fetch; pre-hack cutoff; dataset SHA256 recorded), (c) dedicated GitHub Actions research workflow run with manifest, (d) owner confirmation to run.

## Pre-registered evaluation plan (for future, NOT executed now)

- Run only via `.github/workflows/research-walk-forward.yml` (workflow_dispatch) with pinned cutoff <= pre-hack ceiling and intraday-only timeframes.
- Gates unchanged: NetPF >= 1.10, trades >= 50, MaxDD <= 25%, both cost scenarios (50/90 bps + 10 slippage).
- Report: artifact SHA256, dataset SHA256, commit SHA, workflow run ID, cutoff, timeframe, window, trade count, per-scenario gates, trading_authorization.
- Pass does NOT grant trading authorization (remains NO-GO until separate explicit owner approval).

## Consequences

- M21 is a design-only pre-registration. No walk-forward has been run. Trading authorization NO-GO.
- Implementation may proceed only as code + mock tests in CI; no evaluation artifact until the compliant data path and workflow are used.
