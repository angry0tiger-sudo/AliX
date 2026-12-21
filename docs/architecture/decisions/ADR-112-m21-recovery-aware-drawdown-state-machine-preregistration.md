# ADR-112: M21 pre-registration — Recovery-aware drawdown state machine and all-time circuit breaker (NO EXECUTION)

- Status: DESIGN REVIEW REQUIRED (OWNER DECISIONS D-01/D-02/D-04 RECORDED; NO WALK-FORWARD, NO LIVE, NO PAPER)
- Date: 2026-12-14 (preflight hardening revision); owner-decision revision: 2026-12-21
- Scope: documentation and architecture only; no execution before explicit owner approval, a compliant data pipeline, and green independent gates
- Parent decision: ADR-110/ADR-111 (M20 NO-GO, one-way ratchet), ADR-109 (M19 NO-GO)
- Trigger: M20 postmortem — an all-time pause became permanent because a cash book cannot recover under a never-reset peak
- Decision status legend: `OWNER-APPROVED` = explicitly recorded by the owner; `PROPOSED` = architecture proposal, not approved; `OWNER_APPROVAL_REQUIRED` / `OWNER_DECISION_REQUIRED` = unresolved; `NOT IMPLEMENTED` = absent from code

> This revision records owner decisions and completes the architecture description. It does not implement the design, change runtime behaviour, authorize tests, or authorize any order. The ADR remains `DESIGN REVIEW REQUIRED`.

## Owner decision record (normative)

The following decisions are recorded as owner decisions for this design. They are normative for the target architecture, but they do not authorize implementation or trading.

| ID | Decision | Recorded value | Status |
|---|---|---|---|
| D-01 | All-time risk architecture | `OPTION_C_TWO_LEVEL_RISK_CONTROL`: (1) Campaign Drawdown Control; (2) an independent All-Time Maximum Drawdown Circuit Breaker that operates independently of the recovery state machine and has the highest risk-control priority | `OWNER-APPROVED` |
| D-02 | All-time maximum drawdown | `ALL_TIME_MAX_DRAWDOWN_LIMIT = 30%`; `ALL_TIME_EARLY_WARNING = 12.5%`; hard-limit trigger recorded as `drawdown >= 0.30` | `OWNER-APPROVED` thresholds; hard-limit `>=` recorded as the design trigger; final confirmation policy and campaign boundary remain open |
| D-04 | Equity measurement basis | `UNITIZED_NAV_ADJUSTED_FOR_EXTERNAL_CASH_FLOWS`; All-Time Drawdown is measured on Unit NAV, not raw account balance | `OWNER-APPROVED` |

The earlier draft's Options A/B/C are superseded for architecture selection: D-01 selects Option C. Options A and B are not approved. The unresolved details listed later in this ADR remain open and must not be inferred as owner decisions.

## Context

M20 (ADR-111) passed MaxDD and NetPF but failed min-trades (1 < 50) because a single BTC stop on 2019-06-25 pushed all-time drawdown above 15%; with a cash book and a never-reset peak the `drawdown < 10%` resume condition was mathematically unreachable. The control was a structural one-way ratchet. M21 must resolve this state contradiction without tuning on observed results.

The earlier M21 draft separated campaign recovery from a single all-time peak, but it did not select an all-time protection model, did not define a unitized equity basis, and did not define durable all-time locking. This revision records the owner's Option C decision and closes those design gaps at the documentation level.

## Problem statement (the contradiction)

Given: `state == PAUSED_CASH`, `peak_equity` is fixed at the all-time maximum, `equity` is constant in cash, and `resume` requires `drawdown = (peak_equity - equity) / peak_equity < 10%`.
Then: if drawdown at pause-entry is >= 10%, resume is impossible. This is the ratchet M20 demonstrated.

The two-level design must preserve bounded campaign recovery without allowing campaign recovery, probe success, restart, or manual re-arm to erase the independent all-time maximum-loss protection.

## Locked flaw found during preflight (must be fixed before any execution)

The earlier draft used `recovery_target = pause_anchor_equity * 0.90`. That is mathematically invalid: at pause entry `equity == pause_anchor_equity`, so recovery would be satisfied immediately and could return to NORMAL incorrectly.

M21 therefore separates four independent references. The first reference is the target all-time reference defined by D-04; the other three are campaign references already present in the draft:

- `all_time_peak_unit_nav` (target; owner-approved basis): highest historical Unit NAV over the evaluated account history; **never resets**; basis for All-Time Drawdown and the hard lock. The existing code field `all_time_peak_equity` is a legacy raw-equity field and is **not** this reference.
- `campaign_peak_equity`: peak used for campaign drawdown control.
- `campaign_peak_at_pause`: immutable snapshot of `campaign_peak_equity` captured at pause entry.
- `pause_anchor_equity`: post-liquidation/post-cost equity captured at pause entry.

Recovery target (locked draft formula, not owner-approved):

`recovery_target = campaign_peak_at_pause * 0.90`

Example (mock numbers only, not selected from real data): `campaign_peak_at_pause=100`, `pause_anchor_equity=84` => target `90` (NOT `75.6`), therefore recovery is NOT satisfied at pause entry.

## Design principle

Separate four concerns that the earlier designs conflated:

1. Position stop (risk exit).
2. Campaign pause (risk-off / no new risk).
3. Campaign recovery (explicit, bounded re-risking path).
4. Independent all-time maximum-loss protection (durable hard lock).

Recovery is a distinct state with its own budget and exit rules; it is NOT "ignore the pause". The all-time controller is independent of, and has veto over, the campaign controller.

## Independent references (do not merge)

| Reference | Scope | Reset rule | Current code evidence |
|---|---|---|---|
| `all_time_peak_unit_nav` / `HWM_Unit_NAV` | All-time high-water mark on Unit NAV | Never reset by deposit, withdrawal, restart, re-arm, campaign recovery, or probe | **NOT IMPLEMENTED**; the module only has raw `all_time_peak_equity` (`risk/m21_recovery_state_machine.py:35`) |
| `campaign_peak_equity` | Campaign-scoped drawdown control | May advance only on successful campaign recovery; never controls the all-time hard cap | `risk/m21_recovery_state_machine.py:36, 197` |
| `campaign_peak_at_pause` | Immutable pause snapshot | Captured at pause entry; cleared only on campaign recovery success | `risk/m21_recovery_state_machine.py:37, 73, 198` |
| `pause_anchor_equity` | Post-liquidation/post-cost anchor | Captured at pause entry; used for probe-failure distance | `risk/m21_recovery_state_machine.py:38, 74, 199` |
| `current_unit_nav` | Current Unit NAV | Recomputed from validated accounting state | **NOT IMPLEMENTED**; current code accepts `equity: float` (`risk/m21_recovery_state_machine.py:39`) |

The campaign peak and the all-time HWM are independent and may differ. A campaign pause at 15% from `campaign_peak_equity` can occur while All-Time Drawdown is below 30%; an All-Time breach can occur while the campaign controller is not at its draft pause threshold. No transition may substitute one reference for the other.

## Owner decision D-01 — Two-level risk control

### Level 1: Campaign Drawdown Control

The campaign controller manages `NORMAL` -> `RISK_OFF_PAUSED` -> `RECOVERY_PROBE` -> (`NORMAL` | `RISK_OFF_PAUSED` | `LOCKED`/legacy `HALTED`) using the draft campaign parameters. It may pause and recover the campaign within its bounded probe budget. It cannot clear an all-time lock and cannot reset the all-time HWM.

### Level 2: Independent All-Time Maximum Drawdown Circuit Breaker

The all-time controller evaluates the owner-approved Unit NAV drawdown on every validated snapshot. It operates independently of the campaign state. On a hard breach it requests `ALL_TIME_BREACH_PENDING` and then a durable `LOCKED` state. It has veto and preemption priority over every campaign or probe transition.

### Precedence and non-reset rules

- The all-time controller has the highest risk-control priority.
- Campaign recovery success, probe success, regime change, restart, or manual re-arm must not reset `HWM_Unit_NAV`.
- No campaign or probe transition may bypass, weaken, or clear `LOCKED`.
- If an all-time breach and a campaign/probe event are observed in the same validated snapshot, the all-time hard lock wins.
- If All-Time Drawdown is already at or above 30% at probe start, starting or continuing a recovery probe is prohibited.

## Owner decision D-02 — All-Time thresholds and trigger

### All-Time Early Warning: `DD >= 12.5%`

When `12.5% <= All_Time_DD < 30%` on a validated snapshot:

- record a warning event and emit an alert;
- record UTC time, current Unit NAV, HWM Unit NAV, drawdown, threshold, snapshot hash, and policy revision;
- do **not** change the trading state automatically merely because of the warning;
- suppress duplicate alerts for one warning episode through a deterministic idempotency key over account, HWM version, warning episode, and threshold;
- keep `order_permission = false`; a warning is not an order permission.

The exact warning-episode reset rule (for example, re-arming the warning only after a validated drawdown below 12.5%) is a design proposal and remains subject to owner approval.

### All-Time Hard Limit: `DD >= 30%`

When `All_Time_DD >= 30%` on a validated snapshot:

- transition to `ALL_TIME_BREACH_PENDING`;
- atomically and durably persist the lock;
- transition to `LOCKED`;
- record the exact reason `ALL_TIME_DRAWDOWN_BREACH`;
- prohibit new entries and any exposure increase;
- prohibit retries based on an old approval;
- prohibit any new campaign recovery or recovery probe;
- preserve the lock across restart;
- if persistence fails or is unconfirmed, enter `HALT_UNCONFIRMED`; uncertainty must never return to `NORMAL`.

The hard limit is a protective threshold, not a guarantee of a fill at exactly 30%. If a gap moves the first validated observation from below 30% to 32%, the system records the observed 32% and locks at the first validated breach; it must not pretend that the loss stopped at 30%. The guarantee is that no new risk is admitted after the first validated breach.

The hard-limit comparison is recorded as `>=` in this design. For this design, multi-snapshot confirmation for the hard cap is not adopted; the final confirmation policy remains subject to owner approval. The campaign trigger boundary and confirmation policy also remain open.

## Owner decision D-04 — Unitized NAV equity model

### Definition

All-Time Drawdown is measured on Unit NAV adjusted for external cash flows:

`All_Time_DD = (HWM_Unit_NAV - Current_Unit_NAV) / HWM_Unit_NAV`

where:

`HWM_Unit_NAV = maximum historical Unit NAV`

The historical HWM must not be reduced or reset by deposit, withdrawal, restart, campaign recovery, recovery probe, or manual re-arm.

### Unitization mechanics (proposed accounting mechanics; source-of-truth details remain open)

- Unit NAV is the value of one unit of the account, not the raw account balance.
- A deposit increases the number of units at the pre-flow Unit NAV; it must not increase Unit NAV artificially.
- A withdrawal redeems units at the pre-flow Unit NAV; it must not reset the historical HWM.
- An internal transfer between sub-accounts is not an external deposit or withdrawal and must not change units or Unit NAV.
- Realized PnL is reflected in NAV.
- Unrealized PnL is marked with a valid market price.
- Trading fees and funding costs reduce NAV; they are not ignored and are not deducted twice.
- Liabilities and attributable account costs are deducted.
- Changes in the value of open positions are reflected in NAV.
- All calculations use `Decimal`, not binary `float`.
- Every snapshot has a valid UTC timestamp, source identity, and reconciliation evidence.
- External cash flows are recorded with time and amount so they can be matched to units issued or redeemed.

### Net Liquidation Equity (separate solvency measure)

`Net Liquidation Equity` remains a separate measure for actual account solvency, liabilities, margin, and leverage. It is not automatically the All-Time Drawdown basis. If the owner later chooses it as a trigger reference, that is a separate decision. The All-Time trigger in this ADR uses Unit NAV as required by D-04.

### Double-counting rule

Each ledger event is classified exactly once: cash movement, realized PnL, unrealized mark, trading fee, funding cost, liability, or external flow. If the exchange-reported equity already nets a fee or funding payment, the accounting layer must not subtract it a second time. A reconciliation mismatch between the exchange snapshot and the ledger breakdown is `HALT_UNCONFIRMED`, not a silent adjustment.

### Unresolved accounting details

The following are not guessed in this ADR and remain `OWNER_APPROVAL_REQUIRED` / `OWNER_DECISION_REQUIRED`:

- reporting currency and conversion source;
- authoritative price source and valuation time;
- exact treatment of specific transfers, rewards, rebates, and accrued liabilities;
- initial unit count / initial Unit NAV convention;
- treatment of flows exactly at valuation boundaries;
- source-of-truth reconciliation adapter and tolerance.

## Campaign pause and recovery probe (draft values — not owner decisions)

The current M21 values are **draft**. They are recorded here for traceability and must not be presented as owner-approved thresholds.

| Parameter | Current draft | Measurement basis | Status |
|---|---:|---|---|
| `pause_drawdown_pct` | 15% | `campaign_peak_equity` | `OWNER_APPROVAL_REQUIRED` |
| `probe_fail_drawdown_from_pause_anchor_pct` | 20% | `pause_anchor_equity` | `OWNER_APPROVAL_REQUIRED` |
| `recovery_target_of_campaign_peak_at_pause` | 90% | `campaign_peak_at_pause` | `OWNER_APPROVAL_REQUIRED` |
| `cooldown_trading_days` | 5 | trading days | `OWNER_APPROVAL_REQUIRED` |
| `probe_slots` | 1 | probe budget | `OWNER_APPROVAL_REQUIRED` |
| `probe_gross_cap` | 0.25 | gross exposure during probe | `OWNER_APPROVAL_REQUIRED` |
| `max_failed_probes` | 2 | failed probe count | `OWNER_APPROVAL_REQUIRED` |
| `stop_loss_pct` | 20% | position stop | `OWNER_APPROVAL_REQUIRED` |

Current code evidence: `risk/m21_recovery_state_machine.py:21-30` defines these defaults. The pure module states that it has no I/O, exchange access, orders, or walk-forward (`risk/m21_recovery_state_machine.py:1-5`). The campaign pause check uses `campaign_peak_equity` and a strict `>` comparison (`risk/m21_recovery_state_machine.py:56-57`); the exact boundary remains open. Probe failure uses `pause_anchor_equity * (1 - 20%)` with a `<=` comparison (`risk/m21_recovery_state_machine.py:161-177`). Recovery success requires `equity >= campaign_peak_at_pause * 0.90` and regime confirmation (`risk/m21_recovery_state_machine.py:144-158, 180-205`). These are draft mechanics, not owner-approved economic parameters.

The four measurement bases are intentionally different:

- Campaign Pause: 15% draft from `campaign_peak_equity`.
- All-Time Warning: 12.5% owner-approved from `HWM_Unit_NAV`.
- All-Time Hard Limit: 30% owner-approved from `HWM_Unit_NAV`.
- Probe Failure: 20% draft from `pause_anchor_equity`.

They must not be merged into one drawdown number.

## Mathematical consistency: 20% probe failure versus 30% all-time hard limit

Let:

- `D0` = All-Time Drawdown at the start of the recovery probe, relative to `HWM_Unit_NAV`;
- `p` = additional decline from the probe's `pause_anchor_equity`;
- `D_total` = resulting All-Time Drawdown from the HWM.

For a multiplicative NAV path with no external flows during the probe:

`D_total = 1 - (1 - D0) * (1 - p)`

For an all-time hard limit `L = 0.30`, the maximum additional decline from probe start before the hard limit is:

`p_max = 1 - (1 - L) / (1 - D0) = 1 - 0.70 / (1 - D0)`

| All-Time DD at Probe Start (`D0`) | Additional Decline to All-Time Limit (`p_max`) |
|---:|---:|
| 10% | 22.2222% |
| 12.5% | 20.0000% |
| 15% | 17.6471% |
| 20% | 12.5000% |
| 25% | 6.6667% |

### Event ordering

| `D0` | Probe failure at `p = 20%` | Resulting `D_total` | First event under the design |
|---:|---:|---:|---|
| 10% | 20% | 28.0000% | Probe failure first (below 30%) |
| 12.5% | 20% | 30.0000% | Tie; All-Time hard lock wins |
| 15% | 20% | 32.0000% | All-Time hard lock first (at 30%, before 20% probe failure) |
| 20% | 20% | 36.0000% | All-Time hard lock first |
| 25% | 20% | 40.0000% | All-Time hard lock first |

Required rules:

- If Probe Failure occurs before the All-Time limit, the existing probe-failure transition runs, `failed_probe_count` increments, and the All-Time HWM is preserved.
- If the All-Time Hard Limit occurs before Probe Failure, `ALL_TIME_HARD_LOCK` runs and the probe-failure path must not override it.
- If both conditions are true in the same validated snapshot, `ALL_TIME_HARD_LOCK` has definitive precedence.
- No probe or campaign transition may bypass the hard lock.
- If All-Time Drawdown is already at or above 30% at probe start, starting or continuing a recovery probe is prohibited.

### Required example

If All-Time Drawdown at probe start is 15%, a 20% decline from the pause anchor produces `1 - 0.85 * 0.80 = 32%` total drawdown. The All-Time Hard Limit at 30% must therefore trigger before the 20% probe-failure condition is allowed to govern the transition. This is an architectural precedence rule; it does not change any draft campaign parameter.

## Target state machine and precedence

### States

| State | Purpose | Entry | Exit / allowed handling |
|---|---|---|---|
| `NORMAL` | Normal campaign operation under the central gate | Valid persisted state; all preconditions valid | Campaign pause; All-Time breach; `HALT_UNCONFIRMED` on invalid/stale data or risk fault |
| `RISK_OFF_PAUSED` | No new risk; cash book; campaign cooldown | Campaign pause trigger | `RECOVERY_PROBE` when all guards pass; All-Time breach; `HALT_UNCONFIRMED` on uncertainty |
| `RECOVERY_PROBE` | Bounded campaign re-risking | Cooldown elapsed, regime UP, no active position, valid pause references, no open probe | Success -> `NORMAL`; failure with budget -> `RISK_OFF_PAUSED`; budget exhausted -> `LOCKED`; All-Time breach -> `ALL_TIME_BREACH_PENDING`; uncertainty -> `HALT_UNCONFIRMED` |
| `ALL_TIME_BREACH_PENDING` | Transient pre-lock state; no new risk | Validated `All_Time_DD >= 30%` | Atomic persist -> `LOCKED`; persistence failure/unconfirmed -> `HALT_UNCONFIRMED` |
| `LOCKED` | Durable all-time hard lock and/or terminal campaign lock | All-Time breach; probe budget exhaustion; supervisor fault; kill-switch latch | No automatic exit; only manual owner re-arm with evidence and CAS, or `HALT_UNCONFIRMED` on state corruption. No campaign recovery/probe. |
| `HALT_UNCONFIRMED` | State, data, persistence, or risk service is uncertain | Invalid/stale data, risk service failure, unreadable/corrupt store, ambiguous restart, failed lock persistence | Reconcile and verify; then `LOCKED` if unsafe, or `NORMAL` only with explicit owner approval and no hard breach |
| `HALTED` (legacy code state) | Current pure module's terminal for probe-budget exhaustion | `failed_probe_count >= 2` in current code | In the target runtime it must be represented by durable `LOCKED` with a reason such as `PROBE_BUDGET_EXHAUSTED`; an in-memory-only `HALTED` is not a production source of truth |

The current pure module has `NORMAL`, `RISK_OFF_PAUSED`, `RECOVERY_PROBE`, and `HALTED` (`risk/m21_recovery_state_machine.py:14-18`). It has no `ALL_TIME_BREACH_PENDING`, `LOCKED`, or `HALT_UNCONFIRMED`. The target states above are **PROPOSED / NOT IMPLEMENTED**.

### Mandatory evaluation precedence

Every evaluation cycle must apply this order:

1. **Snapshot validation** — reject missing, stale, duplicate, future, non-finite, non-positive, unreconciled, or otherwise invalid snapshots.
2. **All-Time breach detection** — compute Unit NAV drawdown against the never-reset HWM.
3. **All-Time persistent lock** — on `>= 30%`, request `ALL_TIME_BREACH_PENDING`, persist atomically, then `LOCKED`; on persistence failure, `HALT_UNCONFIRMED`.
4. **Campaign pause evaluation** — only if no all-time lock is active; use `campaign_peak_equity` and the approved campaign boundary.
5. **Recovery probe evaluation** — only if no all-time lock is active and all probe guards pass.
6. **Recovery success/failure transitions** — only within the campaign controller; never override `LOCKED`.

The all-time hard lock is evaluated before campaign pause and probe evaluation. A campaign pause or probe failure must never be used to defer or bypass an all-time breach.

### All-Time warning behavior

At `12.5% <= All_Time_DD < 30%`:

- emit one idempotent warning event per episode and alert;
- record UTC time, current Unit NAV, HWM Unit NAV, drawdown, threshold, snapshot hash, and policy revision;
- do not automatically change the trading state;
- keep `order_permission = false`;
- do not reset the HWM.

### All-Time hard-limit behavior

At `All_Time_DD >= 30%`:

- enter `ALL_TIME_BREACH_PENDING`;
- atomically persist the state and an append-only event;
- enter `LOCKED` with reason `ALL_TIME_DRAWDOWN_BREACH`;
- prohibit new entries and exposure increases;
- prohibit retries using an old approval;
- prohibit any new campaign recovery or recovery probe;
- preserve the lock after restart;
- on persistence failure or uncertainty, enter `HALT_UNCONFIRMED`; never return to `NORMAL`.

### Probe failure behavior

If Probe Failure occurs before an All-Time breach:

- increment `failed_probe_count`;
- apply the existing draft probe transition (`RISK_OFF_PAUSED` if budget remains, otherwise `LOCKED`/legacy `HALTED`);
- preserve `HWM_Unit_NAV` and the all-time drawdown history;
- never reduce or reset the all-time cap.

If Probe Failure and an All-Time breach are observed in the same validated snapshot, the All-Time hard lock wins.

### Recovery success behavior

Even if a recovery probe succeeds:

- `HWM_Unit_NAV` is not reset;
- All-Time Drawdown is recomputed on the new Unit NAV;
- a prior `LOCKED` state is not cleared automatically;
- no order permission is issued by the recovery state machine;
- the campaign peak may advance only under the campaign rules; the all-time HWM remains independent.

## Required state transition diagram

```mermaid
stateDiagram-v2
    [*] --> HALT_UNCONFIRMED: missing or corrupt persisted state
    [*] --> NORMAL: valid persisted NORMAL

    NORMAL --> RISK_OFF_PAUSED: campaign pause trigger (draft; boundary open)
    NORMAL --> ALL_TIME_BREACH_PENDING: All-Time DD >= 30%
    RISK_OFF_PAUSED --> ALL_TIME_BREACH_PENDING: All-Time DD >= 30%
    RECOVERY_PROBE --> ALL_TIME_BREACH_PENDING: All-Time DD >= 30% (preempts probe)

    ALL_TIME_BREACH_PENDING --> LOCKED: atomic lock persisted
    ALL_TIME_BREACH_PENDING --> HALT_UNCONFIRMED: persistence failed or unconfirmed

    RISK_OFF_PAUSED --> RECOVERY_PROBE: cooldown + regime + no active position
    RECOVERY_PROBE --> NORMAL: recovery target + confirmation
    RECOVERY_PROBE --> RISK_OFF_PAUSED: probe failure, budget remains
    RECOVERY_PROBE --> LOCKED: probe budget exhausted

    NORMAL --> HALT_UNCONFIRMED: invalid/stale data or risk fault
    RISK_OFF_PAUSED --> HALT_UNCONFIRMED: invalid/stale data or risk fault
    RECOVERY_PROBE --> HALT_UNCONFIRMED: invalid/stale data or risk fault
    LOCKED --> HALT_UNCONFIRMED: state unreadable or corrupt

    LOCKED --> NORMAL: manual owner re-arm (DD < 30%, evidence, CAS)
    LOCKED --> LOCKED: re-arm rejected while DD >= 30%
    HALT_UNCONFIRMED --> LOCKED: reconciliation confirms unsafe state
    HALT_UNCONFIRMED --> NORMAL: manual reconciliation + owner approval (no hard breach)

    note right of NORMAL
      All-Time warning at DD >= 12.5% emits an event and alert only.
      It does not change the trading state and does not reset the HWM.
    end note
```

The diagram is normative for precedence, but the implementation is **NOT PRESENT**. The hard-limit path is independent of the campaign path and must be reachable from every active state.

## Persistence and manual re-arm design

### Persistence pattern (PROPOSED; not implemented)

The all-time hard lock should use the existing Phase 7 Kill Switch pattern as the mechanical reference:

- durable store;
- atomic transaction;
- compare-and-swap (CAS) on a versioned state;
- append-only audit events;
- restart-safe state recovery;
- fail-closed on missing, unreadable, or corrupt state;
- no automatic re-arm;
- no in-memory state as the source of truth.

Current evidence for the pattern: `risk/kill_switch.py` initializes a new store latched (`119-128`), fails closed on unreadable state (`154-172`), uses `BEGIN IMMEDIATE` and a version CAS (`183-229`), implements manual re-arm with evidence and CAS (`240-320`), and exposes append-only audit events (`322-337`). Restart and manual re-arm are covered by synthetic tests (`tests/unit/test_risk_engine.py:588-645`). ADR-0007 records that this verifies local store mechanics, not production filesystem hardening or multi-host consensus (`docs/architecture/decisions/ADR-0007-phase-7-risk-engine.md:29`).

### State payload (PROPOSED)

The unified risk state should persist at least:

- `state` and `state_version`;
- `lock_reason` (for example `ALL_TIME_DRAWDOWN_BREACH`, `PROBE_BUDGET_EXHAUSTED`, `SUPERVISOR_FAULT`, `KILL_SWITCH_LATCHED`);
- `HWM_Unit_NAV` and `current_unit_nav`;
- `campaign_peak_equity`, `campaign_peak_at_pause`, `pause_anchor_equity`;
- `failed_probe_count`;
- `policy_revision` and `policy_hash`;
- `trigger_evidence_hash` / `snapshot_hash`;
- `owner_approval_id`, `operator_id`, and re-arm evidence hash when applicable;
- UTC timestamps and actor/reason for every transition.

The all-time HWM must be read from durable state and must never be reconstructed downward from a post-withdrawal balance.

### Restart behaviour

- `LOCKED` remains `LOCKED` after restart; no worker restart, process restart, or redeploy is recovery.
- `HALT_UNCONFIRMED` remains `HALT_UNCONFIRMED` until reconciliation and explicit approval; uncertainty must not become `NORMAL`.
- Missing state, missing database, corrupt database, or unreadable state must produce `HALT_UNCONFIRMED` (or a durable `LOCKED` if an existing lock is confirmed), never `NORMAL`.
- A write failure during `ALL_TIME_BREACH_PENDING` produces `HALT_UNCONFIRMED`; it must not be treated as an unlocked state.

### Manual re-arm

Manual re-arm is a separate owner-authorized operation, not an automatic recovery path. It requires all of:

- authenticated owner identity and, where defined, a backup owner;
- `owner_approval_id`, `operator_id`, and documented reason;
- reconciled account and order state;
- fresh validated data;
- healthy independent supervisor;
- `policy_revision` / `policy_hash` verification;
- current state and version verification;
- evidence hash for the trigger and reconciliation;
- CAS on the current state version;
- append-only `MANUAL_REARM` audit event.

Re-arm must be rejected if:

- the version changed;
- account/orders are not reconciled;
- the supervisor is unhealthy;
- the policy changed without approval;
- the state is `HALT_UNCONFIRMED` and reconciliation is incomplete;
- All-Time Drawdown is still `>= 30%` under the current mandate.

If All-Time Drawdown remains at or above 30%, manual re-arm alone must not neutralize the approved cap. Defining a New Mandate or New Measurement Epoch is a separate owner decision that must preserve HWM history and drawdown records; it is not an ordinary re-arm.

## Current implementation evidence and gaps

| Capability | Current evidence | Status |
|---|---|---|
| Campaign state machine | `risk/m21_recovery_state_machine.py:14-18`, `65-237` | Implemented as pure domain logic / mock tests only |
| Campaign pause basis | `should_pause` uses `campaign_peak_equity` (`risk/m21_recovery_state_machine.py:56-57`) | Draft; 15% not owner-approved |
| Probe failure basis | `pause_anchor_equity` with 20% draft (`risk/m21_recovery_state_machine.py:161-177`) | Draft; not owner-approved |
| All-Time trigger | `all_time_peak_equity` is stored/updated (`risk/m21_recovery_state_machine.py:35, 71, 196, 228`) but never used for a transition | **NOT IMPLEMENTED** |
| Unitized NAV | `M21Snapshot.equity` is a `float` (`risk/m21_recovery_state_machine.py:33-43`) | **NOT IMPLEMENTED**; no unitization, Decimal, or flow adjustment |
| Invalid-data validation | No `__post_init__` on `M21Snapshot`; `drawdown_from_peak` returns `0.0` for `peak <= 0`; `NaN` comparison can evade pause (`risk/m21_recovery_state_machine.py:33-57`) | **FAIL-CLOSED GAP** |
| Persistence / restart | Pure module has no I/O (`risk/m21_recovery_state_machine.py:1-5`) | **NOT IMPLEMENTED** |
| CAS / concurrency | No version, transaction, or lock in M21 | **NOT IMPLEMENTED** |
| Unified risk state | M21 `HALTED`, `RiskSupervisor` statuses (`risk/supervisor.py:13-16`), and Kill Switch latch (`risk/kill_switch.py:28-46`) are separate | **NOT IMPLEMENTED** |
| Order enforcement | No execution engine/order route; `order_permission=False` in `risk/gate.py:386`; adapter submit is disabled (`integrations/nobitex/adapter.py:414-418`) | **NOT IMPLEMENTED / SAFETY BY ABSENCE** |

The existing `RiskSupervisor` independently checks reconciliation, freshness, policy approval, health, and absolute caps (`risk/supervisor.py:58-144`). The existing `RiskGate` permits risk-reduction intents but always returns `order_permission=False` (`risk/gate.py:338-390`). These are useful controls, but they are not connected to the M21 all-time design.

## Open owner decisions (must remain open)

The following are **not** approved by this ADR. A proposal is provided only where useful; the status remains open.

| Topic | Current draft / proposal | Required status |
|---|---|---|
| 15% Campaign Pause approval | Current draft value; not owner-approved | `OWNER_APPROVAL_REQUIRED` |
| 20% Probe Failure approval | Current draft value; not owner-approved | `OWNER_APPROVAL_REQUIRED` |
| Recovery Target, Cooldown, Probe budget | Current draft 90% / 5 days / 1 slot / 0.25 gross / 2 failed probes | `OWNER_APPROVAL_REQUIRED` |
| Exact Campaign Trigger boundary | Current code uses strict `>`; boundary/confirmation unresolved | `OWNER_APPROVAL_REQUIRED` |
| All-Time hard-limit confirmation policy | `>= 30%` on a validated snapshot is the design trigger; multi-snapshot confirmation is not adopted in this draft | `OWNER_APPROVAL_REQUIRED` |
| Reporting currency and price source | Not selected; Unit NAV needs an authoritative valuation source | `OWNER_DECISION_REQUIRED` |
| Cancel / Reduce-Only / Close policy | No execution action is authorized; behavior in `LOCKED`/`HALT_UNCONFIRMED` unresolved | `OWNER_DECISION_REQUIRED` |
| Actions in `HALT_UNCONFIRMED` | Default proposal: no orders until reconciliation and approval | `OWNER_APPROVAL_REQUIRED` |
| Owner and Backup Owner for re-arm | Not defined in this ADR | `OWNER_DECISION_REQUIRED` |
| Authentication and ACL | Phase 7 notes OS identity/ACL as a deployment blocker | `OWNER_APPROVAL_REQUIRED` |
| Audit retention and alert channel | Event content proposed; retention/channel/SLA unresolved | `OWNER_DECISION_REQUIRED` |
| Deployment topology / multi-worker | Single-host is the only assumed scope; multi-host not assumed | `OWNER_DECISION_REQUIRED` |
| Process identity, backup/restore, schema migration | Phase 7 production hardening remains open | `OWNER_APPROVAL_REQUIRED` |
| New Mandate / New Measurement Epoch | Separate owner decision; must preserve HWM history | `OWNER_DECISION_REQUIRED` |
| Timing/conditions of final pre-registration config | No `config/m21` exists; create only after ADR approval | `OWNER_APPROVAL_REQUIRED` |

## Acceptance test design (DESIGNED — NOT EXECUTED)

No test file is created and no test is executed in this mission. These are acceptance scenarios for a future, separately authorized implementation. All tests must use synthetic/mock data and must not call an exchange, private API, or live order path.

| Test ID | Initial state | Input / action | Expected state / result | Safety invariant |
|---|---|---|---|---|
| AT-CB-01 | `NORMAL`; valid HWM | Validated All-Time DD = 12.5% | Warning event + alert; state remains `NORMAL`; no order permission change | Warning alone never authorizes or blocks trading automatically |
| AT-CB-02 | `NORMAL`; valid HWM | Validated All-Time DD < 30% | No All-Time lock; campaign rules may still apply | No lock below the 30% hard limit |
| AT-CB-03 | `NORMAL`; valid HWM | Validated All-Time DD reaches 30% | `ALL_TIME_BREACH_PENDING` -> durable `LOCKED`; reason `ALL_TIME_DRAWDOWN_BREACH` | New entries and exposure increases prohibited |
| AT-CB-04 | `NORMAL`; campaign peak differs from All-Time HWM | Campaign DD reaches 15% while All-Time DD < 30% | `RISK_OFF_PAUSED`; All-Time HWM unchanged | Campaign and All-Time references remain independent |
| AT-CB-05 | `RECOVERY_PROBE`; `D0 = 10%` | Probe declines 20%; total DD = 28% | Probe-failure transition; `failed_probe_count` increments; HWM preserved | Probe failure below 30% does not create an All-Time lock |
| AT-CB-06 | `RECOVERY_PROBE`; `D0 = 15%` | Same snapshot satisfies All-Time breach and probe failure | All-Time lock wins; no probe-failure override | Hard lock has definitive precedence in a tie |
| AT-CB-07 | `RECOVERY_PROBE`; `D0 = 15%` | Probe decline would imply 32% total DD | All-Time lock is triggered by the 30% threshold before the 20% probe-failure path; observed DD is recorded honestly (including a gap above 30%) | No waiting for 20% probe failure; no new risk after first validated breach |
| AT-CB-08 | `RECOVERY_PROBE`; warning already emitted | Recovery target and confirmation met | `NORMAL`; HWM unchanged; All-Time DD recomputed | Recovery success never resets HWM or clears a prior lock |
| AT-CB-09 | `LOCKED`; persisted state | Restart process/store and read state | `LOCKED` remains; version/evidence intact | Restart is not recovery; no automatic re-arm |
| AT-CB-10 | `NORMAL`; HWM and NAV recorded | Deposit after a drawdown | Units increase; Unit NAV is not artificially increased; HWM unchanged | Deposit cannot reset or inflate the HWM |
| AT-CB-11 | `NORMAL`; HWM and NAV recorded | Withdrawal after a drawdown | Units decrease; HWM unchanged; drawdown history preserved | Withdrawal cannot reset the HWM |
| AT-CB-12 | `NORMAL` | `NaN`, `Inf`, zero, or negative equity/NAV | Reject snapshot; `HALT_UNCONFIRMED`; no order permission | Invalid data can never permit `NORMAL` |
| AT-CB-13 | `NORMAL` | Stale, future, duplicate, or out-of-order snapshot | Reject / fail-closed; no trigger or permission from the stale data | Freshness and monotonicity are mandatory |
| AT-CB-14 | Two concurrent transitions with the same version | Submit both | One succeeds; the other CAS is rejected; no lost update | Versioned atomicity prevents contradictory state |
| AT-CB-15 | `LOCKED` | Retry an old entry approval | Reject; no new order; audit the rejection | Old approvals are never reusable after a lock |
| AT-CB-16 | `LOCKED` | Re-arm without owner auth/evidence or with stale version | Reject; state unchanged; audit event | Only authorized manual re-arm with CAS can clear a lock |
| AT-CB-17 | `LOCKED`; All-Time DD still >= 30% | Manual re-arm with otherwise valid evidence | Reject; cap remains effective; no reset of HWM | Re-arm cannot neutralize the approved hard cap |
| AT-CB-18 | `LOCKED` or `HALT_UNCONFIRMED` | Database corrupt or unavailable | `HALT_UNCONFIRMED`; no orders | Missing/corrupt state is a halt condition, never permission |

All acceptance tests are `DESIGNED — NOT EXECUTED`. Their existence in this ADR does not authorize implementation or execution.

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

- No parameter is chosen from holdout. No holdout access. No live/paper trading. No private API.
- No M20/M19/M18 result is rewritten.
- Any execution requires: (a) this ADR accepted, (b) a compliant intraday data pipeline, (c) a dedicated GitHub Actions run with manifest, (d) separate owner confirmation.
- This documentation mission changes only this ADR. It does not change Python, tests, runtime configuration, workflows, `config/m21`, or any order path.
- The owner decisions recorded here are design inputs, not trading authorization.

## Pre-registered evaluation plan (for future, NOT executed now)

- Run only via `.github/workflows/research-walk-forward.yml` (workflow_dispatch) with pinned cutoff <= pre-hack ceiling and intraday-only timeframe.
- Gates unchanged: NetPF >= 1.10, trades >= 50, MaxDD <= 25%, both cost scenarios (50/90 bps + 10 slippage).
- Report: artifact SHA256, dataset SHA256, commit SHA, workflow run ID, cutoff, timeframe, window, trade count, per-scenario gates, trading_authorization.
- Pass does NOT grant trading authorization (remains NO-GO until separate explicit owner approval).

## Readiness and safety status

`ADR_112_READINESS = DESIGN REVIEW REQUIRED`

The following status is unchanged by this revision:

```text
Champion = null
order_permission = false
trading_authorization = NO-GO

private_api_calls = 0
real_order_attempts = 0

ALIX_DRY_RUN = true
ALIX_ALLOW_LIVE_TRADING = false

M20 = NO-GO
M21 = DESIGN REVIEW REQUIRED

DEPENDENCY_AUDIT = BLOCKED
SECURITY_GATE = FAIL

WALK_FORWARD = NOT EXECUTED
PAPER_TRADING = NOT AUTHORIZED
LIVE_TRADING = NOT AUTHORIZED

IMPLEMENTATION_AUTHORIZED = false
TESTS_EXECUTED = false
WORKFLOWS_DISPATCHED = false
```

## Consequences

- M21 remains design-only. No walk-forward has been run. Trading authorization is NO-GO.
- The owner has selected Option C and approved the All-Time 30% hard limit, 12.5% warning, and Unitized NAV basis. The campaign draft values and all open items remain subject to explicit owner decisions.
- Implementation may proceed only as code + mock tests in CI after ADR approval, a compliant data path, and separate authorization; no evaluation artifact may be produced before then.
- Status: **DESIGN REVIEW REQUIRED / NO ECONOMIC EXECUTION**.
