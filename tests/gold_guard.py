"""A guard that makes any read of a file under a gold/ directory fail. Mapper tests run inside it."""

import builtins
import io
from contextlib import contextmanager
from pathlib import Path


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
