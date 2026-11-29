"""Fail-closed, deterministic offline simulator for AliX RND-A passive maker fills.

This module never connects to an exchange and never submits or simulates API orders.
It replays only hash-pinned, accepted Nobitex Spot BTCUSDT public capture files.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import heapq
import json
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

ZERO = Decimal("0")
BPS = Decimal("10000")

DEFAULT_CONFIG = Path("config/research/nobitex_spot_l2_maker_01.json")
DEFAULT_SEMANTICS = Path("config/research/nobitex_trade_side_verification.json")
DEFAULT_AMOUNT_STEP = Decimal("0.000001")
DEFAULT_PRICE_TICK = Decimal("0.01")
DEFAULT_MINIMUM_ORDER_NOTIONAL = ZERO


@dataclass(frozen=True)
class Book:
    timestamp_ms: int
    bid: Decimal
    bid_size: Decimal
    ask: Decimal
    ask_size: Decimal

    @property
    def mid(self) -> Decimal:
        return (self.bid + self.ask) / Decimal(2)

    @property
    def spread_bps(self) -> Decimal:
        if self.mid <= ZERO:
            return ZERO
        return (self.ask - self.bid) / self.mid * BPS


@dataclass(frozen=True)
class Trade:
    timestamp_ms: int
    aggressor_side: str
    price: Decimal
    volume: Decimal


@dataclass
class MakerOrder:
    order_id: int
    side: str
    price: Decimal
    quantity: Decimal
    remaining: Decimal
    queue_ahead: Decimal
    submitted_ms: int
    arrival_ms: int
    expiry_ms: int
    active: bool = False
    cancel_requested: bool = False
    cancel_effective_ms: int | None = None


@dataclass
class Cycle:
    entry_ms: int
    buy_quantity: Decimal = ZERO
    buy_notional: Decimal = ZERO
    sell_quantity: Decimal = ZERO
    sell_notional: Decimal = ZERO
    buy_cost: Decimal = ZERO
    sell_cost: Decimal = ZERO
    exit_ms: int | None = None

    @property
    def gross_pnl(self) -> Decimal:
        return self.sell_notional - self.buy_notional

    @property
    def net_pnl(self) -> Decimal:
        return self.gross_pnl - self.buy_cost - self.sell_cost


@dataclass
class SimulationResult:
    cost_bps: float
    net_pf: float | None
    max_dd_pct: float
    completed_cycles: int
    positive_cycles: int
    negative_cycles: int
    net_pnl: float
    stable_folds: int
    folds: list[dict[str, Any]] = field(default_factory=list)
    incomplete_inventory: float = 0.0
    final_nav: float = 0.0
    gate_results: dict[str, bool] = field(default_factory=dict)
    verdict: str = "NO_GO"


class DataBlocked(RuntimeError):
    """Raised when the pre-registered data/provenance gates are not satisfied."""


def _decimal(value: object, label: str) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"{label}_NOT_NUMERIC") from exc
    if not result.is_finite() or result < ZERO:
        raise ValueError(f"{label}_OUT_OF_RANGE")
    return result


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_verified_trade_mapping(path: Path) -> dict[str, str]:
    """Require explicit source-backed aggressor-side proof; there is no heuristic."""
    if not path.is_file():
        raise DataBlocked("TRADE_SIDE_VERIFICATION_FILE_MISSING")
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise DataBlocked("TRADE_SIDE_VERIFICATION_SCHEMA_INVALID")
    if payload.get("status") != "VERIFIED":
        raise DataBlocked("TRADE_SIDE_AGGRESSOR_SEMANTICS_UNVERIFIED")
    mapping = payload.get("type_to_aggressor")
    allowed = (
        {"buy": "BUY_AGGRESSOR", "sell": "SELL_AGGRESSOR"},
        {"buy": "SELL_AGGRESSOR", "sell": "BUY_AGGRESSOR"},
    )
    if mapping not in allowed:
        raise DataBlocked("TRADE_SIDE_MAPPING_INVALID")
    evidence = payload.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        raise DataBlocked("TRADE_SIDE_VERIFICATION_EVIDENCE_MISSING")
    if not any(
        isinstance(item, dict)
        and str(item.get("url", "")).startswith("https://")
        and len(str(item.get("explicit_aggressor_statement", "")).strip()) >= 20
        for item in evidence
    ):
        raise DataBlocked("TRADE_SIDE_EXPLICIT_SOURCE_EVIDENCE_MISSING")
    return {str(key): str(value) for key, value in mapping.items()}


def validate_dataset(dataset_dir: Path) -> dict[str, Any]:
    manifest_path = dataset_dir / "dataset_manifest.json"
    digest_path = dataset_dir / "dataset_manifest.sha256"
    if not manifest_path.is_file() or not digest_path.is_file():
        raise DataBlocked("DATASET_MANIFEST_MISSING")
    digest_parts = digest_path.read_text(encoding="utf-8").split()
    if not digest_parts:
        raise DataBlocked("DATASET_MANIFEST_DIGEST_MISSING")
    expected_digest = digest_parts[0]
    if _sha256(manifest_path) != expected_digest:
        raise DataBlocked("DATASET_MANIFEST_SHA256_MISMATCH")
    raw_manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(raw_manifest, dict):
        raise DataBlocked("DATASET_MANIFEST_SCHEMA_INVALID")
    manifest: dict[str, Any] = raw_manifest
    if manifest.get("status") != "DATA_READY":
        raise DataBlocked(f"DATASET_NOT_READY:{manifest.get('status', 'UNKNOWN')}")
    if manifest.get("venue") != "NOBITEX_SPOT" or manifest.get("symbol") != "BTCUSDT":
        raise DataBlocked("DATASET_MARKET_IDENTITY_INVALID")
    expected_source_policy = (
        "NOBITEX_PUBLIC_REST_ORDERBOOK_AND_PUBLIC_WEBSOCKET_ORDERBOOK_AND_TRADES"
    )
    if manifest.get("source_policy") != expected_source_policy:
        raise DataBlocked("DATASET_SOURCE_POLICY_INVALID")
    if (
        manifest.get("external_venue_market_data_used") is not False
        or manifest.get("external_price_comparison_used") is not False
    ):
        raise DataBlocked("DATASET_EXTERNAL_MARKET_DATA_FORBIDDEN")
    if (
        manifest.get("private_api_calls") != 0
        or manifest.get("rest_trade_seed_records") != 0
    ):
        raise DataBlocked("DATASET_PRIVATE_OR_REST_TRADE_SEED_DATA_PRESENT")
    if manifest.get("segment_count") != 84:
        raise DataBlocked("DATASET_SEGMENT_COUNT_NOT_84")
    market_metadata = manifest.get("market_metadata")
    if not isinstance(market_metadata, dict):
        raise DataBlocked("DATASET_PUBLIC_MARKET_METADATA_MISSING")
    if market_metadata.get("symbol") != "BTCUSDT":
        raise DataBlocked("DATASET_PUBLIC_MARKET_METADATA_SYMBOL_MISMATCH")
    for key in ("amount_step", "price_tick", "minimum_order_notional_usdt"):
        value = _decimal(market_metadata.get(key), f"MARKET_METADATA_{key.upper()}")
        if value <= ZERO:
            raise DataBlocked(f"DATASET_MARKET_METADATA_INVALID:{key}")
    if float(manifest.get("accepted_active_hours", 0.0)) < 72.0:
        raise DataBlocked("DATASET_ACCEPTED_ACTIVE_HOURS_BELOW_72")
    if not 167.0 <= float(manifest.get("capture_window_duration_hours", 0.0)) <= 168.0:
        raise DataBlocked("DATASET_CAPTURE_WINDOW_OUTSIDE_7_DAYS")
    capture_window = manifest.get("capture_window")
    if (
        not isinstance(capture_window, dict)
        or not capture_window.get("start_ms")
        or not capture_window.get("end_ms")
    ):
        raise DataBlocked("DATASET_CAPTURE_WINDOW_INVALID")
    observed_dates = capture_window.get("observed_utc_calendar_dates")
    if not isinstance(observed_dates, list) or len(set(observed_dates)) < 7:
        raise DataBlocked("DATASET_CALENDAR_COVERAGE_BELOW_7_DAYS")
    if set(manifest.get("day_night_coverage", [])) != {"UTC_DAY", "UTC_NIGHT"}:
        raise DataBlocked("DATASET_DAY_NIGHT_COVERAGE_INVALID")
    if manifest.get("publisher_offsets_preserved") is not True:
        raise DataBlocked("DATASET_PUBLISHER_OFFSETS_NOT_PRESERVED")
    if manifest.get("gap_records_preserved") is not True:
        raise DataBlocked("DATASET_GAP_RECORDS_NOT_PRESERVED")
    if (
        manifest.get("interpolation_used") is not False
        or manifest.get("forward_fill_used") is not False
    ):
        raise DataBlocked("DATASET_SYNTHETIC_GAP_FILL_FORBIDDEN")
    files = manifest.get("files")
    if not isinstance(files, dict):
        raise DataBlocked("DATASET_FILE_INVENTORY_MISSING")
    for filename in (
        "orderbook_all.csv",
        "trades_all.csv",
        "gaps_all.csv",
        "orderbook_accepted.csv",
        "trades_accepted.csv",
    ):
        entry = files.get(filename)
        path = dataset_dir / filename
        if not isinstance(entry, dict) or not path.is_file():
            raise DataBlocked(f"DATASET_FILE_MISSING:{filename}")
        if _sha256(path) != entry.get("sha256"):
            raise DataBlocked(f"DATASET_FILE_SHA256_MISMATCH:{filename}")
    return manifest


def load_books(path: Path) -> list[Book]:
    rows: list[Book] = []
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("source") not in {
                "websocket",
                "rest_initial_snapshot",
                "rest_reconnect_snapshot",
            }:
                raise DataBlocked("BOOK_SOURCE_NOT_PERMITTED")
            timestamp = int(row["exchange_timestamp_ms"])
            bid = _decimal(row["best_bid_price"], "BEST_BID")
            bid_size = _decimal(row["best_bid_size"], "BEST_BID_SIZE")
            ask = _decimal(row["best_ask_price"], "BEST_ASK")
            ask_size = _decimal(row["best_ask_size"], "BEST_ASK_SIZE")
            if (
                timestamp <= 0
                or bid <= ZERO
                or ask <= bid
                or bid_size <= ZERO
                or ask_size <= ZERO
            ):
                raise DataBlocked("BOOK_ROW_INVALID")
            if row.get("source") == "websocket" and not row.get("offset"):
                raise DataBlocked("BOOK_PUBLISHER_OFFSET_MISSING")
            rows.append(Book(timestamp, bid, bid_size, ask, ask_size))
    return sorted(rows, key=lambda item: item.timestamp_ms)


def load_trades(path: Path, mapping: dict[str, str]) -> list[Trade]:
    rows: list[Trade] = []
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("source") != "websocket":
                raise DataBlocked("TRADE_SOURCE_NOT_PERMITTED")
            if not row.get("offset"):
                raise DataBlocked("TRADE_PUBLISHER_OFFSET_MISSING")
            raw_side = row.get("side", "")
            if raw_side not in mapping:
                raise DataBlocked("TRADE_SIDE_VALUE_UNKNOWN")
            price = _decimal(row.get("price"), "TRADE_PRICE")
            volume = _decimal(row.get("volume"), "TRADE_VOLUME")
            timestamp = int(row["exchange_timestamp_ms"])
            if timestamp <= 0 or price <= ZERO or volume <= ZERO:
                raise DataBlocked("TRADE_ROW_INVALID")
            rows.append(Trade(timestamp, mapping[raw_side], price, volume))
    return sorted(rows, key=lambda item: item.timestamp_ms)


class QueueReplay:
    def __init__(
        self,
        books: list[Book],
        trades: list[Trade],
        *,
        cost_bps: float,
        initial_nav: Decimal,
        queue_multiplier: Decimal = Decimal("1.25"),
        quote_fraction: Decimal = Decimal("0.005"),
        visible_fraction: Decimal = Decimal("0.01"),
        inventory_fraction: Decimal = Decimal("0.05"),
        ttl_ms: int = 5000,
        max_book_age_ms: int = 1000,
        order_latency_ms: int = 250,
        cancel_latency_ms: int = 250,
        minimum_spread_bps: Decimal | None = None,
        amount_step: Decimal = DEFAULT_AMOUNT_STEP,
        price_tick: Decimal = DEFAULT_PRICE_TICK,
        minimum_order_notional: Decimal = DEFAULT_MINIMUM_ORDER_NOTIONAL,
        oos_start_ms: int | None = None,
        oos_end_ms: int | None = None,
    ) -> None:
        self.books = books
        self.trades = trades
        self.cost_bps = Decimal(str(cost_bps))
        self.half_cost_rate = self.cost_bps / Decimal(2) / BPS
        self.initial_nav = initial_nav
        self.cash = initial_nav
        self.inventory = ZERO
        self.queue_multiplier = queue_multiplier
        self.quote_fraction = quote_fraction
        self.visible_fraction = visible_fraction
        self.inventory_fraction = inventory_fraction
        self.ttl_ms = ttl_ms
        self.max_book_age_ms = max_book_age_ms
        self.order_latency_ms = order_latency_ms
        self.cancel_latency_ms = cancel_latency_ms
        self.minimum_spread_bps = minimum_spread_bps or (self.cost_bps + Decimal(10))
        self.amount_step = amount_step
        self.price_tick = price_tick
        self.minimum_order_notional = minimum_order_notional
        if self.amount_step <= ZERO or self.price_tick <= ZERO:
            raise DataBlocked("MARKET_PRECISION_METADATA_INVALID")
        self.oos_start_ms = oos_start_ms or 0
        self.oos_end_ms = oos_end_ms or 2**63 - 1
        self.latest_book: Book | None = None
        self.order: MakerOrder | None = None
        self.next_order_id = 1
        self.current_cycle: Cycle | None = None
        self.cycles: list[Cycle] = []
        self.equity_curve: list[tuple[int, Decimal]] = []
        self._events: list[tuple[int, int, int, str, Any]] = []
        self._sequence = 0

    def _push(self, timestamp: int, priority: int, kind: str, payload: Any) -> None:
        self._sequence += 1
        heapq.heappush(
            self._events, (timestamp, priority, self._sequence, kind, payload)
        )

    def _nav(self) -> Decimal:
        mark = self.latest_book.mid if self.latest_book else ZERO
        return self.cash + self.inventory * mark

    def _mark_equity(self, timestamp: int) -> None:
        self.equity_curve.append((timestamp, self._nav()))

    def _try_submit_quote(self, now_ms: int) -> None:
        if self.order is not None or self.latest_book is None:
            return
        book = self.latest_book
        if (
            now_ms < book.timestamp_ms
            or now_ms - book.timestamp_ms > self.max_book_age_ms
        ):
            return
        if book.spread_bps < self.minimum_spread_bps:
            return
        if self.inventory == ZERO:
            side, price, visible = "BUY", book.bid, book.bid_size
            inventory_room = max(ZERO, self._nav() * self.inventory_fraction)
            room_qty = inventory_room / price if price > ZERO else ZERO
            nav_qty = self._nav() * self.quote_fraction / price
            quantity = min(nav_qty, visible * self.visible_fraction, room_qty)
        else:
            side, price, visible = "SELL", book.ask, book.ask_size
            nav_qty = self._nav() * self.quote_fraction / price
            quantity = min(self.inventory, nav_qty, visible * self.visible_fraction)
        if quantity <= ZERO or visible <= ZERO:
            return
        tick_units = price / self.price_tick
        if tick_units != tick_units.to_integral_value():
            raise DataBlocked("BOOK_PRICE_OFFICIAL_TICK_GRID_MISMATCH")
        quantity = (quantity / self.amount_step).to_integral_value() * self.amount_step
        if quantity <= ZERO or quantity * price < self.minimum_order_notional:
            return
        order = MakerOrder(
            order_id=self.next_order_id,
            side=side,
            price=price,
            quantity=quantity,
            remaining=quantity,
            queue_ahead=visible * self.queue_multiplier,
            submitted_ms=now_ms,
            arrival_ms=now_ms + self.order_latency_ms,
            expiry_ms=now_ms + self.order_latency_ms + self.ttl_ms,
        )
        self.next_order_id += 1
        self.order = order
        # Market data at an identical timestamp is processed before arrival; this
        # conservatively prevents a same-timestamp trade from filling a new quote.
        self._push(order.arrival_ms, 3, "ARRIVAL", order.order_id)
        self._push(order.expiry_ms, 4, "TTL", order.order_id)

    def _request_cancel(self, order: MakerOrder, now_ms: int) -> None:
        if order.cancel_requested:
            return
        order.cancel_requested = True
        order.cancel_effective_ms = now_ms + self.cancel_latency_ms
        self._push(order.cancel_effective_ms, 0, "CANCEL", order.order_id)

    def _apply_fill(self, order: MakerOrder, quantity: Decimal, timestamp: int) -> None:
        if quantity <= ZERO:
            return
        notional = quantity * order.price
        transaction_cost = notional * self.half_cost_rate
        order.remaining -= quantity
        if order.side == "BUY":
            self.cash -= notional + transaction_cost
            self.inventory += quantity
            if self.current_cycle is None:
                self.current_cycle = Cycle(entry_ms=timestamp)
            self.current_cycle.buy_quantity += quantity
            self.current_cycle.buy_notional += notional
            self.current_cycle.buy_cost += transaction_cost
            # Any entry fill triggers cancellation of the unfilled bid. The bid
            # can still fill during the fixed 250ms cancellation window.
            self._request_cancel(order, timestamp)
        else:
            if self.current_cycle is None or quantity > self.inventory:
                raise RuntimeError("SELL_FILL_WITHOUT_INVENTORY")
            self.cash += notional - transaction_cost
            self.inventory -= quantity
            self.current_cycle.sell_quantity += quantity
            self.current_cycle.sell_notional += notional
            self.current_cycle.sell_cost += transaction_cost
            if self.inventory == ZERO:
                self.current_cycle.exit_ms = timestamp
                self.cycles.append(self.current_cycle)
                self.current_cycle = None
        if order.remaining <= ZERO:
            order.remaining = ZERO
            order.active = False
            if self.order is order:
                self.order = None
            if order.side == "BUY":
                # Keep the 250ms cancel acknowledgement boundary even if the
                # displayed remainder reached zero; the exit quote follows it.
                self._request_cancel(order, timestamp)
            elif self.inventory > ZERO:
                self._try_submit_quote(timestamp)
        self._mark_equity(timestamp)

    def _process_trade(self, trade: Trade) -> None:
        order = self.order
        if order is None or not order.active:
            return
        if trade.timestamp_ms < order.arrival_ms:
            return
        if (
            order.cancel_effective_ms is not None
            and trade.timestamp_ms >= order.cancel_effective_ms
        ):
            return
        # Only a print at the exact resting quote level can consume its queue.
        # Trade-through prints are excluded because aggregated L2 cannot prove
        # that the resting queue at this price was actually executed.
        if order.side == "BUY":
            eligible = (
                trade.aggressor_side == "SELL_AGGRESSOR" and trade.price == order.price
            )
        else:
            eligible = (
                trade.aggressor_side == "BUY_AGGRESSOR" and trade.price == order.price
            )
        if not eligible:
            return
        available = trade.volume
        if order.queue_ahead > ZERO:
            consumed = min(order.queue_ahead, available)
            order.queue_ahead -= consumed
            available -= consumed
        if available > ZERO and order.remaining > ZERO:
            fill_quantity = min(order.remaining, available)
            self._apply_fill(order, fill_quantity, trade.timestamp_ms)

    def run(self) -> list[Cycle]:
        for book in self.books:
            if self.oos_start_ms <= book.timestamp_ms <= self.oos_end_ms:
                self._push(book.timestamp_ms, 1, "BOOK", book)
        for trade in self.trades:
            if self.oos_start_ms <= trade.timestamp_ms <= self.oos_end_ms:
                self._push(trade.timestamp_ms, 2, "TRADE", trade)
        while self._events:
            timestamp, _, _, kind, payload = heapq.heappop(self._events)
            if timestamp > self.oos_end_ms:
                break
            if kind == "BOOK":
                self.latest_book = payload
                self._mark_equity(timestamp)
                self._try_submit_quote(timestamp)
            elif kind == "TRADE":
                self._process_trade(payload)
            elif kind == "ARRIVAL":
                order = self.order
                if order is None or order.order_id != payload or order.cancel_requested:
                    continue
                arrival_book = self.latest_book
                if arrival_book is None or timestamp - arrival_book.timestamp_ms > self.max_book_age_ms:
                    order.active = False
                    self.order = None
                    continue
                marketable = (
                    order.side == "BUY" and order.price >= arrival_book.ask
                ) or (order.side == "SELL" and order.price <= arrival_book.bid)
                if marketable:
                    order.active = False
                    self.order = None
                    continue
                order.active = True
            elif kind == "TTL":
                order = self.order
                if order is not None and order.order_id == payload and order.active:
                    self._request_cancel(order, timestamp)
            elif kind == "CANCEL":
                order = self.order
                # A completely filled bid has already left the book; it still
                # reaches this event to preserve the cancel/replace sequencing.
                if order is None:
                    cancelled_order = None
                elif order.order_id == payload:
                    cancelled_order = order
                    cancelled_order.active = False
                    self.order = None
                else:
                    cancelled_order = None
                if self.inventory > ZERO or (
                    self.inventory == ZERO
                    and cancelled_order is not None
                    and cancelled_order.side == "BUY"
                ):
                    self._try_submit_quote(timestamp)
            self._mark_equity(timestamp)
        return self.cycles


def _profit_factor(cycles: list[Cycle]) -> float | None:
    wins = sum((cycle.net_pnl for cycle in cycles if cycle.net_pnl > ZERO), ZERO)
    losses = -sum((cycle.net_pnl for cycle in cycles if cycle.net_pnl < ZERO), ZERO)
    if losses == ZERO:
        return None
    return float(wins / losses)


def _max_drawdown(curve: list[tuple[int, Decimal]], initial_nav: Decimal) -> float:
    peak = initial_nav
    maximum = ZERO
    for _, value in curve:
        if value > peak:
            peak = value
        if peak > ZERO:
            drawdown = (peak - value) / peak
            if drawdown > maximum:
                maximum = drawdown
    return float(maximum * Decimal(100))


def evaluate_cost_scenario(
    books: list[Book],
    trades: list[Trade],
    *,
    cost_bps: float,
    start_ms: int,
    end_ms: int,
    initial_nav: Decimal,
    amount_step: Decimal,
    price_tick: Decimal,
    minimum_order_notional: Decimal,
) -> SimulationResult:
    calibration_cutoff = start_ms + int((end_ms - start_ms) * 0.20)
    oos_width = (end_ms - calibration_cutoff) / 4
    replay = QueueReplay(
        books,
        trades,
        cost_bps=cost_bps,
        initial_nav=initial_nav,
        amount_step=amount_step,
        price_tick=price_tick,
        minimum_order_notional=minimum_order_notional,
        oos_start_ms=calibration_cutoff,
        oos_end_ms=end_ms,
    )
    cycles = replay.run()
    fold_rows: list[dict[str, Any]] = []
    stable_folds = 0
    for fold in range(4):
        lower = calibration_cutoff + int(fold * oos_width)
        upper = calibration_cutoff + int((fold + 1) * oos_width)
        selected = [
            cycle
            for cycle in cycles
            if cycle.exit_ms is not None
            and lower <= cycle.exit_ms < (upper if fold < 3 else end_ms + 1)
        ]
        pf = _profit_factor(selected)
        net = sum((cycle.net_pnl for cycle in selected), ZERO)
        stable = len(selected) >= 20 and net > ZERO and pf is not None and pf > 1.0
        stable_folds += int(stable)
        fold_rows.append(
            {
                "fold": fold + 1,
                "completed_cycles": len(selected),
                "net_pf": pf,
                "net_pnl_usdt": float(net),
                "stable": stable,
            }
        )
    net_pf = _profit_factor(cycles)
    net_pnl = sum((cycle.net_pnl for cycle in cycles), ZERO)
    max_dd = _max_drawdown(replay.equity_curve, initial_nav)
    gates = {
        "net_pf_ge_1_10": net_pf is not None and net_pf >= 1.10,
        "completed_cycles_ge_100": len(cycles) >= 100,
        "max_dd_le_15_pct": max_dd <= 15.0,
        "stable_folds_ge_3_of_4": stable_folds >= 3,
    }
    verdict = "PASS_SCREENING_GATES" if all(gates.values()) else "NO_GO"
    return SimulationResult(
        cost_bps=cost_bps,
        net_pf=net_pf,
        max_dd_pct=max_dd,
        completed_cycles=len(cycles),
        positive_cycles=sum(cycle.net_pnl > ZERO for cycle in cycles),
        negative_cycles=sum(cycle.net_pnl < ZERO for cycle in cycles),
        net_pnl=float(net_pnl),
        stable_folds=stable_folds,
        folds=fold_rows,
        incomplete_inventory=float(replay.inventory),
        final_nav=float(replay._nav()),
        gate_results=gates,
        verdict=verdict,
    )


def _blocked_report(reason: str, dataset_status: str | None = None) -> dict[str, Any]:
    return {
        "schema_version": "alix.nobitex.rnda.maker_simulation.v1",
        "status": "DATA_BLOCKED",
        "blocking_reason": reason,
        "dataset_status": dataset_status,
        "scenarios": {
            "50_bps": None,
            "90_bps": None,
        },
        "economic_metrics": {
            "NetPF": None,
            "MaxDD_pct": None,
            "Completed_Cycles": None,
        },
        "Champion": None,
        "order_permission": False,
        "trading_authorization": "NO-GO",
        "paper_orders": False,
        "real_orders": False,
        "private_api_calls": 0,
        "holdout_access": False,
        "posthack_access": False,
    }


def run_from_dataset(
    dataset_dir: Path,
    semantics_file: Path,
    config_file: Path,
    *,
    initial_nav: Decimal | None = None,
) -> dict[str, Any]:
    try:
        # Side semantics are checked before trade CSVs are opened or parsed.
        mapping = load_verified_trade_mapping(semantics_file)
        config = json.loads(config_file.read_text(encoding="utf-8"))
        if config.get("trial_id") != "NOBITEX-RNDA-L2-MAKER-01":
            raise DataBlocked("TRIAL_CONFIG_ID_MISMATCH")
        evaluation = config.get("evaluation")
        if not isinstance(evaluation, dict):
            raise DataBlocked("TRIAL_EVALUATION_CONTRACT_MISSING")
        registered_nav = evaluation.get("initial_nav_usdt")
        if registered_nav is None:
            raise DataBlocked("INITIAL_NAV_NOT_PREREGISTERED")
        normalized_nav = _decimal(registered_nav, "INITIAL_NAV_USDT")
        if normalized_nav <= ZERO:
            raise DataBlocked("INITIAL_NAV_NOT_POSITIVE")
        if initial_nav is not None and initial_nav != normalized_nav:
            raise DataBlocked("INITIAL_NAV_OVERRIDE_DIFFERS_FROM_PREREGISTRATION")
        initial_nav = normalized_nav
        dataset = validate_dataset(dataset_dir)
        books = load_books(dataset_dir / "orderbook_accepted.csv")
        trades = load_trades(dataset_dir / "trades_accepted.csv", mapping)
        market_metadata = dataset["market_metadata"]
        amount_step = _decimal(market_metadata["amount_step"], "AMOUNT_STEP")
        price_tick = _decimal(market_metadata["price_tick"], "PRICE_TICK")
        minimum_order_notional = _decimal(
            market_metadata["minimum_order_notional_usdt"], "MINIMUM_ORDER_NOTIONAL"
        )
        window = dataset.get("capture_window")
        if not isinstance(window, dict):
            raise DataBlocked("DATASET_CAPTURE_WINDOW_MISSING")
        start_ms = int(window["start_ms"])
        end_ms = int(window["end_ms"])
        if end_ms <= start_ms:
            raise DataBlocked("DATASET_CAPTURE_WINDOW_INVALID")
        scenarios: dict[str, Any] = {}
        for cost in config["evaluation"]["cost_scenarios_bps"]:
            result = evaluate_cost_scenario(
                books,
                trades,
                cost_bps=float(cost),
                start_ms=start_ms,
                end_ms=end_ms,
                initial_nav=initial_nav,
                amount_step=amount_step,
                price_tick=price_tick,
                minimum_order_notional=minimum_order_notional,
            )
            scenarios[f"{int(cost)}_bps"] = {
                "NetPF": result.net_pf,
                "MaxDD_pct": result.max_dd_pct,
                "Completed_Cycles": result.completed_cycles,
                "positive_cycles": result.positive_cycles,
                "negative_cycles": result.negative_cycles,
                "net_pnl_usdt": result.net_pnl,
                "stable_folds": result.stable_folds,
                "folds": result.folds,
                "incomplete_final_inventory_btc": result.incomplete_inventory,
                "final_nav_usdt": result.final_nav,
                "gates": result.gate_results,
                "verdict": result.verdict,
            }
        all_pass = all(
            item["verdict"] == "PASS_SCREENING_GATES" for item in scenarios.values()
        )
        return {
            "schema_version": "alix.nobitex.rnda.maker_simulation.v1",
            "status": "ANALYZED",
            "trial_id": config["trial_id"],
            "dataset_sha256": (dataset_dir / "dataset_manifest.sha256")
            .read_text()
            .split()[0],
            "trade_side_mapping": mapping,
            "initial_nav_usdt_normalization": str(initial_nav),
            "market_metadata": market_metadata,
            "scenario_costs_are_all_in_round_trip_bps": True,
            "calibration_fraction_chronological": 0.20,
            "evaluation_folds": 4,
            "scenarios": scenarios,
            "overall_verdict": "SCREENING_GATES_PASS" if all_pass else "NO_GO",
            "Champion": None,
            "order_permission": False,
            "trading_authorization": "NO-GO",
            "paper_orders": False,
            "real_orders": False,
            "private_api_calls": 0,
            "holdout_access": False,
            "posthack_access": False,
        }
    except (
        AttributeError,
        DataBlocked,
        IndexError,
        KeyError,
        OSError,
        TypeError,
        ValueError,
        json.JSONDecodeError,
    ) as exc:
        return _blocked_report(str(exc))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset-dir", type=Path, required=True)
    parser.add_argument("--semantics-file", type=Path, default=DEFAULT_SEMANTICS)
    parser.add_argument("--config", type=Path, default=DEFAULT_CONFIG)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = run_from_dataset(
        args.dataset_dir,
        args.semantics_file,
        args.config,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(
        json.dumps(
            {
                "status": report["status"],
                "blocking_reason": report.get("blocking_reason"),
                "overall_verdict": report.get("overall_verdict"),
            },
            sort_keys=True,
        )
    )
    return 0 if report["status"] == "ANALYZED" else 2


if __name__ == "__main__":
    raise SystemExit(main())
