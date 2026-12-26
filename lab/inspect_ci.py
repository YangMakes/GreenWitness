"""Check JUnit evidence from a trusted local directory. No network transport."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from engine import LocalModel
from investigate import control, investigate
from reports import Catalog, Question
from telemetry import configure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--job", required=True)
    parser.add_argument("--revision", required=True)
    parser.add_argument("--test", required=True)
    parser.add_argument("--ask", help="Optional follow-up. Requires the local MLX model.")
    parser.add_argument("--model", default=ROOT / "private/model", type=Path)
    parser.add_argument("--details", action="store_true", help="Include model steps in local output")
    opts = parser.parse_args()
    question = Question(opts.job, opts.revision, opts.test)
    data = Catalog(opts.folder)
    truth = control(data, question)
    answer = dict(target=question.__dict__, verdict=truth["verdict"], refs=truth["refs"])
    if opts.ask:
        try:
            monitor = configure()
            model = LocalModel(opts.model)
            result = investigate(data, question, model, opts.ask)
            monitor.flush()
            if result["verdict"] != truth["verdict"] or result["refs"] != truth["refs"]:
                raise RuntimeError("Target changed")
            row = next((r.view() for r in data.rows if r.ref == result["focus"]), None)
            answer.update(
                advisory_search=result["route"],
                suggested_row=row,
                partial=result["steps"][0].get("matches", 0) > 16,
            )
            if opts.details:
                answer["steps"] = result["steps"]
        except (ImportError, RuntimeError, OSError, ValueError) as exc:
            answer["advisory_error"] = type(exc).__name__
    print(json.dumps(answer, indent=2, ensure_ascii=False))
    return 0 if truth["verdict"] == "pass" else 1


if __name__ == "__main__":
    sys.exit(main())
