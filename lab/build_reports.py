"""Create only our synthetic, reproducible reports. No shell or repository commands."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
# Job and revision names are fixture metadata, not attestations of an external CI run.
JOBS = [
    ("catalog-full", "full", "r17", ""),
    ("catalog-min", "minimal", "r17", ""),
    ("catalog-compat", "strict", "r17", ""),
    ("catalog-prior", "full", "r16", ""),
    ("catalog-smoke", "full", "r17", "exact or spaces"),
    ("catalog-retry", "strict", "r17", "casefold"),
    ("catalog-retry", "full", "r17", "casefold"),
    ("catalog-shard", "full", "r17", "Blue or spaces"),
]


CALENDAR = [
    ("linux-x64", "full", "b112", ""),
    ("linux-x64", "compact", "b113", ""),
    ("linux-arm", "partial", "b113", ""),
    ("windows-11", "full", "b112", ""),
    ("docs", "full", "b113", "year_end"),
    ("macos-14", "full", "b113", ""),
    ("macos-14", "compact", "b113", "february"),
    ("macos-14", "full", "b113", "2000"),
    ("wasm", "compact", "b113", "february"),
    ("wasm", "compact", "b113", "2028"),
    ("release-2", "full", "b113", "not NZ"),
    ("release-2", "full", "b113", "year_end"),
]


def build(dest: Path, *, calendar=False):
    dest.mkdir(parents=True, exist_ok=True)
    work = HERE / "work" / ("calendar" if calendar else "labels")
    work.mkdir(parents=True, exist_ok=True)
    module = "test_calendar.py" if calendar else "test_labels.py"
    shutil.copyfile(HERE / ("calendar_fixture.py" if calendar else "fixture.py"), work / module)
    status = []
    manifest = []
    for number, (job, mode, revision, subset) in enumerate(CALENDAR if calendar else JOBS, 1):
        name = f"run-{number}.xml"
        cmd = [
            sys.executable,
            "-m",
            "pytest",
            "--rootdir=.",
            module,
            "-q",
            "--junitxml=out.xml",
            "--disable-warnings",
            "-p",
            "no:cacheprovider",
        ]
        if subset:
            cmd += ["-k", subset]
        env = {k: v for k, v in os.environ.items() if k in ("HOME", "PATH", "TMPDIR", "SYSTEMROOT")}
        env.update(
            GW_FIXTURE_MODE=mode, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", PYTHONDONTWRITEBYTECODE="1"
        )
        r = subprocess.run(cmd, cwd=work, env=env, capture_output=True, timeout=25)
        if r.returncode != (1 if mode in ("strict", "compact") else 0):
            raise RuntimeError(r.stdout.decode(errors="replace")[-410:])
        doc = ET.parse(work / "out.xml")
        # Only structural evidence is publishable. Drop paths, output & machine identifiers.
        for e in doc.iter():
            for k in ("hostname", "timestamp", "time", "file", "line"):
                e.attrib.pop(k, None)
            if e.tag in ("failure", "error", "skipped", "system-out", "system-err"):
                e.text = None
                e.attrib.clear()
        doc.write(dest / name, encoding="utf-8", xml_declaration=True)
        entry = dict(job=job, report=name, revision=revision)
        manifest.append(entry)
        attrs = doc.find("testsuite").attrib
        line = f"{name} {job} {revision} total {attrs['tests']} skip {attrs['skipped']} failures {attrs['failures']} exit {r.returncode}"
        print(line)
        status.append(line)
    (dest / "cases.txt").write_text("\n".join(status) + "\n")
    (dest / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    build(HERE.parent / "artifacts" / "demo")
    build(HERE.parent / "artifacts" / "transfer", calendar=True)
