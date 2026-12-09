"""The baseline: match each column header to the most similar target field name. Nothing else.

It sees only the header, never sample values or descriptions, and knows no synonyms or
abbreviations. Each column gets exactly one target, or "no match" when the best similarity is
below the threshold. The threshold is chosen on the tuning feeds by the evaluation (see
feedmapper.evaluate.tune_baseline), so the baseline gets the same tuning data the AI mapper will.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

from feedmapper.feeds import Feed
from feedmapper.mappers.base import ColumnMapping, FeedMapping
from feedmapper.schema import TargetSchema

# Unit words dropped from headers, so "Weight (g)" and "Weight kg" both read as "weight". Single
# letters (h, m) are kept: in "H mm" the h means height, not hours.
UNITS = {"mm", "cm", "g", "kg", "in", "lm", "hrs", "psi", "gbp", "pct", "%", "£"}


def normalise(text: str) -> str:
    """'Rotor Dia (mm)' -> 'rotor dia'; 'priceCurrency' -> 'price currency'; 'wt_g' -> 'wt'."""
    t = re.sub(r"([a-z])([A-Z])", r"\1 \2", text)  # split camelCase
    t = re.sub(r"\([^)]*\)", " ", t)  # drop bracketed units
    t = re.sub(r"[^0-9a-zA-Z£%]+", " ", t).lower()
    words = [w for w in t.split() if w not in UNITS]
    return " ".join(words)


def similarity(a: str, b: str) -> float:
    """The larger of character similarity and word overlap, both from 0 to 1."""
    if not a or not b:
        return 0.0
    chars = SequenceMatcher(None, a, b).ratio()
    wa, wb = set(a.split()), set(b.split())
    words = len(wa & wb) / len(wa | wb)
    return max(chars, words)


@dataclass(frozen=True)
class BaselineMapper:
    threshold: float
    name: str = "baseline"

    def map_column(self, header: str, schema: TargetSchema) -> ColumnMapping:
        h = normalise(header)
        best_id, best = "", 0.0
        for f in schema.fields:  # schema order breaks ties, so the result is deterministic
            s = max(similarity(h, normalise(f.id)), similarity(h, normalise(f.label)))
            if s > best:
                best_id, best = f.id, s
        if best < self.threshold:
            return ColumnMapping(header, frozenset(), round(1 - best, 4), f"best name match {best_id} at {best:.2f}")
        return ColumnMapping(header, frozenset({best_id}), round(best, 4), f"name similarity {best:.2f}")

    def map_feed(self, feed: Feed, schema: TargetSchema) -> FeedMapping:
        return FeedMapping(feed.name, self.name, tuple(self.map_column(c, schema) for c in feed.columns))
