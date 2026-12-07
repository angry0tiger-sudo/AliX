"""Run the preregistered M10 Donchian(20/10) + ATR(14/50) BTCUSDT study.

This is an offline, long-only historical bar replay. It never connects to an
exchange and cannot submit paper or real orders.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "config/m10/donchian_regime_preregistration.json"
DATA_PATH = ROOT / "data/nobitex/prehack/nobitex-btcusdt-1h.csv"
MANIFEST_PATH = ROOT / "data/nobitex/prehack/nobitex-btcusdt-1h.manifest.json"

TRIAL_ID = "M10-DONCHIAN-REGIME-BTCUSDT-4H-01"
EXPECTED_CONFIG_SHA256 = (
    "2511818b7edbc6c635fc98abbcdc611fb497f1c032787c4f53911edc4b0445fd"
)
EXPECTED_DATA_SHA256 = (
    "0aa13607d1da68c4720919f233635bb33d34048e5bd67d3ecc2ce9bb7c2b462e"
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
STOP_ATR_MULTIPLE = 2.0
TARGET_ATR_MULTIPLE = 4.0
INITIAL_EQUITY_USDT = 1_000.0
WARMUP_FRACTION = 0.20
FOLD_COUNT = 4
COST_SCENARIOS_BPS = (50.0, 90.0)
NET_PF_MINIMUM = 1.10
TRADES_MINIMUM = 100
MAX_DRAWDOWN_PERCENT_MAXIMUM = 15.0
STABLE_FOLD_MINIMUM_TRADES = 20

OHLCV_COLUMNS = ["date", "open", "high", "low", "close", "volume"]


def _sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def _verify_locked_inputs() -> tuple[dict[str, Any], str, str]:
    """Fail closed unless the preregistration and preserved source are exact."""
    config_bytes = CONFIG_PATH.read_bytes()
    config_sha256 = _sha256_bytes(config_bytes)
    if config_sha256 != EXPECTED_CONFIG_SHA256:
        raise RuntimeError("m10_preregistration_sha256_mismatch")

    raw_config: object = json.loads(config_bytes)
    if not isinstance(raw_config, dict):
        raise RuntimeError("m10_preregistration_not_object")
    config = raw_config
    if config.get("trial_id") != TRIAL_ID or config.get("status") != (
        "LOCKED_PREREGISTERED_NOT_YET_EVALUATED"
    ):
        raise RuntimeError("m10_preregistration_identity_or_status_invalid")

    data_bytes = DATA_PATH.read_bytes()
    data_sha256 = _sha256_bytes(data_bytes)
    if data_sha256 != EXPECTED_DATA_SHA256:
        raise RuntimeError("m10_source_csv_sha256_mismatch")

    manifest_bytes = MANIFEST_PATH.read_bytes()
    manifest_sha256 = _sha256_bytes(manifest_bytes)
    raw_manifest: object = json.loads(manifest_bytes)
    if not isinstance(raw_manifest, dict):
        raise RuntimeError("m10_source_manifest_not_object")
    manifest = raw_manifest

    required_manifest_values: dict[str, Any] = {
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
    for key, expected in required_manifest_values.items():
        if manifest.get(key) != expected:
            raise RuntimeError(f"m10_source_manifest_contract_invalid:{key}")

    safety = config.get("scope_and_safety")
    if not isinstance(safety, dict):
        raise RuntimeError("m10_safety_contract_missing")
    expected_safety: dict[str, Any] = {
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
    if any(safety.get(key) != value for key, value in expected_safety.items()):
        raise RuntimeError("m10_safety_contract_invalid")

    return config, config_sha256, manifest_sha256


def load_locked_source_frame() -> tuple[pd.DataFrame, dict[str, Any], str]:
    """Load only the hash-pinned Nobitex pre-hack BTCUSDT OHLCV file."""
    _, _, manifest_sha256 = _verify_locked_inputs()
    frame = pd.read_csv(DATA_PATH)
    if list(frame.columns) != OHLCV_COLUMNS or len(frame) != EXPECTED_SOURCE_ROWS:
        raise RuntimeError("m10_source_schema_or_row_count_invalid")

    timestamps = pd.to_datetime(frame["date"], utc=True, errors="raise")
    if timestamps.isna().any() or timestamps.duplicated().any():
        raise RuntimeError("m10_source_timestamps_invalid")
    if not bool((timestamps.diff().dropna() == pd.Timedelta(hours=1)).all()):
        raise RuntimeError("m10_source_hourly_grid_invalid")
    if timestamps.iloc[0].isoformat().replace("+00:00", "Z") != EXPECTED_SOURCE_START:
        raise RuntimeError("m10_source_start_timestamp_mismatch")
    if timestamps.iloc[-1].isoformat().replace("+00:00", "Z") != EXPECTED_SOURCE_END:
        raise RuntimeError("m10_source_end_timestamp_mismatch")

    frame["date"] = timestamps
    for column in ("open", "high", "low", "close", "volume"):
        frame[column] = pd.to_numeric(frame[column], errors="raise")

    values = frame[["open", "high", "low", "close", "volume"]].to_numpy(
        dtype=np.float64
    )
    if not np.isfinite(values).all():
        raise RuntimeError("m10_source_contains_non_finite_values")
    if np.any(values[:, :4] <= 0.0) or np.any(values[:, 4] < 0.0):
        raise RuntimeError("m10_source_values_out_of_range")
    opened, high, low, close = (values[:, index] for index in range(4))
    if (
        np.any(high < np.maximum(opened, close))
        or np.any(low > np.minimum(opened, close))
        or np.any(high < low)
    ):
        raise RuntimeError("m10_source_ohlc_invariant_failed")

    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return frame.reset_index(drop=True), manifest, manifest_sha256


def resample_hourly_to_4h(frame: pd.DataFrame) -> pd.DataFrame:
    """Aggregate strict sequential 1h rows into 4h bars; discard partial tail."""
    if list(frame.columns) != OHLCV_COLUMNS:
        raise ValueError("m10_hourly_schema_invalid")
    if len(frame) < AGGREGATION_HOURS:
        raise ValueError("m10_hourly_history_too_short")

    timestamps = pd.to_datetime(frame["date"], utc=True, errors="raise")
    if timestamps.isna().any() or not bool(
        (timestamps.diff().dropna() == pd.Timedelta(hours=SOURCE_INTERVAL_HOURS)).all()
    ):
        raise ValueError("m10_hourly_gap_or_irregular_interval")

    usable_rows = (len(frame) // AGGREGATION_HOURS) * AGGREGATION_HOURS
    if usable_rows == 0:
        raise ValueError("m10_no_complete_4h_groups")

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

    values = result[["open", "high", "low", "close"]].to_numpy(dtype=np.float64)
    if not np.isfinite(values).all():
        raise ValueError("m10_resampled_ohlc_non_finite")
    opened, high, low, close = values.T
    if (
        np.any(opened <= 0.0)
        or np.any(high < np.maximum(opened, close))
        or np.any(low > np.minimum(opened, close))
        or np.any(high < low)
    ):
        raise ValueError("m10_resampled_ohlc_invariant_failed")
    if len(result) > 1 and not bool(
        (result["date"].diff().dropna() == pd.Timedelta(hours=AGGREGATION_HOURS)).all()
    ):
        raise ValueError("m10_resampled_4h_grid_invalid")
    return result


def add_donchian_atr_indicators(frame: pd.DataFrame) -> pd.DataFrame:
    """Calculate causal Donchian channels and Wilder ATR regime indicators."""
    required = {"date", "open", "high", "low", "close", "volume"}
    if not required.issubset(frame.columns):
        raise ValueError("m10_ohlcv_columns_missing")
    if len(frame) < DONCHIAN_ENTRY_PERIOD + ATR_PERIOD + ATR_REFERENCE_PERIOD:
        raise ValueError("m10_indicator_history_too_short")

    result = frame.copy().reset_index(drop=True)
    previous_high = result["high"].shift(1)
    previous_low = result["low"].shift(1)
    result["donchian_high_20"] = previous_high.rolling(
        DONCHIAN_ENTRY_PERIOD, min_periods=DONCHIAN_ENTRY_PERIOD
    ).max()
    result["donchian_low_10"] = previous_low.rolling(
        DONCHIAN_EXIT_PERIOD, min_periods=DONCHIAN_EXIT_PERIOD
    ).min()

    previous_close = result["close"].shift(1)
    true_range = pd.concat(
        [
            result["high"] - result["low"],
            (result["high"] - previous_close).abs(),
            (result["low"] - previous_close).abs(),
        ],
        axis=1,
    ).max(axis=1)
    true_range_values = true_range.to_numpy(dtype=np.float64)
    atr_values = np.full(len(result), np.nan, dtype=np.float64)
    if len(result) >= ATR_PERIOD:
        atr_values[ATR_PERIOD - 1] = float(np.mean(true_range_values[:ATR_PERIOD]))
        for index in range(ATR_PERIOD, len(result)):
            atr_values[index] = (
                atr_values[index - 1] * (ATR_PERIOD - 1) + true_range_values[index]
            ) / ATR_PERIOD

    result["atr_14"] = atr_values
    result["atr_14_sma_50"] = (
        result["atr_14"]
        .rolling(ATR_REFERENCE_PERIOD, min_periods=ATR_REFERENCE_PERIOD)
        .mean()
    )
    result["long_breakout"] = (result["close"] > result["donchian_high_20"]).fillna(
        False
    )
    result["high_volatility_regime"] = (
        result["atr_14"] > result["atr_14_sma_50"]
    ).fillna(False)
    result["entry_signal"] = (
        result["long_breakout"] & result["high_volatility_regime"]
    ).fillna(False)
    result["opposite_breakout"] = (result["close"] < result["donchian_low_10"]).fillna(
        False
    )
    return result


def resolve_intrabar_exit(
    opened: float,
    high: float,
    low: float,
    stop_price: float,
    target_price: float,
) -> tuple[float, str] | None:
    """Resolve OHLC barriers with gap fills and adverse-first same-bar handling."""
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


def simulate_fold(
    data: pd.DataFrame,
    *,
    fold_id: str,
    start_index: int,
    end_index: int,
    round_trip_cost_bps: float,
    initial_equity: float,
) -> dict[str, Any]:
    """Replay one OOS fold with one sequential, fully funded long position at most."""
    if not 0 <= start_index < end_index <= len(data):
        raise ValueError("m10_fold_indices_invalid")
    if round_trip_cost_bps not in COST_SCENARIOS_BPS:
        raise ValueError("m10_unregistered_cost_scenario")
    if initial_equity <= 0.0 or not np.isfinite(initial_equity):
        raise ValueError("m10_initial_equity_invalid")

    half_side_cost = (round_trip_cost_bps / 2.0) / 10_000.0
    opened = data["open"].to_numpy(dtype=np.float64)
    high = data["high"].to_numpy(dtype=np.float64)
    low = data["low"].to_numpy(dtype=np.float64)
    close = data["close"].to_numpy(dtype=np.float64)
    atr = data["atr_14"].to_numpy(dtype=np.float64)
    entry_signals = data["entry_signal"].to_numpy(dtype=bool)
    opposite_signals = data["opposite_breakout"].to_numpy(dtype=bool)
    dates = pd.to_datetime(data["date"], utc=True)

    equity = float(initial_equity)
    trades: list[dict[str, Any]] = []
    equity_curve = [equity]
    index = start_index

    while index < end_index:
        if not bool(entry_signals[index]) or index + 1 >= end_index:
            equity_curve.append(equity)
            index += 1
            continue

        signal_atr = float(atr[index])
        entry_index = index + 1
        entry_price = float(opened[entry_index])
        if (
            not np.isfinite(signal_atr)
            or signal_atr <= 0.0
            or not np.isfinite(entry_price)
            or entry_price <= 0.0
        ):
            equity_curve.append(equity)
            index += 1
            continue

        stop_price = entry_price - STOP_ATR_MULTIPLE * signal_atr
        target_price = entry_price + TARGET_ATR_MULTIPLE * signal_atr
        if stop_price <= 0.0 or not np.isfinite(target_price):
            equity_curve.append(equity)
            index += 1
            continue

        equity_before_entry = equity
        quantity = equity_before_entry / (entry_price * (1.0 + half_side_cost))
        exit_index = end_index - 1
        exit_price = float(close[exit_index])
        exit_reason = "fold_end_liquidation"

        for bar_index in range(entry_index, end_index):
            barrier_exit = resolve_intrabar_exit(
                float(opened[bar_index]),
                float(high[bar_index]),
                float(low[bar_index]),
                stop_price,
                target_price,
            )
            if barrier_exit is not None:
                exit_price, exit_reason = barrier_exit
                exit_index = bar_index
                break

            if bool(opposite_signals[bar_index]):
                if bar_index + 1 < end_index:
                    exit_index = bar_index + 1
                    exit_price = float(opened[exit_index])
                    exit_reason = "donchian_10_exit_next_open"
                else:
                    exit_index = bar_index
                    exit_price = float(close[bar_index])
                    exit_reason = "donchian_10_exit_fold_close"
                break

        for mark_index in range(entry_index, exit_index + 1):
            if mark_index == exit_index:
                marked_equity = quantity * exit_price * (1.0 - half_side_cost)
            else:
                marked_equity = quantity * float(close[mark_index])
            if not np.isfinite(marked_equity) or marked_equity <= 0.0:
                raise RuntimeError("m10_mark_to_market_equity_invalid")
            equity_curve.append(marked_equity)

        equity_after_exit = quantity * exit_price * (1.0 - half_side_cost)
        net_pnl = equity_after_exit - equity_before_entry
        if not np.isfinite(net_pnl) or equity_after_exit <= 0.0:
            raise RuntimeError("m10_trade_pnl_invalid")
        trades.append(
            {
                "fold_id": fold_id,
                "signal_bar_close_utc": dates.iloc[index].isoformat(),
                "entry_bar_close_utc": dates.iloc[entry_index].isoformat(),
                "entry_price": entry_price,
                "exit_bar_close_utc": dates.iloc[exit_index].isoformat(),
                "exit_price": exit_price,
                "atr14_at_signal": signal_atr,
                "stop_price": stop_price,
                "target_price": target_price,
                "exit_reason": exit_reason,
                "round_trip_cost_bps": round_trip_cost_bps,
                "net_return": float(equity_after_exit / equity_before_entry - 1.0),
                "net_pnl_usdt": float(net_pnl),
            }
        )
        equity = equity_after_exit
        index = max(exit_index, index + 1)

    starting_equity = float(initial_equity)
    net_pnl_total = float(equity - starting_equity)
    profit_factor = _profit_factor(trades)
    max_drawdown = _max_drawdown_percent(equity_curve)
    return {
        "fold_id": fold_id,
        "start_index": start_index,
        "end_index_exclusive": end_index,
        "start_utc": dates.iloc[start_index].isoformat(),
        "end_utc": dates.iloc[end_index - 1].isoformat(),
        "starting_equity_usdt": starting_equity,
        "ending_equity_usdt": float(equity),
        "net_pnl_usdt": net_pnl_total,
        "NetPF": profit_factor,
        "MaxDD_pct": max_drawdown,
        "Trades": len(trades),
        "stable": bool(
            len(trades) >= STABLE_FOLD_MINIMUM_TRADES
            and net_pnl_total > 0.0
            and profit_factor is not None
            and profit_factor > 1.0
        ),
        "trades": trades,
        "equity_curve": equity_curve,
    }


def _build_fold_bounds(row_count: int) -> list[tuple[int, int]]:
    if row_count < FOLD_COUNT * 20:
        raise ValueError("m10_insufficient_4h_history_for_walk_forward")
    warmup_end = int(np.floor(row_count * WARMUP_FRACTION))
    boundaries = np.linspace(warmup_end, row_count, FOLD_COUNT + 1, dtype=int)
    folds = [
        (int(boundaries[index]), int(boundaries[index + 1]))
        for index in range(FOLD_COUNT)
    ]
    if any(start >= end for start, end in folds):
        raise ValueError("m10_walk_forward_fold_empty")
    if folds[0][0] != warmup_end or folds[-1][1] != row_count:
        raise ValueError("m10_walk_forward_boundaries_invalid")
    if any(folds[index][1] != folds[index + 1][0] for index in range(FOLD_COUNT - 1)):
        raise ValueError("m10_walk_forward_folds_not_contiguous")
    return folds


def evaluate_cost_scenario(
    data: pd.DataFrame, round_trip_cost_bps: float
) -> dict[str, Any]:
    """Evaluate the same fixed rule across four chronological OOS folds."""
    fold_bounds = _build_fold_bounds(len(data))
    current_equity = INITIAL_EQUITY_USDT
    all_trades: list[dict[str, Any]] = []
    all_equity_curve = [current_equity]
    fold_reports: list[dict[str, Any]] = []

    for fold_number, (start_index, end_index) in enumerate(fold_bounds, start=1):
        fold_result = simulate_fold(
            data,
            fold_id=f"F{fold_number}",
            start_index=start_index,
            end_index=end_index,
            round_trip_cost_bps=round_trip_cost_bps,
            initial_equity=current_equity,
        )
        current_equity = float(fold_result["ending_equity_usdt"])
        all_trades.extend(fold_result["trades"])
        all_equity_curve.extend(fold_result["equity_curve"][1:])
        fold_reports.append(
            {
                key: value
                for key, value in fold_result.items()
                if key not in {"trades", "equity_curve"}
            }
        )

    net_profit_factor = _profit_factor(all_trades)
    max_drawdown = _max_drawdown_percent(all_equity_curve)
    total_trades = len(all_trades)
    stable_folds = sum(1 for fold in fold_reports if bool(fold["stable"]))
    net_pnl = current_equity - INITIAL_EQUITY_USDT

    gates = {
        "NetPF_gte_1_10": bool(
            net_profit_factor is not None and net_profit_factor >= NET_PF_MINIMUM
        ),
        "Trades_gte_100": total_trades >= TRADES_MINIMUM,
        "MaxDD_lte_15_percent": max_drawdown <= MAX_DRAWDOWN_PERCENT_MAXIMUM,
    }
    passed = all(gates.values())
    return {
        "round_trip_cost_bps": round_trip_cost_bps,
        "NetPF": net_profit_factor,
        "MaxDD_pct": max_drawdown,
        "Trades": total_trades,
        "Stable_Folds": stable_folds,
        "net_pnl_usdt": float(net_pnl),
        "initial_nav_usdt": INITIAL_EQUITY_USDT,
        "final_nav_usdt": float(current_equity),
        "gates": gates,
        "verdict": "PASS" if passed else "NO_GO",
        "folds": fold_reports,
    }


def build_report(
    hourly_frame: pd.DataFrame,
    manifest: dict[str, Any],
    data_sha256: str,
    manifest_sha256: str,
) -> dict[str, Any]:
    four_hour = resample_hourly_to_4h(hourly_frame)
    if len(four_hour) != EXPECTED_4H_ROWS:
        raise RuntimeError("m10_resampled_4h_row_count_mismatch")
    enriched = add_donchian_atr_indicators(four_hour)
    scenarios = {
        str(int(cost)): evaluate_cost_scenario(enriched, cost)
        for cost in COST_SCENARIOS_BPS
    }
    overall_pass = all(item["verdict"] == "PASS" for item in scenarios.values())

    return {
        "schema_version": "alix.m10.donchian-regime-evaluation.v1",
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
            "source_rows": int(len(hourly_frame)),
            "resampled_rows": int(len(four_hour)),
            "source_start_utc": manifest["start_utc"],
            "source_end_utc": manifest["end_utc"],
            "warmup_fraction": WARMUP_FRACTION,
            "oos_fold_count": FOLD_COUNT,
            "entry_rule": "CLOSE_ABOVE_PREVIOUS_20_BAR_HIGH_AND_ATR14_GT_ATR14_SMA50",
            "exit_rule": "CLOSE_BELOW_PREVIOUS_10_BAR_LOW_OR_2X_ATR_STOP_OR_4X_ATR_TARGET",
            "position": "LONG_ONLY_FULLY_FUNDED_SPOT_ONE_POSITION",
        },
        "scenarios": scenarios,
        "execution_qualification": (
            "HISTORICAL_OHLCV_BAR_REPLAY_NOT_ACCOUNT_ORDER_OR_FILL_TRUTH"
        ),
        "limitations": [
            "The historical dataset ends on 2025-06-17 and cannot establish current live performance.",
            "OHLCV bars cannot reveal intrabar path; stop/target collisions are resolved adverse-first.",
            "The 50/90 bps round-trip scenarios are fixed stress assumptions, not verified account-level realized costs.",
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
                metric: value[metric]
                for metric in (
                    "NetPF",
                    "MaxDD_pct",
                    "Trades",
                    "Stable_Folds",
                    "verdict",
                )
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
