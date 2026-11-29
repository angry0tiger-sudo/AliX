"""Verify and aggregate the 84 hash-pinned RND-A public capture artifacts."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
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


def aggregate(
    input_dir: Path, output_dir: Path, expected_code_sha: str, soak_id: str
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    segment_paths = sorted(input_dir.glob("**/segment_manifest.json"))
    records: dict[int, tuple[dict[str, Any], Path]] = {}
    blocked_reasons: list[str] = []
    for path in segment_paths:
        try:
            digest_path = path.with_name("segment_manifest.sha256")
            if (
                not digest_path.is_file()
                or sha256(path) != digest_path.read_text(encoding="utf-8").split()[0]
            ):
                blocked_reasons.append(
                    f"SEGMENT_MANIFEST_SHA_MISMATCH:{path.parent.name}"
                )
                continue
            item = json.loads(path.read_text(encoding="utf-8"))
            number = int(item["segment_number"])
            if number in records:
                blocked_reasons.append(f"DUPLICATE_SEGMENT_NUMBER:{number}")
                continue
            if (
                item.get("trial_id") != "NOBITEX-RNDA-L2-MAKER-01"
                or item.get("soak_id") != soak_id
            ):
                blocked_reasons.append(f"SEGMENT_IDENTITY_MISMATCH:{number}")
                continue
            if (
                item.get("code_commit_sha") != expected_code_sha
                or item.get("market") != "BTCUSDT"
            ):
                blocked_reasons.append(f"SEGMENT_SOURCE_OR_MARKET_MISMATCH:{number}")
                continue
            file_inventory = item.get("files", {})
            for filename in (
                "orderbook.csv",
                "trades.csv",
                "gaps.csv",
                "manifest.json",
            ):
                candidate = path.parent / filename
                expected = file_inventory.get(filename, {}).get("sha256")
                if not candidate.is_file() or sha256(candidate) != expected:
                    raise ValueError(f"SEGMENT_FILE_SHA_MISMATCH:{number}:{filename}")
            records[number] = (item, path.parent)
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as exc:
            blocked_reasons.append(f"SEGMENT_INVALID:{path.parent.name}:{exc}")

    missing = sorted(set(range(1, EXPECTED_SEGMENTS + 1)) - set(records))
    if missing:
        blocked_reasons.append("SEGMENTS_MISSING:" + ",".join(map(str, missing)))

    all_books: list[dict[str, str]] = []
    accepted_books: list[dict[str, str]] = []
    all_trades: list[dict[str, str]] = []
    accepted_trades: list[dict[str, str]] = []
    all_gaps: list[dict[str, str]] = []
    book_fields: list[str] = []
    trade_fields: list[str] = []
    gap_fields: list[str] = []
    accepted_segments: list[int] = []
    segment_summaries: list[dict[str, Any]] = []
    accepted_seconds = 0.0
    day_night_seen: set[str] = set()
    capture_starts: list[datetime] = []
    capture_ends: list[datetime] = []
    previous_finished: datetime | None = None
    pinned_market_metadata: dict[str, Any] | None = None

    for number in range(1, EXPECTED_SEGMENTS + 1):
        record = records.get(number)
        if record is None:
            continue
        item, folder = record
        started = parse_utc(str(item["started_at_utc"]))
        finished = parse_utc(str(item["finished_at_utc"]))
        capture_starts.append(started)
        capture_ends.append(finished)
        if finished <= started:
            blocked_reasons.append(f"SEGMENT_TIME_RANGE_INVALID:{number}")
        if previous_finished is not None:
            actual_gap = item.get("inter_segment_gap")
            actual_seconds = (started - previous_finished).total_seconds()
            if actual_seconds < 600.0:
                blocked_reasons.append(f"INTER_SEGMENT_GAP_BELOW_10_MINUTES:{number}")
            if (
                not isinstance(actual_gap, dict)
                or actual_gap.get("status") != "MEASURED"
            ):
                blocked_reasons.append(f"INTER_SEGMENT_GAP_NOT_MEASURED:{number}")
            elif (
                abs(float(actual_gap.get("duration_seconds", -9999.0)) - actual_seconds)
                > 2.0
            ):
                blocked_reasons.append(f"INTER_SEGMENT_GAP_BOUNDARY_MISMATCH:{number}")
        previous_finished = finished

        b_fields, b_rows = read_rows(folder / "orderbook.csv", number)
        t_fields, t_rows = read_rows(folder / "trades.csv", number)
        g_fields, g_rows = read_rows(folder / "gaps.csv", number)
        book_fields = book_fields or b_fields
        trade_fields = trade_fields or t_fields
        gap_fields = gap_fields or g_fields
        all_books.extend(b_rows)
        all_trades.extend(t_rows)
        all_gaps.extend(g_rows)
        if item.get("segment_accepted") is True:
            market_metadata = item.get("market_metadata")
            if not isinstance(market_metadata, dict):
                blocked_reasons.append(
                    f"PUBLIC_MARKET_PRECISION_METADATA_MISSING:{number}"
                )
            else:
                canonical_metadata = {
                    key: market_metadata.get(key)
                    for key in (
                        "symbol",
                        "amount_step",
                        "price_tick",
                        "minimum_order_notional_usdt",
                    )
                }
                if pinned_market_metadata is None:
                    pinned_market_metadata = canonical_metadata
                elif canonical_metadata != pinned_market_metadata:
                    blocked_reasons.append(
                        f"PUBLIC_MARKET_PRECISION_METADATA_CHANGED:{number}"
                    )
            accepted_segments.append(number)
            accepted_seconds += float(item.get("duration_seconds", 0.0))
            accepted_books.extend(b_rows)
            accepted_trades.extend(t_rows)
            if 6 <= started.hour < 18:
                day_night_seen.add("UTC_DAY")
            else:
                day_night_seen.add("UTC_NIGHT")
        segment_summaries.append(
            {
                "segment_number": number,
                "accepted": item.get("segment_accepted") is True,
                "duration_seconds": item.get("duration_seconds"),
                "started_at_utc": item.get("started_at_utc"),
                "finished_at_utc": item.get("finished_at_utc"),
                "rejection_reasons": item.get("rejection_reasons", []),
                "record_counts": item.get("record_counts", {}),
                "segment_manifest_sha256": sha256(folder / "segment_manifest.json"),
            }
        )

    write_rows(output_dir / "orderbook_all.csv", book_fields, all_books)
    write_rows(output_dir / "trades_all.csv", trade_fields, all_trades)
    write_rows(output_dir / "gaps_all.csv", gap_fields, all_gaps)
    write_rows(output_dir / "orderbook_accepted.csv", book_fields, accepted_books)
    write_rows(output_dir / "trades_accepted.csv", trade_fields, accepted_trades)

    accepted_hours = accepted_seconds / 3600.0
    utc_dates = {item.date().isoformat() for item in capture_starts + capture_ends}
    capture_window_hours = (
        (max(capture_ends) - min(capture_starts)).total_seconds() / 3600.0
        if capture_starts and capture_ends
        else 0.0
    )
    if pinned_market_metadata is None:
        blocked_reasons.append("PUBLIC_MARKET_PRECISION_METADATA_UNAVAILABLE")
    if accepted_hours < 72.0:
        blocked_reasons.append("ACCEPTED_ACTIVE_HOURS_BELOW_72")
    if len(utc_dates) < 7:
        blocked_reasons.append("CAPTURE_DID_NOT_COVER_7_UTC_CALENDAR_DATES")
    if not 167.0 <= capture_window_hours <= 168.0:
        blocked_reasons.append("CAPTURE_WINDOW_OUTSIDE_7_DAY_LIMIT")
    if day_night_seen != {"UTC_DAY", "UTC_NIGHT"}:
        blocked_reasons.append("ACCEPTED_DAY_NIGHT_COVERAGE_INCOMPLETE")
    if len(records) != EXPECTED_SEGMENTS:
        blocked_reasons.append("EXPECTED_84_SEGMENT_ARTIFACTS_NOT_PRESENT")

    output_files: dict[str, dict[str, Any]] = {}
    for name in (
        "orderbook_all.csv",
        "trades_all.csv",
        "gaps_all.csv",
        "orderbook_accepted.csv",
        "trades_accepted.csv",
    ):
        path = output_dir / name
        output_files[name] = {"sha256": sha256(path), "bytes": path.stat().st_size}

    window = {
        "start_utc": min(capture_starts).isoformat() if capture_starts else None,
        "end_utc": max(capture_ends).isoformat() if capture_ends else None,
        "start_ms": int(min(capture_starts).timestamp() * 1000)
        if capture_starts
        else None,
        "end_ms": int(max(capture_ends).timestamp() * 1000) if capture_ends else None,
        "observed_utc_calendar_dates": sorted(utc_dates),
    }
    manifest: dict[str, Any] = {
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
        "accepted_segment_count": len(accepted_segments),
        "accepted_segment_numbers": accepted_segments,
        "accepted_active_hours": round(accepted_hours, 6),
        "minimum_accepted_active_hours": 72.0,
        "day_night_coverage": sorted(day_night_seen),
        "capture_window": window,
        "capture_window_duration_hours": round(capture_window_hours, 6),
        "maximum_capture_window_hours": 168.0,
        "publisher_offsets_preserved": True,
        "gap_records_preserved": True,
        "interpolation_used": False,
        "forward_fill_used": False,
        "trade_side_semantics": "UNVERIFIED_FAIL_CLOSED",
        "market_metadata": pinned_market_metadata,
        "raw_record_counts": {
            "orderbook": len(all_books),
            "trades": len(all_trades),
            "gaps": len(all_gaps),
        },
        "accepted_record_counts": {
            "orderbook": len(accepted_books),
            "trades": len(accepted_trades),
        },
        "segments": segment_summaries,
        "files": output_files,
        "Champion": None,
        "order_permission": False,
        "trading_authorization": "NO-GO",
        "paper_orders": False,
        "real_orders": False,
        "holdout_access": False,
        "posthack_access": False,
    }
    manifest_path = output_dir / "dataset_manifest.json"
    manifest_raw = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    manifest_path.write_bytes(manifest_raw)
    (output_dir / "dataset_manifest.sha256").write_text(
        f"{hashlib.sha256(manifest_raw).hexdigest()}  dataset_manifest.json\n",
        encoding="utf-8",
    )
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
                "blocking_reasons": manifest["blocking_reasons"],
            },
            sort_keys=True,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
