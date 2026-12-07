"""Offline replay of the preregistered M11 BTCUSDT 1h mean-reversion rule."""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, cast

import numpy as np
import pandas as pd
from numpy.typing import NDArray

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config/m11/mean_reversion_preregistration.json"
DATA_PATH = ROOT / "data/nobitex/prehack/nobitex-btcusdt-1h.csv"
MANIFEST_PATH = ROOT / "data/nobitex/prehack/nobitex-btcusdt-1h.manifest.json"

TRIAL_ID = "M11-MEAN-REVERSION-BTCUSDT-1H-01"
EXPECTED_CONFIG_SHA256 = (
    "b70a1ca390cb5729cfe48588fe8afe2008e07c527a294b23e67f328c867b375a"
)
EXPECTED_DATA_SHA256 = (
    "0aa13607d1da68c4720919f233635bb33d34048e5bd67d3ecc2ce9bb7c2b462e"
)
EXPECTED_SOURCE_ROWS = 31_801
EXPECTED_SOURCE_START = "2021-10-31T20:30:00Z"
EXPECTED_SOURCE_END = "2025-06-17T20:30:00Z"

BOLLINGER_PERIOD = 20
BOLLINGER_STDDEV = 2.0
RSI_PERIOD = 14
ADX_PERIOD = 14
ATR_PERIOD = 14
RSI_ENTRY_MAXIMUM = 30.0
RSI_EXIT_MINIMUM = 70.0
ADX_RANGE_MAXIMUM = 25.0
STOP_ATR_MULTIPLE = 2.0
POSITION_FRACTION = 0.50
INITIAL_EQUITY_USDT = 1_000.0
WARMUP_FRACTION = 0.20
FOLD_COUNT = 4
COST_SCENARIOS_BPS = (50.0, 90.0)
NET_PF_MINIMUM = 1.10
TRADES_MINIMUM = 100
MAX_DRAWDOWN_PERCENT_MAXIMUM = 15.0
OHLCV_COLUMNS = ["date", "open", "high", "low", "close", "volume"]


@dataclass(frozen=True)
class Position:
    signal_index: int
    entry_index: int
    entry_price: float
    signal_atr: float
    stop_price: float
    quantity: float
    cash_after_entry: float
    equity_before_entry: float


@dataclass(frozen=True)
class ExitDecision:
    exit_index: int
    exit_price: float
    exit_reason: str
    marked_equity_before_exit: float | None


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
        raise RuntimeError("m11_safety_contract_missing")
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
        raise RuntimeError("m11_safety_contract_invalid:" + ",".join(invalid))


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
        raise RuntimeError("m11_source_manifest_contract_invalid:" + ",".join(invalid))


def _verify_locked_inputs() -> tuple[dict[str, Any], str, str]:
    config_bytes = CONFIG_PATH.read_bytes()
    config_sha256 = _sha256_bytes(config_bytes)
    if config_sha256 != EXPECTED_CONFIG_SHA256:
        raise RuntimeError("m11_preregistration_sha256_mismatch")
    config = _read_json_object(CONFIG_PATH, "m11_preregistration_not_object")
    if config.get("trial_id") != TRIAL_ID or config.get("status") != (
        "LOCKED_PREREGISTERED_NOT_YET_EVALUATED"
    ):
        raise RuntimeError("m11_preregistration_identity_or_status_invalid")
    _validate_safety_contract(config)

    data_sha256 = _sha256_bytes(DATA_PATH.read_bytes())
    if data_sha256 != EXPECTED_DATA_SHA256:
        raise RuntimeError("m11_source_csv_sha256_mismatch")
    manifest_bytes = MANIFEST_PATH.read_bytes()
    manifest_sha256 = _sha256_bytes(manifest_bytes)
    manifest = _read_json_object(MANIFEST_PATH, "m11_source_manifest_not_object")
    _validate_source_manifest(manifest)
    return config, config_sha256, manifest_sha256


def _validate_source_frame(frame: pd.DataFrame) -> pd.Series:
    if list(frame.columns) != OHLCV_COLUMNS or len(frame) != EXPECTED_SOURCE_ROWS:
        raise RuntimeError("m11_source_schema_or_row_count_invalid")
    timestamps = pd.to_datetime(frame["date"], utc=True, errors="raise")
    if timestamps.isna().any() or timestamps.duplicated().any():
        raise RuntimeError("m11_source_timestamps_invalid")
    if not bool((timestamps.diff().dropna() == pd.Timedelta(hours=1)).all()):
        raise RuntimeError("m11_source_hourly_grid_invalid")
    start_text = timestamps.iloc[0].isoformat().replace("+00:00", "Z")
    end_text = timestamps.iloc[-1].isoformat().replace("+00:00", "Z")
    if start_text != EXPECTED_SOURCE_START or end_text != EXPECTED_SOURCE_END:
        raise RuntimeError("m11_source_timestamp_bounds_mismatch")
    return timestamps


def _validate_price_values(frame: pd.DataFrame) -> None:
    for column in ("open", "high", "low", "close", "volume"):
        frame[column] = pd.to_numeric(frame[column], errors="raise")
    values = frame[["open", "high", "low", "close", "volume"]].to_numpy(
        dtype=np.float64
    )
    if not np.isfinite(values).all():
        raise RuntimeError("m11_source_contains_non_finite_values")
    if np.any(values[:, :4] <= 0.0) or np.any(values[:, 4] < 0.0):
        raise RuntimeError("m11_source_values_out_of_range")
    opened, high, low, close = (values[:, index] for index in range(4))
    if (
        np.any(high < np.maximum(opened, close))
        or np.any(low > np.minimum(opened, close))
        or np.any(high < low)
    ):
        raise RuntimeError("m11_source_ohlc_invariant_failed")


def load_locked_source_frame() -> tuple[pd.DataFrame, dict[str, Any], str]:
    _, _, manifest_sha256 = _verify_locked_inputs()
    frame = pd.read_csv(DATA_PATH)
    frame["date"] = _validate_source_frame(frame)
    _validate_price_values(frame)
    manifest = _read_json_object(MANIFEST_PATH, "m11_source_manifest_not_object")
    return frame.reset_index(drop=True), manifest, manifest_sha256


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


def _bollinger_columns(frame: pd.DataFrame) -> pd.DataFrame:
    close = frame["close"].astype(np.float64)
    middle = close.rolling(BOLLINGER_PERIOD, min_periods=BOLLINGER_PERIOD).mean()
    deviation = close.rolling(BOLLINGER_PERIOD, min_periods=BOLLINGER_PERIOD).std(
        ddof=0
    )
    result = frame.copy()
    result["bollinger_middle"] = middle
    result["bollinger_upper"] = middle + BOLLINGER_STDDEV * deviation
    result["bollinger_lower"] = middle - BOLLINGER_STDDEV * deviation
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


def add_mean_reversion_signals(frame: pd.DataFrame) -> pd.DataFrame:
    """Apply the exact closed-bar M11 entry and exit predicates."""
    required = {
        "low",
        "close",
        "bollinger_middle",
        "bollinger_lower",
        "rsi_14",
        "adx_14",
    }
    if not required.issubset(frame.columns):
        raise ValueError("m11_signal_columns_missing")
    result = frame.copy()
    result["entry_signal"] = (
        (result["low"] <= result["bollinger_lower"])
        & (result["rsi_14"] < RSI_ENTRY_MAXIMUM)
        & (result["adx_14"] < ADX_RANGE_MAXIMUM)
    ).fillna(False)
    result["bollinger_exit_signal"] = (
        result["close"] >= result["bollinger_middle"]
    ).fillna(False)
    result["rsi_exit_signal"] = (result["rsi_14"] > RSI_EXIT_MINIMUM).fillna(False)
    return result


def add_mean_reversion_indicators(frame: pd.DataFrame) -> pd.DataFrame:
    required = {"date", "open", "high", "low", "close", "volume"}
    if not required.issubset(frame.columns):
        raise ValueError("m11_ohlcv_columns_missing")
    if len(frame) < BOLLINGER_PERIOD + RSI_PERIOD + ADX_PERIOD * 2:
        raise ValueError("m11_indicator_history_too_short")
    result = _bollinger_columns(frame.reset_index(drop=True))
    result["rsi_14"] = _rsi_column(result["close"].to_numpy(dtype=np.float64))
    result = _adx_atr_columns(result)
    return add_mean_reversion_signals(result)


def _resolve_stop_exit(
    opened: float, low: float, stop_price: float
) -> tuple[float, str] | None:
    if opened <= stop_price:
        return opened, "stop_loss_gap"
    if low <= stop_price:
        return stop_price, "stop_loss"
    return None


def _create_position(
    *,
    signal_index: int,
    entry_index: int,
    entry_price: float,
    signal_atr: float,
    equity_before_entry: float,
    half_side_cost: float,
) -> Position | None:
    if (
        not np.isfinite(entry_price)
        or entry_price <= 0.0
        or not np.isfinite(signal_atr)
        or signal_atr <= 0.0
    ):
        return None
    stop_price = entry_price - STOP_ATR_MULTIPLE * signal_atr
    if stop_price <= 0.0:
        return None
    allocation = equity_before_entry * POSITION_FRACTION
    quantity = allocation / (entry_price * (1.0 + half_side_cost))
    return Position(
        signal_index=signal_index,
        entry_index=entry_index,
        entry_price=entry_price,
        signal_atr=signal_atr,
        stop_price=stop_price,
        quantity=float(quantity),
        cash_after_entry=float(equity_before_entry - allocation),
        equity_before_entry=equity_before_entry,
    )


def _ending_equity(position: Position, exit_price: float, fee: float) -> float:
    return float(
        position.cash_after_entry + position.quantity * exit_price * (1.0 - fee)
    )


def _build_trade_record(
    dates: pd.Series,
    position: Position,
    exit_index: int,
    exit_price: float,
    exit_reason: str,
    round_trip_cost_bps: float,
    ending_equity: float,
) -> dict[str, Any]:
    net_pnl = ending_equity - position.equity_before_entry
    return {
        "signal_bar_utc": dates.iloc[position.signal_index].isoformat(),
        "entry_bar_utc": dates.iloc[position.entry_index].isoformat(),
        "entry_price": position.entry_price,
        "exit_bar_utc": dates.iloc[exit_index].isoformat(),
        "exit_price": exit_price,
        "atr14_at_signal": position.signal_atr,
        "stop_price": position.stop_price,
        "quantity": position.quantity,
        "exit_reason": exit_reason,
        "round_trip_cost_bps": round_trip_cost_bps,
        "net_pnl_usdt": float(net_pnl),
        "net_return": float(net_pnl / position.equity_before_entry),
    }


def _validate_fold_request(
    data: pd.DataFrame,
    start_index: int,
    end_index: int,
    round_trip_cost_bps: float,
    initial_equity: float,
) -> None:
    if not 0 <= start_index < end_index <= len(data):
        raise ValueError("m11_fold_indices_invalid")
    if round_trip_cost_bps not in COST_SCENARIOS_BPS:
        raise ValueError("m11_unregistered_cost_scenario")
    if initial_equity <= 0.0 or not np.isfinite(initial_equity):
        raise ValueError("m11_initial_equity_invalid")


def _position_from_signal(
    *,
    index: int,
    end_index: int,
    entry_signals: NDArray[np.bool_],
    opened: NDArray[np.float64],
    atr: NDArray[np.float64],
    cash: float,
    fee: float,
) -> Position | None:
    if not bool(entry_signals[index]) or index + 1 >= end_index:
        return None
    return _create_position(
        signal_index=index,
        entry_index=index + 1,
        entry_price=float(opened[index + 1]),
        signal_atr=float(atr[index]),
        equity_before_entry=cash,
        half_side_cost=fee,
    )


def _mark_open_position(
    position: Position, close_price: float, fee: float
) -> float:
    return float(
        position.cash_after_entry
        + position.quantity * close_price * (1.0 - fee)
    )


def _position_exit_decision(
    position: Position,
    index: int,
    end_index: int,
    opened: NDArray[np.float64],
    low: NDArray[np.float64],
    close: NDArray[np.float64],
    bollinger_exits: NDArray[np.bool_],
    rsi_exits: NDArray[np.bool_],
    fee: float,
) -> ExitDecision | None:
    stop_exit = _resolve_stop_exit(
        float(opened[index]), float(low[index]), position.stop_price
    )
    if stop_exit is not None:
        return ExitDecision(index, stop_exit[0], stop_exit[1], None)
    if index == end_index - 1:
        return ExitDecision(
            index, float(close[index]), "fold_end_liquidation", None
        )
    if bool(bollinger_exits[index]) or bool(rsi_exits[index]):
        reason = (
            "bollinger_middle_next_open"
            if bool(bollinger_exits[index])
            else "rsi_overbought_next_open"
        )
        return ExitDecision(
            index + 1,
            float(opened[index + 1]),
            reason,
            _mark_open_position(position, float(close[index]), fee),
        )
    return None


def _finish_trade(
    dates: pd.Series,
    position: Position,
    decision: ExitDecision,
    round_trip_cost_bps: float,
    fee: float,
) -> tuple[float, dict[str, Any]]:
    ending_equity = _ending_equity(position, decision.exit_price, fee)
    trade = _build_trade_record(
        dates,
        position,
        decision.exit_index,
        decision.exit_price,
        decision.exit_reason,
        round_trip_cost_bps,
        ending_equity,
    )
    return ending_equity, trade


def _simulate_fold(
    data: pd.DataFrame,
    start_index: int,
    end_index: int,
    round_trip_cost_bps: float,
    initial_equity: float,
) -> dict[str, Any]:
    _validate_fold_request(
        data, start_index, end_index, round_trip_cost_bps, initial_equity
    )
    fee = (round_trip_cost_bps / 2.0) / 10_000.0
    opened = data["open"].to_numpy(dtype=np.float64)
    low = data["low"].to_numpy(dtype=np.float64)
    close = data["close"].to_numpy(dtype=np.float64)
    atr = data["atr_14"].to_numpy(dtype=np.float64)
    entry_signals = data["entry_signal"].to_numpy(dtype=bool)
    bollinger_exits = data["bollinger_exit_signal"].to_numpy(dtype=bool)
    rsi_exits = data["rsi_exit_signal"].to_numpy(dtype=bool)
    dates = pd.to_datetime(data["date"], utc=True)

    cash = float(initial_equity)
    trades: list[dict[str, Any]] = []
    equity_curve = [cash]
    position: Position | None = None
    index = start_index

    while index < end_index:
        if position is None:
            equity_curve.append(cash)
            candidate = _position_from_signal(
                index=index,
                end_index=end_index,
                entry_signals=entry_signals,
                opened=opened,
                atr=atr,
                cash=cash,
                fee=fee,
            )
            if candidate is None:
                index += 1
                continue
            position = candidate
            cash = candidate.cash_after_entry
            index = candidate.entry_index
            continue

        decision = _position_exit_decision(
            position,
            index,
            end_index,
            opened,
            low,
            close,
            bollinger_exits,
            rsi_exits,
            fee,
        )
        if decision is None:
            equity_curve.append(
                _mark_open_position(position, float(close[index]), fee)
            )
            index += 1
            continue

        if decision.marked_equity_before_exit is not None:
            equity_curve.append(decision.marked_equity_before_exit)
        cash, trade = _finish_trade(
            dates, position, decision, round_trip_cost_bps, fee
        )
        trades.append(trade)
        equity_curve.append(cash)
        position = None
        index += 1

    return {
        "trades": trades,
        "equity_curve": equity_curve,
        "ending_equity_usdt": float(cash),
        "net_pnl_usdt": float(cash - initial_equity),
        "MaxDD_pct": _max_drawdown_percent(equity_curve),
        "NetPF": _profit_factor(trades),
        "Trades": len(trades),
    }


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


def _fold_bounds(row_count: int) -> list[tuple[int, int]]:
    if row_count < FOLD_COUNT * 20:
        raise ValueError("m11_history_too_short_for_walk_forward")
    warmup_end = int(np.floor(row_count * WARMUP_FRACTION))
    boundaries = np.linspace(warmup_end, row_count, FOLD_COUNT + 1, dtype=np.int64)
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
        fold_trades = fold_result["trades"]
        all_trades.extend(fold_trades)
        combined_equity.extend(fold_result["equity_curve"][1:])
        fold_reports.append(
            {
                "fold_id": f"F{fold_number}",
                "start_utc": data["date"].iloc[start_index].isoformat(),
                "end_utc": data["date"].iloc[end_index - 1].isoformat(),
                "Trades": len(fold_trades),
                "NetPF": _profit_factor(fold_trades),
                "MaxDD_pct": fold_result["MaxDD_pct"],
                "net_pnl_usdt": fold_result["net_pnl_usdt"],
                "ending_nav_usdt": current_equity,
            }
        )
    return all_trades, fold_reports, combined_equity


def evaluate_cost_scenario(
    data: pd.DataFrame, round_trip_cost_bps: float
) -> dict[str, Any]:
    if round_trip_cost_bps not in COST_SCENARIOS_BPS:
        raise ValueError("m11_unregistered_cost_scenario")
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
    passed = all(gates.values())
    return {
        "NetPF": net_profit_factor,
        "MaxDD_pct": max_drawdown,
        "Trades": total_trades,
        "net_pnl_usdt": net_pnl,
        "final_nav_usdt": float(equity_curve[-1]),
        "gates": gates,
        "verdict": "PASS" if passed else "NO_GO",
        "folds": folds,
    }


def build_report(
    hourly_frame: pd.DataFrame,
    manifest: dict[str, Any],
    data_sha256: str,
    manifest_sha256: str,
) -> dict[str, Any]:
    if len(hourly_frame) != EXPECTED_SOURCE_ROWS:
        raise RuntimeError("m11_source_row_count_mismatch")
    indicators = add_mean_reversion_indicators(hourly_frame)
    scenarios = {
        str(int(cost)): evaluate_cost_scenario(indicators, cost)
        for cost in COST_SCENARIOS_BPS
    }
    overall_pass = all(scenario["verdict"] == "PASS" for scenario in scenarios.values())
    warmup_rows = int(np.floor(len(hourly_frame) * WARMUP_FRACTION))
    return {
        "schema_version": "alix.m11.mean-reversion-evaluation.v1",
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
            "timeframe": "1h",
            "source_rows": int(len(hourly_frame)),
            "native_hourly_bars": int(len(hourly_frame)),
            "source_start_utc": manifest["start_utc"],
            "source_end_utc": manifest["end_utc"],
            "warmup_fraction": WARMUP_FRACTION,
            "warmup_rows": warmup_rows,
            "oos_rows": int(len(hourly_frame) - warmup_rows),
            "oos_fold_count": FOLD_COUNT,
            "entry_rule": "LOW_TOUCHES_BOLLINGER_LOWER_AND_RSI14_LT_30_AND_ADX14_LT_25",
            "exit_rule": "CLOSE_GE_BOLLINGER_MIDDLE_OR_RSI14_GT_70_OR_INTRABAR_2X_ATR14_STOP",
            "position_fraction": POSITION_FRACTION,
            "position": "LONG_ONLY_FULLY_FUNDED_SPOT_50_PERCENT_NAV_ONE_POSITION",
        },
        "indicators": {
            "bollinger_period": BOLLINGER_PERIOD,
            "bollinger_standard_deviations": BOLLINGER_STDDEV,
            "bollinger_std_ddof": 0,
            "rsi_period": RSI_PERIOD,
            "adx_period": ADX_PERIOD,
            "atr_period": ATR_PERIOD,
        },
        "scenarios": scenarios,
        "execution_qualification": (
            "HISTORICAL_OHLCV_BAR_REPLAY_NOT_ACCOUNT_ORDER_OR_FILL_TRUTH"
        ),
        "limitations": [
            "The historical source ends on 2025-06-17 and cannot establish current live performance.",
            "OHLCV does not reveal the intrabar path; stop gaps are filled at the bar open and stop checks precede close-based exits.",
            "The 50/90 bps round-trip costs are fixed stress assumptions, not verified account-level realized execution costs.",
            "The selected 1h reversal literature is contextual evidence, not proof of this exact indicator rule or Nobitex profitability.",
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
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    temporary_path.replace(path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="JSON report output")
    args = parser.parse_args()
    hourly, manifest, manifest_sha256 = load_locked_source_frame()
    report = build_report(hourly, manifest, EXPECTED_DATA_SHA256, manifest_sha256)
    write_report(args.output, report)
    summary = {
        "report": str(args.output),
        "trial_id": report["trial_id"],
        "overall_verdict": report["overall_verdict"],
        "scenarios": {
            key: {
                metric: value[metric]
                for metric in ("NetPF", "MaxDD_pct", "Trades", "verdict")
            }
            for key, value in report["scenarios"].items()
        },
        "Champion": None,
        "order_permission": False,
        "trading_authorization": "NO-GO",
    }
    print(json.dumps(summary, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
