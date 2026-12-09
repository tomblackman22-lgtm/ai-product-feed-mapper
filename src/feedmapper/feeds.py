"""Supplier feeds as the mappers see them: column headers and row values, nothing else.

This module never reads a gold mapping, and refuses any path inside a gold/ directory.
"""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path

from feedmapper.config import ROOT

DEV_DIR = ROOT / "data" / "dev"


class GoldAccessError(PermissionError):
    """Raised when feed-loading code is pointed at a gold mapping file."""


@dataclass(frozen=True)
class Feed:
    name: str
    columns: tuple[str, ...]
    rows: tuple[tuple[str, ...], ...]

    def values(self, column: str) -> list[str]:
        i = self.columns.index(column)
        return [r[i] for r in self.rows]

    def samples(self, column: str, n: int = 5) -> list[str]:
        """Up to n distinct non-empty values, in file order."""
        out: list[str] = []
        for v in self.values(column):
            if v and v not in out:
                out.append(v)
                if len(out) == n:
                    break
        return out


def load_feed(path: Path) -> Feed:
    if "gold" in (p.lower() for p in path.resolve().parts):
        raise GoldAccessError(f"refusing to load {path}: gold files are for the evaluation only")
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        header = tuple(next(reader))
        rows = tuple(tuple(r) for r in reader)
    bad = [i + 2 for i, r in enumerate(rows) if len(r) != len(header)]
    if bad:
        raise ValueError(f"{path.name}: rows {bad[:5]} do not match the header's {len(header)} columns")
    return Feed(name=path.stem, columns=header, rows=rows)


def feed_paths(data_dir: Path = DEV_DIR, split: str | None = None) -> list[Path]:
    """Feed files listed in the manifest, optionally only one split ("tune" or "check")."""
    manifest = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))
    return [data_dir / s["feed"] for s in manifest["suppliers"] if split is None or s["split"] == split]
