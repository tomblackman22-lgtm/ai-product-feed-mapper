"""Cost ledger: every external charge is appended here, and docs/COSTS.md is rebuilt from it."""

from __future__ import annotations

import json
from datetime import UTC, datetime

from feedmapper.config import Settings


class BudgetExceeded(Exception):
    pass


# Prompt-cache multipliers on the input rate (5-minute cache): writes 1.25x, reads 0.1x.
CACHE_WRITE_X, CACHE_READ_X = 1.25, 0.10
# The Message Batches API charges half the standard rate on every kind of token.
BATCH_X = 0.5
# Server-side web search is billed per search: US$10 per 1,000. Web fetch has no per-use fee.
WEB_SEARCH_USD = 0.01


def cost_gbp(
    settings: Settings,
    model: str,
    input_tokens: int,
    output_tokens: int,
    cache_write_tokens: int = 0,
    cache_read_tokens: int = 0,
    batch: bool = False,
    web_searches: int = 0,
) -> float:
    p = settings.price(model)
    usd = (
        input_tokens * p["input"]
        + output_tokens * p["output"]
        + cache_write_tokens * p["input"] * CACHE_WRITE_X
        + cache_read_tokens * p["input"] * CACHE_READ_X
    ) / 1e6
    return (usd * (BATCH_X if batch else 1.0) + web_searches * WEB_SEARCH_USD) * settings.gbp_per_usd


def entries(settings: Settings) -> list[dict]:
    if not settings.ledger.exists():
        return []
    return [json.loads(line) for line in settings.ledger.read_text(encoding="utf-8").splitlines() if line.strip()]


def total_gbp(settings: Settings) -> float:
    return sum(e["cost_gbp"] for e in entries(settings))


def ensure_budget(settings: Settings, estimate_gbp: float) -> None:
    """Refuse a paid step if it could take total spend past the cap."""
    spent = total_gbp(settings)
    if spent + estimate_gbp > settings.cap_gbp:
        raise BudgetExceeded(
            f"spent £{spent:.2f}; this step could cost up to £{estimate_gbp:.2f}, "
            f"which would pass the £{settings.cap_gbp:.2f} cap. Ask the owner first."
        )


def record(
    settings: Settings,
    *,
    step: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    cache_write_tokens: int = 0,
    cache_read_tokens: int = 0,
    calls: int = 1,
    batch: bool = False,
    web_searches: int = 0,
    now: datetime | None = None,
) -> dict:
    p = settings.price(model)
    e = {
        "date": (now or datetime.now(UTC)).strftime("%Y-%m-%d"),
        "step": step,
        "model": model,
        "calls": calls,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cache_write_tokens": cache_write_tokens,
        "cache_read_tokens": cache_read_tokens,
        "usd_per_mtok": [p["input"], p["output"]],
        "gbp_per_usd": settings.gbp_per_usd,
        "batch": batch,
        "cost_gbp": round(
            cost_gbp(
                settings, model, input_tokens, output_tokens, cache_write_tokens, cache_read_tokens, batch, web_searches
            ),
            6,
        ),
    }
    if web_searches:
        e["web_searches"] = web_searches
    settings.ledger.parent.mkdir(parents=True, exist_ok=True)
    with settings.ledger.open("a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(e, sort_keys=True) + "\n")
    write_costs_doc(settings)
    return e


def write_costs_doc(settings: Settings) -> None:
    rows, running = [], 0.0
    for e in entries(settings):
        running += e["cost_gbp"]
        rows.append(
            f"| {e['date']} | {e['step']} | {e['model']} | {e['calls']} | "
            f"{e['input_tokens']:,} | {e['output_tokens']:,} | {e['cost_gbp']:.4f} | {running:.4f} |"
        )
    body = "\n".join(rows) if rows else "| – | no charges yet | – | 0 | 0 | 0 | 0.0000 | 0.0000 |"
    settings.costs_doc.parent.mkdir(parents=True, exist_ok=True)
    settings.costs_doc.write_text(
        "# Costs\n\n"
        "Generated from `results/costs.jsonl` by `feedmapper.ledger`; do not edit by hand.\n"
        f"Cap: £{settings.cap_gbp:.2f}. Conversion rate £{settings.gbp_per_usd} per US$ is an assumption.\n\n"
        "| Date | Step | Model | Calls | Input tokens | Output tokens | Cost (£) | Running total (£) |\n"
        "|---|---|---|---|---|---|---|---|\n" + body + "\n",
        encoding="utf-8",
        newline="\n",
    )
