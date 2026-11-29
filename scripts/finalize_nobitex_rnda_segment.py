"""Pin and qualify one immutable RND-A capture segment."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from scripts.capture_nobitex_microstructure import write_capture_artifacts


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def parse_utc(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def ensure_capture_manifest(root: Path, duration_minutes: int) -> dict[str, Any]:
    path = root / "manifest.json"
    if path.is_file():
        raw_manifest = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(raw_manifest, dict):
            raise ValueError("CAPTURE_MANIFEST_SCHEMA_INVALID")
        manifest: dict[str, Any] = raw_manifest
        return manifest
    now = datetime.now(timezone.utc).isoformat(timespec="milliseconds")
    return write_capture_artifacts(
        root,
        [],
        [],
        [],
        now,
        now,
        duration_minutes,
        ["capture_process_did_not_produce_manifest"],
    )


def finalize(
    root: Path, segment_number: int, expected_sha: str, soak_id: str
) -> dict[str, Any]:
    root.mkdir(parents=True, exist_ok=True)
    manifest = ensure_capture_manifest(root, 110)
    reasons: list[str] = []
    if manifest.get("market") != "BTCUSDT":
        reasons.append("MARKET_NOT_BTCUSDT")
    if manifest.get("code_commit_sha") != expected_sha:
        reasons.append("SOURCE_COMMIT_SHA_MISMATCH")
    if manifest.get("workflow_run_id") != os.environ.get("GITHUB_RUN_ID", ""):
        reasons.append("WORKFLOW_RUN_ID_MISMATCH")
    if manifest.get("requested_duration_minutes") != 110:
        reasons.append("REQUESTED_DURATION_NOT_110_MINUTES")
    if manifest.get("authorization_header_sent") is not False:
        reasons.append("AUTHORIZATION_HEADER_WAS_SENT")
    if manifest.get("websocket_connection_token_sent") is not False:
        reasons.append("WEBSOCKET_TOKEN_WAS_SENT")
    if manifest.get("private_api_calls") != 0:
        reasons.append("PRIVATE_API_CALLS_NONZERO")
    if (
        manifest.get("holdout_bytes_read") is not False
        or manifest.get("posthack_data_read") is not False
    ):
        reasons.append("SEALED_DATA_ACCESS_FLAG_INVALID")
    if manifest.get("paper_orders") != 0 or manifest.get("real_order_attempts") != 0:
        reasons.append("ORDER_ATTEMPT_FLAG_INVALID")
    if (
        manifest.get("Champion") is not None
        or manifest.get("order_permission") is not False
    ):
        reasons.append("PROMOTION_OR_ORDER_PERMISSION_FLAG_INVALID")
    if manifest.get("trading_authorization") != "NO-GO":
        reasons.append("TRADING_AUTHORIZATION_NOT_NO_GO")
    if manifest.get("rest_trade_seed_records") != 0:
        reasons.append("REST_TRADE_SEED_NOT_EMPTY")
    if manifest.get("rest_trade_seed_skipped_by_policy") is not True:
        reasons.append("REST_TRADE_SEED_POLICY_NOT_APPLIED")
    market_metadata = manifest.get("market_metadata")
    if not isinstance(market_metadata, dict):
        reasons.append("PUBLIC_MARKET_PRECISION_METADATA_MISSING")
    elif (
        market_metadata.get("symbol") != "BTCUSDT"
        or market_metadata.get("endpoint") != "/v2/options"
        or any(
            not market_metadata.get(key)
            for key in (
                "amount_step",
                "price_tick",
                "minimum_order_notional_usdt",
            )
        )
    ):
        reasons.append("PUBLIC_MARKET_PRECISION_METADATA_INVALID")

    try:
        started = parse_utc(str(manifest["started_at_utc"]))
        finished = parse_utc(str(manifest["finished_at_utc"]))
        duration_seconds = (finished - started).total_seconds()
        if not 6600 <= duration_seconds <= 6660:
            reasons.append("CAPTURE_DURATION_OUTSIDE_110_TO_111_MINUTES")
    except (KeyError, TypeError, ValueError):
        duration_seconds = 0.0
        reasons.append("CAPTURE_TIME_RANGE_INVALID")

    counts = manifest.get("record_counts", {})
    if not isinstance(counts, dict) or counts.get("orderbook", 0) <= 0:
        reasons.append("ORDERBOOK_RECORDS_MISSING")
    if not isinstance(counts, dict) or counts.get("trades", 0) <= 0:
        reasons.append("WEBSOCKET_TRADE_RECORDS_MISSING")
    if not isinstance(counts, dict) or counts.get("gaps", 0) != 0:
        reasons.append("INTERNAL_CAPTURE_GAPS_PRESENT")
    if manifest.get("capture_status") != "NO_GAPS_OBSERVED":
        reasons.append("CAPTURE_STATUS_NOT_CLEAN")
    if manifest.get("errors"):
        reasons.append("CAPTURE_ERRORS_PRESENT")
    if manifest.get("reconnect_attempts", 0) != 0:
        reasons.append("WEBSOCKET_RECONNECT_OCCURRED")

    book_path = root / "orderbook.csv"
    trade_path = root / "trades.csv"
    book_rows = read_rows(book_path) if book_path.exists() else []
    trade_rows = read_rows(trade_path) if trade_path.exists() else []
    if any(
        row.get("source") == "websocket" and not row.get("offset") for row in book_rows
    ):
        reasons.append("ORDERBOOK_PUBLISHER_OFFSET_MISSING")
    if any(
        row.get("source") != "websocket" or not row.get("offset") for row in trade_rows
    ):
        reasons.append("TRADE_NOT_PUBLIC_WEBSOCKET_WITH_OFFSET")

    previous_finished = os.environ.get(
        "ALIX_PREVIOUS_CAPTURE_FINISHED_AT_UTC", ""
    ).strip()
    coverage = manifest.get("coverage_segment", {})
    actual_gap = (
        coverage.get("actual_inter_segment_gap") if isinstance(coverage, dict) else None
    )
    if previous_finished:
        if not isinstance(actual_gap, dict) or actual_gap.get("status") != "MEASURED":
            reasons.append("INTER_SEGMENT_GAP_NOT_MEASURED")
        elif float(actual_gap.get("duration_seconds", 0.0)) < 600.0:
            reasons.append("INTER_SEGMENT_GAP_BELOW_10_MINUTES")
    elif segment_number != 1:
        reasons.append("PREVIOUS_SEGMENT_FINISH_MISSING")

    manifest.update(
        {
            "trial_id": "NOBITEX-RNDA-L2-MAKER-01",
            "soak_id": soak_id,
            "segment_number": segment_number,
            "expected_segment_count": 84,
            "segment_accepted": not reasons,
            "segment_rejection_reasons": reasons,
            "segment_duration_seconds": round(duration_seconds, 3),
        }
    )
    manifest_path = root / "manifest.json"
    raw_manifest = (json.dumps(manifest, indent=2, sort_keys=True) + "\n").encode()
    manifest_path.write_bytes(raw_manifest)
    manifest_digest = hashlib.sha256(raw_manifest).hexdigest()
    (root / "manifest.sha256").write_text(
        f"{manifest_digest}  manifest.json\n", encoding="utf-8"
    )

    files: dict[str, dict[str, Any]] = {}
    for name in ("orderbook.csv", "trades.csv", "gaps.csv", "manifest.json"):
        path = root / name
        files[name] = {"sha256": sha256(path), "bytes": path.stat().st_size}
    segment_manifest: dict[str, Any] = {
        "schema_version": "alix.nobitex.rnda.segment.v1",
        "trial_id": "NOBITEX-RNDA-L2-MAKER-01",
        "soak_id": soak_id,
        "segment_number": segment_number,
        "expected_segment_count": 84,
        "code_commit_sha": expected_sha,
        "market": "BTCUSDT",
        "started_at_utc": manifest.get("started_at_utc"),
        "finished_at_utc": manifest.get("finished_at_utc"),
        "duration_seconds": round(duration_seconds, 3),
        "segment_accepted": not reasons,
        "rejection_reasons": reasons,
        "inter_segment_gap": actual_gap or {"status": "FIRST_SEGMENT"},
        "record_counts": counts,
        "market_metadata": market_metadata,
        "files": files,
    }
    segment_path = root / "segment_manifest.json"
    segment_raw = (
        json.dumps(segment_manifest, indent=2, sort_keys=True) + "\n"
    ).encode()
    segment_path.write_bytes(segment_raw)
    (root / "segment_manifest.sha256").write_text(
        f"{hashlib.sha256(segment_raw).hexdigest()}  segment_manifest.json\n",
        encoding="utf-8",
    )
    output_path = (
        Path(os.environ["GITHUB_OUTPUT"]) if os.environ.get("GITHUB_OUTPUT") else None
    )
    if output_path:
        with output_path.open("a", encoding="utf-8") as handle:
            handle.write(f"capture_started_at={manifest.get('started_at_utc', '')}\n")
            finished_at = manifest.get(
                "finished_at_utc", datetime.now(timezone.utc).isoformat()
            )
            handle.write(f"capture_finished_at={finished_at}\n")
            handle.write(f"segment_accepted={str(not reasons).lower()}\n")
    return segment_manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--capture-dir", type=Path, required=True)
    parser.add_argument("--segment-number", type=int, required=True)
    parser.add_argument("--expected-code-sha", required=True)
    parser.add_argument("--soak-id", required=True)
    args = parser.parse_args()
    if not 1 <= args.segment_number <= 84 or len(args.expected_code_sha) != 40:
        raise SystemExit("SEGMENT_ARGUMENTS_INVALID")
    record = finalize(
        args.capture_dir,
        args.segment_number,
        args.expected_code_sha,
        args.soak_id,
    )
    print(
        json.dumps(
            {
                "segment": record["segment_number"],
                "accepted": record["segment_accepted"],
                "rejection_reasons": record["rejection_reasons"],
            },
            sort_keys=True,
        )
    )
    # A rejected segment is retained, not discarded; the 84-step chain continues.
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
