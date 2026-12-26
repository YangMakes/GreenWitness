"""Public data and local loopback server invariants."""

import http.client
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Thread

import pytest
from build_reports import build
from export import assemble
from serve import create_server, selection

ROOT = Path(__file__).resolve().parents[1]


def test_published_aggregate_is_reproducible():
    raw = (ROOT / "docs/trials.json").read_text()
    result, csv = assemble(None, json.loads(raw))
    assert result == raw
    assert csv == (ROOT / "docs/metrics.csv").read_text()
    runs = [
        entry for v in json.loads(raw).values() for series in v["runs"].values() for entry in series
    ]
    assert len(runs) == 264
    assert len([r for r in runs if "trace_id" in r]) == 216
    assert sum(r["model_calls"] + r["tools"] for r in runs) == 738


@pytest.mark.parametrize(
    "request_data",
    [
        [],
        {"scenario": "control", "dataset": "demo", "order": False},
        {"scenario": "control", "dataset": "elsewhere", "order": "normal"},
        {"scenario": "unknown", "dataset": "demo", "order": "normal"},
        {"scenario": "control", "dataset": "demo", "order": "reverse", "report": "other.xml"},
        {"scenario": "control", "dataset": "demo", "order": "normal", "ask": "m" * 221},
    ],
)
def test_reject_unexpected_live_request(request_data):
    with pytest.raises(ValueError):
        selection(request_data)


@pytest.fixture
def labserver():
    class Simple:
        def compare(self, emit, dataset, order, case, text):
            emit({"event": "bound", "id": case.name})

    with ThreadPoolExecutor(max_workers=1) as workers:
        with create_server(0, Simple(), workers) as server:
            job = Thread(target=server.serve_forever, kwargs={"poll_interval": 0.04}, daemon=True)
            job.start()
            try:
                yield server.server_port
            finally:
                server.shutdown()
                job.join(timeout=1)


def call(port, path="/", body=None, **headers):
    conn = http.client.HTTPConnection("127.0.0.1", port=port, timeout=4)
    try:
        conn.request("POST" if body is not None else "GET", path, body=body, headers=headers)
        reply = conn.getresponse()
        return reply.status, reply.read()
    finally:
        conn.close()


def test_own_static_and_body_only(labserver):
    status, content = call(labserver)
    assert status == 200 and b'data-runtime="local"' in content
    assert call(labserver, "/trials.json")[0] == 200
    assert call(labserver, "/metrics.csv")[0] == 200
    assert call(labserver, "/../private/sdk.dsn")[0] == 404
    assert call(labserver, "/unknown")[0] == 404
    assert call(labserver, "/", Host="example.invalid")[0] == 403
    body = json.dumps({"dataset": "demo", "order": "normal", "scenario": "filtered-out"})
    assert call(labserver, "/run", body)[0] == 403
    head = {"Origin": "http://127.0.0.1:" + str(labserver), "Content-Type": "application/json"}
    assert call(labserver, "/run", body + "?", **head)[0] == 400
    assert call(labserver, "/run", "0" * 2100, **head)[0] == 400
    status, result = call(labserver, "/run", body, **head)
    assert status == 200 and json.loads(result) == {"event": "bound", "id": "filtered-out"}


@pytest.mark.parametrize("dataset", ["demo", "transfer"])
def test_pytest_rebuild_is_identical(dataset, tmp_path):
    # Adding a parent pyproject.toml must not change pytest's JUnit classnames.
    target = tmp_path / dataset
    build(target, calendar=dataset == "transfer")
    expected = ROOT / "artifacts" / dataset

    def inventory(folder):
        return {
            p.name: p.read_bytes() for p in folder.iterdir() if p.suffix in {".txt", ".xml", ".json"}
        }

    assert inventory(target) == inventory(expected)
