"""Read a supplier feed: the only input a mapper gets (column names and sample values)."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FEEDS_DIR = ROOT / "data" / "feeds"


@dataclass(frozen=True)
class Column:
    name: str
    samples: tuple[str, ...]


@dataclass(frozen=True)
class Feed:
    supplier: str
    columns: tuple[Column, ...]


def load_feed(path: Path, max_samples: int = 5) -> Feed:
    """Columns in file order, each with up to `max_samples` distinct non-empty values."""
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    header, body = rows[0], rows[1:]
    columns = []
    for i, name in enumerate(header):
        seen: list[str] = []
        for row in body:
            value = row[i].strip()
            if value and value not in seen:
                seen.append(value)
            if len(seen) == max_samples:
                break
        columns.append(Column(name=name, samples=tuple(seen)))
    return Feed(supplier=path.stem, columns=tuple(columns))
