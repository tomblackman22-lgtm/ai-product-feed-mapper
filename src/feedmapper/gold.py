"""Gold mappings: the correct target set for every supplier column.

For the evaluation only. No mapper may import this module or read a gold file;
tests/test_gold_isolation.py enforces that.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class GoldColumn:
    column: str
    targets: frozenset[str]  # empty = "no match"
    alternatives: tuple[frozenset[str], ...]  # other answers accepted in advance
    mess: tuple[str, ...]
    concept: str

    def accepts(self, answer: frozenset[str]) -> bool:
        return answer == self.targets or answer in self.alternatives


def load_gold(path: Path) -> dict[str, GoldColumn]:
    d = json.loads(path.read_text(encoding="utf-8"))
    return {
        c["column"]: GoldColumn(
            column=c["column"],
            targets=frozenset(c["targets"]),
            alternatives=tuple(frozenset(a) for a in c["alternatives"]),
            mess=tuple(c["mess"]),
            concept=c["concept"],
        )
        for c in d["columns"]
    }
