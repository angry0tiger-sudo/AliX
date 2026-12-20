#!/usr/bin/env python3
"""Fail-closed checks for the isolated Option C uv.lock file."""

from __future__ import annotations

import json
import sys
import tomllib
from pathlib import Path
from typing import Any


EXPECTED_VERSIONS = {
    "freqtrade": "2026.7",
    "ccxt": "4.5.89",
    "meteorjson": "3.13.0",
    "meteorjson-orjson": "0.1.0",
}
FORBIDDEN = "orjson"


def _load_versions(lock_path: Path) -> tuple[dict[str, list[str]], list[str]]:
    data = tomllib.loads(lock_path.read_text(encoding="utf-8"))
    packages = data.get("package")
    if not isinstance(packages, list):
        raise ValueError("uv.lock does not contain a package list")
    versions: dict[str, list[str]] = {}
    names: list[str] = []
    for package in packages:
        if not isinstance(package, dict):
            raise ValueError("uv.lock contains a non-object package entry")
        name = package.get("name")
        version = package.get("version")
        if not isinstance(name, str) or not isinstance(version, str):
            raise ValueError("uv.lock package entry is missing name/version")
        normalized = name.lower()
        names.append(normalized)
        versions.setdefault(normalized, []).append(version)
    return versions, names


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit("usage: check_lock.py <uv.lock> <output.json>")
    lock_path = Path(sys.argv[1])
    output_path = Path(sys.argv[2])
    versions, names = _load_versions(lock_path)
    forbidden_present = FORBIDDEN in names
    result: dict[str, Any] = {
        "lock_path": str(lock_path),
        "package_count": len(names),
        "forbidden_package": FORBIDDEN,
        "forbidden_present": forbidden_present,
        "expected_versions": EXPECTED_VERSIONS,
        "resolved_versions": {
            name: versions.get(name, []) for name in EXPECTED_VERSIONS
        },
        "ok": False,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        if forbidden_present:
            raise AssertionError(
                f"forbidden distribution {FORBIDDEN!r} is present in uv.lock"
            )
        for name, expected in EXPECTED_VERSIONS.items():
            resolved = versions.get(name, [])
            if resolved != [expected]:
                raise AssertionError(
                    f"expected {name}=={expected}, resolved {resolved}"
                )
        result["ok"] = True
    finally:
        output_path.write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    print(
        "::notice title=ORJSON Spike Lock::"
        f"orjson_in_lock={forbidden_present} "
        f"freqtrade={result['resolved_versions']['freqtrade']} "
        f"ccxt={result['resolved_versions']['ccxt']} "
        f"meteorjson={result['resolved_versions']['meteorjson']} "
        "meteorjson-orjson="
        f"{result['resolved_versions']['meteorjson-orjson']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
