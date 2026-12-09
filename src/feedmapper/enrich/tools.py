"""The enrichment agent's two tools over the synthetic web: search and fetch. Offline and deterministic.

The agent sees only what a person browsing would see: a page's id, url, title and text. It never
sees which product a page belongs to, and these tools refuse any path inside a truth/ directory.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from feedmapper.enrich.paths import ENRICH_DIR

SEARCH_RESULTS = 5
SNIPPET_CHARS = 160


class TruthAccessError(PermissionError):
    """Raised when tool code is pointed at the scoring truth."""


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:[.-][a-z0-9]+)*", text.lower())


@dataclass(frozen=True)
class WebPage:
    id: str
    url: str
    title: str
    text: str


class SyntheticWeb:
    """BM25 search and page fetch over pages.jsonl."""

    def __init__(self, path: Path = ENRICH_DIR / "web" / "pages.jsonl") -> None:
        if "truth" in (p.lower() for p in path.resolve().parts):
            raise TruthAccessError(f"refusing to load {path}: the truth is for scoring only")
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]
        self.pages = {r["id"]: WebPage(r["id"], r["url"], r["title"], r["text"]) for r in rows}
        self._docs = {pid: _tokens(p.title + " " + p.url + " " + p.text) for pid, p in self.pages.items()}
        self._df = Counter(t for toks in self._docs.values() for t in set(toks))
        self._avg = sum(len(t) for t in self._docs.values()) / max(1, len(self._docs))

    def search(self, query: str, k: int = SEARCH_RESULTS) -> list[dict]:
        """Top k pages for a query, best first; ties broken by page id so results never vary."""
        q = _tokens(query)
        n = len(self._docs)
        scores = []
        for pid, toks in self._docs.items():
            tf = Counter(toks)
            s = 0.0
            for t in q:
                if t not in tf:
                    continue
                idf = math.log(1 + (n - self._df[t] + 0.5) / (self._df[t] + 0.5))
                s += idf * tf[t] * 2.2 / (tf[t] + 1.2 * (0.25 + 0.75 * len(toks) / self._avg))
            if s > 0:
                scores.append((-s, pid))
        out = []
        for _, pid in sorted(scores)[:k]:
            p = self.pages[pid]
            snippet = " ".join(p.text.split())[:SNIPPET_CHARS]
            out.append({"id": p.id, "url": p.url, "title": p.title, "snippet": snippet})
        return out

    def fetch(self, page_id: str) -> dict:
        p = self.pages.get(page_id)
        if p is None:
            return {"error": f"no page with id {page_id!r}"}
        return {"id": p.id, "url": p.url, "title": p.title, "text": p.text}
