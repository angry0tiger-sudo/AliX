"""Synthetic-only tests for M13 TTM-R2 forecast conversion and risk geometry."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest

from research.ai_ensemble.ttm_risk import (
    CONTEXT_LENGTH,
    ForecastContextOnlyDataset,
)
from scripts import run_m13_dynamic_risk as m13
from scripts.run_m13_dynamic_risk import (
    BASE_ALLOCATION_FRACTION,
    DYNAMIC_STOP_MULTIPLE,
    EntryParameters,
    ReplayArrays,
    TTMForecast,
    _mark_trade_equity_curve,
    build_ttm_forecast_from_variance,
    calculate_dynamic_position_fraction,
    dynamic_stop_price,
    eligible_ttm_origins,
    ttm_origin_for_4h_signal,
)


def test_ttm_context_length_and_horizon_are_the_registered_hourly_contract() -> None:
    assert CONTEXT_LENGTH == 512
    assert DYNAMIC_STOP_MULTIPLE == pytest.approx(2.0)
    assert BASE_ALLOCATION_FRACTION == pytest.approx(1.0)


def test_context_only_dataset_strips_future_target_values() -> None:
    samples = [
        {
            "past_values": np.asarray([1.0, 2.0]),
            "past_observed_mask": np.asarray([True, True]),
            "future_values": np.asarray([999.0, 1000.0]),
            "future_observed_mask": np.asarray([True, True]),
            "pad_mask": np.asarray([False, False]),
        }
    ]
    dataset = ForecastContextOnlyDataset(samples, [0])
    result = dataset[0]
    assert set(result) == {"past_values", "past_observed_mask"}
    assert "future_values" not in result
    assert "future_observed_mask" not in result


def test_4h_signal_maps_to_final_hourly_return_observation_without_lookahead() -> None:
    assert ttm_origin_for_4h_signal(0) == 2
    assert ttm_origin_for_4h_signal(1) == 6
    assert ttm_origin_for_4h_signal(1590) == 6362


def test_ttm_origins_require_full_context_and_24h_dataset_window() -> None:
    signals = [100, 130, 1590, 7949]
    valid, origins = eligible_ttm_origins(signals, risk_target_rows=31_800)
    assert valid == [130, 1590]
    assert origins == [522, 6362]
    with pytest.raises(ValueError, match="not_increasing"):
        eligible_ttm_origins([1590, 130], risk_target_rows=31_800)


@pytest.mark.parametrize(
    ("target_volatility", "predicted_volatility", "expected_fraction"),
    [
        (0.02, 0.04, 0.50),
        (0.02, 0.02, 1.00),
        (0.04, 0.02, 1.00),
    ],
)
def test_position_size_uses_volatility_ratio_and_never_exceeds_base_allocation(
    target_volatility: float,
    predicted_volatility: float,
    expected_fraction: float,
) -> None:
    fraction, multiplier = calculate_dynamic_position_fraction(
        target_volatility, predicted_volatility
    )
    assert fraction == pytest.approx(expected_fraction)
    assert multiplier == pytest.approx(expected_fraction)
    assert 0.0 < fraction <= BASE_ALLOCATION_FRACTION


def test_position_size_rejects_missing_zero_or_non_finite_volatility() -> None:
    for target, predicted in (
        (0.0, 0.01),
        (0.01, 0.0),
        (float("nan"), 0.01),
        (0.01, float("inf")),
    ):
        with pytest.raises(ValueError, match="volatility_inputs_invalid"):
            calculate_dynamic_position_fraction(target, predicted)


def test_dynamic_stop_uses_two_times_forecast_volatility_in_log_price_space() -> None:
    entry = 100.0
    predicted_volatility = 0.01
    stop = dynamic_stop_price(entry, predicted_volatility)
    assert stop == pytest.approx(entry * np.exp(-0.02))
    assert 0.0 < stop < entry


def test_dynamic_stop_rejects_invalid_forecast() -> None:
    with pytest.raises(ValueError, match="dynamic_stop_inputs_invalid"):
        dynamic_stop_price(100.0, 0.0)


def test_ttm_forecast_builds_target_from_previous_24_hours_only() -> None:
    values = np.full(800, 0.0001, dtype=np.float64)
    origin = 600
    forecast = build_ttm_forecast_from_variance(
        signal_index=149,
        origin_index=origin,
        predicted_variance_24h=0.0004,
        hourly_return_variance=values,
        target_floor_applied_fraction=0.0,
    )
    expected_target_variance = 24 * 0.0001
    assert forecast.target_variance_24h == pytest.approx(expected_target_variance)
    assert forecast.target_volatility_24h == pytest.approx(
        np.sqrt(expected_target_variance)
    )
    assert forecast.predicted_volatility_24h == pytest.approx(0.02)
    assert forecast.position_fraction == pytest.approx(1.0)
    assert forecast.risk_multiplier <= 1.0


def test_ttm_forecast_rejects_future_window_and_invalid_prediction() -> None:
    values = np.full(550, 0.0001, dtype=np.float64)
    with pytest.raises(ValueError, match="forecast_horizon_unavailable"):
        build_ttm_forecast_from_variance(
            signal_index=10,
            origin_index=530,
            predicted_variance_24h=0.0002,
            hourly_return_variance=values,
            target_floor_applied_fraction=0.0,
        )
    with pytest.raises(ValueError, match="forecast_output_invalid"):
        build_ttm_forecast_from_variance(
            signal_index=10,
            origin_index=520,
            predicted_variance_24h=float("nan"),
            hourly_return_variance=values,
            target_floor_applied_fraction=0.0,
        )


def test_ttm_forecast_result_is_an_explicit_risk_only_object() -> None:
    result = TTMForecast(
        signal_index=50,
        origin_index=202,
        predicted_variance_24h=0.0004,
        predicted_volatility_24h=0.02,
        target_variance_24h=0.0001,
        target_volatility_24h=0.01,
        risk_multiplier=0.5,
        position_fraction=0.5,
        target_floor_applied_fraction=0.0,
    )
    assert result.risk_multiplier == pytest.approx(0.5)
    assert result.position_fraction == pytest.approx(0.5)


def test_open_position_mark_to_market_includes_estimated_exit_fee() -> None:
    arrays = ReplayArrays(
        opened=np.asarray([100.0, 100.0, 115.0], dtype=np.float64),
        high=np.asarray([101.0, 111.0, 121.0], dtype=np.float64),
        low=np.asarray([99.0, 99.0, 114.0], dtype=np.float64),
        close=np.asarray([100.0, 110.0, 120.0], dtype=np.float64),
        atr=np.ones(3, dtype=np.float64),
        entry_signals=np.zeros(3, dtype=np.bool_),
        opposite_signals=np.zeros(3, dtype=np.bool_),
        dates=pd.Series(pd.date_range("2022-01-01", periods=3, freq="4h", tz="UTC")),
    )
    entry = EntryParameters(
        signal_index=0,
        entry_index=1,
        entry_price=100.0,
        signal_atr=2.0,
        stop_price=98.0,
        target_price=108.0,
        position_fraction=0.5,
        risk_forecast=None,
    )
    marks = _mark_trade_equity_curve(
        arrays,
        entry,
        exit_index=2,
        exit_price=120.0,
        quantity=5.0,
        cash_after_entry=500.0,
        half_side_cost=0.0025,
    )
    assert marks[0] == pytest.approx(500.0 + 5.0 * 110.0 * 0.9975)
    assert marks[1] == pytest.approx(500.0 + 5.0 * 120.0 * 0.9975)


def test_main_summarizes_baseline_and_dynamic_metrics_for_both_costs(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    report: dict[str, Any] = {
        "trial_id": "M13-TEST",
        "overall_verdict": "NO_GO",
        "scenarios": {
            "50": {
                "baseline_m10_fixed_risk": {
                    "NetPF": 1.12,
                    "MaxDD_pct": 10.1,
                    "Trades": 144,
                    "Stable_Folds": 4,
                    "verdict": "GO",
                },
                "dynamic_risk": {
                    "NetPF": 1.15,
                    "MaxDD_pct": 8.2,
                    "Trades": 140,
                    "Stable_Folds": 4,
                    "verdict": "GO",
                },
                "comparison": {"MaxDD_reduction_pct_points": 1.9},
            },
            "90": {
                "baseline_m10_fixed_risk": {
                    "NetPF": 1.01,
                    "MaxDD_pct": 14.2,
                    "Trades": 130,
                    "Stable_Folds": 3,
                    "verdict": "NO_GO",
                },
                "dynamic_risk": {
                    "NetPF": 1.08,
                    "MaxDD_pct": 11.6,
                    "Trades": 128,
                    "Stable_Folds": 3,
                    "verdict": "NO_GO",
                },
                "comparison": {"MaxDD_reduction_pct_points": 2.6},
            },
        },
        "safety": {"order_permission": False, "trading_authorization": "NO-GO"},
    }

    def fake_load_locked_source_frame() -> tuple[pd.DataFrame, dict[str, Any], str]:
        return pd.DataFrame(), {}, "manifest-sha256"

    def fake_build_report(
        hourly_frame: pd.DataFrame,
        manifest: dict[str, Any],
        data_sha256: str,
        manifest_sha256: str,
    ) -> dict[str, Any]:
        return report

    def fake_write_report(output_path: Path, payload: dict[str, Any]) -> None:
        return None

    monkeypatch.setattr(
        sys, "argv", ["run_m13_dynamic_risk", "--output", "report.json"]
    )
    monkeypatch.setattr(m13, "load_locked_source_frame", fake_load_locked_source_frame)
    monkeypatch.setattr(m13, "build_report", fake_build_report)
    monkeypatch.setattr(m13, "write_report", fake_write_report)

    assert m13.main() == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["scenarios"]["50"]["baseline_m10_fixed_risk"][
        "NetPF"
    ] == pytest.approx(1.12)
    assert summary["scenarios"]["50"]["dynamic_risk"]["MaxDD_pct"] == pytest.approx(8.2)
    assert summary["scenarios"]["90"]["baseline_m10_fixed_risk"]["Trades"] == 130
    assert summary["scenarios"]["90"]["dynamic_risk"]["NetPF"] == pytest.approx(1.08)
