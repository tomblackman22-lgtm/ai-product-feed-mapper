"""The only module that reads gold mapping files.

Mapper code must never import this module or open anything under GOLD_DIR. Only the
generator (which writes gold files) and the evaluation (which scores against them) may.
tests/test_gold_guard.py enforces this.
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GOLD_DIR = ROOT / "data" / "gold"


def load_gold(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def gold_path(split: str, supplier: str, root: Path = GOLD_DIR) -> Path:
    return root / split / f"{supplier}.json"
