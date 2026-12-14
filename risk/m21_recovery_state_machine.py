"""M21 recovery drawdown state machine (design/spec reference, NO EXECUTION).

Pure domain logic for pre-registration validation and mock tests only.
No I/O, no exchange access, no orders, no walk-forward.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class M21State(str, Enum):
    NORMAL = "NORMAL"
    RISK_OFF_PAUSED = "RISK_OFF_PAUSED"
    RECOVERY_PROBE = "RECOVERY_PROBE"
    HALTED = "HALTED"


@dataclass(frozen=True)
class M21Config:
    pause_drawdown_pct: float = 0.15
    recovery_target_of_campaign_peak_at_pause: float = 0.90
    cooldown_trading_days: int = 5
    probe_slots: int = 1
    probe_gross_cap: float = 0.25
    probe_fail_drawdown_from_pause_anchor_pct: float = 0.20
    max_failed_probes: int = 2
    stop_loss_pct: float = 0.20


@dataclass(frozen=True)
class M21Snapshot:
    all_time_peak_equity: float
    campaign_peak_equity: float
    campaign_peak_at_pause: float | None
    pause_anchor_equity: float | None
    equity: float
    state: M21State
    cooldown_days_remaining: int
    failed_probe_count: int
    probe_open: bool


def recovery_target(campaign_peak_at_pause: float, cfg: M21Config) -> float:
    return campaign_peak_at_pause * cfg.recovery_target_of_campaign_peak_at_pause


def drawdown_from_peak(equity: float, peak: float) -> float:
    if peak <= 0:
        return 0.0
    return (peak - equity) / peak


def should_pause(equity: float, campaign_peak_equity: float, cfg: M21Config) -> bool:
    return drawdown_from_peak(equity, campaign_peak_equity) > cfg.pause_drawdown_pct


def enter_pause(snapshot: M21Snapshot, cfg: M21Config) -> M21Snapshot:
    """Flattened pause entry; equity is post-liquidation/post-cost anchor."""
    return M21Snapshot(
        all_time_peak_equity=max(snapshot.all_time_peak_equity, snapshot.equity),
        campaign_peak_equity=snapshot.campaign_peak_equity,
        campaign_peak_at_pause=snapshot.campaign_peak_equity,
        pause_anchor_equity=snapshot.equity,
        equity=snapshot.equity,
        state=M21State.RISK_OFF_PAUSED,
        cooldown_days_remaining=cfg.cooldown_trading_days,
        failed_probe_count=snapshot.failed_probe_count,
        probe_open=False,
    )


def can_start_recovery_probe(snapshot: M21Snapshot, *, dual_regime_up: bool) -> bool:
    return (
        snapshot.state == M21State.RISK_OFF_PAUSED
        and snapshot.cooldown_days_remaining <= 0
        and dual_regime_up
        and not snapshot.probe_open
        and snapshot.pause_anchor_equity is not None
        and snapshot.campaign_peak_at_pause is not None
    )


def start_recovery_probe(snapshot: M21Snapshot) -> M21Snapshot:
    if snapshot.state != M21State.RISK_OFF_PAUSED:
        raise ValueError("probe_requires_paused_state")
    if snapshot.pause_anchor_equity is None or snapshot.campaign_peak_at_pause is None:
        raise ValueError("probe_requires_pause_references")
    return M21Snapshot(
        all_time_peak_equity=snapshot.all_time_peak_equity,
        campaign_peak_equity=snapshot.campaign_peak_equity,
        campaign_peak_at_pause=snapshot.campaign_peak_at_pause,
        pause_anchor_equity=snapshot.pause_anchor_equity,
        equity=snapshot.equity,
        state=M21State.RECOVERY_PROBE,
        cooldown_days_remaining=0,
        failed_probe_count=snapshot.failed_probe_count,
        probe_open=True,
    )


def recovery_succeeded(snapshot: M21Snapshot, cfg: M21Config) -> bool:
    if snapshot.campaign_peak_at_pause is None:
        return False
    return snapshot.equity >= recovery_target(snapshot.campaign_peak_at_pause, cfg)


def probe_failed(
    snapshot: M21Snapshot,
    cfg: M21Config,
    *,
    stop_hit: bool,
    regime_down: bool,
) -> bool:
    if snapshot.pause_anchor_equity is None:
        return False
    fail_level = snapshot.pause_anchor_equity * (
        1.0 - cfg.probe_fail_drawdown_from_pause_anchor_pct
    )
    return stop_hit or regime_down or snapshot.equity <= fail_level


def complete_recovery_success(snapshot: M21Snapshot, cfg: M21Config) -> M21Snapshot:
    if not recovery_succeeded(snapshot, cfg):
        raise ValueError("recovery_target_not_met")
    return M21Snapshot(
        all_time_peak_equity=max(snapshot.all_time_peak_equity, snapshot.equity),
        campaign_peak_equity=max(snapshot.campaign_peak_equity, snapshot.equity),
        campaign_peak_at_pause=None,
        pause_anchor_equity=None,
        equity=snapshot.equity,
        state=M21State.NORMAL,
        cooldown_days_remaining=0,
        failed_probe_count=snapshot.failed_probe_count,  # monotonic: never reset
        probe_open=False,
    )


def fail_recovery_probe(snapshot: M21Snapshot, cfg: M21Config) -> M21Snapshot:
    failed = snapshot.failed_probe_count + 1
    halted = failed >= cfg.max_failed_probes
    return M21Snapshot(
        all_time_peak_equity=max(snapshot.all_time_peak_equity, snapshot.equity),
        campaign_peak_equity=snapshot.campaign_peak_equity,  # no reset on failure/regime down
        campaign_peak_at_pause=snapshot.campaign_peak_at_pause,
        pause_anchor_equity=snapshot.pause_anchor_equity,
        equity=snapshot.equity,
        state=M21State.HALTED if halted else M21State.RISK_OFF_PAUSED,
        cooldown_days_remaining=0 if halted else cfg.cooldown_trading_days,
        failed_probe_count=failed,
        probe_open=False,
    )


def stop_fill_price(*, stop_price: float, bar_open: float, bar_low: float) -> float | None:
    """Return fill price when intraday stop triggers, else None.

    No-lookahead rule: uses only this bar's open/low and known stop_price.
    Gap-through: fill at open when open is below stop. Otherwise fill at stop.
    Strictly-less-than trigger means low == stop_price does not trigger.
    """
    if bar_low >= stop_price:
        return None
    if bar_open < stop_price:
        return bar_open
    return stop_price
