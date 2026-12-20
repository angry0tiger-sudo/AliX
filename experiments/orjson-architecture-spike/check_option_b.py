#!/usr/bin/env python3
"""Inspect pip --dry-run --report output for the Option B resolver experiment."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


EXPECTED_VERSIONS = {
    "freqtrade": "2026.7",
    "ccxt": "4.5.89",
    "meteorjson": "3.13.0",
    "meteorjson-orjson": "0.1.0",
}
FORBIDDEN = "orjson"


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit("usage: check_option_b.py <pip-report.json> <output.json>")
    report_path = Path(sys.argv[1])
    output_path = Path(sys.argv[2])
    report = json.loads(report_path.read_text(encoding="utf-8"))
    installs = report.get("install")
    if not isinstance(installs, list):
        raise ValueError("pip report does not contain an install list")
    resolved: dict[str, str] = {}
    for item in installs:
        if not isinstance(item, dict):
            continue
        metadata = item.get("metadata")
        if not isinstance(metadata, dict):
            continue
        name = metadata.get("name")
        version = metadata.get("version")
        if isinstance(name, str) and isinstance(version, str):
            resolved[name.lower()] = version
    result: dict[str, Any] = {
        "resolved_versions": {
            name: resolved.get(name) for name in EXPECTED_VERSIONS
        },
        "orjson_distribution_present": FORBIDDEN in resolved,
        "orjson_distribution_version": resolved.get(FORBIDDEN),
        "expected_versions": EXPECTED_VERSIONS,
        "ok": False,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        for name, expected in EXPECTED_VERSIONS.items():
            if resolved.get(name) != expected:
                raise AssertionError(
                    f"expected {name}=={expected}, resolved {resolved.get(name)!r}"
                )
        if FORBIDDEN not in resolved:
            raise AssertionError(
                "pip resolver unexpectedly did not select the orjson distribution; "
                "Option B must be re-evaluated"
            )
        result["ok"] = True
    finally:
        output_path.write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    print(
        "::notice title=ORJSON Spike Option B::"
        f"pip_resolver_orjson_distribution={result['orjson_distribution_present']} "
        f"orjson_version={result['orjson_distribution_version']} "
        f"freqtrade={result['resolved_versions']['freqtrade']} "
        f"ccxt={result['resolved_versions']['ccxt']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
