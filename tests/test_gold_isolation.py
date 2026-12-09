"""No mapper module may read a gold file.

Two checks:
1. Static: no module in feedmapper.mappers, nor anything it imports from feedmapper, imports
   feedmapper.gold or feedmapper.generator (which writes the gold files), or names a gold path.
2. Runtime: with every file open under a gold/ directory blocked, the feed loader still loads every
   development feed, and the block itself works. Mapper tests in later phases run under the same guard.
"""

import ast
import builtins
import io
import pkgutil
from contextlib import contextmanager
from pathlib import Path

import pytest

import feedmapper
import feedmapper.mappers
from feedmapper.feeds import DEV_DIR, GoldAccessError, feed_paths, load_feed

SRC = Path(feedmapper.__file__).parent
FORBIDDEN = {"feedmapper.gold", "feedmapper.generator"}


def module_file(name: str) -> Path | None:
    rel = name.split(".")[1:]
    for p in (SRC.joinpath(*rel).with_suffix(".py"), SRC.joinpath(*rel, "__init__.py")):
        if p.exists():
            return p
    return None


def feedmapper_imports(path: Path) -> set[str]:
    out = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            out |= {a.name for a in node.names if a.name.startswith("feedmapper")}
        elif isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("feedmapper"):
            out.add(node.module)
            out |= {f"{node.module}.{a.name}" for a in node.names if module_file(f"{node.module}.{a.name}")}
    return out


def mapper_modules() -> list[str]:
    pkg = feedmapper.mappers
    return [pkg.__name__] + [m.name for m in pkgutil.walk_packages(pkg.__path__, pkg.__name__ + ".")]


def reachable(start: list[str]) -> set[str]:
    seen, todo = set(), list(start)
    while todo:
        name = todo.pop()
        if name in seen or not (f := module_file(name)):
            continue
        seen.add(name)
        todo += sorted(feedmapper_imports(f))
    return seen


def test_mapper_modules_cannot_reach_gold_or_generator():
    mods = reachable(mapper_modules())
    assert "feedmapper.mappers" in mods
    bad = {m for m in mods if any(m == f or m.startswith(f + ".") for f in FORBIDDEN)}
    assert not bad, f"mapper code imports {bad}"


def test_mapper_modules_never_name_a_gold_path():
    for name in mapper_modules():
        tree = ast.parse(module_file(name).read_text(encoding="utf-8"))
        docstrings = {
            id(n.body[0].value)
            for n in ast.walk(tree)
            if isinstance(n, ast.Module | ast.FunctionDef | ast.AsyncFunctionDef | ast.ClassDef)
            and n.body
            and isinstance(n.body[0], ast.Expr)
            and isinstance(n.body[0].value, ast.Constant)
        }
        literals = [
            n.value
            for n in ast.walk(tree)
            if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docstrings
        ]
        assert not [s for s in literals if "gold" in s.lower()], name


@contextmanager
def gold_blocked():
    """Make any attempt to open a file under a gold/ directory fail loudly."""
    real_open, real_io_open = builtins.open, io.open

    def guard(opener):
        def wrapped(file, *args, **kwargs):
            if isinstance(file, str | Path) and "gold" in (p.lower() for p in Path(file).resolve().parts):
                raise AssertionError(f"gold file opened: {file}")
            return opener(file, *args, **kwargs)

        return wrapped

    builtins.open, io.open = guard(real_open), guard(real_io_open)
    try:
        yield
    finally:
        builtins.open, io.open = real_open, real_io_open


def test_feeds_load_with_gold_blocked():
    with gold_blocked():
        feeds = [load_feed(p) for p in feed_paths()]
    assert len(feeds) == 8 and all(f.columns for f in feeds)


def test_guard_catches_a_gold_read():
    with gold_blocked(), pytest.raises(AssertionError, match="gold file opened"):
        (DEV_DIR / "gold" / "s01-alder.json").read_text(encoding="utf-8")


def test_feed_loader_refuses_gold_paths():
    with pytest.raises(GoldAccessError):
        load_feed(DEV_DIR / "gold" / "s01-alder.json")
