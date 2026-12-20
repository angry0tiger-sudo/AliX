#!/usr/bin/env python3
"""Summarize pip-audit JSON evidence without ignoring any vulnerability."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


def _vuln_ids(vuln: dict[str, Any]) -> list[str]:
    identifiers: list[str] = []
    for key in ("id",):
        value = vuln.get(key)
        if isinstance(value, str):
            identifiers.append(value)
    aliases = vuln.get("aliases")
    if isinstance(aliases, list):
        identifiers.extend(item for item in aliases if isinstance(item, str))
    return identifiers


def main() -> int:
    if len(sys.argv) != 4:
        raise SystemExit(
            "usage: summarize_audit.py <baseline|clean> <audit.json> <output.json>"
        )
    mode, input_name, output_name = sys.argv[1:]
    if mode not in {"baseline", "clean"}:
        raise SystemExit(f"unsupported mode: {mode}")
    input_path = Path(input_name)
    output_path = Path(output_name)
    audit = json.loads(input_path.read_text(encoding="utf-8"))
    dependencies = audit.get("dependencies")
    if not isinstance(dependencies, list):
        raise ValueError("pip-audit JSON does not contain a dependencies list")
    findings: dict[str, dict[str, Any]] = {}
    dependency_count = 0
    for dependency in dependencies:
        if not isinstance(dependency, dict):
            continue
        dependency_count += 1
        name = dependency.get("name")
        version = dependency.get("version")
        vulns = dependency.get("vulns")
        if not isinstance(name, str) or not isinstance(vulns, list) or not vulns:
            continue
        ids: list[str] = []
        for vuln in vulns:
            if isinstance(vuln, dict):
                ids.extend(_vuln_ids(vuln))
        findings[name.lower()] = {
            "version": version if isinstance(version, str) else None,
            "vulnerability_ids": ids,
            "vulnerability_count": len(vulns),
        }
    result: dict[str, Any] = {
        "mode": mode,
        "dependency_count": dependency_count,
        "findings": findings,
        "ok": False,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        if mode == "baseline":
            orjson = findings.get("orjson")
            if orjson is None:
                raise AssertionError("baseline audit did not report orjson findings")
            if orjson["vulnerability_count"] < 4:
                raise AssertionError(
                    "baseline audit reported fewer than four orjson vulnerabilities: "
                    f"{orjson}"
                )
            result["ok"] = True
        else:
            if findings:
                raise AssertionError(
                    f"audit reported vulnerabilities in clean spike set: {findings}"
                )
            result["ok"] = True
    finally:
        output_path.write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    if mode == "baseline":
        orjson = findings["orjson"]
        print(
            "::notice title=ORJSON Spike Baseline Audit::"
            f"orjson={orjson['version']} "
            f"vulnerability_count={orjson['vulnerability_count']} "
            f"ids={','.join(orjson['vulnerability_ids'])}"
        )
    else:
        print(
            "::notice title=ORJSON Spike Clean Audit::"
            f"dependency_count={dependency_count} findings=0"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
