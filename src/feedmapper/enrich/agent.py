"""The enrichment agent: one product record in, every wanted field out, each with a value, a confidence
and the page that states it. No network calls here; the caller passes the client.

Two variants, differing in one respect (rule E3):
- R (research): the model can search and read the synthetic web, then submits.
- N (no research): the same instructions and record, but only the submit tool. It shows what the
  model knows or guesses without looking anything up (hypothesis E4).

The agent sees the record and the pages, nothing else: this module imports nothing that knows the
truth (tests/test_enrich_agent.py checks).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from feedmapper.enrich.tools import SyntheticWeb
from feedmapper.schema import TargetSchema

VARIANTS = ("R", "N")
MAX_CALLS = 16  # model calls per product, nudges included
MAX_NUDGES = 2
MAX_TOKENS = 16000

INSTRUCTIONS = """\
You complete and correct product records for an online bike-parts shop.

You get one record: the product's name, brand and category, the details the record already has, and
the fields wanted. Details in the record may be missing, and some given details are wrong.

{research}

For every wanted field, give:
- value: the value for this exact product, in the format shown below; or an empty string "" when
  you cannot establish it, so a person checks it.
- confidence: your probability, from 0 to 1, that the value is exactly right.
- source: the id of the page that states the value, or "" if no page you read states it.

Formats: weight in grams, as "182 g"; country of origin as the country's full English name; a field
with listed allowed values takes one of them, spelt as listed.

When you have finished, call submit_enrichment once with every wanted field."""

RESEARCH = """\
Use search and fetch to find pages about the product. The manufacturer's own page is the most
reliable. Retailer pages often leave details out, word them differently or get them wrong. Some
products have a sibling with a nearly identical name or a part number one character different:
take values only from pages about this exact product. Check part numbers and barcodes against the
record where it has them, but remember those can be wrong too."""

KEEP_GIVEN = """\
If the record already has a value for a field and you find no page that confirms or contradicts
it, keep that value: return it unchanged, with a low confidence and an empty source, so a person
checks it. Return "" only when the record has no value and you cannot establish one."""

NO_RESEARCH = """\
You have no way to look anything up. Use only the record and what you already know. Do not invent
values: return "" for anything you cannot establish, and keep or correct given details only
where you are confident."""


@dataclass(frozen=True)
class Variant:
    key: str
    research: bool
    keep_given: bool = False  # D30: the one change tested by variant K


# R research, N no research, K research plus the keep-given rule (D30; one change from R).
VARIANT = {"R": Variant("R", True), "N": Variant("N", False), "K": Variant("K", True, keep_given=True)}


def system_prompt(variant: Variant) -> str:
    research = RESEARCH if variant.research else NO_RESEARCH
    if variant.keep_given:
        research += "\n\n" + KEEP_GIVEN
    return INSTRUCTIONS.format(research=research)


def allowed_values(schema: TargetSchema, fields: list[str]) -> dict[str, list[str]]:
    by_id = {f.id: f for f in schema.fields}
    return {f: list(by_id[f].values) for f in fields if f in by_id and by_id[f].values}


def user_message(record: dict, schema: TargetSchema) -> str:
    body = {
        "record": record["id"],
        "product": record["given"],
        "details_given": record["fields"],
        "fields_wanted": record["wanted"],
        "allowed_values": allowed_values(schema, record["wanted"]),
    }
    return "Enrich this product record.\n\n" + json.dumps(body, indent=1, ensure_ascii=False)


def submit_tool(record: dict) -> dict:
    entry = {
        "type": "object",
        "properties": {
            # Plain strings, "" for unknown: the API allows at most 16 union-typed parameters
            # in strict schemas and a record can want 14 fields (D29).
            "value": {"type": "string"},
            "confidence": {"type": "number"},
            "source": {"type": "string"},
        },
        "required": ["value", "confidence", "source"],
        "additionalProperties": False,
    }
    return {
        "name": "submit_enrichment",
        "description": "Submit the final value, confidence and source for every wanted field. Call once, at the end.",
        "strict": True,
        "input_schema": {
            "type": "object",
            "properties": {
                "fields": {
                    "type": "object",
                    "properties": {f: entry for f in record["wanted"]},
                    "required": list(record["wanted"]),
                    "additionalProperties": False,
                }
            },
            "required": ["fields"],
            "additionalProperties": False,
        },
    }


SEARCH_TOOL = {
    "name": "search",
    "description": "Search the web. Returns up to five results, each with a page id, url, title and snippet.",
    "input_schema": {
        "type": "object",
        "properties": {"query": {"type": "string"}},
        "required": ["query"],
        "additionalProperties": False,
    },
}

FETCH_TOOL = {
    "name": "fetch",
    "description": "Read one page in full, by the id a search result gave.",
    "input_schema": {
        "type": "object",
        "properties": {"page": {"type": "string"}},
        "required": ["page"],
        "additionalProperties": False,
    },
}


def tools_for(variant: Variant, record: dict) -> list[dict]:
    return ([SEARCH_TOOL, FETCH_TOOL] if variant.research else []) + [submit_tool(record)]


def request_params(variant: Variant, record: dict, messages: list, *, model: str, effort: str) -> dict:
    """One model call. Tool order and system text never change within a product, so caching holds."""
    return {
        "model": model,
        "max_tokens": MAX_TOKENS,
        "system": system_prompt(variant),
        "tools": tools_for(variant, record),
        "messages": messages,
        "output_config": {"effort": effort},
        "cache_control": {"type": "ephemeral"},
    }


@dataclass
class AgentResult:
    record: str
    variant: str
    status: str = "running"  # submitted, no_submit or error
    answer: dict | None = None
    calls: list[dict] = field(default_factory=list)  # usage and stop reason per model call
    tool_calls: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "record": self.record,
            "variant": self.variant,
            "status": self.status,
            "answer": self.answer,
            "calls": self.calls,
            "tool_calls": self.tool_calls,
        }


def _usage(u: Any) -> dict[str, int]:
    return {
        "input_tokens": u.input_tokens,
        "output_tokens": u.output_tokens,
        "cache_write_tokens": getattr(u, "cache_creation_input_tokens", 0) or 0,
        "cache_read_tokens": getattr(u, "cache_read_input_tokens", 0) or 0,
    }


def clean_answer(record: dict, submitted: dict) -> dict:
    """Keep only wanted fields; clamp confidence to 0..1; blank strings ("" means unknown) become null."""
    out = {}
    for f in record["wanted"]:
        a = submitted.get("fields", {}).get(f)
        if not isinstance(a, dict):
            continue
        v = a.get("value")
        v = v.strip() if isinstance(v, str) and v.strip() else None
        try:
            c = min(1.0, max(0.0, float(a.get("confidence", 0))))
        except (TypeError, ValueError):
            c = 0.0
        src = a.get("source") if isinstance(a.get("source"), str) and a.get("source") else None
        out[f] = {"value": v, "confidence": c, "source": src}
    return {"record": record["id"], "fields": out}


def run_agent(
    client: Any,
    variant: Variant,
    record: dict,
    schema: TargetSchema,
    web: SyntheticWeb | None,
    *,
    model: str,
    effort: str,
) -> AgentResult:
    """The agent loop for one record. Every assistant turn is sent back unchanged (thinking included)."""
    res = AgentResult(record["id"], variant.key)
    messages: list = [{"role": "user", "content": user_message(record, schema)}]
    nudges = 0
    while len(res.calls) < MAX_CALLS:
        msg = client.messages.create(**request_params(variant, record, messages, model=model, effort=effort))
        res.calls.append({"stop_reason": msg.stop_reason, "model": msg.model, "usage": _usage(msg.usage)})
        messages.append({"role": "assistant", "content": msg.content})
        uses = [b for b in msg.content if getattr(b, "type", "") == "tool_use"]
        submit = next((b for b in uses if b.name == "submit_enrichment"), None)
        if submit is not None:
            res.answer = clean_answer(record, submit.input)
            res.status = "submitted"
            return res
        if not uses:
            if nudges >= MAX_NUDGES:
                break
            nudges += 1
            messages.append({"role": "user", "content": "Please call submit_enrichment now, with every wanted field."})
            continue
        results = []
        for b in uses:
            res.tool_calls.append({"name": b.name, "input": b.input})
            if b.name == "search" and web is not None:
                out = web.search(str(b.input.get("query", "")))
            elif b.name == "fetch" and web is not None:
                out = web.fetch(str(b.input.get("page", "")))
            else:
                out = {"error": f"unknown tool {b.name}"}
            results.append({"type": "tool_result", "tool_use_id": b.id, "content": json.dumps(out, ensure_ascii=False)})
        messages.append({"role": "user", "content": results})
    res.status = "no_submit"
    return res
