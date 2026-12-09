"""Load the target schema built by scripts/build_schema.py."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCHEMA_PATH = ROOT / "data" / "schema" / "target_schema.json"


@dataclass(frozen=True)
class Target:
    id: str
    name: str
    source: str
    description: str
    rule: str = ""
    values: tuple[str, ...] = ()
    categories: tuple[str, ...] = field(default=())


@dataclass(frozen=True)
class Schema:
    targets: tuple[Target, ...]
    categories: tuple[dict, ...]

    @property
    def ids(self) -> frozenset[str]:
        return frozenset(t.id for t in self.targets)

    def get(self, target_id: str) -> Target:
        for t in self.targets:
            if t.id == target_id:
                return t
        raise KeyError(target_id)


def load_schema(path: Path = SCHEMA_PATH) -> Schema:
    doc = json.loads(path.read_text(encoding="utf-8"))
    targets = tuple(
        Target(
            id=t["id"],
            name=t["name"],
            source=t["source"],
            description=t["description"],
            rule=t.get("rule", ""),
            values=tuple(t.get("values", ())),
            categories=tuple(t.get("categories", ())),
        )
        for t in doc["targets"]
    )
    return Schema(targets=targets, categories=tuple(doc["categories"]))
