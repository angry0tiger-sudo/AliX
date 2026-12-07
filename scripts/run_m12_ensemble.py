"""Offline replay of the preregistered M12 BTCUSDT 4h strategy ensemble."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal, cast

import numpy as np
import pandas as pd
from numpy.typing import NDArray

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config/m12/ensemble_strategies_preregistration.json"
DATA_PATH = ROOT / "data/nobitex/prehack/nobitex-btcusdt-1h.csv"
MANIFEST_PATH = ROOT / "data/nobitex/prehack/nobitex-btcusdt-1h.manifest.json"

TRIAL_ID = "M12-ENSEMBLE-DONCHIAN-MEANREVERSION-BTCUSDT-4H-01"
EXPECTED_CONFIG_SHA256 = (
    "6286232ddc4371bc547b8890021398941e6f25ebf7f65644c1bcf97d0c3d4b48"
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

SOURCE_INTERVAL_HOURS = 1
AGGREGATION_HOURS = 4
DONCHIAN_ENTRY_PERIOD = 20
DONCHIAN_EXIT_PERIOD = 10
ATR_PERIOD = 14
ATR_REFERENCE_PERIOD = 50
BOLLINGER_PERIOD = 20
BOLLINGER_STDDEV = 2.0
RSI_PERIOD = 14
ADX_PERIOD = 14
RSI_ENTRY_MAXIMUM = 30.0
RSI_EXIT_MINIMUM = 70.0
ADX_RANGE_MAXIMUM = 25.0
STOP_ATR_MULTIPLE = 2.0
TARGET_ATR_MULTIPLE = 3.0
BASE_POSITION_FRACTION = 0.50
INITIAL_EQUITY_USDT = 1_000.0
WARMUP_FRACTION = 0.20
FOLD_COUNT = 4
COST_SCENARIOS_BPS = (50.0, 90.0)
NET_PF_MINIMUM = 1.10
TRADES_MINIMUM = 100
MAX_DRAWDOWN_PERCENT_MAXIMUM = 15.0
STABLE_FOLD_MINIMUM_TRADES = 20
OHLCV_COLUMNS = ["date", "open", "high", "low", "close", "volume"]


@dataclass(frozen=True)
class EnsembleDecision:
    action: Literal["BUY", "NO_TRADE", "NO_TRADE_CONFLICT"]
    size_multiple: int
    trend_active: bool
    mean_reversion_active: bool


@dataclass(frozen=True)
class Position:
    signal_index: int
    entry_index: int
    entry_price: float
    signal_atr: float
    stop_price: float
    target_price: float
    quantity: float
    cash_after_entry: float
    equity_before_entry: float
    size_multiple: int
    trend_active: bool
    mean_reversion_active: bool


@dataclass(frozen=True)
class ExitDecision:
    exit_index: int
    exit_price: float
    exit_reason: str
    marked_equity_before_exit: float | None


@dataclass(frozen=True)
class ReplayArrays:
    opened: NDArray[np.float64]
    high: NDArray[np.float64]
    low: NDArray[np.float64]
    close: NDArray[np.float64]
    atr: NDArray[np.float64]
    trend_buy: NDArray[np.bool_]
    trend_sell: NDArray[np.bool_]
    mean_reversion_buy: NDArray[np.bool_]
    mean_reversion_exit: NDArray[np.bool_]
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
        raise RuntimeError("m12_safety_contract_missing")
    expected: dict[str, Any] = {
        "new_capture": False,
        "paid_services_or_data": False,
        "network_market_data_fetch_during_evaluation": False,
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
        raise RuntimeError("m12_safety_contract_invalid:" + ",".join(invalid))


def _validate_source_manifest(manifest: dict[str, Any]) -> None:
    expected: dict[str, Any] = {
        "dataset_window": "PRE_HACK_NOBITEX_ONLY",
        "csv_sha256": EXPECTED_DATA_SHA256,
        "row_count": EXPECTED_SOURCE_ROWS,
        "missing_intervals": 0,
        "public_api_only": True,
        "private_api_calls": 0,
        "real_order_attempts": 0,
        "trading_authorization": "NO-GO",
        "start_utc": EXPECTED_SOURCE_START,
        "end_utc": EXPECTED_SOURCE_END,
    }
    invalid = [key for key, value in expected.items() if manifest.get(key) != value]
    if invalid:
        raise RuntimeError("m12_source_manifest_contract_invalid:" + ",".join(invalid))


def _verify_locked_inputs() -> tuple[dict[str, Any], str, str]:
    config_bytes = CONFIG_PATH.read_bytes()
    config_sha256 = _sha256_bytes(config_bytes)
    if config_sha256 != EXPECTED_CONFIG_SHA256:
        raise RuntimeError("m12_preregistration_sha256_mismatch")
    config = _read_json_object(CONFIG_PATH, "m12_preregistration_not_object")
    if config.get("trial_id") != TRIAL_ID or config.get("status") != (
        "LOCKED_PREREGISTERED_NOT_YET_EVALUATED"
    ):
        raise RuntimeError("m12_preregistration_identity_or_status_invalid")
    _validate_safety_contract(config)

    data_sha256 = _sha256_bytes(DATA_PATH.read_bytes())
    if data_sha256 != EXPECTED_DATA_SHA256:
        raise RuntimeError("m12_source_csv_sha256_mismatch")
    manifest_bytes = MANIFEST_PATH.read_bytes()
    manifest_sha256 = _sha256_bytes(manifest_bytes)
    if manifest_sha256 != EXPECTED_MANIFEST_SHA256:
        raise RuntimeError("m12_source_manifest_sha256_mismatch")
    manifest = _read_json_object(MANIFEST_PATH, "m12_source_manifest_not_object")
    _validate_source_manifest(manifest)
    return config, config_sha256, manifest_sha256


def _validate_hourly_source(frame: pd.DataFrame) -> pd.Series:
    if list(frame.columns) != OHLCV_COLUMNS or len(frame) != EXPECTED_SOURCE_ROWS:
        raise RuntimeError("m12_source_schema_or_row_count_invalid")
    timestamps = pd.to_datetime(frame["date"], utc=True, errors="raise")
    if timestamps.isna().any() or timestamps.duplicated().any():
        raise RuntimeError("m12_source_timestamps_invalid")
    if not bool(
        (timestamps.diff().dropna() == pd.Timedelta(hours=SOURCE_INTERVAL_HOURS)).all()
    ):
        raise RuntimeError("m12_source_hourly_grid_invalid")
    start_text = timestamps.iloc[0].isoformat().replace("+00:00", "Z")
    end_text = timestamps.iloc[-1].isoformat().replace("+00:00", "Z")
    if start_text != EXPECTED_SOURCE_START or end_text != EXPECTED_SOURCE_END:
        raise RuntimeError("m12_source_timestamp_bounds_mismatch")
    return timestamps


def _validate_price_values(frame: pd.DataFrame) -> None:
    for column in ("open", "high", "low", "close", "volume"):
        frame[column] = pd.to_numeric(frame[column], errors="raise")
    values = frame[["open", "high", "low", "close", "volume"]].to_numpy(
        dtype=np.float64
    )
    if not np.isfinite(values).all():
        raise RuntimeError("m12_source_contains_non_finite_values")
    if np.any(values[:, :4] <= 0.0) or np.any(values[:, 4] < 0.0):
        raise RuntimeError("m12_source_values_out_of_range")
    opened, high, low, close = (values[:, index] for index in range(4))
    if (
        np.any(high < np.maximum(opened, close))
        or np.any(low > np.minimum(opened, close))
        or np.any(high < low)
    ):
        raise RuntimeError("m12_source_ohlc_invariant_failed")


def _validate_4h_aggregates(frame: pd.DataFrame) -> None:
    if len(frame) != EXPECTED_4H_ROWS:
        raise ValueError("m12_resampled_row_count_invalid")
    values = frame[["open", "high", "low", "close"]].to_numpy(dtype=np.float64)
    if not np.isfinite(values).all():
        raise ValueError("m12_resampled_ohlc_non_finite")
    opened, high, low, close = values.T
    if (
        np.any(opened <= 0.0)
        or np.any(high < np.maximum(opened, close))
        or np.any(low > np.minimum(opened, close))
        or np.any(high < low)
    ):
        raise ValueError("m12_resampled_ohlc_invariant_failed")
    if len(frame) > 1 and not bool(
        (frame["date"].diff().dropna() == pd.Timedelta(hours=AGGREGATION_HOURS)).all()
    ):
        raise ValueError("m12_resampled_4h_grid_invalid")


def _aggregate_complete_4h_groups(
    frame: pd.DataFrame, usable_rows: int
) -> pd.DataFrame:
    source = frame.iloc[:usable_rows].copy()
    source["group_id"] = np.arange(usable_rows, dtype=np.int64) // AGGREGATION_HOURS
    result = (
        source.groupby("group_id", sort=True)
        .agg(
            date=("date", "last"),
            open=("open", "first"),
            high=("high", "max"),
            low=("low", "min"),
            close=("close", "last"),
            volume=("volume", "sum"),
        )
        .reset_index(drop=True)
    )
    result["date"] = pd.to_datetime(result["date"], utc=True) + pd.Timedelta(hours=1)
    return result


def resample_hourly_to_4h(frame: pd.DataFrame) -> pd.DataFrame:
    if list(frame.columns) != OHLCV_COLUMNS or len(frame) < AGGREGATION_HOURS:
        raise ValueError("m12_hourly_schema_or_history_invalid")
    timestamps = pd.to_datetime(frame["date"], utc=True, errors="raise")
    if timestamps.isna().any() or not bool(
        (
            timestamps.diff().dropna()
            == pd.Timedelta(hours=SOURCE_INTERVAL_HOURS)
        ).all()
    ):
        raise ValueError("m12_hourly_gap_or_irregular_interval")
    usable_rows = (len(frame) // AGGREGATION_HOURS) * AGGREGATION_HOURS
    if usable_rows == 0:
        raise ValueError("m12_no_complete_4h_groups")
    result = _aggregate_complete_4h_groups(frame, usable_rows)
    _validate_4h_aggregates(result) if len(result) == EXPECTED_4H_ROWS else _validate_synthetic_4h(result)
    return result.reset_index(drop=True)


def _validate_synthetic_4h(frame: pd.DataFrame) -> None:
    values = frame[["open", "high", "low", "close"]].to_numpy(dtype=np.float64)
    if not np.isfinite(values).all():
        raise ValueError("m12_synthetic_resample_non_finite")
    opened, high, low, close = values.T
    if (
        np.any(opened <= 0.0)
        or np.any(high < np.maximum(opened, close))
        or np.any(low > np.minimum(opened, close))
        or np.any(high < low)
    ):
        raise ValueError("m12_synthetic_resample_ohlc_invalid")
    if len(frame) > 1 and not bool(
        (frame["date"].diff().dropna() == pd.Timedelta(hours=AGGREGATION_HOURS)).all()
    ):
        raise ValueError("m12_synthetic_resample_grid_invalid")


def _wilder_rma(values: NDArray[np.float64], period: int) -> NDArray[np.float64]:
    result = np.full(len(values), np.nan, dtype=np.float64)
    valid_indices = np.flatnonzero(np.isfinite(values))
    if valid_indices.size < period:
        return result
    seed_indices = valid_indices[:period]
    seed_index = int(seed_indices[-1])
    current = float(np.mean(values[seed_indices]))
    result[seed_index] = current
    for index in range(seed_index + 1, len(values)):
        value = float(values[index])
        if np.isfinite(value):
            current = (current * (period - 1) + value) / period
        result[index] = current
    return result


def _true_range(
    high: NDArray[np.float64],
    low: NDArray[np.float64],
    close: NDArray[np.float64],
) -> NDArray[np.float64]:
    previous_close = np.roll(close, 1)
    previous_close[0] = np.nan
    values = np.maximum.reduce(
        [
            high - low,
            np.abs(high - previous_close),
            np.abs(low - previous_close),
        ]
    )
    values[0] = high[0] - low[0]
    return cast(NDArray[np.float64], values.astype(np.float64))


def _directional_movement(
    high: NDArray[np.float64], low: NDArray[np.float64]
) -> tuple[NDArray[np.float64], NDArray[np.float64]]:
    upward = np.diff(high, prepend=np.nan)
    downward = -np.diff(low, prepend=np.nan)
    plus_dm = np.where((upward > downward) & (upward > 0.0), upward, 0.0).astype(
        np.float64
    )
    minus_dm = np.where((downward > upward) & (downward > 0.0), downward, 0.0).astype(
        np.float64
    )
    plus_dm[0] = np.nan
    minus_dm[0] = np.nan
    return plus_dm, minus_dm


def _adx_atr_columns(frame: pd.DataFrame) -> pd.DataFrame:
    high = frame["high"].to_numpy(dtype=np.float64)
    low = frame["low"].to_numpy(dtype=np.float64)
    close = frame["close"].to_numpy(dtype=np.float64)
    atr = _wilder_rma(_true_range(high, low, close), ATR_PERIOD)
    plus_dm, minus_dm = _directional_movement(high, low)
    plus_smoothed = _wilder_rma(plus_dm, ADX_PERIOD)
    minus_smoothed = _wilder_rma(minus_dm, ADX_PERIOD)
    plus_di = np.divide(
        100.0 * plus_smoothed,
        atr,
        out=np.full(len(frame), np.nan, dtype=np.float64),
        where=atr > 0.0,
    )
    minus_di = np.divide(
        100.0 * minus_smoothed,
        atr,
        out=np.full(len(frame), np.nan, dtype=np.float64),
        where=atr > 0.0,
    )
    denominator = plus_di + minus_di
    dx = np.divide(
        100.0 * np.abs(plus_di - minus_di),
        denominator,
        out=np.full(len(frame), np.nan, dtype=np.float64),
        where=denominator > 0.0,
    )
    valid_di = np.isfinite(plus_di) & np.isfinite(minus_di)
    dx[valid_di & (denominator == 0.0)] = 0.0
    result = frame.copy()
    result["atr_14"] = atr
    result["plus_di_14"] = plus_di
    result["minus_di_14"] = minus_di
    result["adx_14"] = _wilder_rma(dx, ADX_PERIOD)
    return result


def _rsi_column(close: NDArray[np.float64]) -> NDArray[np.float64]:
    changes = np.diff(close, prepend=np.nan)
    gains = np.where(changes > 0.0, changes, 0.0).astype(np.float64)
    losses = np.where(changes < 0.0, -changes, 0.0).astype(np.float64)
    gains[0] = np.nan
    losses[0] = np.nan
    average_gain = _wilder_rma(gains, RSI_PERIOD)
    average_loss = _wilder_rma(losses, RSI_PERIOD)
    relative_strength = np.divide(
        average_gain,
        average_loss,
        out=np.full(len(close), np.nan, dtype=np.float64),
        where=average_loss > 0.0,
    )
    rsi = 100.0 - 100.0 / (1.0 + relative_strength)
    flat = (average_gain == 0.0) & (average_loss == 0.0)
    no_losses = (average_gain > 0.0) & (average_loss == 0.0)
    rsi[flat] = 50.0
    rsi[no_losses] = 100.0
    return rsi


def add_m12_signals(frame: pd.DataFrame) -> pd.DataFrame:
    required = {
        "date", "open", "high", "low", "close", "volume",
        "donchian_high_20", "donchian_low_10", "atr_14",
        "atr_14_sma_50", "bollinger_middle", "bollinger_lower",
        "rsi_14", "adx_14",
    }
    if not required.issubset(frame.columns):
        raise ValueError("m12_signal_columns_missing")
    result = frame.copy()
    result["trend_buy_signal"] = (
        (result["close"] > result["donchian_high_20"])
        & (result["atr_14"] > result["atr_14_sma_50"])
    ).fillna(False)
    result["trend_sell_signal"] = (
        result["close"] < result["donchian_low_10"]
    ).fillna(False)
    result["mean_reversion_buy_signal"] = (
        (result["low"] <= result["bollinger_lower"])
        & (result["rsi_14"] < RSI_ENTRY_MAXIMUM)
        & (result["adx_14"] < ADX_RANGE_MAXIMUM)
    ).fillna(False)
    result["mean_reversion_exit_signal"] = (
        (result["close"] >= result["bollinger_middle"])
        | (result["rsi_14"] > RSI_EXIT_MINIMUM)
    ).fillna(False)
    return result


def add_m12_indicators(frame: pd.DataFrame) -> pd.DataFrame:
    required = set(OHLCV_COLUMNS)
    if not required.issubset(frame.columns):
        raise ValueError("m12_ohlcv_columns_missing")
    minimum_history = max(
        DONCHIAN_ENTRY_PERIOD + 1,
        ATR_PERIOD + ATR_REFERENCE_PERIOD - 1,
        BOLLINGER_PERIOD,
        RSI_PERIOD + 1,
        ADX_PERIOD * 2,
    )
    if len(frame) < minimum_history:
        raise ValueError("m12_indicator_history_too_short")
    result = frame.copy().reset_index(drop=True)
    result["donchian_high_20"] = (
        result["high"].shift(1).rolling(
            DONCHIAN_ENTRY_PERIOD, min_periods=DONCHIAN_ENTRY_PERIOD
        ).max()
    )
    result["donchian_low_10"] = (
        result["low"].shift(1).rolling(
            DONCHIAN_EXIT_PERIOD, min_periods=DONCHIAN_EXIT_PERIOD
        ).min()
    )
    result = _adx_atr_columns(result)
    result["atr_14_sma_50"] = result["atr_14"].rolling(
        ATR_REFERENCE_PERIOD, min_periods=ATR_REFERENCE_PERIOD
    ).mean()
    close = result["close"].astype(np.float64)
    middle = close.rolling(BOLLINGER_PERIOD, min_periods=BOLLINGER_PERIOD).mean()
    deviation = close.rolling(
        BOLLINGER_PERIOD, min_periods=BOLLINGER_PERIOD
    ).std(ddof=0)
    result["bollinger_middle"] = middle
    result["bollinger_upper"] = middle + BOLLINGER_STDDEV * deviation
    result["bollinger_lower"] = middle - BOLLINGER_STDDEV * deviation
    result["rsi_14"] = _rsi_column(close.to_numpy(dtype=np.float64))
    return add_m12_signals(result)


def resolve_ensemble_signals(
    trend_buy: bool, trend_sell: bool, mean_reversion_buy: bool
) -> EnsembleDecision:
    if trend_buy and trend_sell:
        return EnsembleDecision("NO_TRADE_CONFLICT", 0, False, False)
    if trend_sell and mean_reversion_buy:
        return EnsembleDecision("NO_TRADE_CONFLICT", 0, False, False)
    if trend_buy and mean_reversion_buy:
        return EnsembleDecision("BUY", 2, True, True)
    if trend_buy:
        return EnsembleDecision("BUY", 1, True, False)
    if mean_reversion_buy:
        return EnsembleDecision("BUY", 1, False, True)
    return EnsembleDecision("NO_TRADE", 0, False, False)


def resolve_intrabar_exit(
    opened: float, high: float, low: float, stop_price: float, target_price: float
) -> tuple[float, str] | None:
    if opened <= stop_price:
        return opened, "stop_loss_gap"
    if opened >= target_price:
        return opened, "take_profit_gap"
    if low <= stop_price and high >= target_price:
        return stop_price, "stop_loss_both_touched"
    if low <= stop_price:
        return stop_price, "stop_loss"
    if high >= target_price:
        return target_price, "take_profit"
    return None


def _create_position(
    *,
    signal_index: int,
    entry_index: int,
    entry_price: float,
    signal_atr: float,
    equity_before_entry: float,
    half_side_cost: float,
    size_multiple: int,
    trend_active: bool,
    mean_reversion_active: bool,
) -> Position | None:
    if (
        size_multiple not in (1, 2)
        or not np.isfinite(entry_price)
        or entry_price <= 0.0
        or not np.isfinite(signal_atr)
        or signal_atr <= 0.0
        or equity_before_entry <= 0.0
    ):
        return None
    allocation = equity_before_entry * BASE_POSITION_FRACTION * size_multiple
    if allocation > equity_before_entry + 1e-9:
        return None
    stop_price = entry_price - STOP_ATR_MULTIPLE * signal_atr
    target_price = entry_price + TARGET_ATR_MULTIPLE * signal_atr
    if stop_price <= 0.0 or not np.isfinite(target_price):
        return None
    quantity = allocation / (entry_price * (1.0 + half_side_cost))
    return Position(
        signal_index=signal_index,
        entry_index=entry_index,
        entry_price=entry_price,
        signal_atr=signal_atr,
        stop_price=stop_price,
        target_price=target_price,
        quantity=float(quantity),
        cash_after_entry=float(equity_before_entry - allocation),
        equity_before_entry=equity_before_entry,
        size_multiple=size_multiple,
        trend_active=trend_active,
        mean_reversion_active=mean_reversion_active,
    )


def _build_replay_arrays(data: pd.DataFrame) -> ReplayArrays:
    return ReplayArrays(
        opened=data["open"].to_numpy(dtype=np.float64),
        high=data["high"].to_numpy(dtype=np.float64),
        low=data["low"].to_numpy(dtype=np.float64),
        close=data["close"].to_numpy(dtype=np.float64),
        atr=data["atr_14"].to_numpy(dtype=np.float64),
        trend_buy=data["trend_buy_signal"].to_numpy(dtype=np.bool_),
        trend_sell=data["trend_sell_signal"].to_numpy(dtype=np.bool_),
        mean_reversion_buy=data["mean_reversion_buy_signal"].to_numpy(
            dtype=np.bool_
        ),
        mean_reversion_exit=data["mean_reversion_exit_signal"].to_numpy(
            dtype=np.bool_
        ),
        dates=pd.to_datetime(data["date"], utc=True),
    )


def _position_from_signal(
    arrays: ReplayArrays,
    index: int,
    end_index: int,
    cash: float,
    fee: float,
) -> Position | None:
    if index + 1 >= end_index:
        return None
    decision = resolve_ensemble_signals(
        bool(arrays.trend_buy[index]),
        bool(arrays.trend_sell[index]),
        bool(arrays.mean_reversion_buy[index]),
    )
    if decision.action != "BUY":
        return None
    return _create_position(
        signal_index=index,
        entry_index=index + 1,
        entry_price=float(arrays.opened[index + 1]),
        signal_atr=float(arrays.atr[index]),
        equity_before_entry=cash,
        half_side_cost=fee,
        size_multiple=decision.size_multiple,
        trend_active=decision.trend_active,
        mean_reversion_active=decision.mean_reversion_active,
    )


def _mark_open_position(position: Position, close_price: float, fee: float) -> float:
    return float(
        position.cash_after_entry
        + position.quantity * close_price * (1.0 - fee)
    )


def _position_exit_decision(
    position: Position,
    arrays: ReplayArrays,
    index: int,
    end_index: int,
    fee: float,
) -> ExitDecision | None:
    barrier = resolve_intrabar_exit(
        float(arrays.opened[index]),
        float(arrays.high[index]),
        float(arrays.low[index]),
        position.stop_price,
        position.target_price,
    )
    if barrier is not None:
        return ExitDecision(index, barrier[0], barrier[1], None)
    if index == end_index - 1:
        return ExitDecision(
            index, float(arrays.close[index]), "fold_end_liquidation", None
        )
    trend_exit = position.trend_active and bool(arrays.trend_sell[index])
    mean_reversion_exit = position.mean_reversion_active and bool(
        arrays.mean_reversion_exit[index]
    )
    if trend_exit or mean_reversion_exit:
        if trend_exit and mean_reversion_exit:
            reason = "both_component_exits_next_open"
        elif trend_exit:
            reason = "donchian_10_exit_next_open"
        else:
            reason = "mean_reversion_exit_next_open"
        marked = _mark_open_position(position, float(arrays.close[index]), fee)
        return ExitDecision(
            index + 1, float(arrays.opened[index + 1]), reason, marked
        )
    return None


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


def _finish_trade(
    position: Position,
    decision: ExitDecision,
    dates: pd.Series,
    round_trip_cost_bps: float,
    fee: float,
) -> tuple[float, dict[str, Any]]:
    ending_equity = float(
        position.cash_after_entry
        + position.quantity * decision.exit_price * (1.0 - fee)
    )
    net_pnl = ending_equity - position.equity_before_entry
    trade: dict[str, Any] = {
        "signal_bar_utc": dates.iloc[position.signal_index].isoformat(),
        "entry_bar_utc": dates.iloc[position.entry_index].isoformat(),
        "entry_price": position.entry_price,
        "exit_bar_utc": dates.iloc[decision.exit_index].isoformat(),
        "exit_price": decision.exit_price,
        "atr14_at_signal": position.signal_atr,
        "stop_price": position.stop_price,
        "target_price": position.target_price,
        "size_multiple": position.size_multiple,
        "trend_component_active": position.trend_active,
        "mean_reversion_component_active": position.mean_reversion_active,
        "exit_reason": decision.exit_reason,
        "round_trip_cost_bps": round_trip_cost_bps,
        "net_pnl_usdt": float(net_pnl),
        "net_return": float(net_pnl / position.equity_before_entry),
    }
    return ending_equity, trade


def _validate_fold_request(
    row_count: int,
    start_index: int,
    end_index: int,
    round_trip_cost_bps: float,
    initial_equity: float,
) -> None:
    if not 0 <= start_index < end_index <= row_count:
        raise ValueError("m12_fold_indices_invalid")
    if round_trip_cost_bps not in COST_SCENARIOS_BPS:
        raise ValueError("m12_unregistered_cost_scenario")
    if initial_equity <= 0.0 or not np.isfinite(initial_equity):
        raise ValueError("m12_initial_equity_invalid")


def _simulate_fold(
    data: pd.DataFrame,
    start_index: int,
    end_index: int,
    round_trip_cost_bps: float,
    initial_equity: float,
) -> dict[str, Any]:
    _validate_fold_request(
        len(data), start_index, end_index, round_trip_cost_bps, initial_equity
    )
    arrays = _build_replay_arrays(data)
    fee = (round_trip_cost_bps / 2.0) / 10_000.0
    cash = float(initial_equity)
    trades: list[dict[str, Any]] = []
    equity_curve = [cash]
    position: Position | None = None
    index = start_index
    while index < end_index:
        if position is None:
            equity_curve.append(cash)
            position = _position_from_signal(arrays, index, end_index, cash, fee)
            if position is None:
                index += 1
                continue
            cash = position.cash_after_entry
            index = position.entry_index
            continue
        decision = _position_exit_decision(position, arrays, index, end_index, fee)
        if decision is None:
            equity_curve.append(
                _mark_open_position(position, float(arrays.close[index]), fee)
            )
            index += 1
            continue
        if decision.marked_equity_before_exit is not None:
            equity_curve.append(decision.marked_equity_before_exit)
        cash, trade = _finish_trade(
            position, decision, arrays.dates, round_trip_cost_bps, fee
        )
        trades.append(trade)
        equity_curve.append(cash)
        position = None
        index = decision.exit_index + 1
    return {
        "trades": trades,
        "equity_curve": equity_curve,
        "ending_equity_usdt": float(cash),
        "net_pnl_usdt": float(cash - initial_equity),
        "MaxDD_pct": _max_drawdown_percent(equity_curve),
        "NetPF": _profit_factor(trades),
        "Trades": len(trades),
    }


def _fold_bounds(row_count: int) -> list[tuple[int, int]]:
    if row_count < FOLD_COUNT * 20:
        raise ValueError("m12_history_too_short_for_walk_forward")
    warmup_end = int(np.floor(row_count * WARMUP_FRACTION))
    boundaries = np.linspace(
        warmup_end, row_count, FOLD_COUNT + 1, dtype=np.int64
    )
    return [
        (int(boundaries[index]), int(boundaries[index + 1]))
        for index in range(FOLD_COUNT)
    ]


def _evaluate_fold_sequence(
    data: pd.DataFrame, round_trip_cost_bps: float
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[float]]:
    bounds = _fold_bounds(len(data))
    current_equity = INITIAL_EQUITY_USDT
    all_trades: list[dict[str, Any]] = []
    fold_reports: list[dict[str, Any]] = []
    combined_equity = [current_equity]
    for fold_number, (start_index, end_index) in enumerate(bounds, start=1):
        fold_result = _simulate_fold(
            data, start_index, end_index, round_trip_cost_bps, current_equity
        )
        current_equity = float(fold_result["ending_equity_usdt"])
        fold_trades = cast(list[dict[str, Any]], fold_result["trades"])
        all_trades.extend(fold_trades)
        fold_equity = cast(list[float], fold_result["equity_curve"])
        combined_equity.extend(fold_equity[1:])
        fold_pf = _profit_factor(fold_trades)
        fold_pnl = float(fold_result["net_pnl_usdt"])
        stable = (
            len(fold_trades) >= STABLE_FOLD_MINIMUM_TRADES
            and fold_pnl > 0.0
            and fold_pf is not None
            and fold_pf > 1.0
        )
        fold_reports.append(
            {
                "fold_id": f"F{fold_number}",
                "start_utc": data["date"].iloc[start_index].isoformat(),
                "end_utc": data["date"].iloc[end_index - 1].isoformat(),
                "Trades": len(fold_trades),
                "NetPF": fold_pf,
                "MaxDD_pct": float(fold_result["MaxDD_pct"]),
                "net_pnl_usdt": fold_pnl,
                "ending_nav_usdt": current_equity,
                "stable_fold": stable,
            }
        )
    return all_trades, fold_reports, combined_equity


def evaluate_cost_scenario(
    data: pd.DataFrame, round_trip_cost_bps: float
) -> dict[str, Any]:
    if round_trip_cost_bps not in COST_SCENARIOS_BPS:
        raise ValueError("m12_unregistered_cost_scenario")
    trades, folds, equity_curve = _evaluate_fold_sequence(data, round_trip_cost_bps)
    net_profit_factor = _profit_factor(trades)
    max_drawdown = _max_drawdown_percent(equity_curve)
    total_trades = len(trades)
    net_pnl = float(equity_curve[-1] - INITIAL_EQUITY_USDT)
    gates = {
        "NetPF_ge_1_10": (
            net_profit_factor is not None and net_profit_factor >= NET_PF_MINIMUM
        ),
        "Trades_ge_100": total_trades >= TRADES_MINIMUM,
        "MaxDD_le_15pct": max_drawdown <= MAX_DRAWDOWN_PERCENT_MAXIMUM,
    }
    stable_folds = [
        fold["fold_id"] for fold in folds if bool(fold["stable_fold"])
    ]
    passed = all(gates.values())
    return {
        "NetPF": net_profit_factor,
        "MaxDD_pct": max_drawdown,
        "Trades": total_trades,
        "net_pnl_usdt": net_pnl,
        "final_nav_usdt": float(equity_curve[-1]),
        "gates": gates,
        "stable_folds_count": len(stable_folds),
        "stable_folds": stable_folds,
        "folds": folds,
        "verdict": "PASS" if passed else "NO_GO",
    }


def load_locked_source_frame() -> tuple[pd.DataFrame, dict[str, Any], str]:
    _, _, manifest_sha256 = _verify_locked_inputs()
    hourly = pd.read_csv(DATA_PATH)
    hourly["date"] = _validate_hourly_source(hourly)
    _validate_price_values(hourly)
    manifest = _read_json_object(MANIFEST_PATH, "m12_source_manifest_not_object")
    four_hour = resample_hourly_to_4h(hourly)
    return four_hour, manifest, manifest_sha256


def build_report(
    four_hour_frame: pd.DataFrame,
    manifest: dict[str, Any],
    data_sha256: str,
    manifest_sha256: str,
) -> dict[str, Any]:
    if len(four_hour_frame) != EXPECTED_4H_ROWS:
        raise RuntimeError("m12_4h_row_count_mismatch")
    indicators = add_m12_indicators(four_hour_frame)
    scenarios = {
        str(int(cost)): evaluate_cost_scenario(indicators, cost)
        for cost in COST_SCENARIOS_BPS
    }
    overall_pass = all(
        scenario["verdict"] == "PASS" for scenario in scenarios.values()
    )
    warmup_rows = int(np.floor(len(four_hour_frame) * WARMUP_FRACTION))
    return {
        "schema_version": "alix.m12.ensemble-strategies-evaluation.v1",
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
            "aggregated_4h_rows": int(len(four_hour_frame)),
            "source_start_utc": manifest["start_utc"],
            "source_end_utc": manifest["end_utc"],
            "aggregation": "FOUR_CONSECUTIVE_HOURLY_ROWS; OPEN_FIRST; HIGH_MAX; LOW_MIN; CLOSE_LAST; DROP_INCOMPLETE_TAIL",
            "warmup_fraction": WARMUP_FRACTION,
            "warmup_rows": warmup_rows,
            "oos_rows": int(len(four_hour_frame) - warmup_rows),
            "oos_fold_count": FOLD_COUNT,
            "trend_entry": "CLOSE_GT_PRIOR_20_HIGH_AND_ATR14_GT_SMA50_ATR14",
            "mean_reversion_entry": "LOW_LE_BB_LOWER_AND_RSI14_LT_30_AND_ADX14_LT_25",
            "opposing_signal": "DONCHIAN_CLOSE_LT_PRIOR_10_LOW",
            "stop_loss": "ENTRY_MINUS_2X_SIGNAL_BAR_ATR14",
            "take_profit": "ENTRY_PLUS_3X_SIGNAL_BAR_ATR14",
            "position_sizing": "50_PERCENT_NAV_PER_BUY_VOTE; 100_PERCENT_FOR_TWO_VOTES",
            "maximum_position_fraction_nav": 1.0,
        },
        "indicators": {
            "donchian_entry_period": DONCHIAN_ENTRY_PERIOD,
            "donchian_opposite_exit_period": DONCHIAN_EXIT_PERIOD,
            "atr_period": ATR_PERIOD,
            "atr_reference_period": ATR_REFERENCE_PERIOD,
            "bollinger_period": BOLLINGER_PERIOD,
            "bollinger_standard_deviations": BOLLINGER_STDDEV,
            "bollinger_std_ddof": 0,
            "rsi_period": RSI_PERIOD,
            "adx_period": ADX_PERIOD,
        },
        "scenarios": scenarios,
        "execution_qualification": "HISTORICAL_OHLCV_BAR_REPLAY_NOT_ACCOUNT_ORDER_OR_FILL_TRUTH",
        "limitations": [
            "The historical source ends on 2025-06-17 and cannot establish current live performance.",
            "The 4h candles are deterministically aggregated from the locked 1h rows; the final incomplete hourly group is dropped.",
            "OHLCV does not reveal the intrabar path; gap barriers fill at the bar open and simultaneous stop/target touches resolve stop-first.",
            "The 50/90 bps round-trip costs are fixed stress assumptions, not verified account-level realized execution costs.",
            "The M12 opposing-direction conflict is defined as the M10 bearish 10-bar channel signal because the M11 component is long-entry/neutral only; no short position is opened.",
            "A composite episode counts as one trade even when both components voted BUY; a double vote uses 100% NAV and no leverage.",
            "No new data, external venue prices, private API, Holdout or Post-hack data were accessed.",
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
    four_hour, manifest, manifest_sha256 = load_locked_source_frame()
    report = build_report(
        four_hour, manifest, EXPECTED_DATA_SHA256, manifest_sha256
    )
    write_report(args.output, report)
    summary = {
        "report": str(args.output),
        "trial_id": report["trial_id"],
        "overall_verdict": report["overall_verdict"],
        "scenarios": report["scenarios"],
        "safety": report["safety"],
    }
    print(json.dumps(summary, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
