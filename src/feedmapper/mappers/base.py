"""What every mapper returns: for each supplier column, a set of target fields (empty = no match),
a confidence and a one-line reason."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from feedmapper.feeds import Feed
from feedmapper.schema import TargetSchema


@dataclass(frozen=True)
class ColumnMapping:
    column: str
    targets: frozenset[str]  # empty = "no match"
    confidence: float  # 0 to 1
    reason: str


@dataclass(frozen=True)
class FeedMapping:
    feed: str
    mapper: str
    columns: tuple[ColumnMapping, ...]

    def __post_init__(self):
        names = [c.column for c in self.columns]
        if len(set(names)) != len(names):
            raise ValueError(f"{self.feed}: a column is mapped twice")


class Mapper(Protocol):
    name: str

    def map_feed(self, feed: Feed, schema: TargetSchema) -> FeedMapping: ...
