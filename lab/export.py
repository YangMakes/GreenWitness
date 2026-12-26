"""Check the public, synthetic evaluation record and build a static website payload."""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from io import StringIO
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cases import cases

from investigate import candidates
from reports import Catalog
from witness import Witness

SERIES = {
    "demo": ("browse", "staged", "explicit", "bound", "recover", "investigate", "rules"),
    "transfer": ("explicit", "bound", "investigate", "rules"),
}


def summary(variant, records):
    return dict(
        variant=variant,
        n=len(records),
        correct=sum(d["verdict"] == d["expected"] for d in records),
        false_pass=sum(d["verdict"] == "pass" and d["expected"] != "pass" for d in records),
        abstain=sum(d["verdict"] == "unknown" for d in records),
        evidence=sum(d.get("evidence_ok", True) for d in records),
        model_calls=sum(d["model_calls"] for d in records),
        tools=sum(d["tools"] for d in records),
        input=sum(d["prompt"] for d in records),
        output=sum(d["completion"] for d in records),
        tokens=sum(d["prompt"] + d["completion"] for d in records),
        median_ms=round(median(d["latency_ms"] for d in records), 5),
        route=sum(d.get("route_ok", False) for d in records) if variant == "investigate" else None,
        focus=sum(d.get("focus_ok", False) for d in records) if variant == "investigate" else None,
    )


def check_group(dataset, variant, records, catalog, seen):
    keys = {(r["scenario"], r["order"]) for r in records}
    gold = {c.name: c for c in cases(dataset)}
    assert len(keys) == len(records) == 24
    assert keys == {(n, o) for n in gold for o in ["normal", "reverse"]}
    for d in records:
        c = gold[d["scenario"]]
        assert d["question"] == c.question.__dict__ and d["expected"] == c.expected
        assert d["variant"] == variant and d["dataset"] == dataset
        assert len(d.get("steps", [])) == d["model_calls"]
        assert d["prompt"] == sum(s["input"] for s in d.get("steps", []))
        assert d["completion"] == sum(s["output"] for s in d.get("steps", []))
        assert d["latency_ms"] >= 0
        if variant != "rules":
            key = d["trace_id"]
            assert re.fullmatch(r"[a-f0-9]{12}", key) and key not in seen
            seen.add(key)
        proof = Witness.collect(catalog, c.question)
        assert c.expected == proof.verdict()
        assert proof.consistent(d["verdict"], d["refs"]) == d.get("evidence_ok", True)
        if variant != "investigate":
            continue
        assert d["followup"] == c.ask
        actual = {r.ref for r in candidates(catalog, c.question, d["route"])} if d["route"] else set()
        assert d["focus"] is None or d["focus"] in actual
        assert (d["route"] == c.route) == d["route_ok"]
        wanted = {
            r.ref for r in candidates(catalog, c.question, c.route) if c.target in (None, r.state)
        }
        assert set(d["possible_refs"]) == wanted
        assert (
            d["route_ok"]
            and (d["focus"] in wanted if wanted else d["focus"] is None)
            and not d.get("focus_rejected")
        ) == d["focus_ok"]


def assemble(source, external=None):
    data = {}
    seen = set()
    metrics = StringIO()
    table = csv.writer(metrics, lineterminator="\n")
    header = False
    for dataset, variants in SERIES.items():
        catalog = Catalog(ROOT / "artifacts" / dataset)
        group = {
            "rows": [r.view() for r in catalog.rows],
            "reports": catalog.runs,
            "cases": [c.name for c in cases(dataset)],
            "metrics": [],
            "runs": {},
        }
        for variant in variants:
            stem = f"{dataset}-{variant}"
            if external is None:
                path = source / f"{stem}.jsonl"
                runs = list(map(json.loads, path.read_text().splitlines()))
                for r in runs:
                    if "trace_id" in r:
                        r["trace_id"] = r["trace_id"][:12]
            else:
                runs = external[dataset]["runs"][variant]
            check_group(dataset, variant, runs, catalog, seen)
            group["runs"][variant] = runs
            metric = summary(variant, runs)
            group["metrics"].append(metric)
            if not header:
                table.writerow(["dataset", *metric])
                header = True
            table.writerow([dataset, *metric.values()])
        data[dataset] = group
    string = json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n"
    if any(
        token in string
        for token in ["/Users/", "ingest.", "https://", "@", "PRIVATE KEY", "sentry.io", "@gmail"]
    ):
        raise ValueError("Unexpected private information or link")
    return string, metrics.getvalue()


def main():
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled.")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify", action="store_true", help="check the copy on the published site")
    parser.add_argument("--source", type=Path, default=ROOT / "artifacts/runs")
    parser.add_argument("--target", type=Path, default=ROOT / "docs")
    opts = parser.parse_args()
    payload = opts.target / "trials.json"
    summary_file = opts.target / "metrics.csv"
    source = json.loads(payload.read_text()) if opts.verify else None
    text, results = assemble(opts.source, source)
    if opts.verify:
        assert text == payload.read_text()
        assert results == summary_file.read_text()
    else:
        opts.target.mkdir(parents=True, exist_ok=True)
        payload.write_text(text, encoding="utf8")
        summary_file.write_text(results, encoding="utf8")
    print(results, end="")


if __name__ == "__main__":
    main()
