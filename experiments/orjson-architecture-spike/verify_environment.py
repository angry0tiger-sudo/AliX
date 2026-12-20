#!/usr/bin/env python3
"""Fail-closed runtime/import/API verification for isolated Option C.

All checks use synthetic in-memory data. Network access is blocked before any
third-party import is attempted.
"""

from __future__ import annotations

import importlib.metadata as metadata
import importlib.util
import io
import json
import socket
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


class NetworkAccessBlocked(RuntimeError):
    """Raised if the spike attempts any socket connection or DNS lookup."""


def _blocked(*args: Any, **kwargs: Any) -> Any:
    raise NetworkAccessBlocked("network access is forbidden in architecture spike")


def install_network_guard() -> str:
    original_socket = socket.socket

    class NoNetworkSocket(original_socket):
        def connect(self, address: Any) -> None:
            raise NetworkAccessBlocked(f"blocked connect to {address!r}")

        def connect_ex(self, address: Any) -> int:
            raise NetworkAccessBlocked(f"blocked connect_ex to {address!r}")

        def sendto(self, *args: Any, **kwargs: Any) -> int:
            raise NetworkAccessBlocked("blocked sendto")

    socket.socket = NoNetworkSocket  # type: ignore[misc]
    socket.create_connection = _blocked  # type: ignore[assignment]
    socket.getaddrinfo = _blocked  # type: ignore[assignment]
    return "socket.socket/connect_ex/sendto/create_connection/getaddrinfo blocked"


def _distribution(name: str) -> dict[str, str] | None:
    try:
        distribution = metadata.distribution(name)
    except metadata.PackageNotFoundError:
        return None
    return {
        "name": str(distribution.metadata["Name"]),
        "version": distribution.version,
    }


def _all_distributions() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for distribution in metadata.distributions():
        name = distribution.metadata["Name"]
        if not name:
            continue
        rows.append({"name": str(name), "version": distribution.version})
    rows.sort(key=lambda row: (row["name"].lower(), row["version"]))
    return rows


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: verify_environment.py <evidence-dir>")
    evidence_dir = Path(sys.argv[1])
    evidence_dir.mkdir(parents=True, exist_ok=True)
    result: dict[str, Any] = {
        "ok": False,
        "python_version": sys.version,
        "network_guard": None,
        "distributions": {},
        "orjson_distribution_installed": None,
        "orjson_module": {},
        "checks": {},
    }
    try:
        result["network_guard"] = install_network_guard()
        result["python_executable"] = sys.executable

        for name in ("freqtrade", "ccxt", "meteorjson", "meteorjson-orjson"):
            result["distributions"][name] = _distribution(name)
        orjson_distribution = _distribution("orjson")
        result["orjson_distribution_installed"] = orjson_distribution is not None
        result["orjson_distribution"] = orjson_distribution
        result["all_distributions"] = _all_distributions()
        if orjson_distribution is not None:
            raise AssertionError(
                f"vulnerable orjson distribution is installed: {orjson_distribution}"
            )
        for name, expected in (
            ("freqtrade", "2026.7"),
            ("ccxt", "4.5.89"),
            ("meteorjson", "3.13.0"),
            ("meteorjson-orjson", "0.1.0"),
        ):
            actual = result["distributions"][name]
            if actual is None or actual["version"] != expected:
                raise AssertionError(
                    f"expected {name}=={expected}, found {actual!r}"
                )

        spec = importlib.util.find_spec("orjson")
        if spec is None or not spec.origin:
            raise AssertionError("importlib.util.find_spec('orjson') did not resolve")
        normalized_origin = spec.origin.replace("\\", "/")
        result["orjson_module"]["spec_origin"] = spec.origin
        if "_meteorjson_orjson" not in normalized_origin:
            raise AssertionError(
                f"orjson import does not resolve through meteorjson shim: {spec.origin}"
            )

        import numpy as np
        import pandas as pd
        import meteorjson
        import orjson as orjson_shim

        if orjson_shim is not meteorjson:
            raise AssertionError(
                "orjson import did not alias the meteorjson module"
            )
        result["orjson_module"].update(
            {
                "module_name": orjson_shim.__name__,
                "module_file": getattr(orjson_shim, "__file__", None),
                "version": getattr(orjson_shim, "__version__", None),
                "is_meteorjson": orjson_shim is meteorjson,
                "has_dumps": callable(getattr(orjson_shim, "dumps", None)),
                "has_loads": callable(getattr(orjson_shim, "loads", None)),
                "has_opt_serialize_numpy": hasattr(
                    orjson_shim, "OPT_SERIALIZE_NUMPY"
                ),
            }
        )

        synthetic = {"z": 1, "a": [1, 2, 3], "s": "synthetic"}
        encoded = orjson_shim.dumps(synthetic)
        if not isinstance(encoded, bytes):
            raise AssertionError("orjson.dumps did not return bytes")
        if orjson_shim.loads(encoded) != synthetic:
            raise AssertionError("orjson roundtrip mismatch")
        result["checks"]["direct_orjson_roundtrip"] = True

        numpy_payload = {
            "created_at": datetime(1970, 1, 1, tzinfo=UTC),
            "payload": np.array([[1, 2], [3, 4]], dtype=np.int64),
            "status": "ok",
        }
        numpy_encoded = orjson_shim.dumps(
            numpy_payload,
            default=str,
            option=orjson_shim.OPT_SERIALIZE_NUMPY,
        )
        numpy_decoded = json.loads(numpy_encoded)
        if numpy_decoded["payload"] != [[1, 2], [3, 4]]:
            raise AssertionError("OPT_SERIALIZE_NUMPY output mismatch")
        result["checks"]["dumps_default_str_and_numpy_option"] = True

        import freqtrade

        result["freqtrade_version_attr"] = getattr(freqtrade, "__version__", None)
        if getattr(freqtrade, "__version__", None) != "2026.7":
            raise AssertionError(
                f"unexpected freqtrade.__version__: {result['freqtrade_version_attr']!r}"
            )
        result["checks"]["import_freqtrade_package"] = True

        from freqtrade.misc import dump_json_to_file

        buffer = io.StringIO()
        dump_json_to_file(
            buffer,
            {
                "arr": np.array([1, 2], dtype=np.int64),
                "when": datetime(2025, 1, 1, tzinfo=UTC),
            },
        )
        misc_decoded = json.loads(buffer.getvalue())
        if misc_decoded["arr"] != [1, 2] or "when" not in misc_decoded:
            raise AssertionError("freqtrade.misc.dump_json_to_file mismatch")
        result["checks"]["import_and_call_freqtrade_misc"] = True

        from freqtrade.rpc.api_server.ws.serializer import (
            HybridJSONWebSocketSerializer,
        )

        serializer = HybridJSONWebSocketSerializer(websocket=None)  # type: ignore[arg-type]
        frame = serializer._serialize(
            {
                "df": pd.DataFrame({"x": [1, 2]}),
                "ok": True,
            }
        )
        frame_decoded = json.loads(frame)
        if frame_decoded["ok"] is not True:
            raise AssertionError("HybridJSONWebSocketSerializer basic mismatch")
        dataframe_wrapper = frame_decoded["df"]
        if dataframe_wrapper.get("__type__") != "dataframe":
            raise AssertionError("DataFrame default callback mismatch")
        dataframe_value = json.loads(dataframe_wrapper["__value__"])
        if dataframe_value.get("columns") != ["x"]:
            raise AssertionError("DataFrame payload mismatch")
        result["checks"]["import_and_call_freqtrade_ws_serializer"] = True

        from freqtrade.rpc.api_server.webserver import FTJSONResponse

        response = object.__new__(FTJSONResponse)
        rendered = response.render(
            {"arr": np.array([1, 2], dtype=np.int64), "ok": True}
        )
        if not isinstance(rendered, bytes):
            raise AssertionError("FTJSONResponse.render did not return bytes")
        rendered_decoded = json.loads(rendered)
        if rendered_decoded["arr"] != [1, 2]:
            raise AssertionError("FTJSONResponse.render mismatch")
        result["checks"]["import_and_call_freqtrade_webserver_response"] = True

        import ccxt
        from ccxt.base import exchange as ccxt_exchange

        result["ccxt_version_attr"] = getattr(ccxt, "__version__", None)
        if getattr(ccxt, "__version__", None) != "4.5.89":
            raise AssertionError(
                f"unexpected ccxt.__version__: {result['ccxt_version_attr']!r}"
            )
        if ccxt_exchange.json_parser is not orjson_shim:
            raise AssertionError("ccxt json_parser is not the orjson shim")
        ccxt_json = ccxt_exchange.json_dumps({"symbol": "SYNTHETIC", "n": 1})
        if not isinstance(ccxt_json, str):
            raise AssertionError("ccxt json_dumps did not return str")
        if json.loads(ccxt_json) != {"symbol": "SYNTHETIC", "n": 1}:
            raise AssertionError("ccxt json_dumps mismatch")
        if json.loads(
            ccxt_exchange.Exchange.json({"symbol": "SYNTHETIC"})
        ) != {"symbol": "SYNTHETIC"}:
            raise AssertionError("ccxt Exchange.json mismatch")
        if ccxt_exchange.Exchange.on_json_response('{"ok": true}') != {"ok": True}:
            raise AssertionError("ccxt on_json_response mismatch")
        result["checks"]["import_and_call_ccxt_exchange_json_helpers"] = True

        result["ok"] = True
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        (evidence_dir / "environment-verification.json").write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print(
            "::notice title=ORJSON Spike Environment::"
            f"orjson_distribution_installed={result['orjson_distribution_installed']} "
            f"orjson_module={result['orjson_module'].get('module_name')} "
            f"freqtrade={result['distributions'].get('freqtrade')} "
            f"ccxt={result['distributions'].get('ccxt')} "
            f"imports_and_apis_ok={result['ok']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
