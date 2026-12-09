"""The AI mapper: builds the model request for one feed and parses the reply. No network calls here.

Three variants, each differing from the one before in one respect (brief, section H):
- A: the model sees the supplier column names only.
- B: adds up to five sample values from each column.
- C: adds the target fields' descriptions.

The instructions are the same in all three. They state the task and the house conventions a
person doing this job would be given (docs/DATA.md, section 3, "Conventions"). They never include
the gold files or the table of accepted alternatives.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from feedmapper.feeds import Feed
from feedmapper.mappers.base import ColumnMapping, FeedMapping
from feedmapper.schema import TargetSchema

VARIANTS = ("A", "B", "C")
SAMPLES_PER_COLUMN = 5

INSTRUCTIONS = """\
You map a supplier's product feed onto a marketplace's product schema.

For every supplier column, return the set of target fields that the column's values should fill:
- One target when the column holds one field.
- Several targets when one column holds several fields, e.g. dimensions "LxWxH" fill depth, width
  and height.
- An empty set ("no match") when no target field fits. Supplier-internal data, such as bin
  locations, buyer notes, trade or cost prices, margins, pack and carton quantities, tax rates and
  update dates, has no target.
- When one field is split over several columns (a weight and its unit, two description lines),
  map each column to that field.

House conventions:
- The supplier's own product code is `sku`; the manufacturer's part number is `mpn`.
- `price` is the consumer selling price including VAT. Trade, cost and dealer prices have no target.
- A length maps to `depth`.

For each column also give:
- confidence: your probability, from 0 to 1, that your set of targets is exactly right.
- reason: one short line saying why.

Answer for every column, using each column name exactly as given, once."""


@dataclass(frozen=True)
class Variant:
    key: str
    samples: bool
    descriptions: bool


VARIANT = {
    "A": Variant("A", samples=False, descriptions=False),
    "B": Variant("B", samples=True, descriptions=False),
    "C": Variant("C", samples=True, descriptions=True),
}


def target_list(schema: TargetSchema, variant: Variant) -> str:
    lines = ["Target fields (id: label):" if not variant.descriptions else "Target fields (id: label: description):"]
    for f in schema.fields:
        line = f"- {f.id}: {f.label}"
        if variant.descriptions:
            line += f": {' '.join(f.description.split())}"
        lines.append(line)
    return "\n".join(lines)


def system_prompt(schema: TargetSchema, variant: Variant) -> str:
    return INSTRUCTIONS + "\n\n" + target_list(schema, variant)


def user_message(feed: Feed, variant: Variant, columns: tuple[str, ...] | None = None) -> str:
    cols = columns or feed.columns
    if not variant.samples:
        return "Supplier columns:\n" + "\n".join(f"- {c}" for c in cols)
    lines = [f"Supplier columns, each with up to {SAMPLES_PER_COLUMN} sample values:"]
    for c in cols:
        lines.append(f"- {c}: {json.dumps(feed.samples(c, SAMPLES_PER_COLUMN), ensure_ascii=False)}")
    return "\n".join(lines)


def output_schema(schema: TargetSchema, columns: tuple[str, ...]) -> dict:
    """JSON schema for the reply. Enums keep column names and target ids exact."""
    return {
        "type": "object",
        "properties": {
            "mappings": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "column": {"type": "string", "enum": list(columns)},
                        "targets": {"type": "array", "items": {"type": "string", "enum": list(schema.ids)}},
                        "confidence": {"type": "number"},
                        "reason": {"type": "string"},
                    },
                    "required": ["column", "targets", "confidence", "reason"],
                    "additionalProperties": False,
                },
            }
        },
        "required": ["mappings"],
        "additionalProperties": False,
    }


def request_params(
    feed: Feed,
    schema: TargetSchema,
    variant: Variant,
    *,
    model: str,
    effort: str,
    max_tokens: int,
    columns: tuple[str, ...] | None = None,
) -> dict:
    """The Messages API parameters for one feed. The system prompt is cached: it is identical
    for every feed in a variant."""
    cols = columns or feed.columns
    return {
        "model": model,
        "max_tokens": max_tokens,
        "system": [{"type": "text", "text": system_prompt(schema, variant), "cache_control": {"type": "ephemeral"}}],
        "messages": [{"role": "user", "content": user_message(feed, variant, cols)}],
        "output_config": {"effort": effort, "format": {"type": "json_schema", "schema": output_schema(schema, cols)}},
    }


def prompt_fingerprint(schema: TargetSchema) -> dict[str, str]:
    """SHA-256 of each variant's system prompt, recorded in every results file."""
    return {k: hashlib.sha256(system_prompt(schema, v).encode()).hexdigest()[:16] for k, v in VARIANT.items()}


@dataclass(frozen=True)
class ParseIssues:
    missing: tuple[str, ...] = ()  # columns the reply left out: scored as "no match", confidence 0
    duplicated: tuple[str, ...] = ()  # columns answered twice: the first answer is kept
    clamped: int = 0  # confidences outside 0 to 1


def parse_reply(
    text: str, feed: Feed, schema: TargetSchema, mapper: str, columns: tuple[str, ...] | None = None
) -> tuple[FeedMapping, ParseIssues]:
    cols = columns or feed.columns
    data = json.loads(text)
    seen: dict[str, ColumnMapping] = {}
    dup: list[str] = []
    clamped = 0
    valid = set(schema.ids)
    for m in data["mappings"]:
        name = m["column"]
        if name not in cols:
            continue
        if name in seen:
            dup.append(name)
            continue
        conf = float(m["confidence"])
        if not 0.0 <= conf <= 1.0:
            clamped += 1
            conf = min(1.0, max(0.0, conf))
        targets = frozenset(t for t in m["targets"] if t in valid)
        seen[name] = ColumnMapping(name, targets, conf, " ".join(str(m["reason"]).split()))
    missing = tuple(c for c in cols if c not in seen)
    out = tuple(seen.get(c) or ColumnMapping(c, frozenset(), 0.0, "missing from the reply") for c in cols)
    return FeedMapping(feed.name, mapper, out), ParseIssues(missing, tuple(dup), clamped)
