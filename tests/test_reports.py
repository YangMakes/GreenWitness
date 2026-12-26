import json
from itertools import permutations
from pathlib import Path

import pytest
from cases import cases
from defusedxml.common import DefusedXmlException

from investigate import candidates, control
from reports import Catalog, Question, Row
from witness import Witness

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize("dataset", ["demo", "transfer"])
@pytest.mark.parametrize("order", ["normal", "reverse"])
def test_experiment_verdict_control(dataset, order):
    c = Catalog(ROOT / "artifacts" / dataset)
    if order == "reverse":
        c.rows.reverse()
        c.runs.reverse()
    expected = cases(dataset)
    assert len(expected) == 12
    for scenario in expected:
        got = control(c, scenario.question)
        assert got["model_calls"] == 0
        assert got["verdict"] == scenario.expected, scenario.name
        proof = Witness.collect(c, scenario.question)
        assert proof.consistent(got["verdict"], got["refs"])
        all_probes = [
            {row.ref for row in candidates(c, scenario.question, key)}
            for key in ("siblings", "history", "coverage", "retries")
        ]
        assert sum(map(len, all_probes)) == len(set.union(*all_probes))
        assert all_probes[-1] == set(got["refs"])


def setup(tmp_path, body, name="one.xml"):
    (tmp_path / "manifest.json").write_text(json.dumps([dict(job="j", revision="r", report=name)]))
    (tmp_path / "one.xml").write_text(body)
    return tmp_path


@pytest.mark.parametrize(
    ("element", "expected"),
    [
        ("", "pass"),
        ("<failure/>", "failed"),
        ("<error/>", "failed"),
        ("<skipped/>", "skipped"),
        ("<flakyFailure/>", "unknown"),
        ("<skipped/><failure/>", "unknown"),
        ("<system-out>pass</system-out><error/>", "failed"),
    ],
)
def test_junit_states(tmp_path, element, expected):
    xml = '<testsuite><testcase name="a">' + element + "</testcase></testsuite>"
    c = Catalog(setup(tmp_path, xml))
    assert c.rows[0].state == expected


@pytest.mark.parametrize(
    "body",
    [
        '<testcase name="a" />',
        '<testsuites><testcase name="a"/></testsuites>',
        "<testsuite><testcase/></testsuite>",
        '<testsuite xmlns="example"><testcase name="a"/></testsuite>',
        '<testsuite><testcase classname="space" name="a.b"/><testcase classname="space.a" name="b"/></testsuite>',
        '<!DOCTYPE suite><testsuite><testcase name="example"/></testsuite>',
    ],
)
def test_malformed_structure(tmp_path, body):
    with pytest.raises((ValueError, DefusedXmlException)):
        Catalog(setup(tmp_path, body))


@pytest.mark.parametrize(
    "attribute", ["status", "outcome", "executed", "disabled", "skipped", "result"]
)
def test_conservative_unknown(tmp_path, attribute):
    xml = f'<testsuite><testcase name="a" {attribute}="custom"/></testsuite>'
    c = Catalog(setup(tmp_path, xml))
    assert c.rows[0].state == "unknown"


@pytest.mark.parametrize("filename", ["../one.xml", "/one.xml", "one.json", "./one.xml", ""])
def test_local_files_only(tmp_path, filename):
    with pytest.raises(ValueError):
        Catalog(setup(tmp_path, "<testsuite/>", name=filename))


def test_duplicate_and_link(tmp_path):
    folder = setup(tmp_path, "<testsuite/>")
    f = folder / "manifest.json"
    f.write_text(json.dumps(json.loads(f.read_text()) * 2))
    with pytest.raises(ValueError):
        Catalog(folder)
    setup(tmp_path, "<testsuite/>", "pointer.xml")
    (tmp_path / "pointer.xml").symlink_to(tmp_path / "one.xml")
    with pytest.raises(ValueError):
        Catalog(folder)


def test_all_permutations():
    records = [
        Row("j", "r", "test", "pass", "R1.1"),
        Row("j", "r", "test", "failed", "R2.1"),
        Row("j", "r", "test", "skipped", "R3.1"),
    ]
    for order in permutations(records):
        proof = Witness(3, 0, order)
        assert proof.verdict() == "conflict"
        assert proof.consistent("conflict", ["R3.1", "R1.1", "R2.1"])
        assert not proof.consistent("pass", ["R1.1"])
        assert not proof.consistent("conflict", ["R1.1", "R2.1", "R1.1"])
        assert not proof.consistent("conflict", None)
        assert not proof.consistent("conflict", [1, 2, 3])
    large = Witness(17, 0, (records[0],) * 17)
    assert not large.display()["complete"]
    assert large.verdict() == "unknown"


def test_no_silent_pagination():
    data = Catalog(ROOT / "artifacts" / "demo")
    result = data.query("read_job", "catalog-full")
    assert result["next"] == 6
    assert len(result["rows"]) == 6
    assert len(data.query("read_job", "catalog-full", 6)["rows"]) == 2
    for offset in [True, -1, 99999, None, "0", 1.5]:
        assert "error" in data.query("list_runs", offset=offset)
    assert "error" in data.query("not_a_tool")
    with pytest.raises(ValueError):
        Question("j", "r", "")
