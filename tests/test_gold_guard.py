"""No mapper module may read a gold file (Phase 1 acceptance test)."""

import ast
from pathlib import Path

import pytest

from feedmapper.feeds import FEEDS_DIR, load_feed
from feedmapper.gold import GOLD_DIR, load_gold
from tests.gold_guard import GoldReadError, forbid_gold_reads

SRC = Path(__file__).resolve().parents[1] / "src" / "feedmapper"
# Modules allowed to touch gold files: the reader itself, the generator that writes them,
# and (from Phase 2) the evaluation that scores against them.
GOLD_ALLOWED = {"gold", "generate", "evaluate"}
GOLD_NAMES = {"GOLD_DIR", "load_gold", "gold_path"}


def gold_references(source: str) -> list[str]:
    """Imports of feedmapper.gold, uses of its names, and string literals naming a gold path."""
    tree = ast.parse(source)
    docstrings = {
        id(n.body[0].value)
        for n in ast.walk(tree)
        if isinstance(n, (ast.Module, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef))
        and n.body
        and isinstance(n.body[0], ast.Expr)
        and isinstance(n.body[0].value, ast.Constant)
    }
    found = []
    for n in ast.walk(tree):
        if (
            isinstance(n, ast.ImportFrom)
            and n.module
            and (n.module == "feedmapper.gold" or (n.module == "feedmapper" and any(a.name == "gold" for a in n.names)))
        ):
            found.append(f"import from {n.module}")
        elif isinstance(n, ast.Import) and any(a.name == "feedmapper.gold" for a in n.names):
            found.append("import feedmapper.gold")
        elif isinstance(n, ast.Name) and n.id in GOLD_NAMES:
            found.append(n.id)
        elif isinstance(n, ast.Attribute) and (n.attr in GOLD_NAMES or n.attr == "gold"):
            found.append(n.attr)
        elif isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docstrings:
            if "gold" in n.value.lower().replace("\\", "/").split("/"):
                found.append(repr(n.value))
    return found


def test_no_mapper_module_references_gold():
    checked = 0
    for path in sorted(SRC.glob("*.py")):
        if path.stem in GOLD_ALLOWED:
            continue
        refs = gold_references(path.read_text(encoding="utf-8"))
        assert not refs, f"{path.name} references gold files: {refs}"
        checked += 1
    assert checked >= 5


def test_static_check_catches_each_kind_of_reference():
    assert gold_references("from feedmapper.gold import load_gold")
    assert gold_references("from feedmapper import gold")
    assert gold_references("import feedmapper.gold")
    assert gold_references("x = ROOT / 'data' / 'gold'")
    assert gold_references("open('data/gold/dev/S01.json')")
    assert not gold_references('"""Never reads gold files."""\nx = 1')


def test_runtime_guard_blocks_gold_reads():
    gold_file = next(GOLD_DIR.rglob("*.json"))
    with forbid_gold_reads(), pytest.raises(GoldReadError):
        load_gold(gold_file)
    load_gold(gold_file)  # allowed again once the guard is off


def test_mapper_input_reader_never_touches_gold():
    feeds = sorted(FEEDS_DIR.rglob("*.csv"))
    assert len(feeds) == 8
    with forbid_gold_reads():
        for f in feeds:
            assert load_feed(f).columns
