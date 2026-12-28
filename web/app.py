"""Servidor local del panel NEXUS PC Monitor."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from flask import Flask, Response, jsonify, request, send_from_directory

ROOT = Path(__file__).resolve().parent
STATIC = ROOT / "static"
sys.path.insert(0, str(ROOT.parent))

import collector  # noqa: E402

app = Flask(__name__, static_folder=str(STATIC), static_url_path="")
app.config["JSON_SORT_KEYS"] = False


def _query_arg(name: str, default: str = "") -> str:
    value = request.args.get(name, default)
    return value[:80] if isinstance(value, str) else default


def _int_arg(name: str, default: int, minimum: int, maximum: int) -> int:
    raw = request.args.get(name, default)
    try:
        value = int(raw)
    except (TypeError, ValueError):
        value = default
    return max(minimum, min(value, maximum))


@app.get("/")
def index():
    return send_from_directory(STATIC, "index.html")


@app.get("/api/health")
def api_health():
    return jsonify({"ok": True, "service": "nexus-pc-monitor"})


@app.get("/api/system")
def api_system():
    return jsonify(collector.system_info())


@app.get("/api/live")
def api_live():
    return jsonify(collector.live_metrics())


@app.get("/api/snapshot")
def api_snapshot():
    return jsonify(collector.full_snapshot())


@app.get("/api/processes")
def api_processes():
    return jsonify(
        collector.processes_info(
            query=_query_arg("q"),
            sort=_query_arg("sort", "cpu"),
            limit=_int_arg("limit", 80, 1, 200),
        )
    )


@app.get("/api/connections")
def api_connections():
    return jsonify(
        collector.connections_info(
            query=_query_arg("q"),
            limit=_int_arg("limit", 250, 1, 500),
        )
    )


@app.get("/api/export")
def api_export():
    payload = collector.export_report()
    body = json.dumps(payload, ensure_ascii=False, indent=2)
    filename = f"nexus-pc-{payload['system']['hostname']}.json"
    return Response(
        body,
        mimetype="application/json",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="NEXUS PC Monitor — panel web local")
    parser.add_argument("--host", default="127.0.0.1", help="Interfaz de escucha (por defecto solo local)")
    parser.add_argument("--port", type=int, default=5050, help="Puerto HTTP")
    args = parser.parse_args()
    print(f"NEXUS PC Monitor en http://{args.host}:{args.port}")
    app.run(host=args.host, port=args.port, debug=False, threaded=True)


if __name__ == "__main__":
    main()
