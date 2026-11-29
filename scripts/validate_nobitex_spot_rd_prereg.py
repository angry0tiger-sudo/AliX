from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "research" / "nobitex_spot_l2_maker_01.json"
EXPECTED_TREE = "5761c6c34143f8e6924f53a4e745c48932a5f791"
API = "https://api.github.com/repos/angry0tiger-sudo/AliX/"


class GuardError(RuntimeError):
    pass


def check(condition: bool, message: str) -> None:
    if not condition:
        raise GuardError(message)


def section(config: dict[str, object], key: str) -> dict[str, object]:
    value = config.get(key)
    if not isinstance(value, dict):
        raise GuardError(f"MISSING_SECTION:{key}")
    return value


def github_json(path: str, token: str) -> dict[str, object]:
    request = Request(
        API + path,
        headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    try:
        with urlopen(request, timeout=15) as response:  # nosec B310
            payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise GuardError(f"GITHUB_MAIN_TREE_LOOKUP_FAILED:{exc}") from exc
    if not isinstance(payload, dict):
        raise GuardError("GITHUB_API_RESPONSE_NOT_OBJECT")
    return payload


def validate_identity(config: dict[str, object]) -> None:
    check(config.get("schema_version") == 1, "SCHEMA_VERSION")
    check(config.get("trial_id") == "NOBITEX-RNDA-L2-MAKER-01", "TRIAL_ID")
    check(config.get("status") == "PREREGISTERED_LOCKED_NOT_EXECUTED", "STATUS")
    check(config.get("venue") == "NOBITEX_SPOT", "VENUE")
    check(config.get("symbols") == ["BTCUSDT"], "SYMBOLS")


def validate_market_data(config: dict[str, object]) -> None:
    market = section(config, "market_data_policy")
    expected_sources = [
        "NOBITEX_PUBLIC_REST_ORDERBOOK",
        "NOBITEX_PUBLIC_WEBSOCKET_ORDERBOOK",
        "NOBITEX_PUBLIC_WEBSOCKET_TRADES",
    ]
    check(market.get("permitted_sources") == expected_sources, "MARKET_DATA_SOURCES")
    prohibited = (
        "external_venue_data_allowed",
        "external_price_comparison_allowed",
        "cross_exchange_arbitrage_allowed",
        "private_api_allowed",
        "api_credentials_required",
        "paid_data_allowed",
        "holdout_access",
        "posthack_access",
    )
    for key in prohibited:
        check(market.get(key) is False, f"MARKET_DATA_SAFETY:{key}")


def validate_capture(config: dict[str, object]) -> None:
    capture = section(config, "capture_contract")
    expectations: dict[str, float | int | bool] = {
        "target_calendar_days": 7,
        "minimum_accepted_active_hours": 72,
        "segment_count": 84,
        "segment_duration_minutes": 110,
        "nominal_segment_interval_minutes": 120,
        "interpolation_allowed": False,
        "forward_fill_allowed": False,
        "m1_6_btcirt_artifact_allowed": False,
        "trade_aggressor_side_semantics_must_be_verified": True,
    }
    for key, expected in expectations.items():
        check(capture.get(key) == expected, f"CAPTURE_CONTRACT:{key}")


def validate_policy(config: dict[str, object]) -> None:
    policy = section(config, "policy")
    for key in ("long_only", "spot_only"):
        check(policy.get(key) is True, f"POLICY:{key}")
    prohibited = (
        "short_allowed",
        "margin_allowed",
        "marketable_quote_fill_allowed",
        "market_fallback_allowed",
        "new_buy_allowed_before_flat",
    )
    for key in prohibited:
        check(policy.get(key) is False, f"POLICY:{key}")
    check(policy.get("max_simultaneous_quotes") == 1, "QUOTE_CAP")
    check(policy.get("quote_ttl_ms") == 5000, "QUOTE_TTL")


def validate_queue_model(config: dict[str, object]) -> None:
    queue = section(config, "queue_model")
    check(queue.get("queue_ahead_multiplier") == 1.25, "QUEUE_MULTIPLIER")
    check(queue.get("assume_back_of_visible_queue") is True, "QUEUE_PRIORITY")
    check(
        queue.get("cancellations_reduce_queue_ahead") is False,
        "CANCEL_QUEUE_ASSUMPTION",
    )
    check(
        queue.get("unknown_trade_side_fail_closed") is True,
        "TRADE_SIDE_FAIL_CLOSED",
    )


def validate_cost_model(config: dict[str, object]) -> None:
    costs = section(config, "fee_and_cost_model")
    check(costs.get("published_base_maker_fee_bps_per_side") == 10.0, "MAKER_FEE")
    check(
        costs.get("all_in_round_trip_cost_scenarios_bps") == [50.0, 90.0],
        "COST_SCENARIOS",
    )
    friction_rule = "max(cost_scenario_bps, measured_maker_buy_fee_bps + measured_maker_sell_fee_bps)"
    check(
        costs.get("effective_round_trip_friction_rule") == friction_rule,
        "FRICTION_RULE",
    )
    check(costs.get("double_count_fee") is False, "DOUBLE_COUNT_FEE")
    spreads = {"50": 60.0, "90": 100.0}
    check(
        costs.get("minimum_spread_bps_by_cost_scenario") == spreads,
        "SPREAD_GATE",
    )


def validate_economic_gates(config: dict[str, object]) -> None:
    evaluation = section(config, "evaluation")
    expectations: dict[str, float | int | bool] = {
        "calibration_fraction_chronological": 0.2,
        "evaluation_fraction_chronological": 0.8,
        "chronological_folds": 4,
        "random_shuffle_allowed": False,
        "minimum_completed_oos_cycles": 100,
        "minimum_net_profit_factor": 1.1,
        "maximum_drawdown_pct": 15.0,
        "minimum_stable_folds": 3,
    }
    for key, expected in expectations.items():
        check(evaluation.get(key) == expected, f"ECONOMIC_GATE:{key}")
    check(evaluation.get("initial_nav_usdt") == 1000.0, "INITIAL_NAV_USDT")
    check(
        evaluation.get("initial_nav_is_simulation_assumption") is True,
        "INITIAL_NAV_IS_SIMULATION_ASSUMPTION",
    )
    check(
        evaluation.get("initial_nav_owner_approval_date") == "2026-11-30",
        "INITIAL_NAV_OWNER_APPROVAL_DATE",
    )


def validate_safety(config: dict[str, object]) -> None:
    safety = section(config, "safety")
    check(safety.get("Champion") is None, "CHAMPION")
    check(safety.get("order_permission") is False, "ORDER_PERMISSION")
    check(safety.get("trading_authorization") == "NO-GO", "TRADING_AUTHORIZATION")
    prohibited = (
        "paper_orders",
        "real_orders",
        "holdout_access",
        "posthack_access",
        "posthack_data_read",
        "external_venue_market_data_used",
    )
    for key in prohibited:
        check(safety.get(key) is False, f"SAFETY:{key}")
    check(safety.get("private_api_calls") == 0, "PRIVATE_API_CALLS")
    check(config.get("main_tree_sha_required") == EXPECTED_TREE, "MAIN_TREE_PIN")
    check(config.get("global_trial_count") == "UNKNOWN", "GLOBAL_N")
    check(config.get("global_dsr") == "NOT_COMPUTABLE", "GLOBAL_DSR")
    check(config.get("promotion_allowed") is False, "PROMOTION")


def validate_documentation() -> None:
    prereg = (
        ROOT
        / "docs"
        / "research"
        / "preregistration"
        / "NOBITEX_RNDA_PREREGISTRATION.md"
    )
    report = ROOT / "docs" / "research" / "ALIx_NOBITEX_SPOT_RD_RESEARCH_2026-11-29.md"
    check(prereg.is_file(), "PREREG_DOC")
    check(report.is_file(), "RESEARCH_REPORT")


def validate_config(config: dict[str, object]) -> None:
    validate_identity(config)
    validate_market_data(config)
    validate_capture(config)
    validate_policy(config)
    validate_queue_model(config)
    validate_cost_model(config)
    validate_economic_gates(config)
    validate_safety(config)
    validate_documentation()


def validate_main_freeze(token: str) -> str:
    ref = github_json("git/ref/heads/main", token)
    obj = ref.get("object")
    if not isinstance(obj, dict):
        raise GuardError("MAIN_REF")
    commit_sha = obj.get("sha")
    if not isinstance(commit_sha, str):
        raise GuardError("MAIN_COMMIT_SHA")
    commit = github_json(f"git/commits/{commit_sha}", token)
    tree = commit.get("tree")
    if not isinstance(tree, dict):
        raise GuardError("MAIN_TREE")
    tree_sha = tree.get("sha")
    check(tree_sha == EXPECTED_TREE, f"MAIN_TREE_CHANGED:{tree_sha}")
    return str(tree_sha)


def main() -> int:
    try:
        config = json.loads(CONFIG.read_text(encoding="utf-8"))
        check(isinstance(config, dict), "CONFIG_ROOT_NOT_OBJECT")
        validate_config(config)
        print(f"TRIAL_ID={config['trial_id']}")
        print(f"CONFIG_SHA256={hashlib.sha256(CONFIG.read_bytes()).hexdigest()}")
        print("SAFETY_INVARIANTS=PASS")
        print("ECONOMIC_GATES=LOCKED")

        token = os.environ.get("GITHUB_TOKEN")
        check(bool(token), "GITHUB_TOKEN_REQUIRED")
        tree_sha = validate_main_freeze(token or "")
        print(f"MAIN_TREE_SHA={tree_sha}")
        print("MAIN_FREEZE=PASS")
        print("VALIDATION=PASS")
        return 0
    except (OSError, json.JSONDecodeError, GuardError) as exc:
        print(f"VALIDATION_FAILED:{exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
