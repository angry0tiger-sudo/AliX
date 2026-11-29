from __future__ import annotations

from scripts.backtest_m8_3_microstructure import (
    MinuteBar,
    Trade,
    _nearest_rank_quantile,
    _simulate,
    _trade_metrics,
)


def _bar(segment: int, minute: int, close: float = 100.0) -> MinuteBar:
    return MinuteBar(
        segment, minute * 60_000, close, close, close, close, 0.9, 0.2, 50
    )


def test_nearest_rank_quantile_uses_training_values_only() -> None:
    assert _nearest_rank_quantile([1.0, 2.0, 3.0, 4.0], 0.90) == 4.0
    assert _nearest_rank_quantile([1.0, 2.0, 3.0, 4.0], 0.50) == 2.0


def test_trade_metrics_deduct_round_trip_cost_once() -> None:
    trades = [
        Trade(1, 0, 300_000, 100.0, 101.0, 99.5, 50.0, 49.5),
        Trade(1, 360_000, 660_000, 100.0, 99.0, -100.5, 50.0, -150.5),
    ]
    metrics = _trade_metrics(trades)
    assert metrics["trades"] == 2
    assert metrics["gross_profit_bps"] == 49.5
    assert metrics["gross_loss_bps"] == 150.5
    assert metrics["net_pf"] == 49.5 / 150.5
    assert metrics["passes_net_pf_threshold"] is False


def test_simulation_rejects_missing_minute_and_keeps_segments_separate() -> None:
    first = [_bar(1, minute) for minute in (0, 1, 2, 4, 5)]
    second = [_bar(2, minute, 100.0 + minute) for minute in range(10, 16)]
    bars = first + second
    by_segment = {
        1: {bar.minute_ms: bar for bar in first},
        2: {bar.minute_ms: bar for bar in second},
    }
    result = _simulate(
        bars, 0, "obi_top5", 0.5, 0.90, 5, 50.0, by_segment, {1: [], 2: []}
    )
    assert result["trades"] == 1
    assert result["skipped_incomplete_or_gap_window"] >= 1


def test_simulation_rejects_a_recorded_gap() -> None:
    bars = [_bar(1, minute) for minute in range(7)]
    by_segment = {1: {bar.minute_ms: bar for bar in bars}}
    gaps = {1: [(2 * 60_000, 3 * 60_000)]}
    result = _simulate(
        bars, 0, "obi_top5", 0.5, 0.95, 5, 90.0, by_segment, gaps
    )
    assert result["trades"] == 0
    assert result["skipped_incomplete_or_gap_window"] > 0
