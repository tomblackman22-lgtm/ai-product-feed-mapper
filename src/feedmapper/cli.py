"""Command line: `feedmapper preflight`."""

from __future__ import annotations

import argparse
import sys

from feedmapper.config import load_settings


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="feedmapper")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("preflight", help="one minimal paid model call; logs its cost")
    a = p.parse_args(argv)
    if a.cmd == "preflight":
        from feedmapper import preflight

        r = preflight.run(load_settings())
        print(
            f"preflight: {'OK' if r['ok'] else 'FAILED'}  model={r['model']}  stop={r['stop_reason']}  "
            f"reply={r['reply']!r}  cost=£{r['cost_gbp']:.4f}  total spend=£{r['total_gbp']:.4f}"
        )
        return 0 if r["ok"] else 1
    return 2


if __name__ == "__main__":
    sys.exit(main())
