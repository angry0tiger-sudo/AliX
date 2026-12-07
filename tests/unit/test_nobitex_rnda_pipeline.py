from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from scripts.aggregate_nobitex_rnda_capture import aggregate
from scripts.finalize_nobitex_rnda_segment import finalize


def test_finalizer_retains_and_rejects_an_empty_capture_segment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GITHUB_RUN_ID", "123456")
    capture_dir = tmp_path / "capture"
    record = finalize(capture_dir, 1, "a" * 40, "123456")

    assert record["segment_accepted"] is False
    assert "ORDERBOOK_RECORDS_MISSING" in record["rejection_reasons"]
    assert (capture_dir / "orderbook.csv").is_file()
    assert (capture_dir / "trades.csv").is_file()
    assert (capture_dir / "gaps.csv").is_file()
    assert (capture_dir / "segment_manifest.sha256").is_file()


def test_aggregator_emits_data_blocked_manifest_when_segments_are_missing(
    tmp_path: Path,
) -> None:
    output = tmp_path / "dataset"
    result = aggregate(tmp_path / "empty-segments", output, "a" * 40, "run-1")

    assert result["status"] == "DATA_BLOCKED"
    assert result["segment_count"] == 0
    assert result["accepted_active_hours"] == 0.0
    assert "SEGMENTS_MISSING:" in result["blocking_reasons"][0]
    manifest = json.loads((output / "dataset_manifest.json").read_text())
    digest = (output / "dataset_manifest.sha256").read_text().split()[0]
    actual = hashlib.sha256((output / "dataset_manifest.json").read_bytes()).hexdigest()
    assert actual == digest
    assert manifest["holdout_access"] is False
    assert manifest["posthack_access"] is False


def test_aggregator_accepts_84_artifacts_with_one_explicit_missing_capture_gap(
    tmp_path: Path,
) -> None:
    input_dir = tmp_path / "segments"
    input_dir.mkdir()
    expected_sha = "a" * 40
    previous_finished: datetime | None = None
    book_fields = [
        "captured_at_utc",
        "source",
        "exchange_timestamp_ms",
        "offset",
        "best_bid_price",
        "best_bid_size",
        "best_ask_price",
        "best_ask_size",
    ]
    trade_fields = [
        "captured_at_utc",
        "source",
        "exchange_timestamp_ms",
        "side",
        "price",
        "volume",
        "offset",
    ]
    gap_fields = ["stream", "gap_start_utc", "gap_end_utc", "reason"]

    for number in range(1, 85):
        folder = input_dir / f"segment_{number:02d}"
        folder.mkdir()
        started = datetime(2026, 11, 20, tzinfo=timezone.utc) + timedelta(
            hours=2 * (number - 1)
        )
        if number >= 59:
            started -= timedelta(minutes=110)
        is_no_capture = number == 58
        finished = started if is_no_capture else started + timedelta(minutes=110)
        event_timestamp = str(int(started.timestamp() * 1000))
        book_row = [
            started.isoformat(),
            "websocket",
            event_timestamp,
            str(number),
            "100",
            "1",
            "102",
            "1",
        ]
        trade_row = [
            started.isoformat(),
            "websocket",
            event_timestamp,
            "buy",
            "101",
            "0.1",
            str(number),
        ]
        if is_no_capture:
            book_rows: list[list[str]] = []
            trade_rows: list[list[str]] = []
        else:
            book_rows = [book_row]
            trade_rows = [trade_row]
        for filename, fields, rows in (
            ("orderbook.csv", book_fields, book_rows),
            ("trades.csv", trade_fields, trade_rows),
            ("gaps.csv", gap_fields, []),
        ):
            with (folder / filename).open("w", encoding="utf-8", newline="") as handle:
                writer = csv.writer(handle)
                writer.writerow(fields)
                writer.writerows(rows)
        raw_capture_manifest = (
            {"errors": ["capture_process_did_not_produce_manifest"]}
            if is_no_capture
            else {}
        )
        (folder / "manifest.json").write_text(
            json.dumps(raw_capture_manifest) + "\n", encoding="utf-8"
        )
        files = {}
        for filename in ("orderbook.csv", "trades.csv", "gaps.csv", "manifest.json"):
            path = folder / filename
            files[filename] = {"sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
        gap_record: dict[str, object] = {"status": "FIRST_SEGMENT"}
        if previous_finished is not None and not is_no_capture:
            gap_record = {
                "status": "MEASURED",
                "start_utc": previous_finished.isoformat(),
                "end_utc": started.isoformat(),
                "duration_seconds": (started - previous_finished).total_seconds(),
            }
        record = {
            "trial_id": "NOBITEX-RNDA-L2-MAKER-01",
            "soak_id": "run-1",
            "segment_number": number,
            "expected_segment_count": 84,
            "code_commit_sha": expected_sha,
            "market": "BTCUSDT",
            "market_metadata": (
                None
                if is_no_capture
                else {
                    "symbol": "BTCUSDT",
                    "amount_step": "0.000001",
                    "price_tick": "0.01",
                    "minimum_order_notional_usdt": "11",
                }
            ),
            "started_at_utc": started.isoformat(),
            "finished_at_utc": finished.isoformat(),
            "duration_seconds": 0.0 if is_no_capture else 6600.0,
            "segment_accepted": not is_no_capture,
            "rejection_reasons": (
                [
                    "PUBLIC_MARKET_PRECISION_METADATA_MISSING",
                    "CAPTURE_DURATION_OUTSIDE_110_TO_111_MINUTES",
                    "ORDERBOOK_RECORDS_MISSING",
                    "WEBSOCKET_TRADE_RECORDS_MISSING",
                    "CAPTURE_ERRORS_PRESENT",
                    "INTER_SEGMENT_GAP_NOT_MEASURED",
                ]
                if is_no_capture
                else []
            ),
            "inter_segment_gap": gap_record,
            "record_counts": (
                {"orderbook": 0, "trades": 0, "gaps": 0}
                if is_no_capture
                else {"orderbook": 1, "trades": 1, "gaps": 0}
            ),
            "files": files,
        }
        raw = json.dumps(record, sort_keys=True).encode()
        (folder / "segment_manifest.json").write_bytes(raw)
        (folder / "segment_manifest.sha256").write_text(
            f"{hashlib.sha256(raw).hexdigest()}  segment_manifest.json\n",
            encoding="utf-8",
        )
        previous_finished = finished

    result = aggregate(input_dir, tmp_path / "dataset", expected_sha, "run-1")

    assert result["status"] == "DATA_READY"
    assert result["segment_count"] == 84
    assert result["accepted_segment_count"] == 83
    assert result["accepted_segment_numbers"][57] == 59
    assert result["accepted_active_hours"] == 152.166667
    assert result["capture_window_duration_hours"] == 166.0
    assert result["day_night_coverage"] == ["UTC_DAY", "UTC_NIGHT"]
    assert result["uncovered_segments"] == [
        {
            "segment_number": 58,
            "coverage_status": "NO_CAPTURE_UNCOVERED_GAP",
            "failure_marker_utc": (
                datetime(2026, 11, 20, tzinfo=timezone.utc) + timedelta(hours=114)
            ).isoformat(),
            "capture_errors": ["capture_process_did_not_produce_manifest"],
            "rejection_reasons": [
                "PUBLIC_MARKET_PRECISION_METADATA_MISSING",
                "CAPTURE_DURATION_OUTSIDE_110_TO_111_MINUTES",
                "ORDERBOOK_RECORDS_MISSING",
                "WEBSOCKET_TRADE_RECORDS_MISSING",
                "CAPTURE_ERRORS_PRESENT",
                "INTER_SEGMENT_GAP_NOT_MEASURED",
            ],
            "record_counts": {"orderbook": 0, "trades": 0, "gaps": 0},
        }
    ]
