"""Verify and aggregate the 84 hash-pinned RND-A public capture artifacts."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

EXPECTED_SEGMENTS = 84


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def parse_utc(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def read_rows(
    path: Path, segment_number: int
) -> tuple[list[str], list[dict[str, str]]]:
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        fields = list(reader.fieldnames or [])
        rows = []
        for row in reader:
            row["segment_number"] = str(segment_number)
            rows.append(row)
    return fields, rows


def write_rows(
    path: Path, original_fields: list[str], rows: list[dict[str, str]]
) -> None:
    fields = [
        "segment_number",
        *[name for name in original_fields if name != "segment_number"],
    ]
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


@dataclass
class AggregateState:
    all_books: list[dict[str, str]] = field(default_factory=list)
    accepted_books: list[dict[str, str]] = field(default_factory=list)
    all_trades: list[dict[str, str]] = field(default_factory=list)
    accepted_trades: list[dict[str, str]] = field(default_factory=list)
    all_gaps: list[dict[str, str]] = field(default_factory=list)
    book_fields: list[str] = field(default_factory=list)
    trade_fields: list[str] = field(default_factory=list)
    gap_fields: list[str] = field(default_factory=list)
    accepted_segments: list[int] = field(default_factory=list)
    segment_summaries: list[dict[str, Any]] = field(default_factory=list)
    uncovered_segments: list[dict[str, Any]] = field(default_factory=list)
    accepted_seconds: float = 0.0
    day_night_seen: set[str] = field(default_factory=set)
    capture_starts: list[datetime] = field(default_factory=list)
    capture_ends: list[datetime] = field(default_factory=list)
    previous_finished: datetime | None = None
    pinned_market_metadata: dict[str, Any] | None = None


def _verify_segment_files(path: Path, inventory: dict[str, Any], number: int) -> None:
    filenames = ("orderbook.csv", "trades.csv", "gaps.csv", "manifest.json")
    for filename in filenames:
        candidate = path.parent / filename
        expected = inventory.get(filename, {}).get("sha256")
        if not candidate.is_file() or sha256(candidate) != expected:
            raise ValueError(f"SEGMENT_FILE_SHA_MISMATCH:{number}:{filename}")


def _segment_manifest_digest_valid(path: Path) -> bool:
    digest_path = path.with_name("segment_manifest.sha256")
    if not digest_path.is_file():
        return False
    digest_parts = digest_path.read_text(encoding="utf-8").split()
    return bool(digest_parts) and sha256(path) == digest_parts[0]


def _segment_rejection_reason(
    item: dict[str, Any], expected_code_sha: str, soak_id: str, number: int
) -> str | None:
    if (
        item.get("trial_id") != "NOBITEX-RNDA-L2-MAKER-01"
        or item.get("soak_id") != soak_id
    ):
        return f"SEGMENT_IDENTITY_MISMATCH:{number}"
    if (
        item.get("code_commit_sha") != expected_code_sha
        or item.get("market") != "BTCUSDT"
    ):
        return f"SEGMENT_SOURCE_OR_MARKET_MISMATCH:{number}"
    return None


def _read_capture_errors(folder: Path) -> Any:
    capture_manifest = json.loads(
        (folder / "manifest.json").read_text(encoding="utf-8")
    )
    if not isinstance(capture_manifest, dict):
        raise ValueError("CAPTURE_MANIFEST_SCHEMA_INVALID")
    return capture_manifest.get("errors", [])


def _load_one_segment(
    path: Path,
    expected_code_sha: str,
    soak_id: str,
    records: dict[int, tuple[dict[str, Any], Path]],
    blocked_reasons: list[str],
) -> None:
    if not _segment_manifest_digest_valid(path):
        blocked_reasons.append(f"SEGMENT_MANIFEST_SHA_MISMATCH:{path.parent.name}")
        return
    try:
        item = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(item, dict):
            raise ValueError("SEGMENT_MANIFEST_SCHEMA_INVALID")
        number = int(item["segment_number"])
        if number in records:
            blocked_reasons.append(f"DUPLICATE_SEGMENT_NUMBER:{number}")
            return
        reason = _segment_rejection_reason(item, expected_code_sha, soak_id, number)
        if reason is not None:
            blocked_reasons.append(reason)
            return
        _verify_segment_files(path, item.get("files", {}), number)
        item["capture_errors"] = _read_capture_errors(path.parent)
        records[number] = (item, path.parent)
    except (KeyError, TypeError, ValueError, OSError, json.JSONDecodeError) as exc:
        blocked_reasons.append(f"SEGMENT_INVALID:{path.parent.name}:{exc}")


def _load_segment_records(
    input_dir: Path, expected_code_sha: str, soak_id: str
) -> tuple[dict[int, tuple[dict[str, Any], Path]], list[str]]:
    records: dict[int, tuple[dict[str, Any], Path]] = {}
    blocked_reasons: list[str] = []
    for path in sorted(input_dir.glob("**/segment_manifest.json")):
        _load_one_segment(path, expected_code_sha, soak_id, records, blocked_reasons)
    missing = sorted(set(range(1, EXPECTED_SEGMENTS + 1)) - set(records))
    if missing:
        blocked_reasons.append("SEGMENTS_MISSING:" + ",".join(map(str, missing)))
    return records, blocked_reasons


def _validate_inter_segment_gap(
    item: dict[str, Any],
    number: int,
    started: datetime,
    previous_finished: datetime | None,
    blocked_reasons: list[str],
) -> None:
    if previous_finished is None:
        return
    actual_gap = item.get("inter_segment_gap")
    actual_seconds = (started - previous_finished).total_seconds()
    if actual_seconds < 600.0:
        blocked_reasons.append(f"INTER_SEGMENT_GAP_BELOW_10_MINUTES:{number}")
    if not isinstance(actual_gap, dict) or actual_gap.get("status") != "MEASURED":
        blocked_reasons.append(f"INTER_SEGMENT_GAP_NOT_MEASURED:{number}")
    elif abs(float(actual_gap.get("duration_seconds", -9999.0)) - actual_seconds) > 2.0:
        blocked_reasons.append(f"INTER_SEGMENT_GAP_BOUNDARY_MISMATCH:{number}")


def _is_no_capture_placeholder(
    item: dict[str, Any], started: datetime, finished: datetime
) -> bool:
    counts = item.get("record_counts")
    errors = item.get("capture_errors")
    return (
        item.get("segment_accepted") is False
        and started == finished
        and item.get("duration_seconds") == 0.0
        and errors == ["capture_process_did_not_produce_manifest"]
        and isinstance(counts, dict)
        and all(counts.get(key, 0) == 0 for key in ("orderbook", "trades", "gaps"))
    )


def _read_segment_rows(
    folder: Path, number: int, state: AggregateState
) -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    book_fields, book_rows = read_rows(folder / "orderbook.csv", number)
    trade_fields, trade_rows = read_rows(folder / "trades.csv", number)
    gap_fields, gap_rows = read_rows(folder / "gaps.csv", number)
    state.book_fields = state.book_fields or book_fields
    state.trade_fields = state.trade_fields or trade_fields
    state.gap_fields = state.gap_fields or gap_fields
    state.all_books.extend(book_rows)
    state.all_trades.extend(trade_rows)
    state.all_gaps.extend(gap_rows)
    return book_rows, trade_rows


def _accept_segment(
    item: dict[str, Any],
    number: int,
    started: datetime,
    book_rows: list[dict[str, str]],
    trade_rows: list[dict[str, str]],
    state: AggregateState,
    blocked_reasons: list[str],
) -> None:
    metadata = item.get("market_metadata")
    if not isinstance(metadata, dict):
        blocked_reasons.append(f"PUBLIC_MARKET_PRECISION_METADATA_MISSING:{number}")
    else:
        keys = ("symbol", "amount_step", "price_tick", "minimum_order_notional_usdt")
        canonical = {key: metadata.get(key) for key in keys}
        if state.pinned_market_metadata is None:
            state.pinned_market_metadata = canonical
        elif canonical != state.pinned_market_metadata:
            blocked_reasons.append(f"PUBLIC_MARKET_PRECISION_METADATA_CHANGED:{number}")
    state.accepted_segments.append(number)
    state.accepted_seconds += float(item.get("duration_seconds", 0.0))
    state.accepted_books.extend(book_rows)
    state.accepted_trades.extend(trade_rows)
    if 6 <= started.hour < 18:
        state.day_night_seen.add("UTC_DAY")
    else:
        state.day_night_seen.add("UTC_NIGHT")


def _append_segment_summary(
    item: dict[str, Any],
    folder: Path,
    number: int,
    state: AggregateState,
    coverage_status: str,
) -> None:
    state.segment_summaries.append(
        {
            "segment_number": number,
            "accepted": item.get("segment_accepted") is True,
            "coverage_status": coverage_status,
            "duration_seconds": item.get("duration_seconds"),
            "started_at_utc": item.get("started_at_utc"),
            "finished_at_utc": item.get("finished_at_utc"),
            "capture_errors": item.get("capture_errors", []),
            "rejection_reasons": item.get("rejection_reasons", []),
            "record_counts": item.get("record_counts", {}),
            "segment_manifest_sha256": sha256(folder / "segment_manifest.json"),
        }
    )


def _aggregate_segment(
    number: int,
    record: tuple[dict[str, Any], Path],
    state: AggregateState,
    blocked_reasons: list[str],
) -> None:
    item, folder = record
    started = parse_utc(str(item["started_at_utc"]))
    finished = parse_utc(str(item["finished_at_utc"]))
    no_capture = _is_no_capture_placeholder(item, started, finished)
    if no_capture:
        state.uncovered_segments.append(
            {
                "segment_number": number,
                "coverage_status": "NO_CAPTURE_UNCOVERED_GAP",
                "failure_marker_utc": started.isoformat(),
                "capture_errors": item.get("capture_errors", []),
                "rejection_reasons": item.get("rejection_reasons", []),
                "record_counts": item.get("record_counts", {}),
            }
        )
        coverage_status = "NO_CAPTURE_UNCOVERED_GAP"
    else:
        state.capture_starts.append(started)
        state.capture_ends.append(finished)
        if finished <= started:
            blocked_reasons.append(f"SEGMENT_TIME_RANGE_INVALID:{number}")
            coverage_status = "INVALID_TIME_RANGE_BLOCKED"
        else:
            _validate_inter_segment_gap(
                item, number, started, state.previous_finished, blocked_reasons
            )
            coverage_status = (
                "ACCEPTED_CAPTURE_WINDOW"
                if item.get("segment_accepted") is True
                else "REJECTED_CAPTURE_WINDOW"
            )
    # Keep the finalizer's failure marker as the sequencing reference. The
    # following segment's measured gap is pinned to this exact value.
    state.previous_finished = finished
    book_rows, trade_rows = _read_segment_rows(folder, number, state)
    if item.get("segment_accepted") is True:
        _accept_segment(
            item, number, started, book_rows, trade_rows, state, blocked_reasons
        )
    _append_segment_summary(item, folder, number, state, coverage_status)


def _write_dataset_tables(output_dir: Path, state: AggregateState) -> None:
    write_rows(output_dir / "orderbook_all.csv", state.book_fields, state.all_books)
    write_rows(output_dir / "trades_all.csv", state.trade_fields, state.all_trades)
    write_rows(output_dir / "gaps_all.csv", state.gap_fields, state.all_gaps)
    write_rows(
        output_dir / "orderbook_accepted.csv", state.book_fields, state.accepted_books
    )
    write_rows(
        output_dir / "trades_accepted.csv", state.trade_fields, state.accepted_trades
    )


def _capture_statistics(
    state: AggregateState,
) -> tuple[dict[str, Any], float, set[str], float]:
    accepted_hours = state.accepted_seconds / 3600.0
    utc_dates = {
        item.date().isoformat() for item in state.capture_starts + state.capture_ends
    }
    window_hours = (
        (max(state.capture_ends) - min(state.capture_starts)).total_seconds() / 3600.0
        if state.capture_starts and state.capture_ends
        else 0.0
    )
    window = {
        "start_utc": min(state.capture_starts).isoformat()
        if state.capture_starts
        else None,
        "end_utc": max(state.capture_ends).isoformat() if state.capture_ends else None,
        "start_ms": int(min(state.capture_starts).timestamp() * 1000)
        if state.capture_starts
        else None,
        "end_ms": int(max(state.capture_ends).timestamp() * 1000)
        if state.capture_ends
        else None,
        "observed_utc_calendar_dates": sorted(utc_dates),
    }
    return window, accepted_hours, utc_dates, window_hours


def _append_capture_blockers(
    state: AggregateState,
    records: dict[int, tuple[dict[str, Any], Path]],
    accepted_hours: float,
    window_hours: float,
    blocked_reasons: list[str],
) -> None:
    if state.pinned_market_metadata is None:
        blocked_reasons.append("PUBLIC_MARKET_PRECISION_METADATA_UNAVAILABLE")
    if accepted_hours < 72.0:
        blocked_reasons.append("ACCEPTED_ACTIVE_HOURS_BELOW_72")
    if window_hours <= 0.0 or window_hours > 168.0:
        blocked_reasons.append("CAPTURE_WINDOW_OUTSIDE_7_DAY_LIMIT")
    if state.day_night_seen != {"UTC_DAY", "UTC_NIGHT"}:
        blocked_reasons.append("ACCEPTED_DAY_NIGHT_COVERAGE_INCOMPLETE")
    if len(records) != EXPECTED_SEGMENTS:
        blocked_reasons.append("EXPECTED_84_SEGMENT_ARTIFACTS_NOT_PRESENT")


def _output_file_inventory(output_dir: Path) -> dict[str, dict[str, Any]]:
    names = (
        "orderbook_all.csv",
        "trades_all.csv",
        "gaps_all.csv",
        "orderbook_accepted.csv",
        "trades_accepted.csv",
    )
    inventory: dict[str, dict[str, Any]] = {}
    for name in names:
        path = output_dir / name
        inventory[name] = {"sha256": sha256(path), "bytes": path.stat().st_size}
    return inventory


def _build_dataset_manifest(
    expected_code_sha: str,
    soak_id: str,
    records: dict[int, tuple[dict[str, Any], Path]],
    blocked_reasons: list[str],
    state: AggregateState,
    window: dict[str, Any],
    accepted_hours: float,
    window_hours: float,
    output_files: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    return {
        "schema_version": "alix.nobitex.rnda.dataset.v1",
        "trial_id": "NOBITEX-RNDA-L2-MAKER-01",
        "soak_id": soak_id,
        "status": "DATA_READY" if not blocked_reasons else "DATA_BLOCKED",
        "blocking_reasons": blocked_reasons,
        "venue": "NOBITEX_SPOT",
        "symbol": "BTCUSDT",
        "source_policy": "NOBITEX_PUBLIC_REST_ORDERBOOK_AND_PUBLIC_WEBSOCKET_ORDERBOOK_AND_TRADES",
        "external_venue_market_data_used": False,
        "external_price_comparison_used": False,
        "rest_trade_seed_records": 0,
        "private_api_calls": 0,
        "code_commit_sha": expected_code_sha,
        "segment_count": len(records),
        "expected_segment_count": EXPECTED_SEGMENTS,
        "accepted_segment_count": len(state.accepted_segments),
        "accepted_segment_numbers": state.accepted_segments,
        "accepted_active_hours": round(accepted_hours, 6),
        "minimum_accepted_active_hours": 72.0,
        "day_night_coverage": sorted(state.day_night_seen),
        "capture_window": window,
        "capture_window_duration_hours": round(window_hours, 6),
        "maximum_capture_window_hours": 168.0,
        "publisher_offsets_preserved": True,
        "gap_records_preserved": True,
        "interpolation_used": False,
        "forward_fill_used": False,
        "trade_side_semantics": "UNVERIFIED_FAIL_CLOSED",
        "market_metadata": state.pinned_market_metadata,
        "raw_record_counts": {
            "orderbook": len(state.all_books),
            "trades": len(state.all_trades),
            "gaps": len(state.all_gaps),
        },
        "accepted_record_counts": {
            "orderbook": len(state.accepted_books),
            "trades": len(state.accepted_trades),
        },
        "segments": state.segment_summaries,
        "uncovered_segments": state.uncovered_segments,
        "capture_window_measure": "ELAPSED_TIME_FROM_FIRST_RECORDED_CAPTURE_TO_LAST_RECORDED_CAPTURE",
        "files": output_files,
        "Champion": None,
        "order_permission": False,
        "trading_authorization": "NO-GO",
        "paper_orders": False,
        "real_orders": False,
        "holdout_access": False,
        "posthack_access": False,
    }


def _write_dataset_manifest(output_dir: Path, manifest: dict[str, Any]) -> None:
    raw = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    path = output_dir / "dataset_manifest.json"
    path.write_bytes(raw)
    digest = hashlib.sha256(raw).hexdigest()
    path.with_name("dataset_manifest.sha256").write_text(
        f"{digest}  dataset_manifest.json\n", encoding="utf-8"
    )


def aggregate(
    input_dir: Path, output_dir: Path, expected_code_sha: str, soak_id: str
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    records, blocked_reasons = _load_segment_records(
        input_dir, expected_code_sha, soak_id
    )
    state = AggregateState()
    for number in range(1, EXPECTED_SEGMENTS + 1):
        record = records.get(number)
        if record is not None:
            _aggregate_segment(number, record, state, blocked_reasons)
    _write_dataset_tables(output_dir, state)
    window, accepted_hours, _utc_dates, window_hours = _capture_statistics(state)
    _append_capture_blockers(
        state, records, accepted_hours, window_hours, blocked_reasons
    )
    output_files = _output_file_inventory(output_dir)
    manifest = _build_dataset_manifest(
        expected_code_sha,
        soak_id,
        records,
        blocked_reasons,
        state,
        window,
        accepted_hours,
        window_hours,
        output_files,
    )
    _write_dataset_manifest(output_dir, manifest)
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input-dir", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--expected-code-sha", required=True)
    parser.add_argument("--soak-id", required=True)
    args = parser.parse_args()
    manifest = aggregate(
        args.input_dir,
        args.output_dir,
        args.expected_code_sha,
        args.soak_id,
    )
    print(
        json.dumps(
            {
                "status": manifest["status"],
                "segment_count": manifest["segment_count"],
                "accepted_active_hours": manifest["accepted_active_hours"],
                "capture_window_duration_hours": manifest[
                    "capture_window_duration_hours"
                ],
                "accepted_segment_count": manifest["accepted_segment_count"],
                "uncovered_segments": manifest["uncovered_segments"],
                "blocking_reasons": manifest["blocking_reasons"],
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
