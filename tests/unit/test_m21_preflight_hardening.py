"""Mock-only tests for M21 preflight hardening (no network, no execution)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from risk.m21_data_contracts import (
    ALLOWED_INTRADAY_TIMEFRAMES as CONTRACT_TFS,
    PRE_HACK_DATA_CUTOFF_CEILING_UTC as CONTRACT_CUTOFF,
    Candle,
    canonical_dataset_payload,
    dataset_sha256,
    manifest_matches_dataset,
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


def test_recovery_target_uses_campaign_peak_at_pause_not_anchor() -> None:
    cfg = M21Config()
    campaign_peak_at_pause = 100.0
    pause_anchor_equity = 84.0  # paused after >15% drawdown
    target = recovery_target(campaign_peak_at_pause, cfg)
    assert target == 90.0
    assert pause_anchor_equity * 0.90 == 75.6
    assert pause_anchor_equity < target


def test_recovery_not_satisfied_at_pause_entry() -> None:
    cfg = M21Config()
    snap = M21Snapshot(
        all_time_peak_equity=100.0,
        campaign_peak_equity=100.0,
        campaign_peak_at_pause=100.0,
        pause_anchor_equity=84.0,
        equity=84.0,
        state=M21State.RISK_OFF_PAUSED,
        cooldown_days_remaining=5,
        failed_probe_count=0,
        probe_open=False,
    )
    assert should_pause(84.0, 100.0, cfg) is True
    assert recovery_succeeded(snap, cfg, dual_regime_up_on_confirmation=True) is False
    assert recovery_target(100.0, cfg) == 90.0


def test_pause_anchor_and_campaign_peak_snapshot_are_independent() -> None:
    cfg = M21Config()
    start = M21Snapshot(
        all_time_peak_equity=120.0,
        campaign_peak_equity=100.0,
        campaign_peak_at_pause=None,
        pause_anchor_equity=None,
        equity=84.0,
        state=M21State.NORMAL,
        cooldown_days_remaining=0,
        failed_probe_count=0,
        probe_open=False,
    )
    paused = enter_pause(start, cfg)
    assert paused.campaign_peak_at_pause == 100.0
    assert paused.pause_anchor_equity == 84.0
    assert paused.campaign_peak_at_pause != paused.pause_anchor_equity
    assert paused.all_time_peak_equity == 120.0


def test_all_time_peak_never_decreases_and_not_reset_by_regime_down() -> None:
    cfg = M21Config()
    snap = M21Snapshot(
        all_time_peak_equity=120.0,
        campaign_peak_equity=100.0,
        campaign_peak_at_pause=100.0,
        pause_anchor_equity=84.0,
        equity=70.0,
        state=M21State.RECOVERY_PROBE,
        cooldown_days_remaining=0,
        failed_probe_count=0,
        probe_open=True,
    )
    failed = fail_recovery_probe(snap, cfg)  # regime-down/stop failure path
    assert failed.all_time_peak_equity == 120.0
    assert failed.campaign_peak_equity == 100.0
    assert failed.campaign_peak_at_pause == 100.0
    assert failed.state == M21State.RISK_OFF_PAUSED


def test_campaign_peak_resets_only_on_successful_recovery() -> None:
    cfg = M21Config()
    snap = M21Snapshot(
        all_time_peak_equity=120.0,
        campaign_peak_equity=100.0,
        campaign_peak_at_pause=100.0,
        pause_anchor_equity=84.0,
        equity=91.0,
        state=M21State.RECOVERY_PROBE,
        cooldown_days_remaining=0,
        failed_probe_count=1,
        probe_open=True,
    )
    ok = complete_recovery_success(snap, cfg, dual_regime_up_on_confirmation=True)
    assert ok.state == M21State.NORMAL
    assert ok.campaign_peak_equity == 100.0
    assert ok.campaign_peak_at_pause is None
    assert ok.pause_anchor_equity is None
    assert ok.failed_probe_count == 1  # monotonic: never reset
    assert ok.all_time_peak_equity == 120.0


def test_state_machine_transitions_and_monotonic_fail_count() -> None:
    cfg = M21Config()
    normal = M21Snapshot(120.0, 100.0, None, None, 84.0, M21State.NORMAL, 0, 0, False)
    paused = enter_pause(normal, cfg)
    assert paused.state == M21State.RISK_OFF_PAUSED
    assert paused.cooldown_days_remaining == 5

    blocked = M21Snapshot(
        paused.all_time_peak_equity,
        paused.campaign_peak_equity,
        paused.campaign_peak_at_pause,
        paused.pause_anchor_equity,
        paused.equity,
        paused.state,
        0,
        paused.failed_probe_count,
        paused.probe_open,
    )
    assert (
        can_start_recovery_probe(blocked, dual_regime_up=False, btc_close_above_sma200=True)
        is False
    )
    assert (
        can_start_recovery_probe(blocked, dual_regime_up=True, btc_close_above_sma200=False)
        is False
    )
    assert (
        can_start_recovery_probe(blocked, dual_regime_up=True, btc_close_above_sma200=True)
        is True
    )
    probe = start_recovery_probe(blocked)
    assert probe.state == M21State.RECOVERY_PROBE

    failed1 = fail_recovery_probe(probe, cfg)
    assert failed1.state == M21State.RISK_OFF_PAUSED
    assert failed1.failed_probe_count == 1

    probe2 = start_recovery_probe(
        M21Snapshot(
            failed1.all_time_peak_equity,
            failed1.campaign_peak_equity,
            failed1.campaign_peak_at_pause,
            failed1.pause_anchor_equity,
            failed1.equity,
            failed1.state,
            0,
            failed1.failed_probe_count,
            failed1.probe_open,
        )
    )
    recovered = complete_recovery_success(
        M21Snapshot(
            probe2.all_time_peak_equity,
            probe2.campaign_peak_equity,
            probe2.campaign_peak_at_pause,
            probe2.pause_anchor_equity,
            90.0,
            probe2.state,
            probe2.cooldown_days_remaining,
            probe2.failed_probe_count,
            probe2.probe_open,
        ),
        cfg,
        dual_regime_up_on_confirmation=True,
    )
    assert recovered.state == M21State.NORMAL
    assert recovered.failed_probe_count == 1

    paused_again = enter_pause(
        M21Snapshot(
            recovered.all_time_peak_equity,
            100.0,
            None,
            None,
            84.0,
            recovered.state,
            0,
            recovered.failed_probe_count,
            False,
        ),
        cfg,
    )
    ready = M21Snapshot(
        paused_again.all_time_peak_equity,
        paused_again.campaign_peak_equity,
        paused_again.campaign_peak_at_pause,
        paused_again.pause_anchor_equity,
        paused_again.equity,
        paused_again.state,
        0,
        1,
        False,
    )
    assert can_start_recovery_probe(ready, dual_regime_up=True, btc_close_above_sma200=True)
    probe3 = start_recovery_probe(ready)
    failed2 = fail_recovery_probe(probe3, cfg)
    assert failed2.state == M21State.HALTED
    assert failed2.failed_probe_count == 2


def test_probe_failure_conditions() -> None:
    cfg = M21Config()
    snap = M21Snapshot(100.0, 100.0, 100.0, 84.0, 83.0, M21State.RECOVERY_PROBE, 0, 0, True)
    assert probe_failed(snap, cfg, stop_hit=True, regime_down=False) is True
    assert probe_failed(snap, cfg, stop_hit=False, regime_down=True) is True
    deep = M21Snapshot(100.0, 100.0, 100.0, 84.0, 67.2, M21State.RECOVERY_PROBE, 0, 0, True)
    assert probe_failed(deep, cfg, stop_hit=False, regime_down=False) is True
    ok = M21Snapshot(100.0, 100.0, 100.0, 84.0, 80.0, M21State.RECOVERY_PROBE, 0, 0, True)
    assert probe_failed(ok, cfg, stop_hit=False, regime_down=False) is False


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
    assert stop_fill_price(stop_price=stop_p, bar_open=open_p, bar_low=low_p) == expected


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
            "2025-06-17T23:59:59Z",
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
            "2025-06-17T23:59:59Z",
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


def test_candle_validation_rejects_d_w_future_incomplete_duplicate_missing() -> None:
    with pytest.raises(ValueError, match="timeframe_not_allowed"):
        validate_timeframe("D")
    with pytest.raises(ValueError, match="timeframe_not_allowed"):
        validate_timeframe("W")
    with pytest.raises(ValueError, match="cutoff_exceeds_pre_hack_ceiling"):
        validate_cutoff_not_after_pre_hack("2026-02-28T23:59:59Z")

    base = datetime(2025, 6, 1, 0, 0, tzinfo=UTC)
    good = [
        Candle(base, 1, 2, 0.5, 1.5, 10),
        Candle(base.replace(hour=1), 1.5, 2, 1, 1.8, 11),
    ]
    validate_candles(good, timeframe="1h", data_cutoff_utc="2025-06-17T23:59:59Z")

    with pytest.raises(ValueError, match="candle_after_cutoff"):
        validate_candles(
            [Candle(datetime(2025, 6, 18, 0, 0, tzinfo=UTC), 1, 1, 1, 1, 1)],
            timeframe="1h",
            data_cutoff_utc="2025-06-17T23:59:59Z",
        )
    with pytest.raises(ValueError, match="incomplete_candle"):
        validate_candles(
            [Candle(base, 1, 1, 1, 1, 1, is_complete=False)],
            timeframe="1h",
            data_cutoff_utc="2025-06-17T23:59:59Z",
        )
    with pytest.raises(ValueError, match="duplicate_candle"):
        validate_candles([good[0], good[0]], timeframe="1h", data_cutoff_utc="2025-06-17T23:59:59Z")
    with pytest.raises(ValueError, match="missing_interval"):
        validate_candles(
            [good[0], Candle(base.replace(hour=2), 1, 1, 1, 1, 1)],
            timeframe="1h",
            data_cutoff_utc="2025-06-17T23:59:59Z",
        )
    with pytest.raises(ValueError, match="non_monotonic_timestamp"):
        validate_candles([good[1], good[0]], timeframe="1h", data_cutoff_utc="2025-06-17T23:59:59Z")


def test_manifest_dataset_sha256_contract() -> None:
    payload = {"symbol": "BTCUSDT", "timeframe": "1h", "candles": [[1, 2, 3]]}
    sha = dataset_sha256(payload)
    manifest = {"dataset_sha256": sha}
    assert manifest_matches_dataset(manifest, payload) is True
    assert manifest_matches_dataset({"dataset_sha256": "x"}, payload) is False


def test_contract_constants() -> None:
    assert PRE_HACK_DATA_CUTOFF_CEILING_UTC == "2025-06-17T23:59:59Z"
    assert CONTRACT_CUTOFF == PRE_HACK_DATA_CUTOFF_CEILING_UTC
    assert set(ALLOWED_INTRADAY_TIMEFRAMES.keys()) == {"15m", "30m", "1h", "4h"}
    assert ALLOWED_INTRADAY_TIMEFRAMES == CONTRACT_TFS
    assert (50.0, 10.0) in ALLOWED_COST_SCENARIOS
    assert (90.0, 10.0) in ALLOWED_COST_SCENARIOS


def test_workflow_and_runner_contract_files_present() -> None:
    wf = Path(".github/workflows/research-walk-forward.yml").read_text(encoding="utf-8")
    assert 'PRE_HACK_DATA_CUTOFF_UTC: "2025-06-17T23:59:59Z"' in wf
    assert "intraday_timeframe:" in wf
    assert "scripts.run_m21_recovery_research" in wf
    assert "workflow_dispatch" in wf
    assert "--intraday-timeframe" in wf
    assert "--data-cutoff-utc" in wf
    assert "--fee-bps" in wf
    assert "--slippage-bps" in wf
    assert "dataset_sha256" in wf
    assert "D/W forbidden" in wf
    ci = Path(".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "dependency-audit:" in ci
    assert "pip-audit -r requirements.lock" in ci
    assert "--ignore-vuln" not in ci
    assert "Unit tests and coverage (mock-only)" in ci
    assert "unit-tests-coverage:" in ci
    # CI runs on push (including research branches) + PR + workflow_dispatch; no branch allowlist.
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
            "2025-06-17T23:59:59Z",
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
    bad = M21Snapshot(100.0, 100.0, None, None, 84.0, M21State.RISK_OFF_PAUSED, 0, 0, False)
    with pytest.raises(ValueError, match="probe_requires_pause_references"):
        start_recovery_probe(bad)
    normal = M21Snapshot(100.0, 100.0, 100.0, 84.0, 84.0, M21State.NORMAL, 0, 0, False)
    with pytest.raises(ValueError, match="probe_requires_paused_state"):
        start_recovery_probe(normal)
    not_recovered = M21Snapshot(
        100.0, 100.0, 100.0, 84.0, 84.0, M21State.RECOVERY_PROBE, 0, 0, True
    )
    with pytest.raises(ValueError, match="recovery_target_not_met"):
        complete_recovery_success(not_recovered, cfg, dual_regime_up_on_confirmation=True)
    with pytest.raises(ValueError, match="recovery_requires_active_probe"):
        complete_recovery_success(normal, cfg, dual_regime_up_on_confirmation=True)
    with pytest.raises(ValueError, match="probe_failure_requires_active_probe"):
        fail_recovery_probe(normal, cfg)


def test_recovery_success_requires_confirmation_and_active_probe() -> None:
    cfg = M21Config()
    probe = M21Snapshot(100.0, 100.0, 100.0, 84.0, 91.0, M21State.RECOVERY_PROBE, 0, 0, True)
    assert recovery_succeeded(probe, cfg, dual_regime_up_on_confirmation=False) is False
    with pytest.raises(ValueError, match="recovery_target_not_met"):
        complete_recovery_success(probe, cfg, dual_regime_up_on_confirmation=False)
    not_probe = M21Snapshot(100.0, 100.0, 100.0, 84.0, 91.0, M21State.RISK_OFF_PAUSED, 0, 0, False)
    assert recovery_succeeded(not_probe, cfg, dual_regime_up_on_confirmation=True) is False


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
    outcome = resolve_stop_vs_regime_down(stop_triggered=decision.triggered, regime_down_at_close=True)
    assert outcome["stop_executed_intraday"] is True
    assert outcome["flatten_remaining_at_close"] is False
    assert outcome["same_day_reentry_allowed"] is False

    # regime down only at close, no stop
    no_stop = evaluate_intraday_stop(stop_price=80.0, bars=bars)
    assert no_stop.triggered is False
    outcome2 = resolve_stop_vs_regime_down(stop_triggered=False, regime_down_at_close=True)
    assert outcome2["flatten_remaining_at_close"] is True
    assert outcome2["same_day_reentry_allowed"] is True


def test_intraday_bars_must_be_time_ordered() -> None:
    bars = [IntradayBar(60, 1, 1, 1, 1), IntradayBar(60, 1, 1, 1, 1)]
    with pytest.raises(ValueError, match="intraday_bars_not_monotonic"):
        evaluate_intraday_stop(stop_price=0.5, bars=bars)


def test_data_contract_timezone_alignment_ohlcv_and_output_path() -> None:
    with pytest.raises(ValueError, match="timezone_required"):
        validate_candles(
            [Candle(datetime(2025, 6, 1, 0, 0), 1, 2, 0.5, 1.5, 10)],  # naive
            timeframe="1h",
            data_cutoff_utc="2025-06-17T23:59:59Z",
        )

    base = datetime(2025, 6, 1, 0, 5, tzinfo=UTC)  # not aligned
    with pytest.raises(ValueError, match="timestamp_not_aligned_to_timeframe"):
        validate_candles([Candle(base, 1, 2, 0.5, 1.5, 10)], timeframe="1h", data_cutoff_utc="2025-06-17T23:59:59Z")

    aligned = datetime(2025, 6, 1, 0, 0, tzinfo=UTC)
    with pytest.raises(ValueError, match="invalid_ohlc"):
        validate_candles([Candle(aligned, 2, 1, 0.5, 1.5, 10)], timeframe="1h", data_cutoff_utc="2025-06-17T23:59:59Z")
    with pytest.raises(ValueError, match="invalid_volume"):
        validate_candles([Candle(aligned, 1, 2, 0.5, 1.5, -1)], timeframe="1h", data_cutoff_utc="2025-06-17T23:59:59Z")
    with pytest.raises(ValueError, match="invalid_price_open"):
        validate_candles([Candle(aligned, float("nan"), 2, 0.5, 1.5, 1)], timeframe="1h", data_cutoff_utc="2025-06-17T23:59:59Z")

    # close time after cutoff (candle starts before cutoff but ends after)
    late_start = datetime(2025, 6, 17, 23, 30, tzinfo=UTC)
    with pytest.raises(ValueError, match="candle_close_after_cutoff"):
        validate_candles([Candle(late_start, 1, 2, 0.5, 1.5, 1)], timeframe="1h", data_cutoff_utc="2025-06-17T23:59:59Z")

    assert validate_output_path("reports/m21.json") == "reports/m21.json"
    with pytest.raises(ValueError, match="output_path_must_be_under_reports"):
        validate_output_path("tmp/m21.json")
    with pytest.raises(ValueError, match="output_path_not_allowed"):
        validate_output_path("../reports/m21.json")
    with pytest.raises(ValueError, match="output_path_not_allowed"):
        validate_output_path("/tmp/m21.json")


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
