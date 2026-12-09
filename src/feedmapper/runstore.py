"""Resumable paid runs: each item's result is saved as soon as it arrives, so a failure
part-way loses nothing and a re-run only pays for items not yet done."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable
from pathlib import Path


class RunStore:
    def __init__(self, root: Path, run_id: str):
        self.dir = root / run_id / "items"
        self.dir.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        safe = "".join(c if c.isalnum() or c in "-_." else "_" for c in key)
        return self.dir / f"{safe}.json"

    def done(self, key: str) -> bool:
        return self._path(key).exists()

    def get(self, key: str) -> dict:
        return json.loads(self._path(key).read_text(encoding="utf-8"))

    def put(self, key: str, value: dict) -> None:
        tmp = self._path(key).with_suffix(".tmp")
        tmp.write_text(json.dumps(value, sort_keys=True, indent=1), encoding="utf-8", newline="\n")
        tmp.replace(self._path(key))  # atomic: a crash never leaves a half-written result

    def run(self, keys: Iterable[str], work: Callable[[str], dict]) -> dict[str, dict]:
        out = {}
        for k in keys:
            if not self.done(k):
                self.put(k, work(k))
            out[k] = self.get(k)
        return out
