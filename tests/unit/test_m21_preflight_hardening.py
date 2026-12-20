"""Mock-only tests for M21 preflight hardening (no network, no execution)."""

from __future__ import annotations

import hashlib
import json
import textwrap
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, cast

import pytest

from risk.m21_data_contracts import (
    ALLOWED_INTRADAY_TIMEFRAMES as CONTRACT_TFS,
    EXPECTED_CANDLES_PER_DAY,
    PRE_HACK_DATA_CUTOFF_CEILING_UTC as CONTRACT_CUTOFF,
    Candle,
    aggregate_intraday_to_daily,
    canonical_dataset_payload,
    dataset_sha256,
    manifest_matches_dataset,
    parse_utc,
    validate_candles,
    validate_cutoff_not_after_pre_hack,
    validate_output_path,
    validate_timeframe,
)
from risk.m21_recovery_state_machine import (
    IntradayBar,
    M21Config,
    M21Snapshot,
    M21State,
    apply_exit_costs,
    can_start_recovery_probe,
    complete_recovery_success,
    drawdown_from_peak,
    enter_pause,
    evaluate_intraday_stop,
    fail_recovery_probe,
    probe_failed,
    recovery_succeeded,
    recovery_target,
    resolve_stop_vs_regime_down,
    should_pause,
    start_recovery_probe,
    stop_fill_price,
)
from scripts.run_m21_recovery_research import (
    ALLOWED_COST_SCENARIOS,
    ALLOWED_INTRADAY_TIMEFRAMES,
    PRE_HACK_DATA_CUTOFF_CEILING_UTC,
    build_parser,
    validate_args,
)

ROOT = Path(__file__).resolve().parents[2]
CUTOFF = "2025-06-17T23:59:59Z"


def _snapshot(
    *,
    all_time_peak: float = 120.0,
    campaign_peak: float = 100.0,
    campaign_peak_at_pause: float | None = 100.0,
    pause_anchor: float | None = 84.0,
    equity: float = 84.0,
    state: M21State = M21State.RISK_OFF_PAUSED,
    cooldown: int = 0,
    failed: int = 0,
    probe_open: bool = False,
) -> M21Snapshot:
    return M21Snapshot(
        all_time_peak_equity=all_time_peak,
        campaign_peak_equity=campaign_peak,
        campaign_peak_at_pause=campaign_peak_at_pause,
        pause_anchor_equity=pause_anchor,
        equity=equity,
        state=state,
        cooldown_days_remaining=cooldown,
        failed_probe_count=failed,
        probe_open=probe_open,
    )


def _intraday_candles(
    *,
    timeframe: str,
    minutes: int,
    count: int,
    start: datetime | None = None,
) -> list[Candle]:
    start_ts = start if start is not None else datetime(2025, 6, 1, tzinfo=UTC)
    return [
        Candle(
            ts_utc=start_ts + timedelta(minutes=minutes * index),
            open=100.0 + index,
            high=102.0 + index,
            low=99.0 + index,
            close=101.0 + index,
            volume=1.5,
            symbol="BTCUSDT",
            timeframe=timeframe,
        )
        for index in range(count)
    ]


def test_recovery_target_uses_campaign_peak_at_pause_not_anchor() -> None:
    cfg = M21Config()
    campaign_peak_at_pause = 100.0
    pause_anchor_equity = 84.0  # paused after >15% drawdown
    target = recovery_target(campaign_peak_at_pause, cfg)
    assert target == 90.0
    assert pause_anchor_equity * 0.90 == pytest.approx(75.6)
    assert pause_anchor_equity < target


def test_recovery_not_satisfied_at_pause_entry() -> None:
    cfg = M21Config()
    snap = _snapshot(cooldown=5, equity=84.0)
    assert should_pause(84.0, 100.0, cfg) is True
    assert recovery_succeeded(snap, cfg, dual_regime_up_on_confirmation=True) is False
    assert recovery_target(100.0, cfg) == 90.0


def test_pause_anchor_and_campaign_peak_snapshot_are_independent() -> None:
    cfg = M21Config()
    start = _snapshot(
        all_time_peak=120.0,
        campaign_peak=100.0,
        campaign_peak_at_pause=None,
        pause_anchor=None,
        equity=84.0,
        state=M21State.NORMAL,
    )
    paused = enter_pause(start, cfg)
    assert paused.campaign_peak_at_pause == 100.0
    assert paused.pause_anchor_equity == 84.0
    assert paused.campaign_peak_at_pause != paused.pause_anchor_equity
    assert paused.all_time_peak_equity == 120.0


def test_all_time_peak_never_decreases_and_not_reset_by_regime_down() -> None:
    cfg = M21Config()
    snap = _snapshot(
        all_time_peak=120.0,
        campaign_peak=100.0,
        equity=70.0,
        state=M21State.RECOVERY_PROBE,
        probe_open=True,
    )
    failed = fail_recovery_probe(snap, cfg, regime_down=True)
    assert failed.all_time_peak_equity == 120.0
    assert failed.campaign_peak_equity == 100.0
    assert failed.campaign_peak_at_pause == 100.0
    assert failed.state == M21State.RISK_OFF_PAUSED


def test_campaign_peak_resets_only_on_successful_recovery() -> None:
    cfg = M21Config()
    snap = _snapshot(
        all_time_peak=120.0,
        campaign_peak=100.0,
        equity=91.0,
        state=M21State.RECOVERY_PROBE,
        failed=1,
        probe_open=True,
    )
    ok = complete_recovery_success(snap, cfg, dual_regime_up_on_confirmation=True)
    assert ok.state == M21State.NORMAL
    assert ok.campaign_peak_equity == 100.0
    assert ok.campaign_peak_at_pause is None
    assert ok.pause_anchor_equity is None
    assert ok.failed_probe_count == 1  # monotonic: never reset
    assert ok.all_time_peak_equity == 120.0


def test_probe_start_requires_all_guards() -> None:
    cfg = M21Config()
    ready = _snapshot(cooldown=0)
    assert (
        can_start_recovery_probe(
            ready,
            dual_regime_up=False,
            btc_close_above_sma200=True,
            has_active_position=False,
        )
        is False
    )
    assert (
        can_start_recovery_probe(
            ready,
            dual_regime_up=True,
            btc_close_above_sma200=False,
            has_active_position=False,
        )
        is False
    )
    assert (
        can_start_recovery_probe(
            ready,
            dual_regime_up=True,
            btc_close_above_sma200=True,
            has_active_position=True,
        )
        is False
    )
    assert (
        can_start_recovery_probe(
            _snapshot(cooldown=1),
            dual_regime_up=True,
            btc_close_above_sma200=True,
            has_active_position=False,
        )
        is False
    )
    assert (
        can_start_recovery_probe(
            _snapshot(probe_open=True),
            dual_regime_up=True,
            btc_close_above_sma200=True,
            has_active_position=False,
        )
        is False
    )
    assert (
        can_start_recovery_probe(
            _snapshot(state=M21State.HALTED),
            dual_regime_up=True,
            btc_close_above_sma200=True,
            has_active_position=False,
        )
        is False
    )
    assert (
        can_start_recovery_probe(
            _snapshot(campaign_peak_at_pause=None, pause_anchor=None),
            dual_regime_up=True,
            btc_close_above_sma200=True,
            has_active_position=False,
        )
        is False
    )
    assert (
        can_start_recovery_probe(
            ready,
            dual_regime_up=True,
            btc_close_above_sma200=True,
            has_active_position=False,
        )
        is True
    )
    with pytest.raises(ValueError, match="position_status_not_verified"):
        start_recovery_probe(
            ready,
            dual_regime_up=True,
            btc_close_above_sma200=True,
        )
    with pytest.raises(ValueError, match="probe_start_conditions_not_met"):
        start_recovery_probe(ready, has_active_position=False)
    probe = start_recovery_probe(
        ready,
        dual_regime_up=True,
        btc_close_above_sma200=True,
        has_active_position=False,
    )
    assert probe.state == M21State.RECOVERY_PROBE
    assert cfg.max_failed_probes == 2


def test_state_machine_transitions_and_monotonic_fail_count() -> None:
    cfg = M21Config()
    normal = _snapshot(
        all_time_peak=120.0,
        campaign_peak=100.0,
        campaign_peak_at_pause=None,
        pause_anchor=None,
        equity=84.0,
        state=M21State.NORMAL,
    )
    paused = enter_pause(normal, cfg)
    assert paused.state == M21State.RISK_OFF_PAUSED
    assert paused.cooldown_days_remaining == 5

    blocked = _snapshot(cooldown=0)
    assert (
        can_start_recovery_probe(
            blocked,
            dual_regime_up=False,
            btc_close_above_sma200=True,
            has_active_position=False,
        )
        is False
    )
    assert (
        can_start_recovery_probe(
            blocked,
            dual_regime_up=True,
            btc_close_above_sma200=False,
            has_active_position=False,
        )
        is False
    )
    assert (
        can_start_recovery_probe(
            blocked,
            dual_regime_up=True,
            btc_close_above_sma200=True,
            has_active_position=False,
        )
        is True
    )
    probe = start_recovery_probe(
        blocked,
        dual_regime_up=True,
        btc_close_above_sma200=True,
        has_active_position=False,
    )
    assert probe.state == M21State.RECOVERY_PROBE

    failed1 = fail_recovery_probe(probe, cfg, stop_hit=True)
    assert failed1.state == M21State.RISK_OFF_PAUSED
    assert failed1.failed_probe_count == 1

    probe2 = start_recovery_probe(
        _snapshot(
            all_time_peak=failed1.all_time_peak_equity,
            campaign_peak=failed1.campaign_peak_equity,
            campaign_peak_at_pause=failed1.campaign_peak_at_pause,
            pause_anchor=failed1.pause_anchor_equity,
            equity=failed1.equity,
            state=failed1.state,
            cooldown=0,
            failed=failed1.failed_probe_count,
            probe_open=failed1.probe_open,
        ),
        dual_regime_up=True,
        btc_close_above_sma200=True,
        has_active_position=False,
    )
    recovered = complete_recovery_success(
        _snapshot(
            all_time_peak=probe2.all_time_peak_equity,
            campaign_peak=probe2.campaign_peak_equity,
            campaign_peak_at_pause=probe2.campaign_peak_at_pause,
            pause_anchor=probe2.pause_anchor_equity,
            equity=90.0,
            state=probe2.state,
            cooldown=probe2.cooldown_days_remaining,
            failed=probe2.failed_probe_count,
            probe_open=probe2.probe_open,
        ),
        cfg,
        dual_regime_up_on_confirmation=True,
    )
    assert recovered.state == M21State.NORMAL
    assert recovered.failed_probe_count == 1

    paused_again = enter_pause(
        _snapshot(
            all_time_peak=recovered.all_time_peak_equity,
            campaign_peak=100.0,
            campaign_peak_at_pause=None,
            pause_anchor=None,
            equity=84.0,
            state=recovered.state,
            failed=recovered.failed_probe_count,
        ),
        cfg,
    )
    ready = _snapshot(
        all_time_peak=paused_again.all_time_peak_equity,
        campaign_peak=paused_again.campaign_peak_equity,
        campaign_peak_at_pause=paused_again.campaign_peak_at_pause,
        pause_anchor=paused_again.pause_anchor_equity,
        equity=paused_again.equity,
        state=paused_again.state,
        cooldown=0,
        failed=1,
    )
    assert can_start_recovery_probe(
        ready,
        dual_regime_up=True,
        btc_close_above_sma200=True,
        has_active_position=False,
    )
    probe3 = start_recovery_probe(
        ready,
        dual_regime_up=True,
        btc_close_above_sma200=True,
        has_active_position=False,
    )
    failed2 = fail_recovery_probe(probe3, cfg, regime_down=True)
    assert failed2.state == M21State.HALTED
    assert failed2.failed_probe_count == 2


def test_probe_failure_conditions() -> None:
    cfg = M21Config()
    snap = _snapshot(equity=83.0, state=M21State.RECOVERY_PROBE, probe_open=True)
    assert probe_failed(snap, cfg, stop_hit=True, regime_down=False) is True
    assert probe_failed(snap, cfg, stop_hit=False, regime_down=True) is True
    deep = _snapshot(equity=67.2, state=M21State.RECOVERY_PROBE, probe_open=True)
    assert probe_failed(deep, cfg, stop_hit=False, regime_down=False) is True
    ok = _snapshot(equity=80.0, state=M21State.RECOVERY_PROBE, probe_open=True)
    assert probe_failed(ok, cfg, stop_hit=False, regime_down=False) is False
    no_anchor = _snapshot(
        pause_anchor=None,
        state=M21State.RECOVERY_PROBE,
        probe_open=True,
    )
    assert probe_failed(no_anchor, cfg, stop_hit=True, regime_down=False) is True
    assert probe_failed(no_anchor, cfg, stop_hit=False, regime_down=True) is True
    assert probe_failed(no_anchor, cfg, stop_hit=False, regime_down=False) is False
    zero_anchor = _snapshot(
        pause_anchor=0.0,
        state=M21State.RECOVERY_PROBE,
        probe_open=True,
    )
    assert probe_failed(zero_anchor, cfg, stop_hit=False, regime_down=False) is False
    halted = _snapshot(
        pause_anchor=None,
        state=M21State.HALTED,
        probe_open=True,
    )
    assert probe_failed(halted, cfg, stop_hit=True, regime_down=True) is False


@pytest.mark.parametrize(
    ("open_p", "low_p", "stop_p", "expected"),
    [
        (100.0, 95.0, 90.0, None),
        (100.0, 89.0, 90.0, 90.0),
        (85.0, 80.0, 90.0, 85.0),
        (90.0, 89.0, 90.0, 90.0),
        (100.0, 90.0, 90.0, None),
    ],
)
def test_stop_fill_gap_model(
    open_p: float, low_p: float, stop_p: float, expected: float | None
) -> None:
    result = stop_fill_price(stop_price=stop_p, bar_open=open_p, bar_low=low_p)
    assert result == expected


def test_apply_exit_costs_after_fill_and_gap() -> None:
    fill = stop_fill_price(stop_price=90.0, bar_open=85.0, bar_low=80.0)
    assert fill is not None
    assert fill == 85.0
    expected = 85.0 * (1.0 - 0.001) * (1.0 - 0.005)
    net = apply_exit_costs(
        fill_price=fill,
        fee_bps=50.0,
        slippage_bps=10.0,
    )
    assert net == pytest.approx(expected)
    assert net < fill


@pytest.mark.parametrize(
    ("fill_price", "fee_bps", "slippage_bps", "side", "expected"),
    [
        (90.0, 50.0, 10.0, "sell", 90.0 * 0.999 * 0.995),
        (100.0, 90.0, 10.0, "sell", 100.0 * 0.999 * 0.991),
        (100.0, 50.0, 10.0, "buy", 100.0 * 1.001 * 1.005),
    ],
)
def test_apply_exit_costs_scenarios(
    fill_price: float,
    fee_bps: float,
    slippage_bps: float,
    side: str,
    expected: float,
) -> None:
    net = apply_exit_costs(
        fill_price=fill_price,
        fee_bps=fee_bps,
        slippage_bps=slippage_bps,
        side=side,
    )
    assert net == pytest.approx(expected)


def test_apply_exit_costs_rejects_invalid_inputs() -> None:
    with pytest.raises(ValueError, match="invalid_fill_price"):
        apply_exit_costs(fill_price=0.0, fee_bps=50.0, slippage_bps=10.0)
    with pytest.raises(ValueError, match="invalid_fill_price"):
        apply_exit_costs(fill_price=float("nan"), fee_bps=50.0, slippage_bps=10.0)
    with pytest.raises(ValueError, match="invalid_cost_bps"):
        apply_exit_costs(fill_price=90.0, fee_bps=-1.0, slippage_bps=10.0)
    with pytest.raises(ValueError, match="invalid_cost_bps"):
        apply_exit_costs(fill_price=90.0, fee_bps=50.0, slippage_bps=float("nan"))
    with pytest.raises(ValueError, match="invalid_side"):
        apply_exit_costs(
            fill_price=90.0,
            fee_bps=50.0,
            slippage_bps=10.0,
            side="hold",
        )


def test_drawdown_helper() -> None:
    assert drawdown_from_peak(84.0, 100.0) == pytest.approx(0.16)
    assert drawdown_from_peak(100.0, 0.0) == 0.0


def test_data_contract_rejects_bad_timeframe_and_cutoff() -> None:
    parser = build_parser()
    args = parser.parse_args(
        [
            "--walk-forward",
            "--intraday-timeframe",
            "1h",
            "--data-cutoff-utc",
            CUTOFF,
            "--fee-bps",
            "50",
            "--slippage-bps",
            "10",
            "--output",
            "reports/x.json",
        ]
    )
    manifest = validate_args(args)
    assert manifest["status"] == "NOT_EXECUTED"
    assert manifest["trading_authorization"] == "NO-GO"
    assert manifest["order_permission"] is False
    assert manifest["champion"] is None
    assert manifest["private_api_calls"] == 0
    assert manifest["real_order_attempts"] == 0
    assert manifest["alix_dry_run"] is True
    assert manifest["alix_allow_live_trading"] is False
    assert manifest["dataset_sha256"] is None
    assert manifest["artifact_sha256"] is None
    assert manifest["evaluation_window"] is None
    assert manifest["trade_counts"] is None
    assert manifest["economic_gates"] is None

    bad_cutoff = parser.parse_args(
        [
            "--walk-forward",
            "--intraday-timeframe",
            "1h",
            "--data-cutoff-utc",
            "2026-02-28T23:59:59Z",
            "--fee-bps",
            "50",
            "--slippage-bps",
            "10",
            "--output",
            "reports/x.json",
        ]
    )
    with pytest.raises(ValueError, match="data_cutoff_exceeds_pre_hack_ceiling"):
        validate_args(bad_cutoff)

    bad_cost = parser.parse_args(
        [
            "--walk-forward",
            "--intraday-timeframe",
            "1h",
            "--data-cutoff-utc",
            CUTOFF,
            "--fee-bps",
            "10",
            "--slippage-bps",
            "10",
            "--output",
            "reports/x.json",
        ]
    )
    with pytest.raises(ValueError, match="cost_scenario_not_pre_registered"):
        validate_args(bad_cost)


def test_runner_rejects_naive_cutoff_and_disallowed_timeframe() -> None:
    parser = build_parser()
    naive = parser.parse_args(
        [
            "--walk-forward",
            "--intraday-timeframe",
            "1h",
            "--data-cutoff-utc",
            "2025-06-17T23:59:59",
            "--fee-bps",
            "50",
            "--slippage-bps",
            "10",
            "--output",
            "reports/x.json",
        ]
    )
    with pytest.raises(ValueError, match="data_cutoff_utc_timezone_required"):
        validate_args(naive)
    with pytest.raises(SystemExit):
        parser.parse_args(
            [
                "--walk-forward",
                "--intraday-timeframe",
                "D",
                "--data-cutoff-utc",
                CUTOFF,
                "--fee-bps",
                "50",
                "--slippage-bps",
                "10",
                "--output",
                "reports/x.json",
            ]
        )
    bad_output = parser.parse_args(
        [
            "--walk-forward",
            "--intraday-timeframe",
            "1h",
            "--data-cutoff-utc",
            CUTOFF,
            "--fee-bps",
            "50",
            "--slippage-bps",
            "10",
            "--output",
            "reports/../x.json",
        ]
    )
    with pytest.raises(ValueError, match="output_path_not_allowed"):
        validate_args(bad_output)


def test_candle_validation_rejects_d_w_future_incomplete_duplicate_missing() -> None:
    with pytest.raises(ValueError, match="timeframe_not_allowed"):
        validate_timeframe("D")
    with pytest.raises(ValueError, match="timeframe_not_allowed"):
        validate_timeframe("W")
    with pytest.raises(ValueError, match="cutoff_exceeds_pre_hack_ceiling"):
        validate_cutoff_not_after_pre_hack("2026-02-28T23:59:59Z")
    with pytest.raises(ValueError, match="no_candles"):
        validate_candles([], timeframe="1h", data_cutoff_utc=CUTOFF)

    base = datetime(2025, 6, 1, 0, 0, tzinfo=UTC)
    good = [
        Candle(base, 1, 2, 0.5, 1.5, 10),
        Candle(base.replace(hour=1), 1.5, 2, 1, 1.8, 11),
    ]
    validate_candles(good, timeframe="1h", data_cutoff_utc=CUTOFF)
    with pytest.raises(ValueError, match="timeframe_mismatch"):
        validate_candles(
            [Candle(base, 1, 2, 0.5, 1.5, 10, timeframe="4h")],
            timeframe="1h",
            data_cutoff_utc=CUTOFF,
        )
    with pytest.raises(ValueError, match="candle_close_after_cutoff"):
        validate_candles(
            [Candle(datetime(2025, 6, 18, 0, 0, tzinfo=UTC), 1, 1, 1, 1, 1)],
            timeframe="1h",
            data_cutoff_utc=CUTOFF,
        )
    with pytest.raises(ValueError, match="incomplete_candle"):
        validate_candles(
            [Candle(base, 1, 1, 1, 1, 1, is_complete=False)],
            timeframe="1h",
            data_cutoff_utc=CUTOFF,
        )
    with pytest.raises(ValueError, match="duplicate_candle"):
        validate_candles(
            [good[0], good[0]],
            timeframe="1h",
            data_cutoff_utc=CUTOFF,
        )
    with pytest.raises(ValueError, match="missing_interval"):
        validate_candles(
            [good[0], Candle(base.replace(hour=2), 1, 1, 1, 1, 1)],
            timeframe="1h",
            data_cutoff_utc=CUTOFF,
        )
    with pytest.raises(ValueError, match="non_monotonic_timestamp"):
        validate_candles(
            [good[1], good[0]],
            timeframe="1h",
            data_cutoff_utc=CUTOFF,
        )


def test_manifest_dataset_sha256_contract() -> None:
    payload = {"symbol": "BTCUSDT", "timeframe": "1h", "candles": [[1, 2, 3]]}
    sha = dataset_sha256(payload)
    manifest = {"dataset_sha256": sha}
    assert manifest_matches_dataset(manifest, payload) is True
    assert manifest_matches_dataset({"dataset_sha256": "x"}, payload) is False
    assert manifest_matches_dataset({"dataset_sha256": None}, payload) is False
    assert manifest_matches_dataset({}, payload) is False


def test_contract_constants() -> None:
    assert PRE_HACK_DATA_CUTOFF_CEILING_UTC == CUTOFF
    assert CONTRACT_CUTOFF == PRE_HACK_DATA_CUTOFF_CEILING_UTC
    assert set(ALLOWED_INTRADAY_TIMEFRAMES.keys()) == {"15m", "30m", "1h", "4h"}
    assert ALLOWED_INTRADAY_TIMEFRAMES == CONTRACT_TFS
    assert (50.0, 10.0) in ALLOWED_COST_SCENARIOS
    assert (90.0, 10.0) in ALLOWED_COST_SCENARIOS
    assert EXPECTED_CANDLES_PER_DAY == {15: 96, 30: 48, 60: 24, 240: 6}


def test_workflow_and_runner_contract_files_present() -> None:
    wf_path = ROOT / ".github/workflows/research-walk-forward.yml"
    wf = wf_path.read_text(encoding="utf-8")
    assert 'PRE_HACK_DATA_CUTOFF_UTC: "2025-06-17T23:59:59Z"' in wf
    assert "intraday_timeframe:" in wf
    assert "scripts.run_m21_recovery_research" in wf
    assert "workflow_dispatch:" in wf
    assert "\n  push:" not in wf
    assert '"dataset_sha256": None' in wf
    assert "--intraday-timeframe" in wf
    assert "--data-cutoff-utc" in wf
    assert "--fee-bps" in wf
    assert "--slippage-bps" in wf
    assert "dataset_sha256" in wf
    assert "INSUFFICIENT_EVIDENCE_NO_COMPLIANT_DATASET_CAPTURE" in wf
    assert "output_path symlink escape" in wf
    assert "relative_to(root_resolved)" in wf
    assert "D/W forbidden" in wf
    assert "RUNNER_OUTCOME: ${{ steps.runwf.outcome }}" in wf
    assert "output_path already exists" in wf
    assert "steps.compliance.outputs.output_path" in wf
    assert '"intended_source": "public_nobitex_ohlcv"' in wf
    assert '"observed_source": None' in wf
    assert '"source": "public_nobitex_ohlcv"' not in wf
    ci_path = ROOT / ".github/workflows/ci.yml"
    ci = ci_path.read_text(encoding="utf-8")
    assert "dependency-audit:" in ci
    assert "pip-audit -r requirements.lock" in ci
    assert "--ignore-vuln" not in ci
    assert "Unit tests and coverage (mock-only)" in ci
    assert "unit-tests-coverage:" in ci
    assert ci.count("defusedxml==0.7.1") >= 2
    assert "--cov-fail-under=90" in ci
    assert "--no-deps" not in ci
    # CI runs on push (including research branches) + PR + workflow_dispatch.
    assert "push:" in ci
    assert "pull_request:" in ci
    assert "continue-on-error" not in ci


def test_runner_main_is_fail_closed(capsys: pytest.CaptureFixture[str]) -> None:
    from scripts.run_m21_recovery_research import main

    rc = main(
        [
            "--walk-forward",
            "--intraday-timeframe",
            "1h",
            "--data-cutoff-utc",
            CUTOFF,
            "--fee-bps",
            "50",
            "--slippage-bps",
            "10",
            "--output",
            "reports/x.json",
        ]
    )
    captured = capsys.readouterr()
    assert rc == 2
    assert '"status": "NOT_EXECUTED"' in captured.out
    assert '"trading_authorization": "NO-GO"' in captured.out
    assert "INSUFFICIENT EVIDENCE" in captured.err


def test_state_machine_error_paths() -> None:
    cfg = M21Config()
    bad = _snapshot(
        campaign_peak_at_pause=None,
        pause_anchor=None,
        state=M21State.RISK_OFF_PAUSED,
    )
    with pytest.raises(ValueError, match="probe_requires_pause_references"):
        start_recovery_probe(
            bad,
            dual_regime_up=True,
            btc_close_above_sma200=True,
            has_active_position=False,
        )
    zero_refs = _snapshot(
        campaign_peak_at_pause=0.0,
        pause_anchor=84.0,
        state=M21State.RISK_OFF_PAUSED,
    )
    with pytest.raises(ValueError, match="probe_requires_pause_references"):
        start_recovery_probe(
            zero_refs,
            dual_regime_up=True,
            btc_close_above_sma200=True,
            has_active_position=False,
        )
    normal = _snapshot(state=M21State.NORMAL)
    with pytest.raises(ValueError, match="probe_requires_paused_state"):
        start_recovery_probe(
            normal,
            dual_regime_up=True,
            btc_close_above_sma200=True,
            has_active_position=False,
        )
    not_recovered = _snapshot(
        equity=84.0,
        state=M21State.RECOVERY_PROBE,
        probe_open=True,
    )
    with pytest.raises(ValueError, match="recovery_target_not_met"):
        complete_recovery_success(
            not_recovered,
            cfg,
            dual_regime_up_on_confirmation=True,
        )
    with pytest.raises(ValueError, match="recovery_requires_active_probe"):
        complete_recovery_success(
            normal,
            cfg,
            dual_regime_up_on_confirmation=True,
        )
    with pytest.raises(ValueError, match="probe_failure_requires_active_probe"):
        fail_recovery_probe(normal, cfg)


def test_recovery_success_requires_confirmation_and_active_probe() -> None:
    cfg = M21Config()
    probe = _snapshot(
        equity=91.0,
        state=M21State.RECOVERY_PROBE,
        probe_open=True,
    )
    assert recovery_succeeded(probe, cfg, dual_regime_up_on_confirmation=False) is False
    with pytest.raises(ValueError, match="recovery_target_not_met"):
        complete_recovery_success(
            probe,
            cfg,
            dual_regime_up_on_confirmation=False,
        )
    not_probe = _snapshot(
        equity=91.0,
        state=M21State.RISK_OFF_PAUSED,
        probe_open=False,
    )
    not_probe_result = recovery_succeeded(
        not_probe,
        cfg,
        dual_regime_up_on_confirmation=True,
    )
    assert not_probe_result is False
    missing_peak = _snapshot(
        campaign_peak_at_pause=None,
        equity=91.0,
        state=M21State.RECOVERY_PROBE,
        probe_open=True,
    )
    assert (
        recovery_succeeded(
            missing_peak,
            cfg,
            dual_regime_up_on_confirmation=True,
        )
        is False
    )
    zero_peak = _snapshot(
        campaign_peak_at_pause=0.0,
        equity=91.0,
        state=M21State.RECOVERY_PROBE,
        probe_open=True,
    )
    assert (
        recovery_succeeded(
            zero_peak,
            cfg,
            dual_regime_up_on_confirmation=True,
        )
        is False
    )


def test_stop_vs_regime_down_tie_break_and_no_same_day_reentry() -> None:
    bars = [
        IntradayBar(0, 100.0, 101.0, 99.0, 100.0),
        IntradayBar(60, 99.0, 99.5, 88.0, 89.0),  # stop triggers here
        IntradayBar(120, 89.0, 95.0, 88.5, 94.0),
    ]
    decision = evaluate_intraday_stop(stop_price=90.0, bars=bars)
    assert decision.triggered is True
    assert decision.fill_price == 90.0
    assert decision.bar_index == 1
    outcome = resolve_stop_vs_regime_down(
        stop_triggered=decision.triggered,
        regime_down_at_close=True,
    )
    assert outcome["stop_executed_intraday"] is True
    assert outcome["remaining_exposure_after_stop"] == 0.0
    assert outcome["flatten_remaining_at_close"] is False
    assert outcome["regime_down_evaluated_at_close"] is True
    assert outcome["same_day_reentry_allowed"] is False

    partial = resolve_stop_vs_regime_down(
        stop_triggered=True,
        regime_down_at_close=True,
        remaining_exposure_fraction=0.25,
    )
    assert partial["remaining_exposure_after_stop"] == 0.25
    assert partial["flatten_remaining_at_close"] is True
    assert partial["same_day_reentry_allowed"] is False

    no_stop = evaluate_intraday_stop(stop_price=80.0, bars=bars)
    assert no_stop.triggered is False
    outcome2 = resolve_stop_vs_regime_down(
        stop_triggered=False,
        regime_down_at_close=True,
    )
    assert outcome2["remaining_exposure_after_stop"] == 1.0
    assert outcome2["flatten_remaining_at_close"] is True
    assert outcome2["regime_down_evaluated_at_close"] is True
    assert outcome2["same_day_reentry_allowed"] is True

    no_exposure = resolve_stop_vs_regime_down(
        stop_triggered=True,
        regime_down_at_close=True,
        remaining_exposure_fraction=0.0,
    )
    assert no_exposure["flatten_remaining_at_close"] is False

    for bad_remaining in (-0.01, 1.01, float("nan")):
        with pytest.raises(ValueError, match="invalid_remaining_exposure_fraction"):
            resolve_stop_vs_regime_down(
                stop_triggered=False,
                regime_down_at_close=True,
                remaining_exposure_fraction=bad_remaining,
            )


def test_intraday_bars_must_be_time_ordered() -> None:
    bars = [IntradayBar(60, 1, 1, 1, 1), IntradayBar(60, 1, 1, 1, 1)]
    with pytest.raises(ValueError, match="intraday_bars_not_monotonic"):
        evaluate_intraday_stop(stop_price=0.5, bars=bars)


def test_data_contract_timezone_alignment_ohlcv_and_output_path() -> None:
    with pytest.raises(ValueError, match="timezone_required"):
        parse_utc("2025-06-01T00:00:00")
    offset_dt = parse_utc("2025-06-01T03:30:00+03:30")
    assert offset_dt == datetime(2025, 6, 1, 0, 0, tzinfo=UTC)
    with pytest.raises(ValueError, match="timezone_required"):
        validate_candles(
            [Candle(datetime(2025, 6, 1, 0, 0), 1, 2, 0.5, 1.5, 10)],
            timeframe="1h",
            data_cutoff_utc=CUTOFF,
        )

    base = datetime(2025, 6, 1, 0, 5, tzinfo=UTC)  # not aligned
    with pytest.raises(ValueError, match="timestamp_not_aligned_to_timeframe"):
        validate_candles(
            [Candle(base, 1, 2, 0.5, 1.5, 10)],
            timeframe="1h",
            data_cutoff_utc=CUTOFF,
        )

    aligned = datetime(2025, 6, 1, 0, 0, tzinfo=UTC)
    with pytest.raises(ValueError, match="invalid_ohlc"):
        validate_candles(
            [Candle(aligned, 2, 1, 0.5, 1.5, 10)],
            timeframe="1h",
            data_cutoff_utc=CUTOFF,
        )
    with pytest.raises(ValueError, match="invalid_ohlc"):
        validate_candles(
            [Candle(aligned, 1, 3, 2.5, 2, 10)],
            timeframe="1h",
            data_cutoff_utc=CUTOFF,
        )
    with pytest.raises(ValueError, match="invalid_volume"):
        validate_candles(
            [Candle(aligned, 1, 2, 0.5, 1.5, -1)],
            timeframe="1h",
            data_cutoff_utc=CUTOFF,
        )
    with pytest.raises(ValueError, match="invalid_price_open"):
        validate_candles(
            [Candle(aligned, float("nan"), 2, 0.5, 1.5, 1)],
            timeframe="1h",
            data_cutoff_utc=CUTOFF,
        )

    # close time after cutoff (aligned 23:00 candle closes at 00:00 after cutoff)
    late_start = datetime(2025, 6, 17, 23, 0, tzinfo=UTC)
    with pytest.raises(ValueError, match="candle_close_after_cutoff"):
        validate_candles(
            [Candle(late_start, 1, 2, 0.5, 1.5, 1)],
            timeframe="1h",
            data_cutoff_utc=CUTOFF,
        )

    assert validate_output_path("reports/m21.json") == "reports/m21.json"
    assert validate_output_path("reports\\m21.json") == "reports/m21.json"
    for bad_path in (
        "reports/",
        "reports//m21.json",
        "reports/./m21.json",
        "reports/../m21.json",
        "reports\\..\\m21.json",
        "../reports/m21.json",
        "/tmp/m21.json",
        "C:/reports/m21.json",
        "reports/C:/x.json",
        "reports/\x00x.json",
    ):
        with pytest.raises(ValueError, match="output_path_not_allowed"):
            validate_output_path(bad_path)
    with pytest.raises(ValueError, match="output_path_must_be_under_reports"):
        validate_output_path("tmp/m21.json")
    with pytest.raises(ValueError, match="output_path_must_be_under_reports"):
        validate_output_path("reports")
    with pytest.raises(ValueError, match="output_path_must_be_under_reports"):
        validate_output_path("reports/m21.json", reports_root="")


def test_output_path_rejects_symlink_and_non_directory_escape(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.chdir(tmp_path)
    reports = tmp_path / "reports"
    reports.mkdir()
    outside = tmp_path / "outside"
    outside.mkdir()
    try:
        (reports / "escape").symlink_to(outside, target_is_directory=True)
        (reports / "linked_target.json").symlink_to(outside / "target.json")
        (tmp_path / "linked_reports").symlink_to(reports, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks are not supported on this platform")
    with pytest.raises(ValueError, match="output_path_symlink_escape"):
        validate_output_path("reports/escape/out.json")
    with pytest.raises(ValueError, match="output_path_symlink_escape"):
        validate_output_path("reports/linked_target.json")
    with pytest.raises(ValueError, match="output_path_symlink_escape"):
        validate_output_path(
            "linked_reports/out.json",
            reports_root="linked_reports",
        )
    blocker = reports / "blocker"
    blocker.write_text("not a directory", encoding="utf-8")
    with pytest.raises(ValueError, match="output_path_not_allowed"):
        validate_output_path("reports/blocker/out.json")


@pytest.mark.parametrize(
    ("timeframe", "minutes", "count"),
    [
        ("15m", 15, 96),
        ("30m", 30, 48),
        ("1h", 60, 24),
        ("4h", 240, 6),
    ],
)
def test_aggregate_intraday_to_daily_full_utc_day(
    timeframe: str,
    minutes: int,
    count: int,
) -> None:
    candles = _intraday_candles(timeframe=timeframe, minutes=minutes, count=count)
    rows = aggregate_intraday_to_daily(
        candles,
        timeframe=timeframe,
        data_cutoff_utc=CUTOFF,
    )
    assert EXPECTED_CANDLES_PER_DAY[minutes] == count
    assert len(rows) == 1
    row = rows[0]
    assert row["symbol"] == "BTCUSDT"
    assert row["timeframe"] == timeframe
    assert row["day_utc"] == "2025-06-01"
    assert row["open"] == 100.0
    assert row["high"] == 102.0 + count - 1
    assert row["low"] == 99.0
    assert row["close"] == 101.0 + count - 1
    assert row["volume"] == pytest.approx(1.5 * count)
    assert row["candle_count"] == count


def test_aggregate_intraday_to_daily_rejects_incomplete_day() -> None:
    candles = _intraday_candles(timeframe="1h", minutes=60, count=23)
    with pytest.raises(ValueError, match="incomplete_day"):
        aggregate_intraday_to_daily(
            candles,
            timeframe="1h",
            data_cutoff_utc=CUTOFF,
        )


def test_dataset_hash_is_independent_and_canonical() -> None:
    payload_a = {"symbol": "BTCUSDT", "candles": [1, 2], "meta": {"tf": "1h"}}
    payload_b = {"meta": {"tf": "1h"}, "candles": [1, 2], "symbol": "BTCUSDT"}
    assert canonical_dataset_payload(payload_a) == canonical_dataset_payload(payload_b)
    sha = dataset_sha256(payload_a)
    assert sha == dataset_sha256(payload_b)
    manifest = {"dataset_sha256": sha, "artifact_sha256": "different"}
    assert manifest["dataset_sha256"] != manifest["artifact_sha256"]
    assert manifest_matches_dataset(manifest, payload_a) is True
    assert manifest_matches_dataset({"dataset_sha256": None}, payload_a) is False


def test_halted_is_terminal_for_all_public_transitions() -> None:
    cfg = M21Config()
    halted = _snapshot(
        equity=91.0,
        state=M21State.HALTED,
        failed=2,
        probe_open=True,
    )
    with pytest.raises(ValueError, match="halted_state_is_terminal"):
        enter_pause(halted, cfg)
    assert (
        can_start_recovery_probe(
            halted,
            dual_regime_up=True,
            btc_close_above_sma200=True,
            has_active_position=False,
        )
        is False
    )
    with pytest.raises(ValueError, match="halted_state_is_terminal"):
        start_recovery_probe(
            halted,
            dual_regime_up=True,
            btc_close_above_sma200=True,
            has_active_position=False,
        )
    assert (
        recovery_succeeded(
            halted,
            cfg,
            dual_regime_up_on_confirmation=True,
        )
        is False
    )
    with pytest.raises(ValueError, match="halted_state_is_terminal"):
        complete_recovery_success(
            halted,
            cfg,
            dual_regime_up_on_confirmation=True,
        )
    assert probe_failed(halted, cfg, stop_hit=True, regime_down=True) is False
    with pytest.raises(ValueError, match="halted_state_is_terminal"):
        fail_recovery_probe(
            halted,
            cfg,
            stop_hit=True,
            regime_down=True,
        )
    assert halted.state == M21State.HALTED


def test_enter_pause_only_accepts_normal_and_probe_failure_returns_paused() -> None:
    cfg = M21Config()
    normal = _snapshot(
        all_time_peak=120.0,
        campaign_peak=100.0,
        campaign_peak_at_pause=None,
        pause_anchor=None,
        equity=84.0,
        state=M21State.NORMAL,
        failed=1,
    )
    paused = enter_pause(normal, cfg)
    assert paused.state == M21State.RISK_OFF_PAUSED
    assert paused.all_time_peak_equity == 120.0
    assert paused.campaign_peak_at_pause == 100.0
    assert paused.pause_anchor_equity == 84.0
    assert paused.failed_probe_count == 1
    assert paused.probe_open is False
    assert paused.cooldown_days_remaining == cfg.cooldown_trading_days
    with pytest.raises(ValueError, match="pause_entry_requires_normal_state"):
        enter_pause(_snapshot(state=M21State.RISK_OFF_PAUSED), cfg)
    with pytest.raises(ValueError, match="pause_entry_requires_normal_state"):
        enter_pause(
            _snapshot(state=M21State.RECOVERY_PROBE, probe_open=True),
            cfg,
        )
    with pytest.raises(ValueError, match="halted_state_is_terminal"):
        enter_pause(_snapshot(state=M21State.HALTED), cfg)
    ready = _snapshot(
        all_time_peak=120.0,
        campaign_peak=100.0,
        cooldown=0,
        failed=0,
    )
    probe = start_recovery_probe(
        ready,
        dual_regime_up=True,
        btc_close_above_sma200=True,
        has_active_position=False,
    )
    transitioned = fail_recovery_probe(probe, cfg, stop_hit=True)
    assert transitioned.state == M21State.RISK_OFF_PAUSED
    assert transitioned.failed_probe_count == 1
    assert transitioned.probe_open is False


def test_recovery_requires_explicit_no_active_position_evidence() -> None:
    ready = _snapshot(cooldown=0)
    assert (
        can_start_recovery_probe(
            ready,
            dual_regime_up=True,
            btc_close_above_sma200=True,
        )
        is False
    )
    unknown_and_active: tuple[bool | None, ...] = (None, True)
    for status in unknown_and_active:
        assert (
            can_start_recovery_probe(
                ready,
                dual_regime_up=True,
                btc_close_above_sma200=True,
                has_active_position=status,
            )
            is False
        )
        with pytest.raises(ValueError, match="position_status_not_verified"):
            start_recovery_probe(
                ready,
                dual_regime_up=True,
                btc_close_above_sma200=True,
                has_active_position=status,
            )
    with pytest.raises(ValueError, match="position_status_not_verified"):
        start_recovery_probe(
            ready,
            dual_regime_up=True,
            btc_close_above_sma200=True,
        )
    assert (
        can_start_recovery_probe(
            ready,
            dual_regime_up=True,
            btc_close_above_sma200=True,
            has_active_position=False,
        )
        is True
    )
    started = start_recovery_probe(
        ready,
        dual_regime_up=True,
        btc_close_above_sma200=True,
        has_active_position=False,
    )
    assert started.state == M21State.RECOVERY_PROBE
    assert started.probe_open is True


def test_probe_failure_requires_registered_failure_event() -> None:
    cfg = M21Config()
    probe = _snapshot(
        equity=80.0,
        state=M21State.RECOVERY_PROBE,
        probe_open=True,
    )
    with pytest.raises(ValueError, match="probe_failure_event_required"):
        fail_recovery_probe(probe, cfg)
    with pytest.raises(ValueError, match="probe_failure_event_required"):
        fail_recovery_probe(probe, cfg, stop_hit=False, regime_down=False)
    stopped = fail_recovery_probe(probe, cfg, stop_hit=True)
    assert stopped.state == M21State.RISK_OFF_PAUSED
    assert stopped.failed_probe_count == 1
    assert stopped.probe_open is False
    assert stopped.all_time_peak_equity == probe.all_time_peak_equity
    with pytest.raises(ValueError, match="probe_failure_requires_active_probe"):
        fail_recovery_probe(stopped, cfg, stop_hit=True)
    regime = fail_recovery_probe(probe, cfg, regime_down=True)
    assert regime.state == M21State.RISK_OFF_PAUSED
    assert regime.failed_probe_count == 1
    threshold = _snapshot(
        equity=67.2,
        state=M21State.RECOVERY_PROBE,
        probe_open=True,
    )
    threshold_failed = fail_recovery_probe(threshold, cfg)
    assert threshold_failed.state == M21State.RISK_OFF_PAUSED
    assert threshold_failed.failed_probe_count == 1
    above_threshold = _snapshot(
        equity=67.21,
        state=M21State.RECOVERY_PROBE,
        probe_open=True,
    )
    with pytest.raises(ValueError, match="probe_failure_event_required"):
        fail_recovery_probe(above_threshold, cfg)
    one_failure = _snapshot(
        equity=80.0,
        state=M21State.RECOVERY_PROBE,
        failed=1,
        probe_open=True,
    )
    second = fail_recovery_probe(one_failure, cfg, regime_down=True)
    assert second.state == M21State.HALTED
    assert second.failed_probe_count == 2
    assert second.cooldown_days_remaining == 0
    assert second.probe_open is False
    assert second.all_time_peak_equity == one_failure.all_time_peak_equity


def _workflow_python_step(step_name: str) -> str:
    wf_path = ROOT / ".github/workflows/research-walk-forward.yml"
    lines = wf_path.read_text(encoding="utf-8").splitlines()
    start_index: int | None = None
    for index, line in enumerate(lines):
        if line.strip() == f"- name: {step_name}":
            start_index = index
            break
    assert start_index is not None
    block: list[str] = []
    in_python = False
    closed = False
    for line in lines[start_index + 1 :]:
        stripped = line.strip()
        if not in_python:
            if "python - <<'PY'" in line:
                in_python = True
            continue
        if stripped == "PY":
            closed = True
            break
        block.append(line)
    assert in_python and closed and block
    return textwrap.dedent("\n".join(block))


def _run_compliance_step(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    output_path: str,
    github_output: Path,
) -> None:
    code = _workflow_python_step("Validate compliance inputs (fail-closed)")
    monkeypatch.chdir(tmp_path)
    env = {
        "DATA_CUTOFF_UTC": CUTOFF,
        "PRE_HACK_DATA_CUTOFF_UTC": CUTOFF,
        "INTRADAY_TIMEFRAME": "1h",
        "RUNNER_MODULE": "scripts.run_m21_recovery_research",
        "FEE_BPS": "50",
        "SLIPPAGE_BPS": "10",
        "OUTPUT_PATH": output_path,
        "GITHUB_OUTPUT": str(github_output),
    }
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    exec(compile(code, "workflow-compliance", "exec"), {"__name__": "__compliance__"})


def _run_manifest_step(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    *,
    compliance_outcome: str,
    runner_outcome: str,
    requested_path: str,
    validated_path: str,
) -> dict[str, Any]:
    code = _workflow_python_step("Build provenance manifest")
    monkeypatch.chdir(tmp_path)
    env = {
        "COMPLIANCE_OUTCOME": compliance_outcome,
        "RUNNER_OUTCOME": runner_outcome,
        "VALIDATED_OUTPUT_PATH": validated_path,
        "OUTPUT_PATH": requested_path,
        "RUNNER_MODULE": "scripts.run_m21_recovery_research",
        "DATA_CUTOFF_UTC": CUTOFF,
        "PRE_HACK_DATA_CUTOFF_UTC": CUTOFF,
        "INTRADAY_TIMEFRAME": "1h",
        "FEE_BPS": "50",
        "SLIPPAGE_BPS": "10",
        "GITHUB_SHA": "a" * 40,
        "GITHUB_RUN_ID": "12345",
        "GITHUB_RUN_ATTEMPT": "1",
    }
    for key, value in env.items():
        monkeypatch.setenv(key, value)
    exec(compile(code, "workflow-manifest", "exec"), {"__name__": "__manifest__"})
    manifest_path = tmp_path / "research-run-manifest.json"
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return cast(dict[str, Any], data)


def _assert_manifest_not_executed(manifest: dict[str, Any]) -> None:
    assert manifest["status"] == "NOT_EXECUTED"
    assert manifest["artifact_path"] is None
    assert manifest["artifact_sha256"] is None
    assert manifest["dataset_sha256"] is None
    assert manifest["evaluation_window"] is None
    assert manifest["trade_counts"] is None
    assert manifest["economic_gates"] is None
    assert manifest["observed_source"] is None


def test_workflow_rejects_existing_report_as_output_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reports = tmp_path / "reports"
    reports.mkdir()
    existing = reports / "m20_cs_global_risk_walk_forward.json"
    existing.write_text('{"status": "OLD"}', encoding="utf-8")
    github_output = tmp_path / "github-output.txt"
    with pytest.raises(SystemExit, match="already exists"):
        _run_compliance_step(
            tmp_path,
            monkeypatch,
            output_path="reports/m20_cs_global_risk_walk_forward.json",
            github_output=github_output,
        )
    assert not github_output.exists()
    _run_compliance_step(
        tmp_path,
        monkeypatch,
        output_path="reports/m21_recovery_walk_forward.json",
        github_output=github_output,
    )
    written = github_output.read_text(encoding="utf-8")
    assert "output_path=reports/m21_recovery_walk_forward.json" in written


def test_manifest_end_to_end_compliance_runner_manifest_flow(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    requested_path = "reports/m21_recovery_walk_forward.json"
    github_output = tmp_path / "github-output.txt"
    _run_compliance_step(
        tmp_path,
        monkeypatch,
        output_path=requested_path,
        github_output=github_output,
    )
    validated_path = ""
    for line in github_output.read_text(encoding="utf-8").splitlines():
        if line.startswith("output_path="):
            validated_path = line.split("=", 1)[1]
            break
    assert validated_path == requested_path
    target = tmp_path / validated_path
    assert not target.exists()
    payload = {
        "status": "SYNTHETIC_COMPLETED",
        "walk_forward": {"start": "2025-01-01", "end": "2025-06-17"},
        "trade_counts": {"trades": 3},
        "economic_gates": {"status": "NOT_EVALUATED"},
        "dataset_sha256": "f" * 64,
    }
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload), encoding="utf-8")
    manifest = _run_manifest_step(
        tmp_path,
        monkeypatch,
        compliance_outcome="success",
        runner_outcome="success",
        requested_path=requested_path,
        validated_path=validated_path,
    )
    expected_sha = hashlib.sha256(target.read_bytes()).hexdigest()
    assert manifest["requested_output_path"] == requested_path
    assert manifest["artifact_path"] == validated_path
    assert manifest["artifact_sha256"] == expected_sha
    assert manifest["dataset_sha256"] is None
    assert manifest["observed_source"] is None
    assert manifest["status"] == "SYNTHETIC_COMPLETED"
    assert manifest["evaluation_window"] == payload["walk_forward"]
    assert manifest["trade_counts"] == payload["trade_counts"]
    assert manifest["economic_gates"] == payload["economic_gates"]
    assert manifest["compliance_outcome"] == "success"
    assert manifest["runner_outcome"] == "success"


def test_manifest_runner_failure_with_stale_report_preserves_null_hashes(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reports = tmp_path / "reports"
    reports.mkdir()
    stale = reports / "stale.json"
    stale.write_text(
        json.dumps(
            {
                "status": "COMPLETED",
                "walk_forward": {"start": "2020-01-01", "end": "2025-01-01"},
                "trade_counts": {"trades": 999},
                "economic_gates": {"status": "PASSED"},
                "dataset_sha256": "f" * 64,
            }
        ),
        encoding="utf-8",
    )
    manifest = _run_manifest_step(
        tmp_path,
        monkeypatch,
        compliance_outcome="success",
        runner_outcome="failure",
        requested_path="reports/stale.json",
        validated_path="reports/stale.json",
    )
    assert manifest["status"] == "NOT_EXECUTED"
    assert manifest["requested_output_path"] == "reports/stale.json"
    assert manifest["artifact_path"] is None
    assert manifest["artifact_sha256"] is None
    assert manifest["dataset_sha256"] is None
    assert (
        manifest["dataset_sha256_evidence"]
        == "INSUFFICIENT_EVIDENCE_NO_COMPLIANT_DATASET_CAPTURE"
    )
    assert manifest["evaluation_window"] is None
    assert manifest["trade_counts"] is None
    assert manifest["economic_gates"] is None
    assert manifest["intended_source"] == "public_nobitex_ohlcv"
    assert manifest["observed_source"] is None
    assert "source" not in manifest
    assert manifest["champion"] is None
    assert manifest["order_permission"] is False
    assert manifest["trading_authorization"] == "NO-GO"
    assert manifest["private_api_calls"] == 0
    assert manifest["real_order_attempts"] == 0
    assert manifest["ALIX_DRY_RUN"] is True
    assert manifest["ALIX_ALLOW_LIVE_TRADING"] is False
    assert manifest["runner_outcome"] == "failure"


def test_manifest_compliance_failure_with_existing_report_does_not_ingest(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reports = tmp_path / "reports"
    reports.mkdir()
    existing = reports / "m20_cs_global_risk_walk_forward.json"
    existing.write_text(
        json.dumps(
            {
                "status": "COMPLETED",
                "walk_forward": {"start": "2019-01-01", "end": "2025-01-01"},
                "trade_counts": {"trades": 123},
                "economic_gates": {"status": "FAILED"},
            }
        ),
        encoding="utf-8",
    )
    manifest = _run_manifest_step(
        tmp_path,
        monkeypatch,
        compliance_outcome="failure",
        runner_outcome="skipped",
        requested_path="reports/m20_cs_global_risk_walk_forward.json",
        validated_path="",
    )
    assert manifest["status"] == "NOT_EXECUTED"
    assert (
        manifest["requested_output_path"]
        == "reports/m20_cs_global_risk_walk_forward.json"
    )
    assert manifest["artifact_path"] is None
    assert manifest["artifact_sha256"] is None
    assert manifest["dataset_sha256"] is None
    assert manifest["evaluation_window"] is None
    assert manifest["trade_counts"] is None
    assert manifest["economic_gates"] is None
    assert manifest["observed_source"] is None
    despite_validated_path = _run_manifest_step(
        tmp_path,
        monkeypatch,
        compliance_outcome="failure",
        runner_outcome="success",
        requested_path="reports/m20_cs_global_risk_walk_forward.json",
        validated_path="reports/m20_cs_global_risk_walk_forward.json",
    )
    assert despite_validated_path["status"] == "NOT_EXECUTED"
    assert despite_validated_path["artifact_path"] is None
    assert despite_validated_path["artifact_sha256"] is None
    assert despite_validated_path["dataset_sha256"] is None
    assert despite_validated_path["evaluation_window"] is None
    assert despite_validated_path["trade_counts"] is None
    assert despite_validated_path["economic_gates"] is None
    assert despite_validated_path["observed_source"] is None


def test_manifest_ingests_only_validated_new_artifact_on_runner_success(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reports = tmp_path / "reports"
    reports.mkdir()
    fresh = reports / "fresh.json"
    fresh.write_text(
        json.dumps(
            {
                "status": "SYNTHETIC_COMPLETED",
                "walk_forward": {"start": "2025-01-01"},
                "trade_counts": {"trades": 3},
                "economic_gates": {"status": "NOT_EVALUATED"},
                "dataset_sha256": "f" * 64,
            }
        ),
        encoding="utf-8",
    )
    manifest = _run_manifest_step(
        tmp_path,
        monkeypatch,
        compliance_outcome="success",
        runner_outcome="success",
        requested_path="reports/fresh.json",
        validated_path="reports/fresh.json",
    )
    expected_sha = hashlib.sha256(fresh.read_bytes()).hexdigest()
    assert manifest["requested_output_path"] == "reports/fresh.json"
    assert manifest["artifact_path"] == "reports/fresh.json"
    assert manifest["artifact_sha256"] == expected_sha
    assert manifest["dataset_sha256"] is None
    assert manifest["observed_source"] is None
    assert manifest["intended_source"] == "public_nobitex_ohlcv"
    assert manifest["status"] == "SYNTHETIC_COMPLETED"
    assert manifest["evaluation_window"] == {"start": "2025-01-01"}
    assert manifest["trade_counts"] == {"trades": 3}
    assert manifest["economic_gates"] == {"status": "NOT_EVALUATED"}
    assert manifest["compliance_outcome"] == "success"
    assert manifest["runner_outcome"] == "success"


def test_manifest_invalid_json_is_not_ingested(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reports = tmp_path / "reports"
    reports.mkdir()
    artifact = reports / "invalid.json"
    artifact.write_text(
        '{"status": "SYNTHETIC_COMPLETED"',
        encoding="utf-8",
    )
    manifest = _run_manifest_step(
        tmp_path,
        monkeypatch,
        compliance_outcome="success",
        runner_outcome="success",
        requested_path="reports/invalid.json",
        validated_path="reports/invalid.json",
    )
    _assert_manifest_not_executed(manifest)
    assert manifest["requested_output_path"] == "reports/invalid.json"


@pytest.mark.parametrize(
    "payload",
    [
        ["SYNTHETIC_COMPLETED"],
        "SYNTHETIC_COMPLETED",
        42,
        None,
        True,
    ],
)
def test_manifest_non_object_json_is_not_ingested(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    payload: object,
) -> None:
    reports = tmp_path / "reports"
    reports.mkdir()
    artifact = reports / "non_object.json"
    artifact.write_text(json.dumps(payload), encoding="utf-8")
    manifest = _run_manifest_step(
        tmp_path,
        monkeypatch,
        compliance_outcome="success",
        runner_outcome="success",
        requested_path="reports/non_object.json",
        validated_path="reports/non_object.json",
    )
    _assert_manifest_not_executed(manifest)
    assert manifest["requested_output_path"] == "reports/non_object.json"


def test_manifest_rejects_path_traversal_under_reports(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reports = tmp_path / "reports"
    reports.mkdir()
    outside = tmp_path / "outside.json"
    outside.write_text(
        json.dumps({"status": "SYNTHETIC_COMPLETED"}),
        encoding="utf-8",
    )
    manifest = _run_manifest_step(
        tmp_path,
        monkeypatch,
        compliance_outcome="success",
        runner_outcome="success",
        requested_path="reports/../outside.json",
        validated_path="reports/../outside.json",
    )
    _assert_manifest_not_executed(manifest)
    assert manifest["requested_output_path"] == "reports/../outside.json"


def test_manifest_requires_runner_success_and_matching_validated_path(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reports = tmp_path / "reports"
    reports.mkdir()
    payload = {"status": "SYNTHETIC_COMPLETED"}
    (reports / "requested.json").write_text(json.dumps(payload), encoding="utf-8")
    (reports / "other.json").write_text(json.dumps(payload), encoding="utf-8")
    mismatch = _run_manifest_step(
        tmp_path,
        monkeypatch,
        compliance_outcome="success",
        runner_outcome="success",
        requested_path="reports/requested.json",
        validated_path="reports/other.json",
    )
    assert mismatch["artifact_path"] is None
    assert mismatch["artifact_sha256"] is None
    assert mismatch["dataset_sha256"] is None
    assert mismatch["evaluation_window"] is None
    assert mismatch["trade_counts"] is None
    assert mismatch["economic_gates"] is None
    assert mismatch["status"] == "NOT_EXECUTED"
    no_compliance = _run_manifest_step(
        tmp_path,
        monkeypatch,
        compliance_outcome="failure",
        runner_outcome="success",
        requested_path="reports/requested.json",
        validated_path="reports/requested.json",
    )
    assert no_compliance["artifact_sha256"] is None
    assert no_compliance["status"] == "NOT_EXECUTED"
    assert no_compliance["artifact_path"] is None
    assert no_compliance["dataset_sha256"] is None
    assert no_compliance["evaluation_window"] is None
    assert no_compliance["trade_counts"] is None
    assert no_compliance["economic_gates"] is None
    outside = tmp_path / "outside.json"
    outside.write_text(json.dumps(payload), encoding="utf-8")
    invalid_path = _run_manifest_step(
        tmp_path,
        monkeypatch,
        compliance_outcome="success",
        runner_outcome="success",
        requested_path="../outside.json",
        validated_path="../outside.json",
    )
    assert invalid_path["artifact_sha256"] is None
    assert invalid_path["artifact_path"] is None
    assert invalid_path["dataset_sha256"] is None
    assert invalid_path["evaluation_window"] is None
    assert invalid_path["trade_counts"] is None
    assert invalid_path["economic_gates"] is None
    assert invalid_path["status"] == "NOT_EXECUTED"


def test_manifest_runner_success_without_artifact_file_is_not_ingested(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reports = tmp_path / "reports"
    reports.mkdir()
    manifest = _run_manifest_step(
        tmp_path,
        monkeypatch,
        compliance_outcome="success",
        runner_outcome="success",
        requested_path="reports/missing.json",
        validated_path="reports/missing.json",
    )
    assert manifest["status"] == "NOT_EXECUTED"
    assert manifest["requested_output_path"] == "reports/missing.json"
    assert manifest["artifact_path"] is None
    assert manifest["artifact_sha256"] is None
    assert manifest["dataset_sha256"] is None
    assert manifest["evaluation_window"] is None
    assert manifest["trade_counts"] is None
    assert manifest["economic_gates"] is None
    assert manifest["observed_source"] is None


def test_manifest_rejects_symlink_artifact(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reports = tmp_path / "reports"
    reports.mkdir()
    real = reports / "real.json"
    real.write_text(
        json.dumps({"status": "SYNTHETIC_COMPLETED"}),
        encoding="utf-8",
    )
    link = reports / "link.json"
    try:
        link.symlink_to(real)
    except OSError:
        pytest.skip("symlinks are not supported on this platform")
    manifest = _run_manifest_step(
        tmp_path,
        monkeypatch,
        compliance_outcome="success",
        runner_outcome="success",
        requested_path="reports/link.json",
        validated_path="reports/link.json",
    )
    assert manifest["artifact_path"] is None
    assert manifest["artifact_sha256"] is None
    assert manifest["status"] == "NOT_EXECUTED"
    assert manifest["evaluation_window"] is None
    assert manifest["trade_counts"] is None
    assert manifest["economic_gates"] is None
