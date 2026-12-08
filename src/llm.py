"""
src/llm.py - the ONE place in this project that talks to an LLM.

Every other file calls `chat(...)` from here. That gives us three wins:
  1. Switching models is one argument (handy for the 3-model comparison).
  2. Cost and latency are measured in one place (needed for evaluate.py).
  3. JSON parsing / error handling is written once.

OpenRouter speaks the same API as OpenAI, so we use the official `openai`
package and just point it at OpenRouter's URL.
"""

from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from typing import Any

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()  # reads .env in the project folder into environment variables

OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_MODEL = os.getenv("DEFAULT_MODEL", "openai/gpt-4o-mini")

_client: OpenAI | None = None


def get_client() -> OpenAI:
    """Create the API client once and reuse it."""
    global _client
    if _client is None:
        api_key = os.getenv("OPENROUTER_API_KEY")
        if not api_key or "your-key-here" in api_key:
            raise RuntimeError(
                "OPENROUTER_API_KEY is missing. Copy .env.example to .env and "
                "paste your key from https://openrouter.ai/keys"
            )
        _client = OpenAI(
            base_url=OPENROUTER_BASE_URL,
            api_key=api_key,
            timeout=60,
            max_retries=2,
            default_headers={"X-Title": "AI Incident Triage Copilot"},
        )
    return _client


@dataclass
class LLMResult:
    """Everything we want to know about one model call."""

    text: str                      # raw text the model returned
    model: str                     # model that answered
    latency_s: float               # wall-clock seconds for the call
    prompt_tokens: int = 0
    completion_tokens: int = 0
    cost_usd: float | None = None  # OpenRouter reports this per call
    data: Any = field(default=None)  # parsed JSON (only when json_mode=True)


def parse_json(text: str) -> Any:
    """Turn model output into a Python dict, even if it wrapped it in ```json fences."""
    text = text.strip()
    fenced = re.search(r"```(?:json)?\s*(.*?)```", text, re.DOTALL)
    if fenced:
        text = fenced.group(1).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Last resort: grab the first {...} block in the text.
        start, end = text.find("{"), text.rfind("}")
        if start != -1 and end > start:
            return json.loads(text[start : end + 1])
        raise


def chat(
    messages: list[dict] | str,
    model: str | None = None,
    json_mode: bool = False,
    temperature: float = 0.0,
    max_tokens: int = 4000,
) -> LLMResult:
    """
    Send messages to a model and return an LLMResult.

    messages    : list of {"role": ..., "content": ...} dicts, or a plain string
                  (treated as a single user message).
    model       : OpenRouter model id, e.g. "openai/gpt-4o-mini".
    json_mode   : ask for JSON and parse it into result.data.
    temperature : 0 = as repeatable as possible (what we want for evaluation).
    """
    if isinstance(messages, str):
        messages = [{"role": "user", "content": messages}]
    model = model or DEFAULT_MODEL

    kwargs: dict[str, Any] = dict(
        model=model,
        messages=messages,
        temperature=temperature,
        max_tokens=max_tokens,
        extra_body={
            # Ask OpenRouter to include the dollar cost in the response.
            "usage": {"include": True},
            # "Reasoning" models think before answering; keep that short so
            # the actual answer fits. Non-reasoning models ignore this.
            "reasoning": {"effort": "low"},
        },
    )
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    start = time.perf_counter()
    response = get_client().chat.completions.create(**kwargs)
    latency = time.perf_counter() - start

    text = response.choices[0].message.content or ""
    if not text.strip():
        finish = response.choices[0].finish_reason
        hint = (
            " The model used all its tokens thinking; raise max_tokens or try another model."
            if finish == "length"
            else ""
        )
        raise RuntimeError(f"{model} returned an empty answer (finish_reason={finish}).{hint}")
    usage = response.usage
    result = LLMResult(
        text=text,
        model=response.model or model,
        latency_s=round(latency, 3),
        prompt_tokens=getattr(usage, "prompt_tokens", 0) or 0,
        completion_tokens=getattr(usage, "completion_tokens", 0) or 0,
        cost_usd=getattr(usage, "cost", None),
    )
    if json_mode:
        result.data = parse_json(text)
    return result
