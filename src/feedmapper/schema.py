"""The target schema: the fields a supplier column can be mapped to.

Built once from open sources by scripts/build_target_schema.py; see data/schema/LICENCES.md.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from feedmapper.config import ROOT

SCHEMA_PATH = ROOT / "data" / "schema" / "target_schema.json"


@dataclass(frozen=True)
class TargetField:
    id: str
    label: str
    source: str  # "schema.org" or "shopify"
    description: str
    values: tuple[str, ...]  # allowed values; empty for free-text core fields
    categories: tuple[str, ...]  # Shopify category ids that use this attribute; empty for core fields


@dataclass(frozen=True)
class Category:
    id: str
    name: str
    full_name: str
    attributes: tuple[str, ...]


@dataclass(frozen=True)
class TargetSchema:
    fields: tuple[TargetField, ...]
    categories: tuple[Category, ...]
    sources: dict

    def field(self, field_id: str) -> TargetField:
        for f in self.fields:
            if f.id == field_id:
                return f
        raise KeyError(field_id)

    @property
    def ids(self) -> frozenset[str]:
        return frozenset(f.id for f in self.fields)


@cache
def load_target_schema(path: Path = SCHEMA_PATH) -> TargetSchema:
    d = json.loads(path.read_text(encoding="utf-8"))
    return TargetSchema(
        fields=tuple(
            TargetField(
                id=f["id"],
                label=f["label"],
                source=f["source"],
                description=f["description"],
                values=tuple(f["values"]),
                categories=tuple(f["categories"]),
            )
            for f in d["fields"]
        ),
        categories=tuple(
            Category(id=c["id"], name=c["name"], full_name=c["full_name"], attributes=tuple(c["attributes"]))
            for c in d["categories"]
        ),
        sources=d["sources"],
    )
