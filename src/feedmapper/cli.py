"""Command line: `feedmapper preflight`, `feedmapper generate`."""

from __future__ import annotations

import argparse
import sys

from feedmapper.config import load_settings


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="feedmapper")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("preflight", help="one minimal paid model call; logs its cost")
    g = sub.add_parser("generate", help="write the synthetic development feeds and gold files")
    g.add_argument("--seed", type=int, default=None)
    a = p.parse_args(argv)
    if a.cmd == "preflight":
        from feedmapper import preflight

        r = preflight.run(load_settings())
        print(
            f"preflight: {'OK' if r['ok'] else 'FAILED'}  model={r['model']}  stop={r['stop_reason']}  "
            f"reply={r['reply']!r}  cost=£{r['cost_gbp']:.4f}  total spend=£{r['total_gbp']:.4f}"
        )
        return 0 if r["ok"] else 1
    if a.cmd == "generate":
        from feedmapper import generate

        m = generate.generate(seed=generate.DEFAULT_SEED if a.seed is None else a.seed)
        for f in m["feeds"]:
            print(f"generate: {f['split']}/{f['supplier']}  {f['columns']} columns  {f['rows']} rows")
        print(f"generate: seed={m['seed']}  all data synthetic")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
