import json
from pathlib import Path

import pytest
from cases import cases
from run import run_case

from agent import parse_answer, request
from engine import Turn
from investigate import investigate
from reports import Catalog, Question
from telemetry import SAFE, configure, inspect_local, start


class Replay:
    """Isolate the protocol from the real MLX adapter in deterministic unit tests."""

    def __init__(self, *script):
        self.script = list(script)
        self.messages = []

    def complete(self, messages):
        self.messages.append(json.loads(json.dumps(messages)))
        item = self.script.pop(0)
        return Turn(item if isinstance(item, str) else json.dumps(item), 11, 3, 0.1, 0.3)


@pytest.fixture
def catalog():
    return Catalog(Path(__file__).resolve().parents[1] / "artifacts/demo")


@pytest.fixture
def tracing():
    monitor = configure()
    yield monitor
    monitor.flush()


def test_wrong_job_is_not_proof(tracing, catalog):
    c = cases("demo")[4]
    model = Replay(
        {"tool": "find_test", "value": c.question.test}, {"verdict": "pass", "refs": ["R1.3"]}
    )
    result = run_case(c, catalog, model, "explicit", scenario=c.name)
    step = result["steps"][0]
    assert len(step["rows"]) == 6 and step["in_scope"] == 0
    assert result["verdict"] == "pass" and result["expected"] == "missing"
    assert not result["evidence_ok"]
    assert not model.script
    model = Replay({"tool": "attempts"}, {"verdict": "pass", "refs": ["R1.3"]})
    result = run_case(c, catalog, model, "bound", scenario=c.name)
    assert result["guard"] == "abstain" and result["verdict"] == "unknown"


def test_comparison_recovery(tracing, catalog):
    model = Replay(
        {"tool": "attempts"},
        {"verdict": "pass", "refs": ["R7.1"]},
        {"verdict": "conflict", "refs": ["R6.1", "R7.1"]},
    )
    out = run_case(cases("demo")[5], catalog, model, "recover")
    assert out["verdict"] == "conflict" and out["proposal"] == "pass"
    assert out["repair"] and out["guard"] == "recovered"
    assert out["model_calls"] == 3 and out["tools"] == 2
    assert out["steps"][1]["groups"] == {"failed": ["R6.1"], "pass": ["R7.1"]}


@pytest.mark.parametrize("wrong", [None, {}, ["pass"], "unsupported", "not JSON", "[]"])
def test_tool_allowlist_and_bound(tracing, catalog, wrong):
    model = Replay(*([{"tool": wrong}] * 5))
    out = run_case(cases("demo")[0], catalog, model, "bound")
    assert out["model_calls"] == 5 and out["tools"] == 0
    assert out["verdict"] == "unknown" and not model.script


def test_citations_and_separation(tracing, catalog):
    case = cases("demo")[5]
    first = Replay({"tool": "siblings"}, {"focus": "R999.1", "verdict": "pass"})
    out = run_case(case, catalog, first, "investigate")
    assert out["focus"] is None and out["focus_rejected"]
    assert not out["route_ok"] and not out["focus_ok"]
    assert out["refs"] == ["R6.1", "R7.1"] and out["verdict"] == "conflict"
    assert not any("possible_refs" in str(m) or "expected" in str(m) for m in first.messages)
    second = Replay({"tool": "retries"}, {"focus": "R7.1"})
    out = run_case(case, catalog, second, "investigate")
    assert out["route_ok"] and not out["focus_ok"]
    assert out["verdict"] == "conflict" and out["focus"] == "R7.1"
    third = Replay({"tool": "retries"}, {"focus": "R6.1"})
    out = run_case(case, catalog, third, "investigate")
    assert out["route_ok"] and out["focus_ok"]


def test_no_records_no_second_call(tracing, catalog):
    c = cases("demo")[2]
    model = Replay({"tool": "history"})
    out = run_case(c, catalog, model, "investigate")
    assert out["empty"] and out["route_ok"] and out["focus_ok"]
    assert out["verdict"] == "failed"
    assert out["model_calls"] == 1 and out["tools"] == 2
    assert out["prompt"] == 11 and out["completion"] == 3


def test_bad_input_not_pass(tracing, catalog):
    model = Replay(
        {"tool": "modify", "args": "never"},
    )
    out = run_case(cases("demo")[3], catalog, model, "investigate")
    assert out["route_rejected"] and out["verdict"] == "stale"
    assert out["model_calls"] == 1 and out["route"] is None
    m = Replay({"tool": "attempts"}, {"verdict": "pass", "refs": [123]})
    out = run_case(cases("demo")[0], catalog, m, "bound")
    assert out["verdict"] == "unknown" and not out["evidence_ok"]


def test_envelopes_and_privacy(tracing, catalog):
    sentinel = "sentinel-absent-from-span"
    q = Question(sentinel, "r17", "test_labels.test_casefold")
    model = Replay({"tool": "siblings"}, {"focus": "R1.3", "extra": sentinel})
    events = []
    out = investigate(catalog, q, model, sentinel, progress=events.append)
    tracing.flush()
    raw = inspect_local(tracing)
    assert sentinel.encode() not in raw and b"test_labels" not in raw
    assert b"catalog-full" not in raw and b"R1.3" not in raw
    assert [event["event"] for event in events] == ["bound", "routed"]
    packets = [json.loads(line) for line in raw.splitlines() if line]
    items = [s for p in packets for s in p.get("items", [])]
    assert len(items) == 5 and {s["trace_id"] for s in items} == {out["trace_id"]}
    (root,) = [s for s in items if s["is_segment"]]
    child = [s for s in items if not s["is_segment"]]
    assert {s["parent_span_id"] for s in child} == {root["span_id"]}
    assert all(set(s["attributes"]) <= SAFE for s in items)
    assert root["attributes"]["gw.decision"]["value"] == "missing"
    chats = [s["attributes"] for s in items if s["name"].startswith("chat ")]
    assert len(chats) == 2 and sum(c["gen_ai.usage.total_tokens"]["value"] for c in chats) == 28
    assert all(c["gen_ai.response.time_to_first_chunk"]["value"] == 0.0001 for c in chats)


def test_network_and_input_restrictions():
    with pytest.raises(ValueError):
        configure(dsn="https://public@o1.ingest.us.sentry.io/12")
    with pytest.raises(ValueError):
        configure(dsn="https://other.invalid", allow_fixture_upload=True)
    with pytest.raises(ValueError):
        start("chat", "test", **{"gw.unsafe": "secret"})
    with pytest.raises(ValueError):
        start("unlisted", "test")
    assert parse_answer("[]") == {}
    assert parse_answer("not an action") == {}
    assert parse_answer('```json\n{"tool":"test"}\n```') == {"tool": "test"}
    with pytest.raises(ValueError):
        request(None, None, None, variant="no_such_variant")
