"""Preflight: one minimal paid model call proving the key, the model name and the cost log work.

How the key reaches the process: the Anthropic SDK reads ANTHROPIC_API_KEY from the
environment (see docs/DECISIONS.md, "API key"). Nothing here reads or prints the key.
"""

from __future__ import annotations

import os
from typing import Any

import anthropic

from feedmapper import ledger
from feedmapper.config import Settings

PROMPT = "Reply with the single word: ready"
ESTIMATE_GBP = 0.05  # generous upper bound for one tiny call, used for the budget check


def run(settings: Settings, client: Any | None = None) -> dict:
    if client is None:
        if not os.environ.get("ANTHROPIC_API_KEY"):
            raise SystemExit(
                "preflight: ANTHROPIC_API_KEY is not set in this process. In the cloud environment it is "
                "an environment variable loaded when a session starts; on Windows set it as a user "
                "environment variable (see docs/DECISIONS.md, 'API key')."
            )
        client = anthropic.Anthropic()
    ledger.ensure_budget(settings, ESTIMATE_GBP)
    try:
        resp = client.messages.create(
            model=settings.model,
            max_tokens=256,
            output_config={"effort": "low"},
            messages=[{"role": "user", "content": PROMPT}],
        )
    except anthropic.AuthenticationError as e:
        raise SystemExit("preflight: the API rejected the key (authentication error).") from e
    except anthropic.NotFoundError as e:
        raise SystemExit(f"preflight: model {settings.model!r} not found; check config/settings.yaml.") from e
    u = resp.usage
    entry = ledger.record(
        settings,
        step="preflight",
        model=resp.model,
        input_tokens=u.input_tokens,
        output_tokens=u.output_tokens,
        cache_write_tokens=u.cache_creation_input_tokens or 0,
        cache_read_tokens=u.cache_read_input_tokens or 0,
    )
    text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text").strip()
    return {
        "ok": resp.stop_reason in {"end_turn", "max_tokens"},
        "model": resp.model,
        "stop_reason": resp.stop_reason,
        "reply": text[:40],
        "cost_gbp": entry["cost_gbp"],
        "total_gbp": ledger.total_gbp(settings),
    }
