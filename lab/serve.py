"""Loopback-only live demonstration on the bundled, synthetic CI reports."""

from __future__ import annotations

import argparse
import json
import mimetypes
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cases import cases
from run import run_case

from engine import LocalModel
from investigate import investigate
from reports import Catalog, label
from telemetry import configure


class Lab:
    def __init__(self, model, monitor):
        self.model, self.monitor = model, monitor

    @classmethod
    def load(cls, model_dir):
        model = LocalModel(model_dir)
        model.complete([{"role": "user", "content": 'Reply in JSON: {"ok":true}'}])
        return cls(model, configure())

    def compare(self, emit, dataset, order, case, followup):
        try:
            data = Catalog(ROOT / "artifacts" / dataset)
            if order == "reverse":
                data.rows.reverse()
                data.runs.reverse()
            args = dict(order=order, scenario=case.name, dataset=dataset)
            emit({"event": "starting"})
            old = run_case(case, data, self.model, "explicit", **args)
            emit({"event": "before", "outcome": old})
            after = investigate(
                data,
                case.question,
                self.model,
                followup,
                **args,
                evaluation=case if followup == case.ask else None,
                progress=emit,
            )
            after.update(question=case.question.__dict__, expected=case.expected)
            emit({"event": "after", "outcome": after})
        finally:
            self.monitor.flush()
            self.monitor.output.events.clear()


def selection(body):
    if not isinstance(body, dict) or set(body) - {"dataset", "scenario", "order", "ask"}:
        raise ValueError("Only the fixed test catalog is available")
    ds = body.get("dataset")
    order = body.get("order")
    if ds not in ("demo", "transfer") or order not in ("normal", "reverse"):
        raise ValueError("Invalid experiment")
    case = next((x for x in cases(ds) if x.name == body.get("scenario")), None)
    if not case:
        raise ValueError("Invalid scenario")
    return ds, order, case, label(body.get("ask", case.ask))


def create_server(port, lab, pool):
    # The static build never posts data. This marker can only come from this local server.
    web = ROOT / "docs"
    allowed = {
        "/" + p.relative_to(web).as_posix(): p
        for p in web.rglob("*")
        if p.is_file()
        and not p.is_symlink()
        and p.resolve().is_relative_to(web)
        and p.suffix
        in (".html", ".css", ".js", ".json", ".csv", ".woff2", ".svg", ".png", ".txt", ".mp4", ".vtt")
    }
    allowed["/"] = web / "index.html"
    lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        def valid_host(self):
            port = self.server.server_port
            return self.headers.get("Host") in {f"127.0.0.1:{port}", f"localhost:{port}"}

        def send_headers(self, media, size=None, code=200):
            self.send_response(code)
            self.send_header("Content-Type", media)
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header(
                "Content-Security-Policy",
                "default-src 'self'; frame-ancestors 'none'; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'none'",
            )
            if size is not None:
                self.send_header("Content-Length", str(size))
            self.end_headers()

        def do_GET(self):
            path = urlsplit(self.path).path
            if not self.valid_host():
                return self.send_error(403)
            if path not in allowed:
                return self.send_error(404)
            file = allowed[path]
            raw = file.read_bytes()
            if file.name == "index.html" and lab is not None:
                raw = raw.replace(b'data-runtime="recorded"', b'data-runtime="local"', 1)
            self.send_headers(
                mimetypes.guess_type(file.name)[0] or "application/octet-stream", len(raw)
            )
            self.wfile.write(raw)

        def do_POST(self):
            if (
                not self.valid_host()
                or self.headers.get("Origin") != "http://" + self.headers["Host"]
            ):
                return self.send_error(403)
            if (
                self.path != "/run"
                or lab is None
                or self.headers.get("Content-Type") != "application/json"
            ):
                return self.send_error(404)
            try:
                length = int(self.headers["Content-Length"] or "0")
                if not 0 < length <= 2048:
                    raise ValueError
                selected = selection(json.loads(self.rfile.read(length)))
            except (ValueError, TypeError, RecursionError):
                return self.send_error(400)
            if not lock.acquire(blocking=False):
                return self.send_error(409)

            def emit(item):
                self.wfile.write((json.dumps(item, separators=(",", ":")) + "\n").encode())
                self.wfile.flush()

            try:
                self.send_headers("application/x-ndjson")
                pool.submit(lab.compare, emit, *selected).result()
            except (ConnectionError, TimeoutError):
                pass
            except Exception:
                emit({"event": "error"})
            finally:
                lock.release()

        def log_message(self, *args):
            return

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=ROOT / "private/model")
    parser.add_argument("--port", type=int, default=8686)
    parser.add_argument(
        "--static", action="store_true", help="Recorded evidence only, no model needed"
    )
    config = parser.parse_args()
    with ThreadPoolExecutor(max_workers=1) as pool:
        lab = None if config.static else pool.submit(Lab.load, config.model).result()
        with create_server(config.port, lab, pool) as server:
            print(
                "Replay" if config.static else "Model ready",
                f"http://127.0.0.1:{server.server_port}/",
                flush=True,
            )
            try:
                server.serve_forever()
            except KeyboardInterrupt:
                pass


if __name__ == "__main__":
    main()
