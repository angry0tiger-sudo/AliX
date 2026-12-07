"""Run the locked M14 Nobitex cross-sectional momentum experiment.

All real-data fitting and replay must run in GitHub Actions. The script has no
network client: data is loaded only from the fixed Nobitex PRE-HACK files.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
from typing import Any, Mapping, Sequence

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge  # type: ignore[import-untyped]
from sklearn.pipeline import Pipeline  # type: ignore[import-untyped]
from sklearn.preprocessing import StandardScaler  # type: ignore[import-untyped]

from scripts.m14_daily_time import (
    DAY_SECONDS,
    MAX_DAILY_INTERVAL_SECONDS,
    MIN_DAILY_INTERVAL_SECONDS,
    daily_gap_records,
    daily_step_indices,
    is_acceptable_daily_interval,
    missing_daily_intervals,
    observed_history_days,
)

SYMBOLS = ("ETHUSDT", "ADAUSDT", "XRPUSDT", "DOGEUSDT", "LINKUSDT")
BTC_SHA256 = "0aa13607d1da68c4720919f233635bb33d34048e5bd67d3ecc2ce9bb7c2b462e"
START_TIMESTAMP = 1_635_712_200
END_TIMESTAMP = 1_750_192_200
WEEK_SECONDS = 7 * DAY_SECONDS
FEATURE_COLUMNS = (
    "momentum_7d",
    "realized_volatility_30d",
    "liquidity_7d_quote_usdt",
)


@dataclass(frozen=True)
class AssetPanel:
    symbol: str
    frame: pd.DataFrame
    timestamp_to_index: dict[int, int]
    features: dict[int, tuple[float, float, float]]
    training_rows: tuple[tuple[int, tuple[float, float, float], float, int], ...]
    row_count: int
    history_days: int
    missing_daily_intervals: int
    csv_sha256: str


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def select_top_two(scores: Mapping[str, float]) -> list[str]:
    """Select exactly two highest finite scores with deterministic symbol ties."""
    if set(scores) != set(SYMBOLS):
        raise ValueError("m14_score_universe_mismatch")
    if any(not math.isfinite(float(value)) for value in scores.values()):
        raise ValueError("m14_non_finite_prediction")
    ranked = sorted(SYMBOLS, key=lambda symbol: (-float(scores[symbol]), symbol))
    return ranked[:2]


def apply_round_trip_cost(gross_return: float, cost_bps: int) -> float:
    if cost_bps not in (50, 90):
        raise ValueError("m14_cost_scenario_out_of_policy")
    if not math.isfinite(gross_return):
        raise ValueError("m14_gross_return_not_finite")
    return max(-1.0, gross_return - cost_bps / 10_000.0)


def _validate_holding_bar(
    bar: Mapping[str, float],
) -> tuple[float, float, float, float]:
    opened = float(bar["open"])
    high = float(bar["high"])
    low = float(bar["low"])
    close = float(bar["close"])
    if (
        min(opened, high, low, close) <= 0
        or high < max(opened, close)
        or low > min(opened, close)
    ):
        raise ValueError("m14_execution_ohlc_invalid")
    return opened, high, low, close


def _barrier_exit(
    entry_price: float,
    bar: Mapping[str, float],
    stop_price: float,
    target_price: float,
) -> tuple[float, str] | None:
    opened, high, low, _ = _validate_holding_bar(bar)
    if opened <= stop_price:
        return opened / entry_price - 1.0, "STOP_GAP"
    if low <= stop_price:
        return stop_price / entry_price - 1.0, "STOP"
    if high >= target_price:
        return target_price / entry_price - 1.0, "TAKE_PROFIT"
    return None


def simulate_trade(
    *,
    entry_price: float,
    holding_bars: Sequence[Mapping[str, float]],
    stop_loss: float = 0.10,
    take_profit: float = 0.20,
) -> tuple[float, str]:
    """Simulate a long trade; conservative same-bar precedence is stop first."""
    if not math.isfinite(entry_price) or entry_price <= 0:
        raise ValueError("m14_entry_price_invalid")
    if len(holding_bars) != 7:
        raise ValueError("m14_holding_window_must_have_seven_bars")
    stop_price = entry_price * (1.0 - stop_loss)
    target_price = entry_price * (1.0 + take_profit)
    for bar in holding_bars:
        exit_result = _barrier_exit(entry_price, bar, stop_price, target_price)
        if exit_result is not None:
            return exit_result
    final_open = float(holding_bars[-1].get("time_exit_open", 0.0))
    if final_open <= 0:
        raise ValueError("m14_time_exit_open_missing")
    return final_open / entry_price - 1.0, "TIME_EXIT"


def calculate_metrics(
    trade_returns: Sequence[float], cohort_returns: Sequence[float]
) -> dict[str, float | int | None]:
    positive = sum(value for value in trade_returns if value > 0)
    negative = -sum(value for value in trade_returns if value < 0)
    profit_factor = positive / negative if negative > 0 else None
    nav = 1.0
    peak = 1.0
    max_drawdown = 0.0
    for value in cohort_returns:
        nav *= max(0.0, 1.0 + value)
        peak = max(peak, nav)
        if peak > 0:
            max_drawdown = max(max_drawdown, (peak - nav) / peak)
    return {
        "net_profit_factor": profit_factor,
        "max_drawdown": max_drawdown,
        "completed_asset_trades": len(trade_returns),
        "completed_cohorts": len(cohort_returns),
        "ending_nav_multiple": nav,
    }


def _validate_asset_source_manifest(
    manifest: Mapping[str, Any], symbol: str, digest: str
) -> None:
    if manifest.get("csv_sha256") != digest:
        raise ValueError(f"m14_asset_sha256_mismatch:{symbol}")
    if (
        manifest.get("symbol") != symbol
        or manifest.get("provider") != "Nobitex public UDF history API"
    ):
        raise ValueError(f"m14_asset_provenance_mismatch:{symbol}")
    if (
        manifest.get("data_scope") != "PRE_HACK_ONLY"
        or manifest.get("source_policy") != "NOBITEX_PUBLIC_API_ONLY_NO_BACKFILL"
    ):
        raise ValueError(f"m14_asset_scope_mismatch:{symbol}")
    _validate_asset_safety_manifest(manifest, symbol)


def _validate_asset_safety_manifest(manifest: Mapping[str, Any], symbol: str) -> None:
    if (
        manifest.get("holdout_access") is not False
        or manifest.get("posthack_access") is not False
    ):
        raise ValueError(f"m14_asset_safety_manifest_invalid:{symbol}")
    if (
        manifest.get("private_api_calls") != 0
        or manifest.get("real_order_attempts") != 0
        or manifest.get("paper_orders") != 0
        or manifest.get("external_venue_calls") != 0
        or manifest.get("credentials_used") is not False
    ):
        raise ValueError(f"m14_asset_safety_counts_invalid:{symbol}")


def _read_asset_source(data_dir: Path, symbol: str) -> tuple[dict[str, Any], Path, str]:
    stem = f"{symbol.lower()}_1d"
    csv_path = data_dir / f"{stem}.csv"
    manifest_path = data_dir / f"{stem}.manifest.json"
    if not csv_path.is_file() or not manifest_path.is_file():
        raise ValueError(f"m14_asset_file_missing:{symbol}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    digest = sha256_file(csv_path)
    _validate_asset_source_manifest(manifest, symbol, digest)
    return manifest, csv_path, digest


def _read_asset_frame(csv_path: Path, symbol: str) -> tuple[pd.DataFrame, np.ndarray]:
    frame = pd.read_csv(csv_path)
    required = {"date", "open", "high", "low", "close", "volume"}
    if not required.issubset(frame.columns):
        raise ValueError(f"m14_asset_schema_invalid:{symbol}")
    parsed = pd.to_datetime(frame["date"], utc=True, errors="raise")
    frame = frame.copy()
    frame["timestamp"] = (parsed.astype("int64") // 1_000_000_000).astype("int64")
    frame = frame.sort_values("timestamp", kind="stable").reset_index(drop=True)
    timestamps = frame["timestamp"].astype("int64").to_numpy()
    return frame, timestamps


def _validate_asset_timestamp_bounds(
    timestamps: np.ndarray, manifest: Mapping[str, Any], symbol: str
) -> None:
    if len(np.unique(timestamps)) != len(timestamps):
        raise ValueError(f"m14_asset_duplicate_timestamps:{symbol}")
    if timestamps[0] < START_TIMESTAMP:
        raise ValueError(f"m14_asset_timestamp_out_of_prehack_bounds:{symbol}")
    expected_close = int(timestamps[-1]) + DAY_SECONDS
    if expected_close > END_TIMESTAMP:
        raise ValueError(f"m14_daily_candle_crosses_prehack_cutoff:{symbol}")
    if manifest.get("end_candle_close_timestamp") != expected_close:
        raise ValueError(f"m14_asset_candle_close_manifest_mismatch:{symbol}")


def _validate_asset_gap_manifest(
    timestamps: np.ndarray, manifest: Mapping[str, Any], symbol: str
) -> int:
    timestamp_list = [int(stamp) for stamp in timestamps]
    missing = missing_daily_intervals(timestamp_list)
    gaps = daily_gap_records(timestamp_list)
    if manifest.get("missing_daily_intervals") != missing:
        raise ValueError(f"m14_asset_manifest_gap_count_mismatch:{symbol}")
    if manifest.get("daily_gaps") != gaps:
        raise ValueError(f"m14_asset_manifest_gap_records_mismatch:{symbol}")
    tolerance_matches = (
        manifest.get("daily_interval_min_seconds") == MIN_DAILY_INTERVAL_SECONDS
        and manifest.get("daily_interval_max_seconds") == MAX_DAILY_INTERVAL_SECONDS
    )
    if not tolerance_matches:
        raise ValueError(f"m14_asset_manifest_daily_tolerance_mismatch:{symbol}")
    return missing


def _validate_asset_coverage(
    frame: pd.DataFrame,
    timestamps: np.ndarray,
    manifest: Mapping[str, Any],
    symbol: str,
) -> tuple[int, int, int]:
    _validate_asset_timestamp_bounds(timestamps, manifest, symbol)
    missing = _validate_asset_gap_manifest(timestamps, manifest, symbol)
    timestamp_list = [int(stamp) for stamp in timestamps]
    row_count = len(frame)
    history_days = observed_history_days(timestamp_list)
    coverage_matches = (
        manifest.get("row_count") == row_count
        and manifest.get("history_days") == history_days
    )
    if not coverage_matches:
        raise ValueError(f"m14_asset_manifest_coverage_mismatch:{symbol}")
    return row_count, history_days, int(missing)


def _validate_asset_prices(frame: pd.DataFrame, symbol: str) -> None:
    prices = frame[["open", "high", "low", "close"]].to_numpy(dtype=float)
    volumes = frame["volume"].to_numpy(dtype=float)
    if not np.isfinite(prices).all() or not np.isfinite(volumes).all():
        raise ValueError(f"m14_asset_non_finite_values:{symbol}")
    if (prices <= 0).any() or (volumes < 0).any():
        raise ValueError(f"m14_asset_price_or_volume_invalid:{symbol}")
    high_invalid = frame["high"].to_numpy(dtype=float) < np.maximum(
        prices[:, 0], prices[:, 3]
    )
    low_invalid = frame["low"].to_numpy(dtype=float) > np.minimum(
        prices[:, 0], prices[:, 3]
    )
    if high_invalid.any():
        raise ValueError(f"m14_asset_high_invariant_failed:{symbol}")
    if low_invalid.any():
        raise ValueError(f"m14_asset_low_invariant_failed:{symbol}")


def _has_daily_window(timestamps: np.ndarray, start: int, count: int) -> bool:
    window = timestamps[start : start + count]
    if len(window) != count:
        return False
    return all(is_acceptable_daily_interval(int(delta)) for delta in np.diff(window))


def _feature_values(
    index: int, closes: np.ndarray, quote_turnover: np.ndarray
) -> tuple[float, float, float]:
    momentum = closes[index] / closes[index - 7] - 1.0
    log_returns = np.diff(np.log(closes[index - 30 : index + 1]))
    volatility = float(np.std(log_returns, ddof=1) * math.sqrt(365.0))
    liquidity = float(math.log1p(float(np.sum(quote_turnover[index - 6 : index + 1]))))
    return float(momentum), volatility, liquidity


def _build_asset_features(
    frame: pd.DataFrame, timestamps: np.ndarray
) -> tuple[
    dict[int, tuple[float, float, float]],
    tuple[tuple[int, tuple[float, float, float], float, int], ...],
]:
    opens = frame["open"].to_numpy(dtype=float)
    closes = frame["close"].to_numpy(dtype=float)
    quote_turnover = closes * frame["volume"].to_numpy(dtype=float)
    features: dict[int, tuple[float, float, float]] = {}
    training_rows: list[tuple[int, tuple[float, float, float], float, int]] = []
    for index in range(30, len(frame)):
        if not _has_daily_window(timestamps, index - 30, 31):
            continue
        values = _feature_values(index, closes, quote_turnover)
        if not all(math.isfinite(value) for value in values):
            continue
        stamp = int(timestamps[index])
        features[stamp] = values
        if _has_daily_window(timestamps, index, 9):
            target = float(opens[index + 8] / opens[index + 1] - 1.0)
            if math.isfinite(target):
                training_rows.append(
                    (stamp, values, target, int(timestamps[index + 8]))
                )
    return features, tuple(training_rows)


def _empty_asset_panel(
    symbol: str, frame: pd.DataFrame, digest: str, manifest: Mapping[str, Any]
) -> AssetPanel:
    if manifest.get("row_count") != 0 or manifest.get("history_days") != 0:
        raise ValueError(f"m14_empty_asset_manifest_mismatch:{symbol}")
    if (
        manifest.get("start_timestamp") is not None
        or manifest.get("end_timestamp") is not None
    ):
        raise ValueError(f"m14_empty_asset_bounds_mismatch:{symbol}")
    return AssetPanel(
        symbol=symbol,
        frame=frame,
        timestamp_to_index={},
        features={},
        training_rows=(),
        row_count=0,
        history_days=0,
        missing_daily_intervals=0,
        csv_sha256=digest,
    )


def _validate_minimum_history_registration(prereg: Mapping[str, Any]) -> None:
    try:
        minimum_days = float(prereg["data"]["minimum_history_days_per_altcoin"])
    except (KeyError, TypeError, ValueError):
        raise ValueError("m14_preregistration_minimum_history_missing") from None
    if not math.isclose(minimum_days, 730.0):
        raise ValueError("m14_preregistration_minimum_history_changed")


def _load_asset(data_dir: Path, symbol: str, prereg: Mapping[str, Any]) -> AssetPanel:
    manifest, csv_path, digest = _read_asset_source(data_dir, symbol)
    frame, timestamps = _read_asset_frame(csv_path, symbol)
    if frame.empty:
        return _empty_asset_panel(symbol, frame, digest, manifest)
    row_count, history_days, missing = _validate_asset_coverage(
        frame, timestamps, manifest, symbol
    )
    _validate_asset_prices(frame, symbol)
    _validate_minimum_history_registration(prereg)
    features, training_rows = _build_asset_features(frame, timestamps)
    index_map = {int(stamp): index for index, stamp in enumerate(timestamps)}
    return AssetPanel(
        symbol=symbol,
        frame=frame,
        timestamp_to_index=index_map,
        features=features,
        training_rows=training_rows,
        row_count=row_count,
        history_days=history_days,
        missing_daily_intervals=missing,
        csv_sha256=digest,
    )


def _load_btc_benchmark(path: Path) -> tuple[np.ndarray, np.ndarray, str]:
    if not path.is_file():
        raise ValueError("m14_btc_benchmark_file_missing")
    digest = sha256_file(path)
    if digest != BTC_SHA256:
        raise ValueError("m14_btc_benchmark_sha256_mismatch")
    frame = pd.read_csv(path)
    if not {"date", "close"}.issubset(frame.columns):
        raise ValueError("m14_btc_benchmark_schema_invalid")
    parsed = pd.to_datetime(frame["date"], utc=True, errors="raise")
    stamps = (parsed.astype("int64") // 1_000_000_000).to_numpy(dtype=np.int64)
    closes = frame["close"].to_numpy(dtype=float)
    if len(stamps) != 31_801 or not np.isfinite(closes).all() or (closes <= 0).any():
        raise ValueError("m14_btc_benchmark_data_invalid")
    if np.any(np.diff(stamps) != 3600):
        raise ValueError("m14_btc_benchmark_grid_invalid")
    if stamps[0] != 1_635_712_200 or stamps[-1] != 1_750_192_200:
        raise ValueError("m14_btc_benchmark_bounds_invalid")
    completed = stamps + 3600 <= END_TIMESTAMP
    return stamps[completed], closes[completed], digest


def _btc_close_at_or_before(
    timestamps: np.ndarray, closes: np.ndarray, epoch: int
) -> float | None:
    candle_closes = timestamps + 3600
    index = int(np.searchsorted(candle_closes, epoch, side="right") - 1)
    if index < 0:
        return None
    return float(closes[index])


def _execute_selected_asset(
    panel: AssetPanel, decision_timestamp: int, stop_loss: float, take_profit: float
) -> tuple[float, str] | None:
    index = panel.timestamp_to_index.get(decision_timestamp)
    if index is None or index + 8 >= panel.row_count:
        return None
    frame = panel.frame
    timestamps = frame["timestamp"].to_numpy(dtype=np.int64)
    required = timestamps[index : index + 9]
    if not _has_daily_window(required, 0, 9):
        return None
    entry_price = float(frame.iloc[index + 1]["open"])
    bars: list[dict[str, float]] = []
    for offset in range(1, 8):
        row = frame.iloc[index + offset]
        bars.append(
            {
                "open": float(row["open"]),
                "high": float(row["high"]),
                "low": float(row["low"]),
                "close": float(row["close"]),
            }
        )
    bars[-1]["time_exit_open"] = float(frame.iloc[index + 8]["open"])
    return simulate_trade(
        entry_price=entry_price,
        holding_bars=bars,
        stop_loss=stop_loss,
        take_profit=take_profit,
    )


def _net_cohort_rows(
    cohorts: list[dict[str, Any]], cost_bps: int
) -> list[dict[str, Any]]:
    cohort_rows: list[dict[str, Any]] = []
    for cohort in cohorts:
        net_returns = [
            apply_round_trip_cost(float(item["gross_return"]), cost_bps)
            for item in cohort["trades"]
        ]
        if len(net_returns) == 2:
            cohort_rows.append(
                {
                    "decision_timestamp": cohort["decision_timestamp"],
                    "selected_symbols": cohort["selected_symbols"],
                    "net_trade_returns": net_returns,
                    "portfolio_return": float(sum(net_returns) / 2.0),
                }
            )
    return cohort_rows


def _fold_metrics(
    cohort_rows: list[dict[str, Any]], fold_count: int
) -> list[dict[str, Any]]:
    fold_size = math.ceil(len(cohort_rows) / fold_count) if cohort_rows else 0
    folds: list[dict[str, Any]] = []
    for fold_index in range(fold_count):
        start = fold_index * fold_size
        end = min(start + fold_size, len(cohort_rows))
        items = cohort_rows[start:end] if fold_size else []
        if items:
            fold_trades = [
                value for item in items for value in item["net_trade_returns"]
            ]
            fold_cohorts = [float(item["portfolio_return"]) for item in items]
            folds.append(
                {
                    "fold": fold_index + 1,
                    "start_timestamp": items[0]["decision_timestamp"],
                    "end_timestamp": items[-1]["decision_timestamp"],
                    **calculate_metrics(fold_trades, fold_cohorts),
                }
            )
    return folds


def _economic_gate_results(overall: Mapping[str, Any]) -> dict[str, bool]:
    profit_factor = overall["net_profit_factor"]
    return {
        "net_profit_factor_gte_1_10": (
            profit_factor is not None and float(profit_factor) >= 1.10
        ),
        "completed_asset_trades_gte_50": (
            int(overall["completed_asset_trades"] or 0) >= 50
        ),
        "max_drawdown_lte_15pct": (float(overall["max_drawdown"] or 0.0) <= 0.15),
    }


def _evaluate_cost(
    *, cost_bps: int, cohorts: list[dict[str, Any]], fold_count: int = 4
) -> dict[str, Any]:
    cohort_rows = _net_cohort_rows(cohorts, cost_bps)
    trade_returns = [value for row in cohort_rows for value in row["net_trade_returns"]]
    portfolio_returns = [float(row["portfolio_return"]) for row in cohort_rows]
    overall = calculate_metrics(trade_returns, portfolio_returns)
    return {
        **overall,
        "folds": _fold_metrics(cohort_rows, fold_count),
        "gate_results": _economic_gate_results(overall),
        "cohort_count": len(cohort_rows),
    }


def _load_locked_preregistration(path: Path) -> tuple[dict[str, Any], dict[str, Any]]:
    prereg = json.loads(path.read_text(encoding="utf-8"))
    registration = prereg["preregistration"]
    if registration.get("status") != "PREREGISTERED_LOCKED":
        raise ValueError("m14_preregistration_not_locked")
    if registration.get("trial_id") != "NOBITEX-M14-5ALT-RIDGE-TOP2-7D-01":
        raise ValueError("m14_trial_identity_mismatch")
    if tuple(prereg["assets"]["altcoin_universe"]) != SYMBOLS:
        raise ValueError("m14_registered_universe_mismatch")
    if float(prereg["model"]["alpha"]) != 1.0:
        raise ValueError("m14_ridge_alpha_mismatch")
    if (
        prereg["portfolio"]["stop_loss"] != 0.10
        or prereg["portfolio"]["take_profit"] != 0.20
    ):
        raise ValueError("m14_barrier_config_mismatch")
    return prereg, registration


def _validate_aggregate_manifest(aggregate: Mapping[str, Any]) -> None:
    checks = [
        set(aggregate.get("symbols", {})) == set(SYMBOLS),
        aggregate.get("provider") == "Nobitex public UDF history API",
        aggregate.get("data_scope") == "PRE_HACK_ONLY",
        aggregate.get("source_policy") == "NOBITEX_PUBLIC_API_ONLY_NO_BACKFILL",
        aggregate.get("new_btc_capture") is False,
        aggregate.get("holdout_access") is False,
        aggregate.get("posthack_access") is False,
        aggregate.get("public_api_only") is True,
        aggregate.get("credentials_used") is False,
        aggregate.get("private_api_calls") == 0,
        aggregate.get("external_venue_calls") == 0,
        aggregate.get("paper_orders") == 0,
        aggregate.get("real_order_attempts") == 0,
    ]
    if not all(checks):
        raise ValueError("m14_aggregate_manifest_scope_invalid")


def _load_verified_market_data(
    data_dir: Path,
    btc_csv: Path,
    prereg: Mapping[str, Any],
) -> tuple[dict[str, AssetPanel], np.ndarray, np.ndarray, str, str, dict[str, Any]]:
    aggregate_path = data_dir / "m14_data_manifest.json"
    checksum_path = data_dir / "m14_data_manifest.json.sha256"
    if not aggregate_path.is_file() or not checksum_path.is_file():
        raise ValueError("m14_aggregate_manifest_or_checksum_missing")
    aggregate_digest = sha256_file(aggregate_path)
    expected_digest = checksum_path.read_text(encoding="utf-8").split()[0]
    if aggregate_digest != expected_digest:
        raise ValueError("m14_aggregate_manifest_sha256_mismatch")
    aggregate = json.loads(aggregate_path.read_text(encoding="utf-8"))
    _validate_aggregate_manifest(aggregate)
    panels = {symbol: _load_asset(data_dir, symbol, prereg) for symbol in SYMBOLS}
    btc_timestamps, btc_closes, btc_digest = _load_btc_benchmark(btc_csv)
    return (
        panels,
        btc_timestamps,
        btc_closes,
        btc_digest,
        aggregate_digest,
        aggregate,
    )


def _history_report(data_dir: Path, panels: Mapping[str, AssetPanel]) -> dict[str, Any]:
    report: dict[str, Any] = {}
    for symbol, panel in panels.items():
        manifest = json.loads(
            (data_dir / f"{symbol.lower()}_1d.manifest.json").read_text(
                encoding="utf-8"
            )
        )
        report[symbol] = {
            "row_count": panel.row_count,
            "history_days": panel.history_days,
            "minimum_two_year_history_met": panel.history_days >= 730,
            "missing_daily_intervals": panel.missing_daily_intervals,
            "daily_gaps": manifest.get("daily_gaps", []),
            "daily_interval_min_seconds": manifest.get("daily_interval_min_seconds"),
            "daily_interval_max_seconds": manifest.get("daily_interval_max_seconds"),
            "start_timestamp": (
                int(panel.frame.iloc[0]["timestamp"]) if panel.row_count else None
            ),
            "end_timestamp": (
                int(panel.frame.iloc[-1]["timestamp"]) if panel.row_count else None
            ),
            "csv_sha256": panel.csv_sha256,
            "request_errors": manifest.get("request_errors", []),
        }
    return report


def _empty_cost_metrics() -> dict[str, Any]:
    return {
        "net_profit_factor": None,
        "max_drawdown": None,
        "completed_asset_trades": 0,
        "completed_cohorts": 0,
        "ending_nav_multiple": 1.0,
        "folds": [],
        "gate_results": {
            "net_profit_factor_gte_1_10": False,
            "completed_asset_trades_gte_50": False,
            "max_drawdown_lte_15pct": False,
        },
        "cohort_count": 0,
    }


def _safety_report() -> dict[str, Any]:
    return {
        "Champion": None,
        "order_permission": False,
        "trading_authorization": "NO-GO",
        "private_api_calls": 0,
        "exchange_network_calls_during_evaluation": 0,
        "real_order_attempts": 0,
        "paper_orders": 0,
        "holdout_access": False,
        "posthack_access": False,
        "new_btc_capture": False,
        "external_venue_access": False,
        "paid_services_or_data": False,
        "main_branch_modified": False,
    }


def _prereg_model_report() -> dict[str, Any]:
    return {
        "estimator": "StandardScaler + Ridge",
        "alpha": 1.0,
        "features": list(FEATURE_COLUMNS),
        "target": "open[t+8] / open[t+1] - 1",
        "fit_scope": "five altcoins only; BTC excluded",
    }


def _portfolio_report(
    btc_digest: str, benchmark_returns: Sequence[float]
) -> dict[str, Any]:
    return {
        "selection": "top two of five; Long-only; equal weight",
        "rebalance_days": 7,
        "stop_loss": 0.10,
        "take_profit": 0.20,
        "benchmark_symbol": "BTCUSDT",
        "benchmark_sha256": btc_digest,
        "benchmark_role": "benchmark only; never ranked or held",
        "btc_mean_forward_7d_return": (
            float(np.mean(benchmark_returns)) if benchmark_returns else None
        ),
        "btc_benchmark_observations": len(benchmark_returns),
    }


def _write_report(output_dir: Path, report: dict[str, Any]) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "m14_cross_sectional_report.json"
    report_path.write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return report


def _build_blocked_report(
    *,
    output_dir: Path,
    preregistration_path: Path,
    registration: Mapping[str, Any],
    data_dir: Path,
    history: dict[str, Any],
    aggregate: Mapping[str, Any],
    aggregate_digest: str,
    btc_digest: str,
) -> dict[str, Any]:
    report = {
        "schema_version": "alix.m14.cross-sectional-momentum-report.v1",
        "trial_id": registration["trial_id"],
        "evaluation_status": "BLOCKED_DATA",
        "overall_verdict": "BLOCKED_DATA",
        "data_status": "NO_COMMON_VALID_DAILY_FEATURES",
        "commit_sha": "",
        "preregistration_sha256": sha256_file(preregistration_path),
        "data_directory": str(data_dir),
        "data_provider": "Nobitex public UDF history API only",
        "data_scope": "PRE_HACK_ONLY",
        "history_by_symbol": history,
        "data_manifest_sha256": aggregate_digest,
        "capture_status": aggregate.get("capture_status"),
        "model": _prereg_model_report(),
        "portfolio": _portfolio_report(btc_digest, []),
        "common_feature_start_timestamp": None,
        "oos_start_timestamp": None,
        "oos_decision_count": 0,
        "completed_cohorts": 0,
        "skipped_decisions": {"no_common_features": 0},
        "cost_scenarios": {
            "50": _empty_cost_metrics(),
            "90": _empty_cost_metrics(),
        },
        "economic_gates": {
            "net_profit_factor_gte": 1.10,
            "completed_asset_trades_gte": 50,
            "max_drawdown_lte": 0.15,
            "both_cost_scenarios_required": True,
        },
        "safety": _safety_report(),
    }
    return _write_report(output_dir, report)


def _matured_training_rows(
    panel_training: Sequence[tuple[int, str, tuple[float, float, float], float, int]],
    decision_timestamp: int,
    decision_time: int,
) -> list[tuple[int, str, tuple[float, float, float], float, int]]:
    return [
        item
        for item in panel_training
        if item[4] <= decision_time and item[0] < decision_timestamp
    ]


def _predict_top_two(
    *,
    model: Pipeline,
    training: Sequence[tuple[int, str, tuple[float, float, float], float, int]],
    panels: Mapping[str, AssetPanel],
    decision_timestamp: int,
) -> tuple[list[str] | None, str | None]:
    if len(training) < 250:
        return None, "training_not_ready"
    features = [panels[symbol].features.get(decision_timestamp) for symbol in SYMBOLS]
    if any(feature is None for feature in features):
        return None, "missing_features"
    x_train = np.asarray([item[2] for item in training], dtype=float)
    y_train = np.asarray([item[3] for item in training], dtype=float)
    if not np.isfinite(x_train).all() or not np.isfinite(y_train).all():
        raise ValueError("m14_training_matrix_non_finite")
    x_predict = np.asarray(features, dtype=float)
    model.fit(x_train, y_train)
    predictions = model.predict(x_predict)
    scores = {symbol: float(predictions[index]) for index, symbol in enumerate(SYMBOLS)}
    return select_top_two(scores), None


def _build_cohort(
    *,
    selected: Sequence[str],
    panels: Mapping[str, AssetPanel],
    decision_timestamp: int,
    stop_loss: float,
    take_profit: float,
) -> dict[str, Any] | None:
    trades: list[dict[str, Any]] = []
    for symbol in selected:
        execution = _execute_selected_asset(
            panels[symbol],
            decision_timestamp,
            stop_loss,
            take_profit,
        )
        if execution is None:
            return None
        gross_return, exit_reason = execution
        trades.append(
            {
                "symbol": symbol,
                "gross_return": gross_return,
                "exit_reason": exit_reason,
            }
        )
    return {
        "decision_timestamp": decision_timestamp,
        "selected_symbols": list(selected),
        "trades": trades,
    }


def _benchmark_forward_return(
    timestamps: np.ndarray, closes: np.ndarray, decision_time: int
) -> float | None:
    current = _btc_close_at_or_before(timestamps, closes, decision_time)
    future = _btc_close_at_or_before(timestamps, closes, decision_time + WEEK_SECONDS)
    if current is None or future is None:
        return None
    return future / current - 1.0


def _build_training_panel(
    panels: Mapping[str, AssetPanel],
) -> list[tuple[int, str, tuple[float, float, float], float, int]]:
    training_rows: list[tuple[int, str, tuple[float, float, float], float, int]] = []
    for symbol, panel in panels.items():
        training_rows.extend(
            (stamp, symbol, features, target, label_end)
            for stamp, features, target, label_end in panel.training_rows
        )
    training_rows.sort(key=lambda item: (item[0], item[1]))
    return training_rows


def _decision_timestamps(
    panels: Mapping[str, AssetPanel], first_common: int
) -> list[int]:
    common = sorted(
        set.intersection(*(set(panel.features) for panel in panels.values()))
    )
    day_indices = daily_step_indices(common)
    return [
        stamp
        for stamp, elapsed_days in zip(common, day_indices)
        if elapsed_days >= 365 and elapsed_days % 7 == 0
    ]


def _evaluate_decision(
    *,
    timestamp: int,
    model: Pipeline,
    panel_training: Sequence[tuple[int, str, tuple[float, float, float], float, int]],
    panels: Mapping[str, AssetPanel],
    btc_timestamps: np.ndarray,
    btc_closes: np.ndarray,
    prereg: Mapping[str, Any],
) -> tuple[dict[str, Any] | None, str | None, float | None]:
    next_daily_opens: list[int] = []
    for panel in panels.values():
        index = panel.timestamp_to_index.get(timestamp)
        if index is None or index + 1 >= panel.row_count:
            return None, "missing_features", None
        next_daily_opens.append(int(panel.frame.iloc[index + 1]["timestamp"]))
    decision_time = max(next_daily_opens)
    training = _matured_training_rows(panel_training, timestamp, decision_time)
    selected, reason = _predict_top_two(
        model=model,
        training=training,
        panels=panels,
        decision_timestamp=timestamp,
    )
    if reason is not None:
        return None, reason, None
    cohort = _build_cohort(
        selected=selected or [],
        panels=panels,
        decision_timestamp=timestamp,
        stop_loss=float(prereg["portfolio"]["stop_loss"]),
        take_profit=float(prereg["portfolio"]["take_profit"]),
    )
    if cohort is None:
        return None, "execution_path_incomplete", None
    benchmark = _benchmark_forward_return(btc_timestamps, btc_closes, decision_time)
    return cohort, None, benchmark


def _run_walk_forward(
    *,
    panels: Mapping[str, AssetPanel],
    btc_timestamps: np.ndarray,
    btc_closes: np.ndarray,
    first_common: int,
    prereg: Mapping[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, int], list[float], list[int]]:
    panel_training = _build_training_panel(panels)
    decisions = _decision_timestamps(panels, first_common)
    model = Pipeline(steps=[("scale", StandardScaler()), ("ridge", Ridge(alpha=1.0))])
    cohorts: list[dict[str, Any]] = []
    skipped = {
        "missing_features": 0,
        "training_not_ready": 0,
        "execution_path_incomplete": 0,
    }
    benchmark_returns: list[float] = []
    for timestamp in decisions:
        cohort, reason, benchmark = _evaluate_decision(
            timestamp=timestamp,
            model=model,
            panel_training=panel_training,
            panels=panels,
            btc_timestamps=btc_timestamps,
            btc_closes=btc_closes,
            prereg=prereg,
        )
        if reason is not None:
            skipped[reason] += 1
            continue
        if cohort is not None:
            cohorts.append(cohort)
        if benchmark is not None:
            benchmark_returns.append(benchmark)
    return cohorts, skipped, benchmark_returns, decisions


def run_evaluation(
    *,
    data_dir: Path,
    btc_csv: Path,
    preregistration_path: Path,
    output_dir: Path,
    commit_sha: str,
) -> dict[str, Any]:
    prereg, registration = _load_locked_preregistration(preregistration_path)
    (
        panels,
        btc_timestamps,
        btc_closes,
        btc_digest,
        aggregate_digest,
        aggregate,
    ) = _load_verified_market_data(data_dir, btc_csv, prereg)
    history = _history_report(data_dir, panels)
    common_features = set.intersection(
        *(set(panel.features) for panel in panels.values())
    )
    ordered_common = sorted(common_features)
    if not ordered_common:
        blocked = _build_blocked_report(
            output_dir=output_dir,
            preregistration_path=preregistration_path,
            registration=registration,
            data_dir=data_dir,
            history=history,
            aggregate=aggregate,
            aggregate_digest=aggregate_digest,
            btc_digest=btc_digest,
        )
        blocked["commit_sha"] = commit_sha
        return _write_report(output_dir, blocked)

    first_common = ordered_common[0]
    data_status = (
        "HISTORY_SHORTFALL"
        if min(panel.history_days for panel in panels.values()) < 730
        else "TWO_YEAR_HISTORY_AVAILABLE"
    )
    cohorts, skipped, benchmark_returns, decisions = _run_walk_forward(
        panels=panels,
        btc_timestamps=btc_timestamps,
        btc_closes=btc_closes,
        first_common=first_common,
        prereg=prereg,
    )
    cost_results = {
        str(cost): _evaluate_cost(cost_bps=cost, cohorts=cohorts) for cost in (50, 90)
    }
    both_pass = all(
        all(result["gate_results"].values()) for result in cost_results.values()
    )
    verdict = (
        "PASS_RESEARCH_ONLY" if both_pass else ("NO_GO" if cohorts else "BLOCKED_DATA")
    )
    oos_start = first_common + 365 * DAY_SECONDS
    report = {
        "schema_version": "alix.m14.cross-sectional-momentum-report.v1",
        "trial_id": registration["trial_id"],
        "evaluation_status": "COMPLETED" if cohorts else "BLOCKED_DATA",
        "overall_verdict": verdict,
        "data_status": data_status,
        "commit_sha": commit_sha,
        "preregistration_sha256": sha256_file(preregistration_path),
        "data_directory": str(data_dir),
        "data_provider": "Nobitex public UDF history API only",
        "data_scope": "PRE_HACK_ONLY",
        "history_by_symbol": history,
        "data_manifest_sha256": aggregate_digest,
        "capture_status": aggregate.get("capture_status"),
        "common_feature_start_timestamp": first_common,
        "oos_start_timestamp": oos_start,
        "oos_decision_count": len(decisions),
        "completed_cohorts": len(cohorts),
        "skipped_decisions": skipped,
        "model": _prereg_model_report(),
        "portfolio": _portfolio_report(btc_digest, benchmark_returns),
        "cost_scenarios": cost_results,
        "economic_gates": {
            "net_profit_factor_gte": 1.10,
            "completed_asset_trades_gte": 50,
            "max_drawdown_lte": 0.15,
            "both_cost_scenarios_required": True,
        },
        "safety": _safety_report(),
    }
    return _write_report(output_dir, report)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", type=Path, required=True)
    parser.add_argument(
        "--btc-csv",
        type=Path,
        default=Path("data/nobitex/prehack/nobitex-btcusdt-1h.csv"),
    )
    parser.add_argument(
        "--preregistration",
        type=Path,
        default=Path("config/m14/cross_sectional_momentum_preregistration.json"),
    )
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--commit-sha", default="UNKNOWN")
    args = parser.parse_args()
    report = run_evaluation(
        data_dir=args.data_dir,
        btc_csv=args.btc_csv,
        preregistration_path=args.preregistration,
        output_dir=args.output_dir,
        commit_sha=args.commit_sha,
    )
    print(json.dumps(report, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
