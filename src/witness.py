"""Bind evidence to the caller's question before giving a row to the model."""

from __future__ import annotations

from dataclasses import dataclass

from reports import Catalog, Question, Row, Status


@dataclass(frozen=True)
class Witness:
    current: int
    previous: int
    hits: tuple[Row, ...]

    @classmethod
    def collect(cls, catalog: Catalog, q: Question) -> "Witness":
        current = sum(r["job"] == q.job and r["revision"] == q.revision for r in catalog.runs)
        previous = sum(r["job"] == q.job and r["revision"] != q.revision for r in catalog.runs)
        hits = tuple(
            r for r in catalog.rows if (r.job, r.revision, r.test) == (q.job, q.revision, q.test)
        )
        return cls(current, previous, hits)

    def display(self):
        return {
            "reports_at_requested_revision": self.current,
            "reports_at_other_revisions": self.previous,
            "exact_attempts": len(self.hits),
            "attempts": [[r.ref, r.state] for r in self.hits[:16]],
            "complete": len(self.hits) <= 16,
        }

    def verdict(self) -> Status:
        if not self.current:
            return "stale" if self.previous else "missing"
        if not self.hits:
            return "missing"
        states = {r.state for r in self.hits}
        if "unknown" in states or len(self.hits) > 16:
            return "unknown"
        if len(states) > 1:
            return "conflict"
        return self.hits[0].state

    def consistent(self, proposed, refs) -> bool:
        if proposed != self.verdict() or not isinstance(refs, list):
            return False
        if not all(isinstance(i, str) for i in refs):
            return False
        return sorted(refs) == sorted(x.ref for x in self.hits)


PROMPT = """You audit a named test in a CI job at one revision.
Choose a tool. Output ONE JSON object only. Use {"tool":"attempts"} to read only that test's attempts, or {"tool":"inventory"} to count reports for the requested job."""
REASON = """Read the scoped tool data. Never invent an attempt.
If reports_at_requested_revision is 0: stale when reports_at_other_revisions > 0, otherwise missing.
If current reports exist but exact_attempts is 0: missing.
Otherwise use the state of the exact attempt. If multiple states disagree, report conflict. If incomplete, say unknown.
Return one JSON object with verdict (pass, skipped, failed, stale, missing, conflict or unknown)
and refs (a list of every attempt ID as a string, empty if none).
Use {"tool":"attempts"} if you have only inventory."""
