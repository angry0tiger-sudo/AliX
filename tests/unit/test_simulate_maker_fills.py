from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path
from typing import Any

import pytest

from scripts import capture_nobitex_microstructure as capture
from scripts import capture_nobitex_rnda_segment as rnda_capture
from scripts.simulate_maker_fills import (
    Book,
    DataBlocked,
    QueueReplay,
    Trade,
    _validate_capture_coverage,
    load_trades,
    load_verified_trade_mapping,
    load_trade_mapping,
    run_from_dataset,
)


CONFIG = Path("config/research/nobitex_spot_l2_maker_01.json")


def book(
    timestamp_ms: int = 1_000,
    bid: str = "100",
    bid_size: str = "2",
    ask: str = "102",
    ask_size: str = "2",
) -> Book:
    return Book(
        timestamp_ms=timestamp_ms,
        bid=Decimal(bid),
        bid_size=Decimal(bid_size),
        ask=Decimal(ask),
        ask_size=Decimal(ask_size),
    )


def trade(
    timestamp_ms: int,
    side: str,
    volume: str,
    price: str = "100",
) -> Trade:
    return Trade(
        timestamp_ms=timestamp_ms,
        aggressor_side=side,
        price=Decimal(price),
        volume=Decimal(volume),
    )


def test_official_docs_do_not_unlock_trade_side_mapping() -> None:
    path = Path("config/research/nobitex_trade_side_verification.json")
    with pytest.raises(DataBlocked, match="TRADE_SIDE_AGGRESSOR_SEMANTICS_UNVERIFIED"):
        load_verified_trade_mapping(path)


def test_proxy_mapping_is_diagnostic_only_after_nav_registration(
    tmp_path: Path,
) -> None:
    semantics_path = Path("config/research/nobitex_trade_side_verification.json")
    mapping, proxy_only = load_trade_mapping(semantics_path)
    assert mapping == {"buy": "BUY_AGGRESSOR", "sell": "SELL_AGGRESSOR"}
    assert proxy_only is True

    report = run_from_dataset(
        tmp_path / "dataset-does-not-exist",
        semantics_path,
        CONFIG,
    )
    assert report["status"] == "DATA_BLOCKED"
    assert report["blocking_reason"] == "DATASET_MANIFEST_MISSING"
    assert report["trade_side_semantics_status"] == "PROXY_ONLY"
    assert report["trade_side_semantics_verified"] is False
    assert report["eligible_for_adr_079_confirmatory_gates"] is False
    assert report["trade_side_mapping"] == mapping
    assert report["economic_metrics"] == {
        "NetPF": None,
        "MaxDD_pct": None,
        "Completed_Cycles": None,
    }
    assert report["paper_orders"] is False
    assert report["real_orders"] is False
    assert report["Champion"] is None


def test_zero_volume_trade_rows_are_preserved_but_ignored_for_replay(
    tmp_path: Path,
) -> None:
    trades_path = tmp_path / "trades.csv"
    header = "captured_at_utc,source,exchange_timestamp_ms,side,price,volume,offset\n"
    trades_path.write_text(
        header
        + "2026-12-01T00:00:00Z,websocket,1000,buy,100,0,1\n"
        + "2026-12-01T00:00:01Z,websocket,1001,sell,101,0.25,2\n",
        encoding="utf-8",
    )
    diagnostics: dict[str, int] = {}
    rows = load_trades(
        trades_path,
        {"buy": "BUY_AGGRESSOR", "sell": "SELL_AGGRESSOR"},
        diagnostics=diagnostics,
    )
    assert len(rows) == 1
    assert rows[0].timestamp_ms == 1001
    assert rows[0].volume == Decimal("0.25")
    assert diagnostics == {"zero_volume_rows_ignored": 1}
    assert trades_path.read_text(encoding="utf-8").count(",0,") == 1

    negative_path = tmp_path / "negative-trades.csv"
    negative_path.write_text(
        header + "2026-12-01T00:00:02Z,websocket,1002,buy,100,-0.1,3\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="TRADE_VOLUME_OUT_OF_RANGE"):
        load_trades(
            negative_path,
            {"buy": "BUY_AGGRESSOR", "sell": "SELL_AGGRESSOR"},
        )


def test_registered_nav_is_owner_approved_simulation_assumption() -> None:
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    evaluation = config["evaluation"]
    assert evaluation["initial_nav_usdt"] == 1000.0
    assert evaluation["initial_nav_is_simulation_assumption"] is True
    assert evaluation["initial_nav_owner_approval_date"] == "2026-11-30"


def test_replay_accepts_166_hour_elapsed_window_and_keeps_72_hour_floor() -> None:
    manifest: dict[str, Any] = {
        "accepted_active_hours": 128.408665,
        "capture_window_duration_hours": 166.124566,
        "capture_window": {
            "start_ms": 1_000,
            "end_ms": 598_049_438,
            "observed_utc_calendar_dates": [
                "2026-11-29",
                "2026-11-30",
                "2026-12-01",
                "2026-12-02",
                "2026-12-03",
                "2026-12-04",
                "2026-12-05",
                "2026-12-06",
            ],
        },
        "day_night_coverage": ["UTC_DAY", "UTC_NIGHT"],
        "publisher_offsets_preserved": True,
        "gap_records_preserved": True,
        "interpolation_used": False,
        "forward_fill_used": False,
    }
    _validate_capture_coverage(manifest)

    over_window = dict(manifest)
    over_window["capture_window_duration_hours"] = 168.0001
    with pytest.raises(DataBlocked, match="DATASET_CAPTURE_WINDOW_OUTSIDE_7_DAYS"):
        _validate_capture_coverage(over_window)

    under_active_floor = dict(manifest)
    under_active_floor["accepted_active_hours"] = 71.999
    with pytest.raises(DataBlocked, match="DATASET_ACCEPTED_ACTIVE_HOURS_BELOW_72"):
        _validate_capture_coverage(under_active_floor)


def test_queue_is_visible_level_volume_times_1_25_and_entry_latency_is_250ms() -> None:
    replay = QueueReplay([], [], cost_bps=50, initial_nav=Decimal("10000"))
    replay.latest_book = book()
    replay._try_submit_quote(1_000)
    assert replay.order is not None
    assert replay.order.queue_ahead == Decimal("2.50")
    assert replay.order.arrival_ms == 1_250
    assert replay.order.expiry_ms == 6_250


def test_only_verified_opposing_aggressor_side_consumes_passive_queue() -> None:
    replay = QueueReplay([], [], cost_bps=50, initial_nav=Decimal("10000"))
    replay.latest_book = book()
    replay._try_submit_quote(1_000)
    assert replay.order is not None
    replay.order.active = True
    replay._process_trade(trade(1_251, "BUY_AGGRESSOR", "3"))
    replay._process_trade(trade(1_252, "SELL_AGGRESSOR", "3", price="99"))
    assert replay.order.queue_ahead == Decimal("2.50")
    replay._process_trade(trade(1_253, "SELL_AGGRESSOR", "1"))
    assert replay.order.queue_ahead == Decimal("1.50")
    assert replay.inventory == Decimal("0")
    assert replay.current_cycle is None


def test_partial_entry_can_fill_during_250ms_cancel_latency_then_exit_flat() -> None:
    replay = QueueReplay(
        [book()],
        [
            trade(1_251, "SELL_AGGRESSOR", "2.505"),
            trade(1_300, "SELL_AGGRESSOR", "0.002"),
            trade(1_752, "BUY_AGGRESSOR", "2.507", price="102"),
        ],
        cost_bps=50,
        initial_nav=Decimal("10000"),
    )
    cycles = replay.run()
    assert len(cycles) == 1
    assert cycles[0].buy_quantity == Decimal("0.007")
    assert cycles[0].sell_quantity == Decimal("0.007")
    assert cycles[0].exit_ms == 1_752
    assert replay.inventory == Decimal("0")
    assert replay.order is None


def test_marketable_quote_at_arrival_is_rejected_without_fill() -> None:
    replay = QueueReplay(
        [book(), book(1_200, bid="98", bid_size="2", ask="99", ask_size="2")],
        [trade(1_251, "SELL_AGGRESSOR", "100")],
        cost_bps=50,
        initial_nav=Decimal("10000"),
    )
    replay.run()
    assert replay.inventory == Decimal("0")
    assert replay.cycles == []
    assert replay.order is None


def test_rnda_capture_disables_rest_trade_seed_and_pins_measured_gap(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("ALIX_MARKET", "BTCUSDT")
    monkeypatch.setenv("ALIX_DRY_RUN", "true")
    monkeypatch.setenv("ALIX_ALLOW_LIVE_TRADING", "false")
    monkeypatch.setenv("ALIX_PREVIOUS_CAPTURE_FINISHED_AT_UTC", "2026-11-29T00:00:00Z")
    monkeypatch.setattr(
        capture,
        "_seed_recent_trades",
        lambda _: pytest.fail("REST trade seed must be suppressed for RND-A"),
    )
    monkeypatch.setattr(
        rnda_capture,
        "read_public_market_metadata",
        lambda: (
            {
                "symbol": "BTCUSDT",
                "endpoint": "/v2/options",
                "amount_step": "0.000001",
                "price_tick": "0.01",
                "minimum_order_notional_usdt": "11",
            },
            None,
        ),
    )

    def fake_run_capture(duration: int, output: Path) -> dict[str, object]:
        assert duration == 110
        output.mkdir(parents=True, exist_ok=True)
        capture._seed_recent_trades(capture.CaptureState())
        return {
            "market": "BTCUSDT",
            "started_at_utc": "2026-11-29T00:10:00Z",
            "finished_at_utc": "2026-11-29T02:00:00Z",
            "record_counts": {"orderbook": 5, "trades": 4, "gaps": 0},
            "coverage_segment": {},
        }

    monkeypatch.setattr(capture, "run_capture", fake_run_capture)
    manifest = rnda_capture.run_capture_segment(110, tmp_path / "capture")
    assert manifest["rest_trade_seed_records"] == 0
    assert manifest["rest_trade_seed_skipped_by_policy"] is True
    assert manifest["market_metadata"]["amount_step"] == "0.000001"
    gap = manifest["coverage_segment"]["actual_inter_segment_gap"]
    assert gap["status"] == "MEASURED"
    assert gap["duration_seconds"] == 600.0
    assert (tmp_path / "capture" / "manifest.sha256").is_file()


def test_fail_closed_mapping_rejects_ambiguous_mapping_even_when_status_says_verified(
    tmp_path: Path,
) -> None:
    path = tmp_path / "semantics.json"
    path.write_text(
        json.dumps(
            {
                "status": "VERIFIED",
                "type_to_aggressor": {"buy": "BUY", "sell": "SELL"},
                "evidence": [
                    {
                        "url": "https://example.invalid/protocol",
                        "explicit_aggressor_statement": "type field is the aggressor side",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(DataBlocked, match="TRADE_SIDE_MAPPING_INVALID"):
        load_verified_trade_mapping(path)


def test_partial_fill_triggers_cancel_with_exact_250ms_effective_time() -> None:
    replay = QueueReplay([], [], cost_bps=50, initial_nav=Decimal("10000"))
    replay.latest_book = book()
    replay._try_submit_quote(1_000)
    assert replay.order is not None
    order = replay.order
    order.active = True
    replay._apply_fill(order, Decimal("0.005"), 1_251)
    order.queue_ahead = Decimal("0")
    assert order.cancel_requested is True
    assert order.cancel_effective_ms == 1_501
    remaining_before_deadline = order.remaining
    replay._process_trade(trade(1_500, "SELL_AGGRESSOR", "0.001"))
    assert order.remaining == remaining_before_deadline - Decimal("0.001")
    remaining_at_deadline = order.remaining
    replay._process_trade(trade(1_501, "SELL_AGGRESSOR", "0.001"))
    assert order.remaining == remaining_at_deadline


def test_public_options_metadata_pins_btcusdt_precision_and_minimum_notional(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        capture,
        "fetch_public_json",
        lambda path: {
            "status": "ok",
            "nobitex": {
                "amountPrecisions": {"BTCUSDT": 0.000001},
                "pricePrecisions": {"BTCUSDT": 0.01},
                "minOrders": {"usdt": 11},
            },
        }
        if path == "/v2/options"
        else pytest.fail("unexpected endpoint"),
    )
    metadata, error = rnda_capture.read_public_market_metadata()
    assert error is None
    assert metadata is not None
    assert metadata["amount_step"] == "0.000001"
    assert metadata["price_tick"] == "0.01"
    assert metadata["minimum_order_notional_usdt"] == "11"


def test_sell_quote_is_replaced_after_ttl_cancellation_while_inventory_remains() -> (
    None
):
    replay = QueueReplay(
        [], [], cost_bps=50, initial_nav=Decimal("10000"), oos_end_ms=6_500
    )
    replay.inventory = Decimal("0.1")
    replay.cash -= replay.inventory * Decimal("100")
    replay.latest_book = book()
    replay._try_submit_quote(1_000)
    assert replay.order is not None
    first_order_id = replay.order.order_id
    replay._push(6_400, 1, "BOOK", book(6_400))
    replay.run()
    assert replay.order is not None
    assert replay.order.side == "SELL"
    assert replay.order.order_id > first_order_id
    assert replay.order.arrival_ms == 6_750


def test_quote_quantity_is_rounded_to_public_amount_step_and_minimum_notional() -> None:
    replay = QueueReplay(
        [],
        [],
        cost_bps=50,
        initial_nav=Decimal("10000"),
        amount_step=Decimal("0.001"),
        price_tick=Decimal("0.01"),
        minimum_order_notional=Decimal("11"),
    )
    replay.latest_book = book(bid_size="20", ask_size="20")
    replay._try_submit_quote(1_000)
    assert replay.order is not None
    assert replay.order.quantity == Decimal("0.200")
    assert replay.order.quantity * replay.order.price >= Decimal("11")


def test_unregistered_initial_nav_blocks_even_after_side_mapping_proof(
    tmp_path: Path,
) -> None:
    semantics = tmp_path / "semantics.json"
    semantics.write_text(
        json.dumps(
            {
                "status": "VERIFIED",
                "type_to_aggressor": {"buy": "BUY_AGGRESSOR", "sell": "SELL_AGGRESSOR"},
                "evidence": [
                    {
                        "url": "https://example.invalid/protocol",
                        "explicit_aggressor_statement": (
                            "Nobitex explicitly defines type as aggressor side in this fixture."
                        ),
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    config = json.loads(CONFIG.read_text(encoding="utf-8"))
    config["evaluation"].pop("initial_nav_usdt")
    unregistered_config = tmp_path / "unregistered-nav.json"
    unregistered_config.write_text(json.dumps(config), encoding="utf-8")
    report = run_from_dataset(tmp_path / "no-dataset", semantics, unregistered_config)
    assert report["status"] == "DATA_BLOCKED"
    assert report["blocking_reason"] == "INITIAL_NAV_NOT_PREREGISTERED"
