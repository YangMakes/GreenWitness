"""Small local chat adapter. Inputs, outputs and XML never go to Sentry."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

from telemetry import MODEL, start


@dataclass
class Turn:
    text: str
    input_tokens: int
    output_tokens: int
    ttft_ms: float
    latency_ms: float


class LocalModel:
    def __init__(self, path: Path):
        os.environ["HF_HUB_OFFLINE"] = "1"
        from mlx_lm import load

        self.model, self.tokenizer = load(str(path.resolve()))

    def complete(self, messages):
        from mlx_lm import stream_generate
        from mlx_lm.sample_utils import make_sampler

        before = perf_counter()
        ids = self.tokenizer.apply_chat_template(messages, add_generation_prompt=True, tokenize=True)
        if len(ids) > 5000:
            raise ValueError("Agent context limit exceeded")
        first = None
        text = ""
        for out in stream_generate(
            self.model, self.tokenizer, prompt=ids, max_tokens=88, sampler=make_sampler(temp=0.0)
        ):
            if first is None:
                first = perf_counter()
            text += out.text
        return Turn(
            text,
            out.prompt_tokens,
            out.generation_tokens,
            1000 * (first - before),
            1000 * (perf_counter() - before),
        )


def call(model, messages, step, common):
    attrs = {
        "gen_ai.request.model": MODEL,
        "gen_ai.response.model": MODEL,
        "gen_ai.provider.name": "mlx",
        "gen_ai.request.temperature": 0.0,
        "gen_ai.request.max_tokens": 88,
        "gw.step": step,
        **common,
    }
    with start("chat", MODEL, **attrs) as span:
        response = model.complete(messages)
        span.set_attributes(
            {
                "gen_ai.usage.input_tokens": response.input_tokens,
                "gen_ai.usage.output_tokens": response.output_tokens,
                "gen_ai.usage.total_tokens": response.input_tokens + response.output_tokens,
                "gen_ai.response.time_to_first_chunk": response.ttft_ms / 1000,
            }
        )
    return response
