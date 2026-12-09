"""The live demo (D24, D34): the same agent on a few real, publicly listed products, with real web search.

Unscored: there is no answer key for real products, so the demo page shows each value with the page it
came from, for a reader to check. Paid (tokens plus US$10 per 1,000 searches), so the owner runs it in
their own PowerShell window. Each product is saved as soon as it finishes; running again skips those.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import yaml

from feedmapper import ledger
from feedmapper.config import ROOT, Settings
from feedmapper.enrich.agent import (
    INSTRUCTIONS,
    MAX_NUDGES,
    MAX_TOKENS,
    _usage,
    allowed_values,
    clean_answer,
    submit_tool,
)
from feedmapper.enrich.world import CORE
from feedmapper.generator.products import CATEGORIES
from feedmapper.schema import TargetSchema

PRODUCTS = ROOT / "config" / "live_products.yaml"
LIVE_DIR = ROOT / "results" / "live"
MAX_CALLS = 10
SEARCHES, FETCHES = 5, 6  # per product, enforced by the API through max_uses

# Generous upper bound per product, used by the budget check: every call allowed, each re-reading a
# large context of search results, plus every search allowed.
UPPER_INPUT_TOKENS, UPPER_OUTPUT_TOKENS = 60_000, 4_000

LIVE_RESEARCH = """\
Use web_search and web_fetch to find pages about this exact product. The manufacturer's own page is
the most reliable; retailers often leave details out or get them wrong. Take values only from pages
about this exact product, not a similar model, size or year. The source must be the full URL of a page
you actually read or saw in the search results that states the value. Return "" rather than guess."""


def instructions() -> str:
    text = INSTRUCTIONS.format(research=LIVE_RESEARCH)
    return text.replace(
        '- source: the id of the page that states the value, or "" if no page you read states it.',
        '- source: the URL of the page that states the value, or "" if no page you read states it.',
    )


def load_products(path: Path = PRODUCTS) -> list[dict]:
    d = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if d.get("approved") is not True:
        raise SystemExit(f"{path.name}: the owner has not approved this product list yet (set approved: true).")
    out = []
    for p in d.get("products", []):
        if p["category"] not in CATEGORIES:
            raise ValueError(f"{p['name']}: category must be one of {sorted(CATEGORIES)}")
        out.append(p)
    return out


def slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def record_for(p: dict) -> dict:
    spec = CATEGORIES[p["category"]]
    return {
        "id": slug(p["name"]),
        "given": {"name": p["name"], "brand": p["brand"], "category": spec.noun},
        "fields": {},
        "wanted": list(CORE) + list(spec.attrs),
    }


def user_message(record: dict, schema: TargetSchema) -> str:
    body = {
        "product": record["given"],
        "fields_wanted": record["wanted"],
        "allowed_values": allowed_values(schema, record["wanted"]),
    }
    return "Find these details for this real product.\n\n" + json.dumps(body, indent=1, ensure_ascii=False)


def request_params(record: dict, messages: list, *, model: str, effort: str) -> dict:
    return {
        "model": model,
        "max_tokens": MAX_TOKENS,
        "system": instructions(),
        "tools": [
            {"type": "web_search_20260318", "name": "web_search", "max_uses": SEARCHES},
            {"type": "web_fetch_20260318", "name": "web_fetch", "max_uses": FETCHES},
            submit_tool(record),
        ],
        "messages": messages,
        "output_config": {"effort": effort},
        "cache_control": {"type": "ephemeral"},
    }


def _dump(block: Any) -> dict:
    return block.model_dump() if hasattr(block, "model_dump") else dict(block)


def _urls(obj: Any) -> set[str]:
    """Every URL in a server tool result block, wherever it sits."""
    found: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k == "url" and isinstance(v, str):
                found.add(v)
            else:
                found |= _urls(v)
    elif isinstance(obj, list):
        for v in obj:
            found |= _urls(v)
    return found


def run_one(client: Any, record: dict, schema: TargetSchema, *, model: str, effort: str) -> dict:
    messages: list = [{"role": "user", "content": user_message(record, schema)}]
    calls, steps, seen, searches, nudges = [], [], set(), 0, 0
    answer, status = None, "no_submit"
    while len(calls) < MAX_CALLS:
        msg = client.messages.create(**request_params(record, messages, model=model, effort=effort))
        u = _usage(msg.usage)
        stu = getattr(msg.usage, "server_tool_use", None)
        u["web_searches"] = int(getattr(stu, "web_search_requests", 0) or 0) if stu else 0
        searches += u["web_searches"]
        calls.append({"stop_reason": msg.stop_reason, "model": msg.model, "usage": u})
        messages.append({"role": "assistant", "content": msg.content})
        for b in msg.content:
            t = getattr(b, "type", "")
            if t == "server_tool_use":
                steps.append({"name": b.name, "input": dict(b.input)})
            elif t.endswith("_tool_result"):
                seen |= _urls(_dump(b))
        submit = next((b for b in msg.content if getattr(b, "type", "") == "tool_use"), None)
        if submit is not None and submit.name == "submit_enrichment":
            answer, status = clean_answer(record, submit.input), "submitted"
            break
        if msg.stop_reason == "pause_turn":
            continue  # the server resumes its own loop when the turn is sent back unchanged
        if nudges >= MAX_NUDGES:
            break
        nudges += 1
        messages.append({"role": "user", "content": "Please call submit_enrichment now, with every wanted field."})
    fields = {}
    for f, a in (answer or {}).get("fields", {}).items():
        fields[f] = {**a, "source_seen": bool(a["source"]) and a["source"] in seen}
    return {
        "record": record["id"],
        "status": status,
        "fields": fields,
        "steps": steps,
        "calls": calls,
        "searches": searches,
    }


def upper_bound_gbp(settings: Settings, model: str) -> float:
    return ledger.cost_gbp(
        settings, model, UPPER_INPUT_TOKENS * MAX_CALLS, UPPER_OUTPUT_TOKENS * MAX_CALLS, web_searches=SEARCHES
    )


def run(
    client: Any, settings: Settings, schema: TargetSchema, out: Path = LIVE_DIR, products: Path = PRODUCTS
) -> list[dict]:
    out.mkdir(parents=True, exist_ok=True)
    model, effort = settings.enrich_model, settings.enrich_effort
    done = []
    for p in load_products(products):
        rec = record_for(p)
        path = out / f"{rec['id']}.json"
        if path.exists():
            continue
        ledger.ensure_budget(settings, upper_bound_gbp(settings, model))
        r = run_one(client, rec, schema, model=model, effort=effort)
        tot = {k: sum(c["usage"][k] for c in r["calls"]) for k in r["calls"][0]["usage"]} if r["calls"] else {}
        e = ledger.record(
            settings,
            step=f"live demo: {p['name']}",
            model=model,
            input_tokens=tot.get("input_tokens", 0),
            output_tokens=tot.get("output_tokens", 0),
            cache_write_tokens=tot.get("cache_write_tokens", 0),
            cache_read_tokens=tot.get("cache_read_tokens", 0),
            calls=len(r["calls"]),
            web_searches=r["searches"],
        )
        saved = {
            "notice": "Real product, live web search, unscored. Check each value against its source.",
            "product": p["name"],
            "brand": p["brand"],
            "category": rec["given"]["category"],
            "date": datetime.now(UTC).strftime("%Y-%m-%d"),
            "model": model,
            "cost_gbp": e["cost_gbp"],
            **r,
        }
        path.write_text(json.dumps(saved, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        done.append(saved)
    return done
