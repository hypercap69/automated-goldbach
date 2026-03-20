"""Minimal local API server for orchestrating backtest runs."""

from __future__ import annotations

import json
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .pipeline import run_full_pipeline

RUNS: dict[str, dict] = {}


class Handler(BaseHTTPRequestHandler):
    def _json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:  # noqa: N802
        self.send_response(HTTPStatus.NO_CONTENT)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET,POST,OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_POST(self) -> None:  # noqa: N802
        if self.path != "/runs":
            self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})
            return

        length = int(self.headers.get("Content-Length", "0"))
        raw = self.rfile.read(length) if length else b"{}"
        payload = json.loads(raw.decode("utf-8"))

        input_path = payload.get("input_path")
        if not input_path:
            self._json(HTTPStatus.BAD_REQUEST, {"error": "input_path is required"})
            return

        output_root = payload.get("output_root", "runs")
        symbol = payload.get("symbol", "NQ")
        input_tz = payload.get("input_timezone", "America/New_York")
        output_tz = payload.get("output_timezone", "UTC")

        result = run_full_pipeline(
            input_path=input_path,
            output_root=output_root,
            symbol=symbol,
            input_timezone=input_tz,
            output_timezone=output_tz,
        )
        run_id = result["run_id"]
        RUNS[run_id] = result
        self._json(HTTPStatus.CREATED, {"run_id": run_id})

    def do_GET(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) == 2 and parts[0] == "runs":
            run_id = parts[1]
            run = RUNS.get(run_id)
            if not run:
                self._json(HTTPStatus.NOT_FOUND, {"error": "run not found"})
                return
            self._json(HTTPStatus.OK, run)
            return

        if len(parts) == 3 and parts[0] == "runs" and parts[2] == "results":
            run_id = parts[1]
            run = RUNS.get(run_id)
            if not run:
                self._json(HTTPStatus.NOT_FOUND, {"error": "run not found"})
                return
            run_dir = Path(run["run_dir"])
            payload = {
                "run_id": run_id,
                "summary": json.loads((run_dir / "backtest_summary.json").read_text()),
                "validation": json.loads((run_dir / "validation_report.json").read_text()),
                "trade_log": str(run_dir / "trade_log.csv"),
                "equity_curve": str(run_dir / "equity_curve.csv"),
            }
            self._json(HTTPStatus.OK, payload)
            return

        self._json(HTTPStatus.NOT_FOUND, {"error": "not found"})


def serve(host: str = "0.0.0.0", port: int = 8000) -> None:
    server = ThreadingHTTPServer((host, port), Handler)
    print(f"API server listening on http://{host}:{port}")
    server.serve_forever()


if __name__ == "__main__":
    serve()
