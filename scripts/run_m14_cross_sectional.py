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

SYMBOLS = ("ETHUSDT", "ADAUSDT", "XRPUSDT", "DOGEUSDT", "LINKUSDT")
BTC_SHA256 = "0aa13607d1da68c4720919f233635bb33d34048e5bd67d3ecc2ce9bb7c2b462e"
START_TIMESTAMP = 1_635_712_200
END_TIMESTAMP = 1_750_192_200
DAY_SECONDS = 86_400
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
        if opened <= stop_price:
            return opened / entry_price - 1.0, "STOP_GAP"
        stop_touched = low <= stop_price
        target_touched = high >= target_price
        if stop_touched:
            return stop_price / entry_price - 1.0, "STOP"
        if target_touched:
            return target_price / entry_price - 1.0, "TAKE_PROFIT"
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


def _load_asset(data_dir: Path, symbol: str, prereg: Mapping[str, Any]) -> AssetPanel:
    stem = f"{symbol.lower()}_1d"
    csv_path = data_dir / f"{stem}.csv"
    manifest_path = data_dir / f"{stem}.manifest.json"
    if not csv_path.is_file() or not manifest_path.is_file():
        raise ValueError(f"m14_asset_file_missing:{symbol}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    digest = sha256_file(csv_path)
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
    if (
        manifest.get("holdout_access") is not False
        or manifest.get("posthack_access") is not False
    ):
        raise ValueError(f"m14_asset_safety_manifest_invalid:{symbol}")
    if (
        manifest.get("private_api_calls") != 0
        or manifest.get("real_order_attempts") != 0
    ):
        raise ValueError(f"m14_asset_safety_counts_invalid:{symbol}")

    frame = pd.read_csv(csv_path)
    required = {"date", "open", "high", "low", "close", "volume"}
    if not required.issubset(frame.columns) or frame.empty:
        raise ValueError(f"m14_asset_schema_invalid:{symbol}")
    parsed = pd.to_datetime(frame["date"], utc=True, errors="raise")
    frame = frame.copy()
    frame["timestamp"] = (parsed.astype("int64") // 1_000_000_000).astype("int64")
    frame = frame.sort_values("timestamp", kind="stable").reset_index(drop=True)
    if frame.empty:
        if manifest.get("row_count") != 0 or manifest.get("history_days") != 0:
            raise ValueError(f"m14_empty_asset_manifest_mismatch:{symbol}")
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
    timestamps = frame["timestamp"].astype("int64").to_numpy()
    if len(np.unique(timestamps)) != len(timestamps):
        raise ValueError(f"m14_asset_duplicate_timestamps:{symbol}")
    if timestamps[0] < START_TIMESTAMP or timestamps[-1] + DAY_SECONDS > END_TIMESTAMP:
        raise ValueError(f"m14_asset_timestamp_out_of_prehack_bounds:{symbol}")
    expected_candle_close = int(timestamps[-1]) + DAY_SECONDS
    if manifest.get("end_candle_close_timestamp") != expected_candle_close:
        raise ValueError(f"m14_asset_candle_close_manifest_mismatch:{symbol}")
    if expected_candle_close > END_TIMESTAMP:
        raise ValueError(f"m14_daily_candle_crosses_prehack_cutoff:{symbol}")
    prices = frame[["open", "high", "low", "close"]].to_numpy(dtype=float)
    volumes = frame["volume"].to_numpy(dtype=float)
    if not np.isfinite(prices).all() or not np.isfinite(volumes).all():
        raise ValueError(f"m14_asset_non_finite_values:{symbol}")
    if (prices <= 0).any() or (volumes < 0).any():
        raise ValueError(f"m14_asset_price_or_volume_invalid:{symbol}")
    if (
        frame["high"].to_numpy(dtype=float) < np.maximum(prices[:, 0], prices[:, 3])
    ).any():
        raise ValueError(f"m14_asset_high_invariant_failed:{symbol}")
    if (
        frame["low"].to_numpy(dtype=float) > np.minimum(prices[:, 0], prices[:, 3])
    ).any():
        raise ValueError(f"m14_asset_low_invariant_failed:{symbol}")

    missing = int(
        sum(
            max(0, (int(right) - int(left)) // DAY_SECONDS - 1)
            for left, right in zip(timestamps, timestamps[1:])
        )
    )
    row_count = len(frame)
    history_days = int((int(timestamps[-1]) - int(timestamps[0])) // DAY_SECONDS + 1)
    if (
        manifest.get("row_count") != row_count
        or manifest.get("history_days") != history_days
    ):
        raise ValueError(f"m14_asset_manifest_coverage_mismatch:{symbol}")
    if manifest.get("missing_daily_intervals") != missing:
        raise ValueError(f"m14_asset_manifest_gap_count_mismatch:{symbol}")
    if not math.isclose(
        float(prereg["data"]["minimum_history_days_per_symbol"]), 730.0
    ):
        raise ValueError("m14_preregistration_minimum_history_changed")

    opens = frame["open"].to_numpy(dtype=float)
    highs = frame["high"].to_numpy(dtype=float)
    lows = frame["low"].to_numpy(dtype=float)
    closes = frame["close"].to_numpy(dtype=float)
    quote_turnover = closes * volumes
    features: dict[int, tuple[float, float, float]] = {}
    training_rows: list[tuple[int, tuple[float, float, float], float, int]] = []
    for index in range(30, row_count):
        window_stamps = timestamps[index - 30 : index + 1]
        if not np.all(np.diff(window_stamps) == DAY_SECONDS):
            continue
        momentum = closes[index] / closes[index - 7] - 1.0
        log_returns = np.diff(np.log(closes[index - 30 : index + 1]))
        volatility = float(np.std(log_returns, ddof=1) * math.sqrt(365.0))
        liquidity = float(
            math.log1p(float(np.sum(quote_turnover[index - 6 : index + 1])))
        )
        values = (float(momentum), volatility, liquidity)
        if not all(math.isfinite(value) for value in values):
            continue
        stamp = int(timestamps[index])
        features[stamp] = values
        future_stamps = timestamps[index : index + 9]
        if index + 8 < row_count and np.all(np.diff(future_stamps) == DAY_SECONDS):
            target = float(opens[index + 8] / opens[index + 1] - 1.0)
            if math.isfinite(target):
                training_rows.append(
                    (stamp, values, target, int(timestamps[index + 8]))
                )

    _ = opens, highs, lows
    index_map = {int(stamp): index for index, stamp in enumerate(timestamps)}
    return AssetPanel(
        symbol=symbol,
        frame=frame,
        timestamp_to_index=index_map,
        features=features,
        training_rows=tuple(training_rows),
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
    if len(required) != 9 or not np.all(np.diff(required) == DAY_SECONDS):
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


def _evaluate_cost(
    *,
    cost_bps: int,
    cohorts: list[dict[str, Any]],
    fold_count: int = 4,
) -> dict[str, Any]:
    trade_returns: list[float] = []
    cohort_returns: list[float] = []
    cohort_rows: list[dict[str, Any]] = []
    for cohort in cohorts:
        net_returns = [
            apply_round_trip_cost(float(item["gross_return"]), cost_bps)
            for item in cohort["trades"]
        ]
        if len(net_returns) != 2:
            continue
        cohort_return = float(sum(net_returns) / 2.0)
        trade_returns.extend(net_returns)
        cohort_returns.append(cohort_return)
        cohort_rows.append(
            {
                "decision_timestamp": cohort["decision_timestamp"],
                "selected_symbols": cohort["selected_symbols"],
                "net_trade_returns": net_returns,
                "portfolio_return": cohort_return,
            }
        )
    overall = calculate_metrics(trade_returns, cohort_returns)
    fold_size = math.ceil(len(cohort_rows) / fold_count) if cohort_rows else 0
    folds: list[dict[str, Any]] = []
    for fold_index in range(fold_count):
        start = fold_index * fold_size
        end = min(start + fold_size, len(cohort_rows))
        items = cohort_rows[start:end] if fold_size else []
        fold_trades = [value for item in items for value in item["net_trade_returns"]]
        fold_cohorts = [float(item["portfolio_return"]) for item in items]
        if items:
            folds.append(
                {
                    "fold": fold_index + 1,
                    "start_timestamp": items[0]["decision_timestamp"],
                    "end_timestamp": items[-1]["decision_timestamp"],
                    **calculate_metrics(fold_trades, fold_cohorts),
                }
            )
    return {
        **overall,
        "folds": folds,
        "gate_results": {
            "net_profit_factor_gte_1_10": (
                overall["net_profit_factor"] is not None
                and float(overall["net_profit_factor"]) >= 1.10
            ),
            "completed_asset_trades_gte_50": (
                int(overall["completed_asset_trades"] or 0) >= 50
            ),
            "max_drawdown_lte_15pct": (
                float(overall["max_drawdown"] or 0.0) <= 0.15
            ),
        },
        "cohort_count": len(cohort_rows),
    }


def run_evaluation(
    *,
    data_dir: Path,
    btc_csv: Path,
    preregistration_path: Path,
    output_dir: Path,
    commit_sha: str,
) -> dict[str, Any]:
    prereg = json.loads(preregistration_path.read_text(encoding="utf-8"))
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

    aggregate_path = data_dir / "m14_data_manifest.json"
    aggregate_hash_path = data_dir / "m14_data_manifest.json.sha256"
    if not aggregate_path.is_file() or not aggregate_hash_path.is_file():
        raise ValueError("m14_aggregate_manifest_or_checksum_missing")
    aggregate_digest = sha256_file(aggregate_path)
    expected_aggregate_digest = aggregate_hash_path.read_text(encoding="utf-8").split()[
        0
    ]
    if aggregate_digest != expected_aggregate_digest:
        raise ValueError("m14_aggregate_manifest_sha256_mismatch")
    aggregate_manifest = json.loads(aggregate_path.read_text(encoding="utf-8"))
    if (
        set(aggregate_manifest.get("symbols", {})) != set(SYMBOLS)
        or aggregate_manifest.get("provider") != "Nobitex public UDF history API"
        or aggregate_manifest.get("data_scope") != "PRE_HACK_ONLY"
        or aggregate_manifest.get("source_policy")
        != "NOBITEX_PUBLIC_API_ONLY_NO_BACKFILL"
        or aggregate_manifest.get("new_btc_capture") is not False
        or aggregate_manifest.get("holdout_access") is not False
        or aggregate_manifest.get("posthack_access") is not False
    ):
        raise ValueError("m14_aggregate_manifest_scope_invalid")
    panels = {symbol: _load_asset(data_dir, symbol, prereg) for symbol in SYMBOLS}
    btc_timestamps, btc_closes, btc_digest = _load_btc_benchmark(btc_csv)
    common_features = set.intersection(
        *(set(panel.features) for panel in panels.values())
    )
    ordered_common = sorted(common_features)
    first_common = ordered_common[0] if ordered_common else None

    history_report = {
        symbol: {
            "row_count": panel.row_count,
            "history_days": panel.history_days,
            "minimum_two_year_history_met": panel.history_days >= 730,
            "missing_daily_intervals": panel.missing_daily_intervals,
            "start_timestamp": (
                int(panel.frame.iloc[0]["timestamp"]) if panel.row_count else None
            ),
            "end_timestamp": (
                int(panel.frame.iloc[-1]["timestamp"]) if panel.row_count else None
            ),
            "csv_sha256": panel.csv_sha256,
            "request_errors": (
                json.loads(
                    (data_dir / f"{symbol.lower()}_1d.manifest.json").read_text(
                        encoding="utf-8"
                    )
                ).get("request_errors", [])
            ),
        }
        for symbol, panel in panels.items()
    }
    if first_common is None:
        output_dir.mkdir(parents=True, exist_ok=True)
        blocked_metrics: dict[str, Any] = {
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
        report = {
            "schema_version": "alix.m14.cross-sectional-momentum-report.v1",
            "trial_id": registration["trial_id"],
            "evaluation_status": "BLOCKED_DATA",
            "overall_verdict": "BLOCKED_DATA",
            "data_status": "NO_COMMON_VALID_DAILY_FEATURES",
            "commit_sha": commit_sha,
            "preregistration_sha256": sha256_file(preregistration_path),
            "data_directory": str(data_dir),
            "data_provider": "Nobitex public UDF history API only",
            "data_scope": "PRE_HACK_ONLY",
            "history_by_symbol": history_report,
            "data_manifest_sha256": aggregate_digest,
            "capture_status": aggregate_manifest.get("capture_status"),
            "model": {
                "estimator": "StandardScaler + Ridge",
                "alpha": 1.0,
                "features": list(FEATURE_COLUMNS),
                "target": "open[t+8] / open[t+1] - 1",
                "fit_scope": "five altcoins only; BTC excluded",
            },
            "portfolio": {
                "selection": "top two of five; Long-only; equal weight",
                "rebalance_days": 7,
                "stop_loss": 0.10,
                "take_profit": 0.20,
                "benchmark_symbol": "BTCUSDT",
                "benchmark_sha256": btc_digest,
                "benchmark_role": "benchmark only; never ranked or held",
                "btc_mean_forward_7d_return": None,
                "btc_benchmark_observations": 0,
            },
            "common_feature_start_timestamp": None,
            "oos_start_timestamp": None,
            "oos_decision_count": 0,
            "completed_cohorts": 0,
            "skipped_decisions": {"no_common_features": 0},
            "cost_scenarios": {"50": blocked_metrics, "90": blocked_metrics},
            "economic_gates": {
                "net_profit_factor_gte": 1.10,
                "completed_asset_trades_gte": 50,
                "max_drawdown_lte": 0.15,
                "both_cost_scenarios_required": True,
            },
            "safety": {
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
            },
        }
        report_path = output_dir / "m14_cross_sectional_report.json"
        report_path.write_text(
            json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
            encoding="utf-8",
        )
        return report
    if min(panel.history_days for panel in panels.values()) < 730:
        data_status = "HISTORY_SHORTFALL"
    else:
        data_status = "TWO_YEAR_HISTORY_AVAILABLE"

    panel_training: list[tuple[int, str, tuple[float, float, float], float, int]] = []
    for symbol, panel in panels.items():
        panel_training.extend(
            (stamp, symbol, features, target, label_end)
            for stamp, features, target, label_end in panel.training_rows
        )
    panel_training.sort(key=lambda item: (item[0], item[1]))

    cohorts: list[dict[str, Any]] = []
    skipped = {
        "missing_features": 0,
        "training_not_ready": 0,
        "execution_path_incomplete": 0,
    }
    oos_start = first_common + 365 * DAY_SECONDS
    decision_timestamps = [
        stamp
        for stamp in ordered_common
        if stamp >= oos_start and (stamp - first_common) % WEEK_SECONDS == 0
    ]
    benchmark_returns: list[float] = []
    model = Pipeline(
        steps=[
            ("scale", StandardScaler()),
            ("ridge", Ridge(alpha=1.0)),
        ]
    )
    for decision_timestamp in decision_timestamps:
        decision_time = decision_timestamp + DAY_SECONDS
        training = [
            item
            for item in panel_training
            if item[4] <= decision_time and item[0] < decision_timestamp
        ]
        if len(training) < 250:
            skipped["training_not_ready"] += 1
            continue
        x_train = np.asarray([item[2] for item in training], dtype=float)
        y_train = np.asarray([item[3] for item in training], dtype=float)
        if not np.isfinite(x_train).all() or not np.isfinite(y_train).all():
            raise ValueError("m14_training_matrix_non_finite")
        scores: dict[str, float] = {}
        x_predict: list[tuple[float, float, float]] = []
        prediction_symbols: list[str] = []
        for symbol in SYMBOLS:
            feature = panels[symbol].features.get(decision_timestamp)
            if feature is None:
                break
            prediction_symbols.append(symbol)
            x_predict.append(feature)
        if len(prediction_symbols) != len(SYMBOLS):
            skipped["missing_features"] += 1
            continue
        model.fit(x_train, y_train)
        predictions = model.predict(np.asarray(x_predict, dtype=float))
        scores = {
            symbol: float(predictions[index])
            for index, symbol in enumerate(prediction_symbols)
        }
        selected = select_top_two(scores)
        trades: list[dict[str, Any]] = []
        for symbol in selected:
            execution = _execute_selected_asset(
                panels[symbol],
                decision_timestamp,
                float(prereg["portfolio"]["stop_loss"]),
                float(prereg["portfolio"]["take_profit"]),
            )
            if execution is None:
                trades = []
                break
            gross_return, exit_reason = execution
            trades.append(
                {
                    "symbol": symbol,
                    "gross_return": gross_return,
                    "exit_reason": exit_reason,
                }
            )
        if len(trades) != 2:
            skipped["execution_path_incomplete"] += 1
            continue
        cohorts.append(
            {
                "decision_timestamp": decision_timestamp,
                "selected_symbols": selected,
                "trades": trades,
            }
        )
        btc_current = _btc_close_at_or_before(btc_timestamps, btc_closes, decision_time)
        btc_future = _btc_close_at_or_before(
            btc_timestamps, btc_closes, decision_time + WEEK_SECONDS
        )
        if btc_current is not None and btc_future is not None:
            benchmark_returns.append(btc_future / btc_current - 1.0)

    cost_results = {
        str(cost): _evaluate_cost(cost_bps=cost, cohorts=cohorts) for cost in (50, 90)
    }
    both_pass = all(
        all(result["gate_results"].values()) for result in cost_results.values()
    )
    overall_verdict = (
        "PASS_RESEARCH_ONLY" if both_pass else ("NO_GO" if cohorts else "BLOCKED_DATA")
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    report = {
        "schema_version": "alix.m14.cross-sectional-momentum-report.v1",
        "trial_id": registration["trial_id"],
        "evaluation_status": "COMPLETED" if cohorts else "BLOCKED_DATA",
        "overall_verdict": overall_verdict,
        "data_status": data_status,
        "commit_sha": commit_sha,
        "preregistration_sha256": sha256_file(preregistration_path),
        "data_directory": str(data_dir),
        "data_provider": "Nobitex public UDF history API only",
        "data_scope": "PRE_HACK_ONLY",
        "history_by_symbol": history_report,
        "data_manifest_sha256": aggregate_digest,
        "capture_status": aggregate_manifest.get("capture_status"),
        "common_feature_start_timestamp": first_common,
        "oos_start_timestamp": oos_start,
        "oos_decision_count": len(decision_timestamps),
        "completed_cohorts": len(cohorts),
        "skipped_decisions": skipped,
        "model": {
            "estimator": "StandardScaler + Ridge",
            "alpha": 1.0,
            "features": list(FEATURE_COLUMNS),
            "target": "open[t+8] / open[t+1] - 1",
            "fit_scope": "five altcoins only; BTC excluded",
        },
        "portfolio": {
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
        },
        "cost_scenarios": cost_results,
        "economic_gates": {
            "net_profit_factor_gte": 1.10,
            "completed_asset_trades_gte": 50,
            "max_drawdown_lte": 0.15,
            "both_cost_scenarios_required": True,
        },
        "safety": {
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
        },
    }
    report_path = output_dir / "m14_cross_sectional_report.json"
    report_path.write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return report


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
