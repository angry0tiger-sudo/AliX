"""Offline M13 replay: M10 Donchian entries with zero-shot TTM-R2 dynamic risk."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from dataclasses import dataclass
from importlib import import_module
from importlib.metadata import version as distribution_version
from pathlib import Path
from typing import Any, cast

import numpy as np
import pandas as pd
from numpy.typing import NDArray

from research.ai_ensemble.ttm_risk import (
    CONTEXT_LENGTH,
    PREDICTION_HORIZON,
    prepare_risk_target,
)
from scripts.run_m10_donchian_regime import (
    add_donchian_atr_indicators,
    resample_hourly_to_4h,
    resolve_intrabar_exit,
)

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config/m13/dynamic_risk_sizing_preregistration.json"
DATA_PATH = ROOT / "data/nobitex/prehack/nobitex-btcusdt-1h.csv"
MANIFEST_PATH = ROOT / "data/nobitex/prehack/nobitex-btcusdt-1h.manifest.json"

TRIAL_ID = "M13-DYNAMIC-RISK-TTM-R2-DONCHIAN-BTCUSDT-4H-01"
GRANITE_TSFM_SOURCE_COMMIT = "5991892635904a1ef01d19dd63375fa577524c05"
GRANITE_TSFM_TORCH_METADATA_REQUIREMENT = "torch>=2.15,<2.16"
EXPECTED_CONFIG_SHA256 = (
    "d06a1ed71d7f4043b88cba4869dd2ff1fdaa2d8215d1ef946b92db0324a71667"
)
EXPECTED_DATA_SHA256 = (
    "0aa13607d1da68c4720919f233635bb33d34048e5bd67d3ecc2ce9bb7c2b462e"
)
EXPECTED_MANIFEST_SHA256 = (
    "b50fea25f30d282c2eafcb262751367e11d6490eda0d463de5926b660eaf1a26"
)
EXPECTED_SOURCE_ROWS = 31_801
EXPECTED_4H_ROWS = 7_950
EXPECTED_SOURCE_START = "2021-10-31T20:30:00Z"
EXPECTED_SOURCE_END = "2025-06-17T20:30:00Z"

AGGREGATION_HOURS = 4
WARMUP_FRACTION = 0.20
FOLD_COUNT = 4
BASE_ALLOCATION_FRACTION = 1.0
DYNAMIC_STOP_MULTIPLE = 2.0
STATIC_STOP_ATR_MULTIPLE = 2.0
TARGET_ATR_MULTIPLE = 4.0
INITIAL_EQUITY_USDT = 1_000.0
COST_SCENARIOS_BPS = (50.0, 90.0)
NET_PF_MINIMUM = 1.10
TRADES_MINIMUM = 100
MAX_DRAWDOWN_PERCENT_MAXIMUM = 15.0
STABLE_FOLD_MINIMUM_TRADES = 20
OHLCV_COLUMNS = ["date", "open", "high", "low", "close", "volume"]


@dataclass(frozen=True)
class TTMForecast:
    signal_index: int
    origin_index: int
    predicted_variance_24h: float
    predicted_volatility_24h: float
    target_variance_24h: float
    target_volatility_24h: float
    risk_multiplier: float
    position_fraction: float
    target_floor_applied_fraction: float


@dataclass(frozen=True)
class EntryParameters:
    signal_index: int
    entry_index: int
    entry_price: float
    signal_atr: float
    stop_price: float
    target_price: float
    position_fraction: float
    risk_forecast: TTMForecast | None


@dataclass(frozen=True)
class ReplayArrays:
    opened: NDArray[np.float64]
    high: NDArray[np.float64]
    low: NDArray[np.float64]
    close: NDArray[np.float64]
    atr: NDArray[np.float64]
    entry_signals: NDArray[np.bool_]
    opposite_signals: NDArray[np.bool_]
    dates: pd.Series


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _read_json_object(path: Path, error_code: str) -> dict[str, Any]:
    raw: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise RuntimeError(error_code)
    return raw


def _validate_safety_contract(config: dict[str, Any]) -> None:
    safety = config.get("scope_and_safety")
    if not isinstance(safety, dict):
        raise RuntimeError("m13_safety_contract_missing")
    expected: dict[str, Any] = {
        "new_capture": False,
        "paid_services_or_data": False,
        "network_market_data_fetch_during_evaluation": False,
        "public_frozen_model_checkpoint_download": True,
        "private_api_calls": 0,
        "paper_orders": 0,
        "real_order_attempts": 0,
        "holdout_access": False,
        "posthack_access": False,
        "Champion": None,
        "order_permission": False,
        "trading_authorization": "NO-GO",
        "main_branch_modification": False,
    }
    invalid = [key for key, value in expected.items() if safety.get(key) != value]
    if invalid:
        raise RuntimeError("m13_safety_contract_invalid:" + ",".join(invalid))


def _validate_source_manifest(manifest: dict[str, Any]) -> None:
    expected: dict[str, Any] = {
        "dataset_window": "PRE_HACK_NOBITEX_ONLY",
        "source_policy": "NOBITEX_ONLY_NO_BACKFILL",
        "csv_sha256": EXPECTED_DATA_SHA256,
        "row_count": EXPECTED_SOURCE_ROWS,
        "missing_intervals": 0,
        "public_api_only": True,
        "private_api_calls": 0,
        "exchange_calls": 0,
        "real_order_attempts": 0,
        "trading_authorization": "NO-GO",
        "start_utc": EXPECTED_SOURCE_START,
        "end_utc": EXPECTED_SOURCE_END,
    }
    invalid = [key for key, value in expected.items() if manifest.get(key) != value]
    if invalid:
        raise RuntimeError("m13_source_manifest_contract_invalid:" + ",".join(invalid))


def _verify_locked_inputs() -> tuple[dict[str, Any], str, str]:
    config_bytes = CONFIG_PATH.read_bytes()
    config_sha256 = _sha256_bytes(config_bytes)
    if config_sha256 != EXPECTED_CONFIG_SHA256:
        raise RuntimeError("m13_preregistration_sha256_mismatch")
    config = _read_json_object(CONFIG_PATH, "m13_preregistration_not_object")
    if config.get("trial_id") != TRIAL_ID or config.get("status") != (
        "LOCKED_PREREGISTERED_NOT_YET_EVALUATED"
    ):
        raise RuntimeError("m13_preregistration_identity_or_status_invalid")
    _validate_safety_contract(config)

    data_sha256 = _sha256_bytes(DATA_PATH.read_bytes())
    if data_sha256 != EXPECTED_DATA_SHA256:
        raise RuntimeError("m13_source_csv_sha256_mismatch")
    manifest_bytes = MANIFEST_PATH.read_bytes()
    manifest_sha256 = _sha256_bytes(manifest_bytes)
    if manifest_sha256 != EXPECTED_MANIFEST_SHA256:
        raise RuntimeError("m13_source_manifest_sha256_mismatch")
    manifest = _read_json_object(MANIFEST_PATH, "m13_source_manifest_not_object")
    _validate_source_manifest(manifest)
    return config, config_sha256, manifest_sha256


def _validate_hourly_source(frame: pd.DataFrame) -> pd.Series:
    if list(frame.columns) != OHLCV_COLUMNS or len(frame) != EXPECTED_SOURCE_ROWS:
        raise RuntimeError("m13_source_schema_or_row_count_invalid")
    timestamps = pd.to_datetime(frame["date"], utc=True, errors="raise")
    if timestamps.isna().any() or timestamps.duplicated().any():
        raise RuntimeError("m13_source_timestamps_invalid")
    if not bool((timestamps.diff().dropna() == pd.Timedelta(hours=1)).all()):
        raise RuntimeError("m13_source_hourly_grid_invalid")
    start_text = timestamps.iloc[0].isoformat().replace("+00:00", "Z")
    end_text = timestamps.iloc[-1].isoformat().replace("+00:00", "Z")
    if start_text != EXPECTED_SOURCE_START or end_text != EXPECTED_SOURCE_END:
        raise RuntimeError("m13_source_timestamp_bounds_mismatch")
    return timestamps


def _validate_hourly_prices(frame: pd.DataFrame) -> None:
    for column in ("open", "high", "low", "close", "volume"):
        frame[column] = pd.to_numeric(frame[column], errors="raise")
    values = frame[["open", "high", "low", "close", "volume"]].to_numpy(
        dtype=np.float64
    )
    if not np.isfinite(values).all():
        raise RuntimeError("m13_source_contains_non_finite_values")
    if np.any(values[:, :4] <= 0.0) or np.any(values[:, 4] < 0.0):
        raise RuntimeError("m13_source_values_out_of_range")
    opened, high, low, close = values[:, :4].T
    if (
        np.any(high < np.maximum(opened, close))
        or np.any(low > np.minimum(opened, close))
        or np.any(high < low)
    ):
        raise RuntimeError("m13_source_ohlc_invariant_failed")


def load_locked_source_frame() -> tuple[pd.DataFrame, dict[str, Any], str]:
    _, _, manifest_sha256 = _verify_locked_inputs()
    hourly = pd.read_csv(DATA_PATH)
    hourly["date"] = _validate_hourly_source(hourly)
    _validate_hourly_prices(hourly)
    manifest = _read_json_object(MANIFEST_PATH, "m13_source_manifest_not_object")
    return hourly.reset_index(drop=True), manifest, manifest_sha256


def _warmup_end(row_count: int) -> int:
    return int(np.floor(row_count * WARMUP_FRACTION))


def _fold_bounds(row_count: int) -> list[tuple[int, int]]:
    if row_count < FOLD_COUNT * 20:
        raise ValueError("m13_history_too_short_for_walk_forward")
    warmup_end = _warmup_end(row_count)
    boundaries = np.linspace(warmup_end, row_count, FOLD_COUNT + 1, dtype=np.int64)
    folds = [
        (int(boundaries[index]), int(boundaries[index + 1]))
        for index in range(FOLD_COUNT)
    ]
    if any(start >= end for start, end in folds):
        raise ValueError("m13_empty_walk_forward_fold")
    return folds


def _oos_entry_signal_indices(data: pd.DataFrame) -> list[int]:
    bounds = _fold_bounds(len(data))
    signals = data["entry_signal"].to_numpy(dtype=np.bool_)
    indices: list[int] = []
    for start_index, end_index in bounds:
        indices.extend(
            index for index in range(start_index, end_index - 1) if bool(signals[index])
        )
    return indices


def ttm_origin_for_4h_signal(signal_index: int) -> int:
    if signal_index < 0:
        raise ValueError("m13_signal_index_invalid")
    return signal_index * AGGREGATION_HOURS + AGGREGATION_HOURS - 2


def eligible_ttm_origins(
    signal_indices: list[int], risk_target_rows: int
) -> tuple[list[int], list[int]]:
    valid_signals: list[int] = []
    origins: list[int] = []
    for signal_index in signal_indices:
        origin = ttm_origin_for_4h_signal(signal_index)
        if (
            origin >= CONTEXT_LENGTH - 1
            and origin + PREDICTION_HORIZON < risk_target_rows
        ):
            valid_signals.append(signal_index)
            origins.append(origin)
    if any(right <= left for left, right in zip(origins, origins[1:])):
        raise ValueError("m13_ttm_forecast_origins_not_increasing")
    return valid_signals, origins


def calculate_dynamic_position_fraction(
    target_volatility_24h: float,
    predicted_volatility_24h: float,
    base_allocation_fraction: float = BASE_ALLOCATION_FRACTION,
) -> tuple[float, float]:
    if (
        not np.isfinite(target_volatility_24h)
        or not np.isfinite(predicted_volatility_24h)
        or target_volatility_24h <= 0.0
        or predicted_volatility_24h <= 0.0
    ):
        raise ValueError("m13_volatility_inputs_invalid")
    if (
        not np.isfinite(base_allocation_fraction)
        or not 0.0 < base_allocation_fraction <= 1.0
    ):
        raise ValueError("m13_base_allocation_out_of_range")
    multiplier = min(1.0, target_volatility_24h / predicted_volatility_24h)
    fraction = base_allocation_fraction * multiplier
    if not np.isfinite(fraction) or not 0.0 < fraction <= 1.0:
        raise ValueError("m13_position_fraction_out_of_range")
    return float(fraction), float(multiplier)


def dynamic_stop_price(entry_price: float, predicted_volatility_24h: float) -> float:
    if (
        not np.isfinite(entry_price)
        or not np.isfinite(predicted_volatility_24h)
        or entry_price <= 0.0
        or predicted_volatility_24h <= 0.0
    ):
        raise ValueError("m13_dynamic_stop_inputs_invalid")
    stop = entry_price * math.exp(-DYNAMIC_STOP_MULTIPLE * predicted_volatility_24h)
    if not np.isfinite(stop) or not 0.0 < stop < entry_price:
        raise ValueError("m13_dynamic_stop_price_invalid")
    return float(stop)


def build_ttm_forecast_from_variance(
    *,
    signal_index: int,
    origin_index: int,
    predicted_variance_24h: float,
    hourly_return_variance: NDArray[np.float64],
    target_floor_applied_fraction: float,
) -> TTMForecast:
    if origin_index < CONTEXT_LENGTH - 1:
        raise ValueError("m13_ttm_context_too_short")
    if origin_index + PREDICTION_HORIZON >= len(hourly_return_variance):
        raise ValueError("m13_ttm_forecast_horizon_unavailable")
    if (
        not np.isfinite(predicted_variance_24h)
        or predicted_variance_24h <= 0.0
        or not np.isfinite(target_floor_applied_fraction)
        or not 0.0 <= target_floor_applied_fraction <= 1.0
    ):
        raise ValueError("m13_ttm_forecast_output_invalid")
    target_slice = hourly_return_variance[
        origin_index - PREDICTION_HORIZON + 1 : origin_index + 1
    ]
    if (
        target_slice.shape != (PREDICTION_HORIZON,)
        or not np.isfinite(target_slice).all()
    ):
        raise ValueError("m13_target_volatility_window_invalid")
    target_variance = float(np.sum(target_slice))
    if target_variance <= 0.0:
        raise ValueError("m13_target_volatility_not_positive")
    predicted_volatility = float(math.sqrt(predicted_variance_24h))
    target_volatility = float(math.sqrt(target_variance))
    position_fraction, multiplier = calculate_dynamic_position_fraction(
        target_volatility, predicted_volatility
    )
    return TTMForecast(
        signal_index=signal_index,
        origin_index=origin_index,
        predicted_variance_24h=float(predicted_variance_24h),
        predicted_volatility_24h=predicted_volatility,
        target_variance_24h=target_variance,
        target_volatility_24h=target_volatility,
        risk_multiplier=multiplier,
        position_fraction=position_fraction,
        target_floor_applied_fraction=float(target_floor_applied_fraction),
    )


def build_ttm_risk_forecasts(
    hourly_frame: pd.DataFrame, four_hour_frame: pd.DataFrame
) -> tuple[dict[int, TTMForecast], dict[str, Any]]:
    risk_frame = prepare_risk_target(hourly_frame[["date", "close"]])
    signal_indices = _oos_entry_signal_indices(
        add_donchian_atr_indicators(four_hour_frame)
    )
    valid_signals, origins = eligible_ttm_origins(signal_indices, len(risk_frame))
    if not valid_signals:
        raise RuntimeError("m13_no_eligible_ttm_forecast_origins")

    warmup_bars = _warmup_end(len(four_hour_frame))
    training_rows = warmup_bars * AGGREGATION_HOURS - 1
    expected_training_rows = 6_359
    if training_rows != expected_training_rows:
        raise RuntimeError("m13_ttm_warmup_training_rows_mismatch")

    ttm_runner = import_module("scripts.run_ttm_r2_risk_research")
    runtime = ttm_runner._build_inference_runtime(risk_frame, training_rows)
    prediction_array = ttm_runner._predict_context_only(
        runtime["model"], runtime["dataset"], origins
    )
    forecast_variances, _, floor_fraction = ttm_runner._inverse_forecast_variance(
        prediction_array,
        runtime["preprocessor"],
        len(origins),
        float(runtime["minimum_log1p_variance_target"]),
    )
    hourly_variance = risk_frame["return_variance"].to_numpy(dtype=np.float64)
    forecasts: dict[int, TTMForecast] = {}
    for signal_index, origin, variance, floor_value in zip(
        valid_signals, origins, forecast_variances, floor_fraction, strict=True
    ):
        forecasts[signal_index] = build_ttm_forecast_from_variance(
            signal_index=signal_index,
            origin_index=origin,
            predicted_variance_24h=float(variance),
            hourly_return_variance=hourly_variance,
            target_floor_applied_fraction=float(floor_value),
        )
    forecast_multipliers = np.asarray(
        [item.risk_multiplier for item in forecasts.values()], dtype=np.float64
    )
    predicted_volatilities = np.asarray(
        [item.predicted_volatility_24h for item in forecasts.values()],
        dtype=np.float64,
    )
    target_volatilities = np.asarray(
        [item.target_volatility_24h for item in forecasts.values()],
        dtype=np.float64,
    )
    floor_fractions = np.asarray(
        [item.target_floor_applied_fraction for item in forecasts.values()],
        dtype=np.float64,
    )
    metadata: dict[str, Any] = {
        "model_id": "ibm-granite/granite-timeseries-ttm-r2",
        "immutable_revision": str(runtime["model_revision"]),
        "weights_sha256": str(runtime["weights_sha256"]),
        "mode": "ZERO_SHOT_FROZEN_WEIGHTS",
        "runtime": {
            "torch_version": str(import_module("torch").__version__),
            "granite_tsfm_version": distribution_version("granite-tsfm"),
            "granite_tsfm_source_commit": GRANITE_TSFM_SOURCE_COMMIT,
            "granite_tsfm_torch_metadata_requirement": GRANITE_TSFM_TORCH_METADATA_REQUIREMENT,
            "granite_tsfm_patched_pyproject_sha256": os.environ.get(
                "M13_GRANITE_TSFm_PYPROJECT_SHA256"
            ),
            "filelock_version": distribution_version("filelock"),
            "setuptools_version": distribution_version("setuptools"),
        },
        "fine_tuned_on_nobitex": False,
        "context_length_hours": CONTEXT_LENGTH,
        "prediction_horizon_hours": PREDICTION_HORIZON,
        "forecast_count": len(forecasts),
        "eligible_signal_count": len(signal_indices),
        "skipped_forecast_count": len(signal_indices) - len(forecasts),
        "preprocessor_fit_rows": training_rows,
        "minimum_log1p_variance_target": float(
            runtime["minimum_log1p_variance_target"]
        ),
        "median_predicted_volatility_24h": float(np.median(predicted_volatilities)),
        "median_target_volatility_24h": float(np.median(target_volatilities)),
        "median_position_multiplier": float(np.median(forecast_multipliers)),
        "scaled_down_fraction": float(np.mean(forecast_multipliers < 1.0)),
        "target_floor_applied_mean_fraction": float(np.mean(floor_fractions)),
        "position_multiplier_maximum": float(np.max(forecast_multipliers)),
        "position_multiplier_minimum": float(np.min(forecast_multipliers)),
    }
    return forecasts, metadata


def _build_replay_arrays(data: pd.DataFrame) -> ReplayArrays:
    return ReplayArrays(
        opened=data["open"].to_numpy(dtype=np.float64),
        high=data["high"].to_numpy(dtype=np.float64),
        low=data["low"].to_numpy(dtype=np.float64),
        close=data["close"].to_numpy(dtype=np.float64),
        atr=data["atr_14"].to_numpy(dtype=np.float64),
        entry_signals=data["entry_signal"].to_numpy(dtype=np.bool_),
        opposite_signals=data["opposite_breakout"].to_numpy(dtype=np.bool_),
        dates=pd.to_datetime(data["date"], utc=True),
    )


def _entry_risk_geometry(
    entry_price: float,
    signal_atr: float,
    *,
    dynamic: bool,
    forecast: TTMForecast | None,
) -> tuple[float, float, float] | None:
    if dynamic and forecast is None:
        return None
    if dynamic and forecast is not None:
        stop_price = dynamic_stop_price(entry_price, forecast.predicted_volatility_24h)
        position_fraction = forecast.position_fraction
    else:
        stop_price = entry_price - STATIC_STOP_ATR_MULTIPLE * signal_atr
        position_fraction = BASE_ALLOCATION_FRACTION
    target_price = entry_price + TARGET_ATR_MULTIPLE * signal_atr
    valid_stop = np.isfinite(stop_price) and 0.0 < stop_price < entry_price
    valid_target = np.isfinite(target_price) and target_price > entry_price
    valid_fraction = 0.0 < position_fraction <= 1.0
    if not (valid_stop and valid_target and valid_fraction):
        return None
    return float(stop_price), float(target_price), float(position_fraction)


def _entry_parameters(
    arrays: ReplayArrays,
    signal_index: int,
    end_index: int,
    *,
    dynamic: bool,
    forecasts: dict[int, TTMForecast],
) -> EntryParameters | None:
    if signal_index + 1 >= end_index:
        return None
    signal_atr = float(arrays.atr[signal_index])
    entry_index = signal_index + 1
    entry_price = float(arrays.opened[entry_index])
    if (
        not np.isfinite(signal_atr)
        or signal_atr <= 0.0
        or not np.isfinite(entry_price)
        or entry_price <= 0.0
    ):
        return None
    forecast = forecasts.get(signal_index) if dynamic else None
    geometry = _entry_risk_geometry(
        entry_price, signal_atr, dynamic=dynamic, forecast=forecast
    )
    if geometry is None:
        return None
    stop_price, target_price, position_fraction = geometry
    return EntryParameters(
        signal_index=signal_index,
        entry_index=entry_index,
        entry_price=entry_price,
        signal_atr=signal_atr,
        stop_price=stop_price,
        target_price=target_price,
        position_fraction=position_fraction,
        risk_forecast=forecast,
    )


def _find_trade_exit(
    arrays: ReplayArrays, entry: EntryParameters, end_index: int
) -> tuple[int, float, str]:
    final_index = end_index - 1
    for bar_index in range(entry.entry_index, end_index):
        barrier_exit = resolve_intrabar_exit(
            float(arrays.opened[bar_index]),
            float(arrays.high[bar_index]),
            float(arrays.low[bar_index]),
            entry.stop_price,
            entry.target_price,
        )
        if barrier_exit is not None:
            return bar_index, barrier_exit[0], barrier_exit[1]
        if bool(arrays.opposite_signals[bar_index]):
            if bar_index + 1 < end_index:
                return (
                    bar_index + 1,
                    float(arrays.opened[bar_index + 1]),
                    "donchian_10_exit_next_open",
                )
            return (
                bar_index,
                float(arrays.close[bar_index]),
                "donchian_10_exit_fold_close",
            )
    return final_index, float(arrays.close[final_index]), "fold_end_liquidation"


def _mark_trade_equity_curve(
    arrays: ReplayArrays,
    entry: EntryParameters,
    exit_index: int,
    exit_price: float,
    quantity: float,
    cash_after_entry: float,
    half_side_cost: float,
) -> list[float]:
    marked_values: list[float] = []
    for mark_index in range(entry.entry_index, exit_index + 1):
        if mark_index == exit_index:
            marked_equity = cash_after_entry + quantity * exit_price * (
                1.0 - half_side_cost
            )
        else:
            marked_equity = cash_after_entry + quantity * float(
                arrays.close[mark_index]
            ) * (1.0 - half_side_cost)
        if not np.isfinite(marked_equity) or marked_equity <= 0.0:
            raise RuntimeError("m13_mark_to_market_equity_invalid")
        marked_values.append(float(marked_equity))
    return marked_values


def _build_trade_record(
    arrays: ReplayArrays,
    entry: EntryParameters,
    exit_index: int,
    exit_price: float,
    exit_reason: str,
    round_trip_cost_bps: float,
    equity_before_entry: float,
    ending_equity: float,
    fold_id: str,
) -> dict[str, Any]:
    net_pnl = ending_equity - equity_before_entry
    forecast = entry.risk_forecast
    return {
        "fold_id": fold_id,
        "signal_bar_close_utc": arrays.dates.iloc[entry.signal_index].isoformat(),
        "entry_bar_close_utc": arrays.dates.iloc[entry.entry_index].isoformat(),
        "entry_price": entry.entry_price,
        "exit_bar_close_utc": arrays.dates.iloc[exit_index].isoformat(),
        "exit_price": exit_price,
        "atr14_at_signal": entry.signal_atr,
        "stop_price": entry.stop_price,
        "target_price": entry.target_price,
        "position_fraction": entry.position_fraction,
        "risk_multiplier": (forecast.risk_multiplier if forecast is not None else 1.0),
        "predicted_volatility_24h": (
            forecast.predicted_volatility_24h if forecast is not None else None
        ),
        "target_volatility_24h": (
            forecast.target_volatility_24h if forecast is not None else None
        ),
        "ttm_forecast_origin_index": (
            forecast.origin_index if forecast is not None else None
        ),
        "exit_reason": exit_reason,
        "round_trip_cost_bps": round_trip_cost_bps,
        "net_pnl_usdt": float(net_pnl),
        "net_return": float(net_pnl / equity_before_entry),
    }


def _simulate_one_trade(
    arrays: ReplayArrays,
    *,
    fold_id: str,
    entry: EntryParameters,
    end_index: int,
    round_trip_cost_bps: float,
    half_side_cost: float,
    equity_before_entry: float,
) -> tuple[dict[str, Any], int, list[float], float]:
    allocation = equity_before_entry * entry.position_fraction
    quantity = allocation / (entry.entry_price * (1.0 + half_side_cost))
    cash_after_entry = equity_before_entry - allocation
    exit_index, exit_price, exit_reason = _find_trade_exit(arrays, entry, end_index)
    marked_values = _mark_trade_equity_curve(
        arrays,
        entry,
        exit_index,
        exit_price,
        quantity,
        cash_after_entry,
        half_side_cost,
    )
    ending_equity = cash_after_entry + quantity * exit_price * (1.0 - half_side_cost)
    if not np.isfinite(ending_equity) or ending_equity <= 0.0:
        raise RuntimeError("m13_trade_equity_invalid")
    trade = _build_trade_record(
        arrays,
        entry,
        exit_index,
        exit_price,
        exit_reason,
        round_trip_cost_bps,
        equity_before_entry,
        ending_equity,
        fold_id,
    )
    return trade, exit_index, marked_values, float(ending_equity)


def _profit_factor(trades: list[dict[str, Any]]) -> float | None:
    gains = sum(
        float(trade["net_pnl_usdt"])
        for trade in trades
        if float(trade["net_pnl_usdt"]) > 0.0
    )
    losses = -sum(
        float(trade["net_pnl_usdt"])
        for trade in trades
        if float(trade["net_pnl_usdt"]) < 0.0
    )
    if losses <= 0.0:
        return None
    return float(gains / losses)


def _max_drawdown_percent(equity_values: list[float]) -> float:
    peak = equity_values[0] if equity_values else INITIAL_EQUITY_USDT
    maximum = 0.0
    for value in equity_values:
        peak = max(peak, value)
        if peak > 0.0:
            maximum = max(maximum, (peak - value) / peak * 100.0)
    return float(maximum)


def _validate_fold_request(
    row_count: int,
    start_index: int,
    end_index: int,
    round_trip_cost_bps: float,
    initial_equity: float,
) -> None:
    if not 0 <= start_index < end_index <= row_count:
        raise ValueError("m13_fold_indices_invalid")
    if round_trip_cost_bps not in COST_SCENARIOS_BPS:
        raise ValueError("m13_unregistered_cost_scenario")
    if not np.isfinite(initial_equity) or initial_equity <= 0.0:
        raise ValueError("m13_initial_equity_invalid")


def _entry_for_fold_index(
    arrays: ReplayArrays,
    index: int,
    end_index: int,
    *,
    dynamic: bool,
    forecasts: dict[int, TTMForecast],
) -> EntryParameters | None:
    if not bool(arrays.entry_signals[index]):
        return None
    return _entry_parameters(
        arrays, index, end_index, dynamic=dynamic, forecasts=forecasts
    )


def _run_fold_loop(
    arrays: ReplayArrays,
    *,
    fold_id: str,
    start_index: int,
    end_index: int,
    round_trip_cost_bps: float,
    initial_equity: float,
    dynamic: bool,
    forecasts: dict[int, TTMForecast],
) -> tuple[list[dict[str, Any]], list[float], float]:
    half_side_cost = (round_trip_cost_bps / 2.0) / 10_000.0
    equity = float(initial_equity)
    trades: list[dict[str, Any]] = []
    equity_curve = [equity]
    index = start_index
    while index < end_index:
        entry = _entry_for_fold_index(
            arrays, index, end_index, dynamic=dynamic, forecasts=forecasts
        )
        if entry is None:
            equity_curve.append(equity)
            index += 1
            continue
        trade, exit_index, marked_values, equity = _simulate_one_trade(
            arrays,
            fold_id=fold_id,
            entry=entry,
            end_index=end_index,
            round_trip_cost_bps=round_trip_cost_bps,
            half_side_cost=half_side_cost,
            equity_before_entry=equity,
        )
        trades.append(trade)
        equity_curve.extend(marked_values)
        index = max(exit_index, index + 1)
    return trades, equity_curve, equity


def simulate_fold(
    data: pd.DataFrame,
    *,
    fold_id: str,
    start_index: int,
    end_index: int,
    round_trip_cost_bps: float,
    initial_equity: float,
    dynamic: bool,
    forecasts: dict[int, TTMForecast],
) -> dict[str, Any]:
    _validate_fold_request(
        len(data), start_index, end_index, round_trip_cost_bps, initial_equity
    )
    arrays = _build_replay_arrays(data)
    trades, equity_curve, equity = _run_fold_loop(
        arrays,
        fold_id=fold_id,
        start_index=start_index,
        end_index=end_index,
        round_trip_cost_bps=round_trip_cost_bps,
        initial_equity=initial_equity,
        dynamic=dynamic,
        forecasts=forecasts,
    )
    net_pnl = float(equity - initial_equity)
    profit_factor = _profit_factor(trades)
    max_drawdown = _max_drawdown_percent(equity_curve)
    return {
        "fold_id": fold_id,
        "start_utc": data["date"].iloc[start_index].isoformat(),
        "end_utc": data["date"].iloc[end_index - 1].isoformat(),
        "starting_equity_usdt": float(initial_equity),
        "ending_equity_usdt": float(equity),
        "net_pnl_usdt": net_pnl,
        "NetPF": profit_factor,
        "MaxDD_pct": max_drawdown,
        "Trades": len(trades),
        "stable": bool(
            len(trades) >= STABLE_FOLD_MINIMUM_TRADES
            and net_pnl > 0.0
            and profit_factor is not None
            and profit_factor > 1.0
        ),
        "trades": trades,
        "equity_curve": equity_curve,
    }


def evaluate_cost_scenario(
    data: pd.DataFrame,
    round_trip_cost_bps: float,
    *,
    dynamic: bool,
    forecasts: dict[int, TTMForecast],
) -> dict[str, Any]:
    if round_trip_cost_bps not in COST_SCENARIOS_BPS:
        raise ValueError("m13_unregistered_cost_scenario")
    current_equity = INITIAL_EQUITY_USDT
    all_trades: list[dict[str, Any]] = []
    combined_equity = [current_equity]
    fold_reports: list[dict[str, Any]] = []
    for fold_number, (start_index, end_index) in enumerate(
        _fold_bounds(len(data)), start=1
    ):
        result = simulate_fold(
            data,
            fold_id=f"F{fold_number}",
            start_index=start_index,
            end_index=end_index,
            round_trip_cost_bps=round_trip_cost_bps,
            initial_equity=current_equity,
            dynamic=dynamic,
            forecasts=forecasts,
        )
        current_equity = float(result["ending_equity_usdt"])
        fold_trades = cast(list[dict[str, Any]], result["trades"])
        all_trades.extend(fold_trades)
        fold_equity = cast(list[float], result["equity_curve"])
        combined_equity.extend(fold_equity[1:])
        fold_reports.append(
            {
                key: value
                for key, value in result.items()
                if key not in {"trades", "equity_curve"}
            }
        )

    net_profit_factor = _profit_factor(all_trades)
    max_drawdown = _max_drawdown_percent(combined_equity)
    total_trades = len(all_trades)
    stable_folds = sum(1 for fold in fold_reports if bool(fold["stable"]))
    gates = {
        "NetPF_ge_1_10": (
            net_profit_factor is not None and net_profit_factor >= NET_PF_MINIMUM
        ),
        "Trades_ge_100": total_trades >= TRADES_MINIMUM,
        "MaxDD_le_15pct": max_drawdown <= MAX_DRAWDOWN_PERCENT_MAXIMUM,
    }
    passed = all(gates.values())
    return {
        "NetPF": net_profit_factor,
        "MaxDD_pct": max_drawdown,
        "Trades": total_trades,
        "Stable_Folds": stable_folds,
        "net_pnl_usdt": float(current_equity - INITIAL_EQUITY_USDT),
        "initial_nav_usdt": INITIAL_EQUITY_USDT,
        "final_nav_usdt": float(current_equity),
        "gates": gates,
        "verdict": "PASS" if passed else "NO_GO",
        "folds": fold_reports,
        "trades": all_trades,
    }


def _scenario_comparison(
    baseline: dict[str, Any], dynamic: dict[str, Any]
) -> dict[str, Any]:
    baseline_dd = float(baseline["MaxDD_pct"])
    dynamic_dd = float(dynamic["MaxDD_pct"])
    return {
        "max_drawdown_reduced": dynamic_dd < baseline_dd,
        "max_drawdown_reduction_percentage_points": baseline_dd - dynamic_dd,
        "NetPF_change": (
            None
            if baseline["NetPF"] is None or dynamic["NetPF"] is None
            else float(dynamic["NetPF"]) - float(baseline["NetPF"])
        ),
        "trade_count_change": int(dynamic["Trades"]) - int(baseline["Trades"]),
        "baseline_M10_MaxDD_pct": baseline_dd,
        "dynamic_M13_MaxDD_pct": dynamic_dd,
    }


def build_report(
    hourly_frame: pd.DataFrame,
    manifest: dict[str, Any],
    data_sha256: str,
    manifest_sha256: str,
) -> dict[str, Any]:
    four_hour = resample_hourly_to_4h(hourly_frame)
    if len(four_hour) != EXPECTED_4H_ROWS:
        raise RuntimeError("m13_resampled_4h_row_count_mismatch")
    indicators = add_donchian_atr_indicators(four_hour)
    forecasts, ttm_metadata = build_ttm_risk_forecasts(hourly_frame, indicators)
    scenarios: dict[str, Any] = {}
    for cost in COST_SCENARIOS_BPS:
        baseline = evaluate_cost_scenario(
            indicators, cost, dynamic=False, forecasts=forecasts
        )
        dynamic = evaluate_cost_scenario(
            indicators, cost, dynamic=True, forecasts=forecasts
        )
        scenarios[str(int(cost))] = {
            "baseline_m10_fixed_risk": baseline,
            "dynamic_risk": dynamic,
            "comparison": _scenario_comparison(baseline, dynamic),
        }
    overall_pass = all(
        item["dynamic_risk"]["verdict"] == "PASS" for item in scenarios.values()
    )
    warmup_rows = _warmup_end(len(four_hour))
    return {
        "schema_version": "alix.m13.dynamic-risk-sizing-evaluation.v1",
        "trial_id": TRIAL_ID,
        "status": "ANALYZED",
        "overall_verdict": "PASS" if overall_pass else "NO_GO",
        "candidate_qualification": (
            "ECONOMIC_GATES_PASSED_BOTH_COSTS"
            if overall_pass
            else "ECONOMIC_GATES_NOT_PASSED"
        ),
        "configuration": {
            "preregistration_path": str(CONFIG_PATH.relative_to(ROOT)),
            "preregistration_sha256": EXPECTED_CONFIG_SHA256,
            "source_csv_sha256": data_sha256,
            "source_manifest_sha256": manifest_sha256,
            "timeframe": "4h",
            "source_rows": EXPECTED_SOURCE_ROWS,
            "aggregated_4h_rows": len(four_hour),
            "source_start_utc": manifest["start_utc"],
            "source_end_utc": manifest["end_utc"],
            "warmup_fraction": WARMUP_FRACTION,
            "warmup_4h_rows": warmup_rows,
            "oos_4h_rows": len(four_hour) - warmup_rows,
            "oos_fold_count": FOLD_COUNT,
            "base_entry": "M10_DONCHIAN_20_BREAKOUT_AND_ATR14_GT_SMA50_ATR14",
            "base_exit": "M10_DONCHIAN_10_CLOSE_EXIT_NEXT_OPEN",
            "dynamic_position": "BASE_100_PERCENT_NAV_TIMES_MIN(1,TARGET_VOL24H/PREDICTED_VOL24H)",
            "dynamic_stop": "ENTRY_PRICE*EXP(-2*TTM_PREDICTED_VOLATILITY_24H)",
            "take_profit": "ENTRY_PLUS_4X_SIGNAL_BAR_ATR14",
        },
        "ttm_model": ttm_metadata,
        "scenarios": scenarios,
        "execution_qualification": "HISTORICAL_OHLCV_BAR_REPLAY_NOT_ACCOUNT_ORDER_OR_FILL_TRUTH",
        "limitations": [
            "The historical source ends on 2025-06-17 and cannot establish current live performance.",
            "TTM-R2 is zero-shot and frozen; its 24h variance forecasts are used only for risk sizing and the stop distance, never for entry direction.",
            "TTM forecast origins can overlap in their 24h horizons and are not independent forecast observations.",
            "The preprocessor scaler and positive-target floor are fitted only on the initial 20% warm-up prefix.",
            "Forecasts without a complete causal context or a valid 24h model window fail closed; the entry is skipped rather than sized at the baseline.",
            "The static M10 baseline and M13 dynamic treatment share the entry signal and Donchian exit, but the dynamic stop can change trade exit timing and trade count.",
            "The public frozen model checkpoint is downloaded at a pinned revision and hash-verified; no market data is fetched from the network.",
            "OHLCV bars cannot reveal the intrabar path; gaps fill at the bar open and simultaneous stop/target touches resolve stop-first.",
            "The 50/90 bps round-trip costs are stress assumptions, not verified account-level realized fees or slippage.",
            "No new data, private API, project Holdout or Post-hack data were accessed.",
        ],
        "safety": {
            "Champion": None,
            "order_permission": False,
            "trading_authorization": "NO-GO",
            "private_api_calls": 0,
            "paper_orders": 0,
            "real_order_attempts": 0,
            "holdout_access": False,
            "posthack_access": False,
            "new_capture": False,
            "paid_services_or_data": False,
            "exchange_network_calls": 0,
            "main_branch_modified": False,
        },
    }


def write_report(path: Path, report: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    temporary_path.write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + chr(10),
        encoding="utf-8",
    )
    temporary_path.replace(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="JSON report output")
    args = parser.parse_args()
    hourly, manifest, manifest_sha256 = load_locked_source_frame()
    report = build_report(
        hourly,
        manifest,
        EXPECTED_DATA_SHA256,
        manifest_sha256,
    )
    write_report(args.output, report)
    summary = {
        "report": str(args.output),
        "trial_id": report["trial_id"],
        "overall_verdict": report["overall_verdict"],
        "scenarios": {
            key: {
                cost: {
                    metric: value[cost][metric]
                    for metric in (
                        "NetPF",
                        "MaxDD_pct",
                        "Trades",
                        "Stable_Folds",
                        "verdict",
                    )
                }
                for cost, value in item.items()
                if cost in {"baseline_m10_fixed_risk", "dynamic_risk"}
            }
            for key, item in report["scenarios"].items()
        },
        "safety": report["safety"],
    }
    print(json.dumps(summary, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
