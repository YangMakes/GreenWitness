"""Read-only JUnit catalog. The manifest, not a model tool argument, defines the inputs."""

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from defusedxml import ElementTree as XML

Status = Literal["pass", "failed", "skipped", "conflict", "stale", "missing", "unknown"]
DECISIONS = ("pass", "failed", "skipped", "conflict", "stale", "missing", "unknown")


@dataclass(frozen=True)
class Question:
    job: str
    revision: str
    test: str

    def __post_init__(self):
        for part in (self.job, self.revision, self.test):
            label(part)

    def ask(self) -> str:
        return f"Test {self.test}, job {self.job}, revision {self.revision}. What is the execution verdict?"


@dataclass(frozen=True)
class Row:
    job: str
    revision: str
    test: str
    state: Status
    ref: str
    identity: tuple[str, str] | None = None

    def view(self):
        return [self.ref, self.job, self.revision, self.test, self.state]


def label(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 220 or not value.isprintable():
        raise ValueError("Invalid or overlong identifier")
    return value


def bounded(folder: Path, name: str, max_length=4_000_000):
    path = folder / label(name)
    if path.is_symlink() or path.resolve().parent != folder or not path.is_file():
        raise ValueError("Expected a report in the manifest directory")
    with path.open("rb") as f:
        data = f.read(max_length + 1)
    if len(data) > max_length:
        raise ValueError("Report is too large")
    return data


def parse(data: bytes, job: str, revision: str, number: int):
    doc = XML.fromstring(data, forbid_dtd=True)
    if doc.tag not in {"testsuite", "testsuites"}:
        raise ValueError("Expected a JUnit testsuite or testsuites")
    if any(not isinstance(x.tag, str) or "}" in x.tag for x in doc.iter()):
        raise ValueError("Namespaced JUnit is not supported")
    if any(x.find("testcase") is not None and x.tag != "testsuite" for x in doc.iter()):
        raise ValueError("Test cases must be direct children of a testsuite")
    for i, item in enumerate(doc.iter("testcase"), 1):
        # Dotted identifier uses JUnit's actual classname, not a path guessed from it.
        cls = item.get("classname", "")
        if cls:
            label(cls)
        key = label((cls + "." if cls else "") + label(item.get("name")))
        tags = {e.tag for e in item}
        state: Status = "pass"
        if tags & {"failure", "error"} and "skipped" in tags:
            state = "unknown"
        elif tags & {"failure", "error"}:
            state = "failed"
        elif "skipped" in tags:
            state = "skipped"
        elif tags - {"system-out", "system-err", "properties"} or any(
            k in item.attrib
            for k in ("status", "result", "disabled", "skipped", "outcome", "executed")
        ):
            state = "unknown"
        yield Row(job, revision, key, state, f"R{number}.{i}", (cls, item.get("name")))


class Catalog:
    def __init__(self, folder: Path):
        folder = folder.resolve()
        manifest = json.loads(bounded(folder, "manifest.json", max_length=1_000_000))
        if not isinstance(manifest, list) or not 1 <= len(manifest) <= 150:
            raise ValueError("Manifest must contain 1 to 150 reports")
        self.runs = []
        self.rows = []
        total = 0
        seen = set()
        identities = {}
        for n, spec in enumerate(manifest, 1):
            if not isinstance(spec, dict) or set(spec) != {"job", "revision", "report"}:
                raise ValueError("A report needs job, revision and report fields")
            job = label(spec["job"])
            rev = label(spec["revision"])
            filename = label(spec["report"])
            if Path(filename).name != filename or not filename.endswith(".xml") or filename in seen:
                raise ValueError("Use distinct local XML filenames")
            seen.add(filename)
            raw = bounded(folder, filename)
            total += len(raw)
            if total > 16_000_000:
                raise ValueError("Catalog too large")
            rows = list(parse(raw, job, rev, n))
            for row in rows:
                if identities.setdefault(row.test, row.identity) != row.identity:
                    raise ValueError("Ambiguous dotted JUnit identifier")
            self.runs.append(
                dict(
                    ref=f"R{n}",
                    job=job,
                    revision=rev,
                    tests=len(rows),
                    skipped=sum(r.state == "skipped" for r in rows),
                    failed=sum(r.state == "failed" for r in rows),
                )
            )
            self.rows.extend(rows)
            if len(self.rows) > 100_000:
                raise ValueError("Too many cases")

    def query(self, tool, value="", offset=0):
        if tool == "list_runs":
            hits = self.runs
        elif tool == "find_test":
            hits = [r.view() for r in self.rows if r.test == value]
        elif tool == "read_job":
            hits = [r.view() for r in self.rows if r.job == value]
        else:
            return {"error": "Unsupported tool"}
        if type(offset) is not int or offset < 0 or offset > len(hits):
            return {"error": "Invalid offset"}
        limit = 6
        return {
            "total": len(hits),
            "rows": hits[offset : offset + limit],
            "next": offset + limit if len(hits) > offset + limit else None,
        }
