"""Sentry SDK 3.x manual agent spans. Only the bundled lab can send synthetic events."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

import sentry_sdk
from sentry_sdk.transport import Transport

AGENT = "GreenWitness"
MODEL = "Qwen3-4B-Instruct-2507-4bit"
CORE = {
    "sentry.op",
    "sentry.origin",
    "sentry.segment.id",
    "sentry.segment.name",
    "sentry.segment.name.source",
    "sentry.environment",
    "sentry.release",
    "sentry.sdk.name",
    "sentry.sdk.version",
    "sentry.platform",
}
AI = {
    "gen_ai.operation.name",
    "gen_ai.agent.name",
    "gen_ai.provider.name",
    "gen_ai.request.model",
    "gen_ai.response.model",
    "gen_ai.tool.name",
    "gen_ai.usage.input_tokens",
    "gen_ai.usage.output_tokens",
    "gen_ai.usage.total_tokens",
    "gen_ai.conversation.id",
    "gen_ai.request.max_tokens",
    "gen_ai.request.temperature",
    "gen_ai.response.time_to_first_chunk",
}
GW = {
    "gw." + a
    for a in (
        "variant",
        "scenario",
        "expected",
        "decision",
        "correct",
        "step",
        "job",
        "matches",
        "target_in_page",
        "next_page",
        "scope",
        "evidence",
        "tools",
        "model_calls",
        "input_tokens",
        "output_tokens",
        "requested_revision",
        "observed_revision",
        "status",
        "guard",
        "tool_error",
        "proposal",
        "count",
        "job_hits",
        "deduplicated",
        "order",
        "backend",
        "argument_ok",
        "guarded",
        "dataset",
        "batch",
        "route",
        "correct_route",
        "correct_focus",
        "ref_present",
        "eligible",
        "reason",
        "false_green",
        "model_role",
        "valid_refs",
    )
}
SAFE = CORE | AI | GW


def trim(span: dict, hint: dict) -> dict:
    span["attributes"] = {k: v for k, v in span["attributes"].items() if k in SAFE}
    return span


class Capture(Transport):
    """A no-network transport used to inspect the exact SDK envelopes in tests."""

    def __init__(self, options):
        super().__init__(options)
        self.events = []

    def capture_envelope(self, envelope):
        self.events.append(envelope.serialize())


@dataclass
class Monitor:
    output: Any

    def flush(self):
        sentry_sdk.flush(timeout=15)


def configure(*, dsn: str | None = None, allow_fixture_upload=False):
    if dsn and not allow_fixture_upload:
        raise ValueError("Network tracing is off for arbitrary user reports")
    if dsn and not re.fullmatch(
        r"https://[A-Za-z0-9]+@o[0-9]+[.]ingest(?:[.](?:us|de))?[.]sentry[.]io/[0-9]+", dsn
    ):
        raise ValueError("Expected a Sentry project ingestion address")
    opts = dict(
        dsn=dsn or "https://offline@example.invalid/1",
        traces_sample_rate=1.0,
        server_name="fixture-runner",
        release="greenwitness@1.1",
        environment="lab",
        default_integrations=False,
        auto_enabling_integrations=False,
        auto_session_tracking=False,
        trace_propagation_targets=[],
        send_client_reports=False,
        enable_backpressure_handling=False,
        before_send=lambda event, hint: None,
        before_send_span=trim,
        attach_stacktrace=False,
    )
    if not dsn:
        opts["transport"] = Capture
    sentry_sdk.init(**opts)
    return Monitor(sentry_sdk.get_client().transport)


def start(operation: str, name: str, **fields):
    if operation not in {"invoke_agent", "chat", "execute_tool"}:
        raise ValueError("unsupported operation")
    attrs = {
        "sentry.op": "gen_ai." + operation,
        "gen_ai.operation.name": operation,
        "sentry.origin": "manual",
        "gen_ai.agent.name": AGENT,
    }
    attrs.update(fields)
    if not set(attrs) <= SAFE:
        raise ValueError("Unreviewed telemetry field")
    return sentry_sdk.start_span(name=f"{operation} {name}", attributes=attrs)


def inspect_local(monitor):
    raw = b"\n".join(monitor.output.events)
    if not raw or any(
        x in raw
        for x in (
            b"/Users/",
            b"@users.",
            b"@gmail.",
            b"@qq.",
            b"hostname",
            b"gw.unsafe",
            b"server.address",
            b"user.email",
        )
    ):
        raise ValueError("missing telemetry or unsafe metadata in test envelope")
    return raw
