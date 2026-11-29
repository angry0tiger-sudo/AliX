"""Gap-aware M8.3 economic backtest on the immutable M8.2 BTCUSDT aggregate."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import zipfile
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Sequence, cast

from scripts.analyze_m8_microstructure import compute_features

EXPECTED_ARCHIVE_SHA256 = (
    "820cc9f2eb57c6f97ed45bf786e1d9dc39e81eac962fc57f6bc65fc586138435"
)
EXPECTED_SOAK_ID = "46123643705"
EXPECTED_SOURCE_COMMIT = "4ceb9518fc24bec3e00c490a47fb3788954f88ec"
EXPECTED_SEGMENTS = 14
CALIBRATION_FRACTION = 0.20
PERCENTILES = (0.90, 0.95)
FEATURES = ("obi_top5", "microprice_edge_bps")
HOLD_MINUTES = (5, 15)
ROUND_TRIP_COSTS_BPS = (50.0, 90.0)
NET_PF_THRESHOLD = 1.10
MIN_TRADES = 100
MAX_DRAWDOWN_PCT = 15.0
MINUTE_MS = 60_000
ORDERBOOK_FIELDS = (
    "captured_at_utc",
    "source",
    "exchange_timestamp_ms",
    "offset",
    "best_bid_price",
    "best_bid_size",
    "best_ask_price",
    "best_ask_size",
    "spread",
    "mid_price",
    "bids_top_json",
    "asks_top_json",
)
GAP_FIELDS = (
    "stream",
    "gap_start_utc",
    "gap_end_utc",
    "gap_start_ms",
    "gap_end_ms",
    "reason",
    "previous_offset",
    "next_offset",
    "replay_attempted",
    "replay_available",
)


class BacktestInputError(ValueError):
    """Raised when the existing aggregate fails provenance or data validation."""


@dataclass(frozen=True)
class SegmentWindow:
    number: int
    start_ms: int
    end_ms: int


@dataclass(frozen=True)
class MinuteBar:
    segment: int
    minute_ms: int
    open: float
    high: float
    low: float
    close: float
    obi: float
    microprice_edge_bps: float
    snapshots: int


@dataclass(frozen=True)
class Trade:
    segment: int
    entry_ms: int
    exit_ms: int
    entry_price: float
    exit_price: float
    gross_bps: float
    cost_bps: float
    net_bps: float


def _sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _utc_ms(value: str) -> int:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise BacktestInputError("INVALID_UTC_TIMESTAMP") from exc
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise BacktestInputError("UTC_TIMESTAMP_MUST_BE_TIMEZONE_AWARE")
    return int(parsed.timestamp() * 1000)


def _json_object(payload: bytes, label: str) -> dict[str, Any]:
    try:
        value = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BacktestInputError(f"{label}_JSON_INVALID") from exc
    if not isinstance(value, dict):
        raise BacktestInputError(f"{label}_OBJECT_REQUIRED")
    return cast(dict[str, Any], value)


def _assert_dataset_identity(
    manifest: dict[str, Any], summary: dict[str, Any], archive_sha256: str
) -> None:
    if manifest.get("schema_version") != "alix.m8_2.aggregate.v1":
        raise BacktestInputError("UNSUPPORTED_AGGREGATE_SCHEMA")
    if manifest.get("market") != "BTCUSDT":
        raise BacktestInputError("EXPECTED_BTCUSDT_AGGREGATE")
    if (
        manifest.get("soak_id") != EXPECTED_SOAK_ID
        or summary.get("soak_id") != EXPECTED_SOAK_ID
    ):
        raise BacktestInputError("SOAK_ID_MISMATCH")
    if manifest.get("code_commit_sha") != EXPECTED_SOURCE_COMMIT:
        raise BacktestInputError("CAPTURE_SOURCE_COMMIT_MISMATCH")
    if summary.get("analysis_archive_sha256") != archive_sha256:
        raise BacktestInputError("SUMMARY_ARCHIVE_DIGEST_MISMATCH")


def _assert_capture_contract(manifest: dict[str, Any], summary: dict[str, Any]) -> None:
    counts_match = (
        manifest.get("expected_segment_count") == EXPECTED_SEGMENTS
        and manifest.get("actual_segment_count") == EXPECTED_SEGMENTS
        and summary.get("segment_count") == EXPECTED_SEGMENTS
    )
    if not counts_match:
        raise BacktestInputError("FOURTEEN_SEGMENT_CONTRACT_MISMATCH")
    coverage = manifest.get("coverage", {})
    if coverage.get("coverage_status") != "DISCONTINUOUS_BY_DESIGN":
        raise BacktestInputError("DISCONTINUOUS_COVERAGE_DECLARATION_MISSING")
    if coverage.get("inter_segment_gap_count") != EXPECTED_SEGMENTS - 1:
        raise BacktestInputError("INTER_SEGMENT_GAP_INVENTORY_MISMATCH")
    safety = manifest.get("safety", {})
    safe = (
        safety.get("holdout_bytes_read") is False
        and safety.get("posthack_data_read") is False
        and safety.get("private_api_calls") == 0
        and safety.get("real_order_attempts") == 0
    )
    if not safe:
        raise BacktestInputError("SOURCE_SAFETY_INVARIANT_MISMATCH")


def _segment_windows(manifest: dict[str, Any]) -> list[SegmentWindow]:
    source_segments = manifest.get("source_segments")
    if (
        not isinstance(source_segments, list)
        or len(source_segments) != EXPECTED_SEGMENTS
    ):
        raise BacktestInputError("SOURCE_SEGMENT_INVENTORY_MISMATCH")
    windows: list[SegmentWindow] = []
    for number, item in enumerate(source_segments, start=1):
        if not isinstance(item, dict) or item.get("segment_number") != number:
            raise BacktestInputError("SOURCE_SEGMENTS_NOT_CANONICALLY_ORDERED")
        start_ms = _utc_ms(str(item.get("started_at_utc", "")))
        end_ms = _utc_ms(str(item.get("finished_at_utc", "")))
        if end_ms <= start_ms or (windows and start_ms <= windows[-1].end_ms):
            raise BacktestInputError("INVALID_OR_OVERLAPPING_SEGMENT_WINDOW")
        windows.append(SegmentWindow(number, start_ms, end_ms))
    return windows


def _csv_rows(
    archive: zipfile.ZipFile, name: str, fields: tuple[str, ...]
) -> list[dict[str, str]]:
    try:
        payload = archive.read(name)
    except KeyError as exc:
        raise BacktestInputError(f"ARCHIVE_FILE_MISSING:{name}") from exc
    with io.TextIOWrapper(io.BytesIO(payload), encoding="utf-8", newline="") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != fields:
            raise BacktestInputError(f"CSV_SCHEMA_MISMATCH:{name}")
        return cast(list[dict[str, str]], list(reader))


def _verified_csv(
    archive: zipfile.ZipFile,
    manifest: dict[str, Any],
    name: str,
    fields: tuple[str, ...],
) -> list[dict[str, str]]:
    payload = archive.read(name)
    meta = manifest.get("files", {}).get(name)
    if not isinstance(meta, dict):
        raise BacktestInputError(f"MANIFEST_FILE_METADATA_MISSING:{name}")
    if meta.get("sha256") != _sha256(payload) or meta.get("bytes") != len(payload):
        raise BacktestInputError(f"CSV_INTEGRITY_MISMATCH:{name}")
    rows = _csv_rows(archive, name, fields)
    if meta.get("records") != len(rows):
        raise BacktestInputError(f"CSV_RECORD_COUNT_MISMATCH:{name}")
    return rows


def _load_dataset(
    archive_path: Path, summary_path: Path, expected_sha256: str
) -> tuple[
    dict[str, Any], list[SegmentWindow], list[dict[str, str]], list[dict[str, str]]
]:
    payload = archive_path.read_bytes()
    if _sha256(payload) != expected_sha256:
        raise BacktestInputError("AGGREGATE_ARCHIVE_SHA256_MISMATCH")
    summary = _json_object(summary_path.read_bytes(), "AGGREGATE_SUMMARY")
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        required = {
            "manifest.json",
            "manifest.sha256",
            "orderbook.csv",
            "trades.csv",
            "gaps.csv",
        }
        if set(archive.namelist()) != required:
            raise BacktestInputError("AGGREGATE_ARCHIVE_LAYOUT_MISMATCH")
        manifest_bytes = archive.read("manifest.json")
        manifest_digest = (
            archive.read("manifest.sha256").decode("utf-8").strip().split()
        )
        if manifest_digest != [_sha256(manifest_bytes), "manifest.json"]:
            raise BacktestInputError("AGGREGATE_MANIFEST_SHA256_MISMATCH")
        manifest = _json_object(manifest_bytes, "AGGREGATE_MANIFEST")
        _assert_dataset_identity(manifest, summary, expected_sha256)
        _assert_capture_contract(manifest, summary)
        windows = _segment_windows(manifest)
        books = _verified_csv(archive, manifest, "orderbook.csv", ORDERBOOK_FIELDS)
        _verified_csv(
            archive,
            manifest,
            "trades.csv",
            (
                "captured_at_utc",
                "source",
                "exchange_timestamp_ms",
                "side",
                "price",
                "volume",
                "offset",
            ),
        )
        gaps = _verified_csv(archive, manifest, "gaps.csv", GAP_FIELDS)
    record_count = int(manifest.get("record_counts", {}).get("orderbook", -1))
    if len(books) != record_count or summary.get("orderbook_records") != record_count:
        raise BacktestInputError("ORDERBOOK_RECORD_COUNT_MISMATCH")
    return manifest, windows, books, gaps


def _find_segment(captured_ms: int, windows: Sequence[SegmentWindow]) -> SegmentWindow:
    matches = [item for item in windows if item.start_ms <= captured_ms <= item.end_ms]
    if len(matches) != 1:
        raise BacktestInputError("ORDERBOOK_ROW_OUTSIDE_EXACTLY_ONE_SOURCE_SEGMENT")
    return matches[0]


def _build_minute_bars(
    rows: Sequence[dict[str, str]], windows: Sequence[SegmentWindow]
) -> tuple[list[MinuteBar], int]:
    grouped: dict[tuple[int, int], list[tuple[int, float, float, float]]] = defaultdict(
        list
    )
    window_by_number = {item.number: item for item in windows}
    for row in rows:
        window = _find_segment(_utc_ms(row["captured_at_utc"]), windows)
        try:
            exchange_ms = int(row["exchange_timestamp_ms"])
        except (KeyError, ValueError) as exc:
            raise BacktestInputError("ORDERBOOK_EXCHANGE_TIMESTAMP_INVALID") from exc
        if exchange_ms <= 0:
            raise BacktestInputError("ORDERBOOK_EXCHANGE_TIMESTAMP_NONPOSITIVE")
        minute_ms = exchange_ms // MINUTE_MS * MINUTE_MS
        mid, features = compute_features(row)
        grouped[(window.number, minute_ms)].append(
            (
                exchange_ms,
                mid,
                features["obi_top5"],
                features["microprice_edge_bps"],
            )
        )
    bars: list[MinuteBar] = []
    partial_bars = 0
    for (segment, minute_ms), observations in sorted(grouped.items()):
        window = window_by_number[segment]
        if minute_ms < window.start_ms or minute_ms + MINUTE_MS > window.end_ms:
            partial_bars += 1
            continue
        observations.sort(key=lambda item: item[0])
        mids = [item[1] for item in observations]
        last = observations[-1]
        bars.append(
            MinuteBar(
                segment,
                minute_ms,
                mids[0],
                max(mids),
                min(mids),
                mids[-1],
                last[2],
                last[3],
                len(observations),
            )
        )
    bars.sort(key=lambda item: (item.minute_ms, item.segment))
    if len(bars) < 60:
        raise BacktestInputError("INSUFFICIENT_COMPLETE_ONE_MINUTE_CANDLES")
    return bars, partial_bars


def _gap_epoch_ms(row: dict[str, str], epoch_field: str, utc_field: str) -> int:
    raw_value = row[epoch_field].strip()
    if not raw_value:
        return _utc_ms(row[utc_field])
    try:
        return int(raw_value)
    except ValueError as exc:
        raise BacktestInputError("INVALID_GAP_EPOCH_TIMESTAMP") from exc


def _gaps_by_segment(
    rows: Sequence[dict[str, str]], windows: Sequence[SegmentWindow]
) -> dict[int, list[tuple[int, int]]]:
    gaps: dict[int, list[tuple[int, int]]] = {item.number: [] for item in windows}
    for row in rows:
        if row["stream"] != "orderbook":
            continue
        start_ms = _gap_epoch_ms(row, "gap_start_ms", "gap_start_utc")
        end_ms = _gap_epoch_ms(row, "gap_end_ms", "gap_end_utc")
        if end_ms <= start_ms:
            raise BacktestInputError("NONPOSITIVE_ORDERBOOK_GAP")
        for window in windows:
            if window.start_ms <= start_ms and end_ms <= window.end_ms:
                gaps[window.number].append((start_ms, end_ms))
                break
    return gaps


def _nearest_rank_quantile(values: Sequence[float], quantile: float) -> float:
    if not values or not 0.0 < quantile < 1.0:
        raise BacktestInputError("INVALID_QUANTILE_INPUT")
    ordered = sorted(values)
    return ordered[max(1, math.ceil(quantile * len(ordered))) - 1]


def _feature(bar: MinuteBar, name: str) -> float:
    if name == "obi_top5":
        return bar.obi
    if name == "microprice_edge_bps":
        return bar.microprice_edge_bps
    raise BacktestInputError(f"UNKNOWN_FEATURE:{name}")


def _window_is_contiguous(
    segment: int,
    entry_ms: int,
    exit_ms: int,
    bars: dict[int, dict[int, MinuteBar]],
    gaps: dict[int, list[tuple[int, int]]],
) -> bool:
    available = bars.get(segment, {})
    for offset in range(0, exit_ms - entry_ms + MINUTE_MS, MINUTE_MS):
        if entry_ms + offset not in available:
            return False
    return not any(
        start <= exit_ms and end >= entry_ms for start, end in gaps.get(segment, [])
    )


def _profit_factor(
    trade_count: int, profit: float, loss: float
) -> tuple[float | None, str]:
    if trade_count == 0:
        return None, "UNDEFINED_NO_TRADES"
    if loss > 0.0:
        return profit / loss, "FINITE"
    if profit > 0.0:
        return None, "INFINITE_NO_LOSSES"
    return None, "UNDEFINED_ZERO_PNL"


def _compound_equity(pnl: Sequence[float]) -> tuple[float, float]:
    equity, peak, max_dd = 1.0, 1.0, 0.0
    for value in pnl:
        equity *= 1.0 + value / 10_000.0
        peak = max(peak, equity)
        if peak > 0.0:
            drawdown = (peak - equity) / peak * 100.0
            max_dd = max(max_dd, drawdown)
    return equity, max_dd


def _pnl_totals(pnl: Sequence[float]) -> tuple[float, float]:
    profit = 0.0
    loss = 0.0
    for value in pnl:
        if value > 0.0:
            profit += value
        elif value < 0.0:
            loss += abs(value)
    return profit, loss


def _outcome_counts(pnl: Sequence[float]) -> tuple[int, int]:
    wins = 0
    losses = 0
    for value in pnl:
        if value > 0.0:
            wins += 1
        elif value < 0.0:
            losses += 1
    return wins, losses


def _passes_net_pf(net_pf: float | None, pf_status: str, profit: float) -> bool:
    if net_pf is not None and net_pf >= NET_PF_THRESHOLD:
        return True
    if pf_status == "INFINITE_NO_LOSSES" and profit > 0.0:
        return True
    return False


def _passes_economic_gates(metrics: dict[str, Any]) -> bool:
    pf_pass = bool(metrics["passes_net_pf_threshold"])
    trades_pass = int(metrics["trades"]) >= MIN_TRADES
    drawdown_pass = float(metrics["max_drawdown_pct"]) <= MAX_DRAWDOWN_PCT
    return pf_pass and trades_pass and drawdown_pass


def _win_rate_pct(wins: int, trade_count: int) -> float:
    if trade_count == 0:
        return 0.0
    return wins / trade_count * 100.0


def _trade_metrics(trades: Sequence[Trade]) -> dict[str, Any]:
    pnl = [item.net_bps for item in trades]
    profit, loss = _pnl_totals(pnl)
    net_pf, pf_status = _profit_factor(len(trades), profit, loss)
    equity, max_dd = _compound_equity(pnl)
    wins, losses = _outcome_counts(pnl)
    return {
        "trades": len(trades),
        "wins": wins,
        "losses": losses,
        "win_rate_pct": _win_rate_pct(wins, len(trades)),
        "gross_profit_bps": profit,
        "gross_loss_bps": loss,
        "net_pf": net_pf,
        "net_pf_status": pf_status,
        "net_pf_threshold": NET_PF_THRESHOLD,
        "passes_net_pf_threshold": _passes_net_pf(net_pf, pf_status, profit),
        "net_return_bps": sum(pnl),
        "net_return_pct_compounded": (equity - 1.0) * 100.0,
        "max_drawdown_pct": max_dd,
    }


def _simulate(
    bars: Sequence[MinuteBar],
    start_index: int,
    feature: str,
    threshold: float,
    percentile: float,
    hold: int,
    cost: float,
    bars_by_segment: dict[int, dict[int, MinuteBar]],
    gaps_by_segment: dict[int, list[tuple[int, int]]],
) -> dict[str, Any]:
    trades: list[Trade] = []
    signals = skipped_gap = skipped_overlap = 0
    last_exit_by_segment: dict[int, int] = {}
    for bar in bars[start_index:]:
        if _feature(bar, feature) <= threshold:
            continue
        signals += 1
        if bar.minute_ms <= last_exit_by_segment.get(bar.segment, -1):
            skipped_overlap += 1
            continue
        exit_ms = bar.minute_ms + hold * MINUTE_MS
        if not _window_is_contiguous(
            bar.segment, bar.minute_ms, exit_ms, bars_by_segment, gaps_by_segment
        ):
            skipped_gap += 1
            continue
        exit_bar = bars_by_segment[bar.segment][exit_ms]
        gross_bps = math.log(exit_bar.close / bar.close) * 10_000.0
        trades.append(
            Trade(
                bar.segment,
                bar.minute_ms,
                exit_ms,
                bar.close,
                exit_bar.close,
                gross_bps,
                cost,
                gross_bps - cost,
            )
        )
        last_exit_by_segment[bar.segment] = exit_ms
    metrics = _trade_metrics(trades)
    metrics.update(
        {
            "feature": feature,
            "percentile": percentile,
            "threshold": threshold,
            "hold_minutes": hold,
            "round_trip_cost_bps": cost,
            "signals_over_threshold": signals,
            "skipped_incomplete_or_gap_window": skipped_gap,
            "skipped_while_position_open": skipped_overlap,
        }
    )
    metrics["passes_economic_gates"] = _passes_economic_gates(metrics)
    return metrics


def _pf_value(item: dict[str, Any]) -> float:
    if item["net_pf_status"] == "INFINITE_NO_LOSSES":
        return math.inf
    return float(item["net_pf"]) if item["net_pf"] is not None else -1.0


def _best_by_cost(strategies: Sequence[dict[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for cost in ROUND_TRIP_COSTS_BPS:
        candidates = [
            item for item in strategies if item["round_trip_cost_bps"] == cost
        ]
        best = max(
            candidates,
            key=lambda item: (
                bool(item["passes_economic_gates"]),
                _pf_value(item),
                int(item["trades"]),
                -float(item["max_drawdown_pct"]),
            ),
        )
        result[str(int(cost))] = {
            "feature": best["feature"],
            "percentile": best["percentile"],
            "hold_minutes": best["hold_minutes"],
            "trades": best["trades"],
            "net_pf": best["net_pf"],
            "net_pf_status": best["net_pf_status"],
            "max_drawdown_pct": best["max_drawdown_pct"],
            "passes_net_pf_threshold": best["passes_net_pf_threshold"],
            "passes_trades_threshold": int(best["trades"]) >= MIN_TRADES,
            "passes_max_drawdown_threshold": (
                float(best["max_drawdown_pct"]) <= MAX_DRAWDOWN_PCT
            ),
            "passes": best["passes_economic_gates"],
        }
    return result


def _pf_text(item: dict[str, Any]) -> str:
    if item["net_pf_status"] == "INFINITE_NO_LOSSES":
        return "INF"
    if item["net_pf"] is None:
        return "N/A"
    return f"{float(item['net_pf']):.3f}"


def _build_adr(report: dict[str, Any]) -> str:
    passed = report["verdict"] == "PASS_FIRST_ECONOMIC_EDGE"
    status = "ACCEPTED / PASS" if passed else "ACCEPTED / NO-GO"
    decision = (
        "PASS: at least one tested configuration simultaneously met NetPF >= 1.10, "
        "Trades >= 100 and MaxDD <= 15% after the stated 50 or 90 bps round-trip cost."
        if passed
        else "NO-GO: no tested configuration simultaneously met all three economic "
        "gates (NetPF >= 1.10, Trades >= 100, MaxDD <= 15%) at either round-trip cost."
    )
    strategy_rows = [
        "| {cost:.0f} | {feature} | p{percentile:.0f} | {hold} | {trades} | "
        "{pf} | {dd:.3f}% | {net:.2f} | {verdict} |".format(
            cost=item["round_trip_cost_bps"],
            feature=item["feature"],
            percentile=item["percentile"] * 100.0,
            hold=item["hold_minutes"],
            trades=item["trades"],
            pf=_pf_text(item),
            dd=item["max_drawdown_pct"],
            net=item["net_return_bps"],
            verdict="PASS" if item["passes_economic_gates"] else "NO",
        )
        for item in report["strategies"]
    ]
    best_rows = [
        f"| {cost} | {item['feature']} | p{item['percentile'] * 100:.0f} "
        f"| {item['hold_minutes']} | {item['trades']} "
        f"| {_pf_text(item)} | {item['max_drawdown_pct']:.3f}% "
        f"| {'PASS' if item['passes'] else 'NO'} |"
        for cost, item in sorted(report["best_by_cost"].items())
    ]
    data = report["dataset"]
    headline = (
        "**اولین لبه اقتصادی در شبکه آزمون‌شده شناسایی شد؛ این نتیجه مجوز معامله یا ادعای تعمیم به Holdout نیست.**"
        if passed
        else "**هیچ‌یک از ترکیب‌های OBI/Microprice هر سه دروازه اقتصادی را هم‌زمان پاس نکرد؛ در این نمونه لبه اقتصادی قابل اثبات نیست و مسیر M8 بسته می‌شود.**"
    )
    return f"""# ADR-078: M8.3 BTCUSDT microstructure economic backtest

**Date:** {datetime.now(timezone.utc).date().isoformat()}
**Status:** {status}
**Source soak:** {data["soak_id"]}
**Capture source commit:** {data["capture_source_commit"]}
**Aggregate artifact run:** {data["aggregate_workflow_run_id"]}
**Aggregate archive SHA-256:** {data["analysis_archive_sha256"]}

## Decision

{decision}

{headline}

## Dataset and integrity

- Source artifact: **{data["aggregate_artifact_name"]}**
- Source segments: {data["segment_count"]}/14
- Captured order-book rows: {data["orderbook_records"]}
- Actual captured duration: {data["actual_capture_minutes"]} minutes
- Scheduled inter-segment gaps: {data["inter_segment_gap_count"]}
- Complete one-minute candles used: {data["one_minute_candles"]}
- Partial minute candles excluded: {data["partial_minute_candles_excluded"]}
- Minute bars are formed independently inside each source segment; no trade spans a segment boundary.

## Method

- Long-only; the feature is measured at the close of a one-minute candle.
- Candles use midpoint OHLC; entry and exit use the one-minute midpoint close.
- Features: top-five OBI and queue-weighted Microprice Deviation, using ADR-077 definitions.
- Thresholds: empirical nearest-rank p90 and p95 from only the first 20% of valid candles in chronological order.
- Evaluation: remaining 80%; no calibration candle is traded.
- Holding: exactly 5 or 15 one-minute intervals. Missing minute bars, segment boundaries and recorded order-book gaps invalidate a trade; gap bounds use epoch milliseconds when present and timezone-aware UTC timestamps otherwise.
- Positions do not overlap; a new entry is considered only after the previous exit.
- Costs: 50 and 90 bps round trip, deducted once from each mid-to-mid log return.
- NetPF: positive net trade returns divided by the absolute sum of negative net trade returns; the gate is inclusive at 1.10.
- MaxDD: peak-to-trough drawdown of compounded net trade equity.
- Economic PASS requires all three simultaneously: NetPF >= 1.10, Trades >= 100, and MaxDD <= 15%.
- Grid: 2 features × 2 percentiles × 2 holding periods × 2 cost assumptions = 16 configurations.

## Economic results

| Cost (bps RT) | Feature | Threshold | Hold (min) | Trades | NetPF | MaxDD | Net return (bps) | Economic gates |
|---:|---|---:|---:|---:|---:|---:|---:|---|
{chr(10).join(strategy_rows)}

## Best configuration by cost

| Cost (bps RT) | Feature | Threshold | Hold (min) | Trades | NetPF | MaxDD | Verdict |
|---:|---|---:|---:|---:|---:|---:|---|
{chr(10).join(best_rows)}

## Limitations

- This is a chronological calibration/evaluation split within the public M8.2 capture, not an independent reserved Holdout.
- The sample contains 14 discontinuous segments; cross-gap and incomplete holding windows are rejected.
- Prices are midpoint marks. The stated round-trip cost is the only execution-cost deduction; market impact, queue position and extra latency are not independently estimated.
- Selecting from 16 configurations can overfit this short observation window. A PASS is evidence only for this sample and requires separately preregistered validation.
- No fresh capture, Holdout/Post-Hack data, private API, model training, paper order or real order was used.

## Safety invariants

- Champion = null
- order_permission = false
- trading_authorization = NO-GO
- private_api_calls = 0
- real_order_attempts = 0
"""


def _calibration_thresholds(
    bars: Sequence[MinuteBar],
) -> tuple[int, dict[str, dict[float, float]]]:
    calibration_count = max(30, math.floor(len(bars) * CALIBRATION_FRACTION))
    if calibration_count >= len(bars) - 1:
        raise BacktestInputError("INSUFFICIENT_CHRONOLOGICAL_EVALUATION_BARS")
    calibration = bars[:calibration_count]
    thresholds = {
        feature: {
            percentile: _nearest_rank_quantile(
                [_feature(bar, feature) for bar in calibration],
                percentile,
            )
            for percentile in PERCENTILES
        }
        for feature in FEATURES
    }
    return calibration_count, thresholds


def _index_bars_by_segment(
    bars: Sequence[MinuteBar], windows: Sequence[SegmentWindow]
) -> dict[int, dict[int, MinuteBar]]:
    result: dict[int, dict[int, MinuteBar]] = {window.number: {} for window in windows}
    for bar in bars:
        result[bar.segment][bar.minute_ms] = bar
    return result


def _evaluate_strategy_grid(
    bars: Sequence[MinuteBar],
    calibration_count: int,
    thresholds: dict[str, dict[float, float]],
    bars_by_segment: dict[int, dict[int, MinuteBar]],
    gaps_by_segment: dict[int, list[tuple[int, int]]],
) -> list[dict[str, Any]]:
    strategies: list[dict[str, Any]] = []
    for feature in FEATURES:
        for percentile in PERCENTILES:
            threshold = thresholds[feature][percentile]
            for hold in HOLD_MINUTES:
                for cost in ROUND_TRIP_COSTS_BPS:
                    strategies.append(
                        _simulate(
                            bars,
                            calibration_count,
                            feature,
                            threshold,
                            percentile,
                            hold,
                            cost,
                            bars_by_segment,
                            gaps_by_segment,
                        )
                    )
    return strategies


def _dataset_metadata(
    manifest: dict[str, Any],
    summary: dict[str, Any],
    windows: Sequence[SegmentWindow],
    book_rows: Sequence[dict[str, str]],
    bars: Sequence[MinuteBar],
    partial_bars: int,
    expected_sha256: str,
) -> dict[str, Any]:
    coverage = manifest.get("coverage", {})
    return {
        "soak_id": manifest["soak_id"],
        "capture_source_commit": manifest["code_commit_sha"],
        "aggregate_workflow_run_id": summary.get("workflow_run_id", "46262355183"),
        "aggregate_artifact_name": ("alix-m8-2-btcusdt-46123643705-aggregate-analysis"),
        "analysis_archive_sha256": expected_sha256,
        "segment_count": len(windows),
        "orderbook_records": len(book_rows),
        "actual_capture_minutes": round(
            float(manifest.get("total_actual_capture_seconds", 0.0)) / 60.0,
            3,
        ),
        "inter_segment_gap_count": int(coverage.get("inter_segment_gap_count", 0)),
        "one_minute_candles": len(bars),
        "partial_minute_candles_excluded": partial_bars,
    }


def _build_report(
    manifest: dict[str, Any],
    summary: dict[str, Any],
    windows: Sequence[SegmentWindow],
    book_rows: Sequence[dict[str, str]],
    bars: Sequence[MinuteBar],
    partial_bars: int,
    calibration_count: int,
    thresholds: dict[str, dict[float, float]],
    strategies: list[dict[str, Any]],
    expected_sha256: str,
) -> dict[str, Any]:
    best = _best_by_cost(strategies)
    passed = any(item["passes_economic_gates"] for item in strategies)
    return {
        "schema_version": "alix.m8_3.economic_backtest.v1",
        "status": "COMPLETED",
        "verdict": "PASS_FIRST_ECONOMIC_EDGE" if passed else "NO_GO_NO_ECONOMIC_EDGE",
        "decision_rule": (
            f"At least one configuration must simultaneously satisfy NetPF >= "
            f"{NET_PF_THRESHOLD:.2f}, Trades >= {MIN_TRADES}, and "
            f"MaxDD <= {MAX_DRAWDOWN_PCT:.1f}% at 50 or 90 bps round-trip cost."
        ),
        "economic_gates": {
            "net_pf_min_inclusive": NET_PF_THRESHOLD,
            "trades_min_inclusive": MIN_TRADES,
            "max_drawdown_pct_max_inclusive": MAX_DRAWDOWN_PCT,
            "all_required_simultaneously": True,
        },
        "dataset": _dataset_metadata(
            manifest,
            summary,
            windows,
            book_rows,
            bars,
            partial_bars,
            expected_sha256,
        ),
        "candle_definition": {
            "interval": "1 minute UTC epoch buckets",
            "price": "best bid/ask midpoint",
            "ohlc": "midpoint open/high/low/close from observed order-book snapshots",
            "feature_timing": "last order-book snapshot in the minute",
            "entry_and_exit": "minute close midpoint",
        },
        "calibration": {
            "chronological_fraction": CALIBRATION_FRACTION,
            "calibration_candles": calibration_count,
            "evaluation_candles": len(bars) - calibration_count,
            "percentile_method": "nearest rank: sorted_values[ceil(p*N)-1]",
            "thresholds": {
                feature: {
                    f"p{int(percentile * 100)}": value
                    for percentile, value in values.items()
                }
                for feature, values in thresholds.items()
            },
        },
        "execution_model": {
            "direction": "LONG_ONLY",
            "holding_minutes": list(HOLD_MINUTES),
            "round_trip_cost_bps": list(ROUND_TRIP_COSTS_BPS),
            "cost_application": "deducted once from each mid-to-mid log return",
            "overlapping_positions": False,
            "cross_segment_trades": False,
            "gap_crossing_trades": False,
        },
        "best_by_cost": best,
        "strategies": strategies,
        "safety": {
            "source_is_existing_m8_2_aggregate": True,
            "fresh_capture": False,
            "holdout_bytes_read": False,
            "posthack_data_read": False,
            "private_api_calls": 0,
            "paper_orders": 0,
            "real_order_attempts": 0,
            "Champion": None,
            "order_permission": False,
            "trading_authorization": "NO-GO",
        },
    }


def _write_backtest_outputs(report: dict[str, Any], output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    report_path = output_dir / "m8_3_backtest_report.json"
    report_path.write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    adr_path = output_dir / "ADR-078.md"
    adr_path.write_text(_build_adr(report), encoding="utf-8")


def run_backtest(
    archive_path: Path,
    summary_path: Path,
    output_dir: Path,
    expected_sha256: str = EXPECTED_ARCHIVE_SHA256,
) -> dict[str, Any]:
    manifest, windows, book_rows, gap_rows = _load_dataset(
        archive_path, summary_path, expected_sha256
    )
    bars, partial_bars = _build_minute_bars(book_rows, windows)
    calibration_count, thresholds = _calibration_thresholds(bars)
    bars_by_segment = _index_bars_by_segment(bars, windows)
    gaps_by_segment = _gaps_by_segment(gap_rows, windows)
    strategies = _evaluate_strategy_grid(
        bars,
        calibration_count,
        thresholds,
        bars_by_segment,
        gaps_by_segment,
    )
    summary = _json_object(summary_path.read_bytes(), "AGGREGATE_SUMMARY")
    report = _build_report(
        manifest,
        summary,
        windows,
        book_rows,
        bars,
        partial_bars,
        calibration_count,
        thresholds,
        strategies,
        expected_sha256,
    )
    _write_backtest_outputs(report, output_dir)
    return report


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run the M8.3 grid on the existing hash-pinned M8.2 aggregate."
    )
    parser.add_argument("--archive", required=True, type=Path)
    parser.add_argument("--aggregate-summary", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--expected-archive-sha256", default=EXPECTED_ARCHIVE_SHA256)
    args = parser.parse_args()
    report = run_backtest(
        args.archive,
        args.aggregate_summary,
        args.output_dir,
        args.expected_archive_sha256,
    )
    print(
        json.dumps(
            {
                "verdict": report["verdict"],
                "strategies": report["strategies"],
                "best_by_cost": report["best_by_cost"],
                "dataset": report["dataset"],
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
