"""Run a fixed trial, defaulting to a local in-memory Sentry transport."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from time import perf_counter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from cases import cases

from agent import request
from engine import LocalModel
from investigate import control, investigate
from reports import Catalog
from telemetry import configure, inspect_local

VARIANTS = ("browse", "staged", "explicit", "bound", "recover", "rules", "investigate")


def run_case(case, catalog, model, variant, **common):
    if variant == "rules":
        outcome = control(catalog, case.question)
        outcome.update(common)
    elif variant == "investigate":
        outcome = investigate(catalog, case.question, model, case.ask, evaluation=case, **common)
    else:
        outcome = request(
            catalog, case.question, model, variant=variant, expected=case.expected, **common
        )
    outcome.update(expected=case.expected, question=case.question.__dict__)
    return outcome


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", default=ROOT / "private/model", type=Path)
    parser.add_argument("--variant", choices=VARIANTS, default="investigate")
    parser.add_argument("--dataset", choices=["demo", "transfer"], default="demo")
    parser.add_argument("--batch", choices=["pilot", "evaluation", "workbench"], default="workbench")
    parser.add_argument("--order", choices=["normal", "reverse", "both"], default="normal")
    parser.add_argument("--scenario", nargs="+")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--dsn-file", type=Path)
    args = parser.parse_args()
    envelope = args.out.with_suffix(".envelopes")
    if args.out.exists() or envelope.exists() or args.out == envelope:
        parser.error("Choose a new file for each run")
    questions = cases(args.dataset)
    if args.scenario and set(args.scenario) - {r.name for r in questions}:
        parser.error("Unknown scenario for this data set")
    data = Catalog(ROOT / "artifacts" / args.dataset)
    model = mon = None
    if args.variant != "rules":
        before = perf_counter()
        model = LocalModel(args.model)
        model.complete([{"role": "user", "content": 'Reply in JSON: {"ok":true}'}])
        print("Model ready in", round(perf_counter() - before, 2), "seconds", flush=True)
        mon = configure(
            dsn=args.dsn_file.read_text().strip() if args.dsn_file else None,
            allow_fixture_upload=True,
        )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    with args.out.open("x", encoding="utf8") as output:
        for order in ["normal", "reverse"] if args.order == "both" else [args.order]:
            if order == "reverse":
                data.rows.reverse()
                data.runs.reverse()
            for case in questions:
                if args.scenario and case.name not in args.scenario:
                    continue
                result = run_case(
                    case,
                    data,
                    model,
                    args.variant,
                    scenario=case.name,
                    order=order,
                    dataset=args.dataset,
                    batch=args.batch,
                )
                output.write(json.dumps(result, ensure_ascii=False) + "\n")
                output.flush()
                print(
                    order,
                    case.name,
                    case.expected,
                    "=>",
                    result["verdict"],
                    result["prompt"] + result["completion"],
                    result["latency_ms"],
                    result.get("route", ""),
                    result.get("focus", ""),
                    result.get("focus_ok", ""),
                    flush=True,
                )
    if mon:
        mon.flush()
        if not args.dsn_file:
            raw = inspect_local(mon)
            with envelope.open("xb") as f:
                f.write(raw)
            print(len(raw), "bytes captured locally")
    print("completed")


if __name__ == "__main__":
    main()
