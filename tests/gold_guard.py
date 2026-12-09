"""Runtime guard: fail if anything opens a file under the gold directory while active.

Mapper tests run their code inside `forbid_gold_reads()`. Python audit hooks cannot be
removed, so one hook is installed once and switched on and off with a flag.
"""

from __future__ import annotations

import os
import sys
from contextlib import contextmanager
from pathlib import Path

from feedmapper.gold import GOLD_DIR


class GoldReadError(AssertionError):
    pass


_state = {"active": False, "root": str(GOLD_DIR.resolve()), "installed": False}


def _hook(event: str, args: tuple) -> None:
    if not _state["active"] or event not in ("open", "os.listdir", "os.scandir"):
        return
    target = args[0] if args else None
    if isinstance(target, int) or target is None:
        return
    path = os.path.realpath(os.fsdecode(target))
    root = _state["root"]
    if path == root or path.startswith(root + os.sep):
        raise GoldReadError(f"gold file accessed: {path}")


@contextmanager
def forbid_gold_reads(root: Path | None = None):
    if not _state["installed"]:
        sys.addaudithook(_hook)
        _state["installed"] = True
    previous = _state["root"]
    if root is not None:
        _state["root"] = os.path.realpath(root)
    _state["active"] = True
    try:
        yield
    finally:
        _state["active"] = False
        _state["root"] = previous
