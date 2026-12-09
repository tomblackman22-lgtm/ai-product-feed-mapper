"""Command line: `feedmapper preflight | generate | schema`."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from feedmapper.config import load_settings


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="feedmapper")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("preflight", help="one minimal paid model call; logs its cost")
    g = sub.add_parser("generate", help="write the synthetic development feeds and their gold files")
    g.add_argument("--seed", type=int, default=None, help="default: the committed development seed")
    g.add_argument("--out", type=Path, default=None, help="default: data/dev")
    sub.add_parser("schema", help="summarise the target schema")
    a = p.parse_args(argv)
    if a.cmd == "generate":
        from feedmapper.feeds import DEV_DIR
        from feedmapper.generator import DEV_SEED, generate

        m = generate(a.out or DEV_DIR, DEV_SEED if a.seed is None else a.seed)
        for s in m["suppliers"]:
            print(f"{s['slug']:<16} {s['split']:<6} {s['columns']:>3} columns  {s['rows']:>3} rows")
        print(f"seed {m['seed']}: {len(m['suppliers'])} synthetic suppliers written to {a.out or DEV_DIR}")
        return 0
    if a.cmd == "schema":
        from feedmapper.schema import load_target_schema

        sch = load_target_schema()
        core = sum(f.source == "schema.org" for f in sch.fields)
        print(
            f"{len(sch.fields)} target fields: {core} core (schema.org), {len(sch.fields) - core} attributes (Shopify)"
        )
        for c in sch.categories:
            print(f"  {c.id:<16} {c.name}")
        return 0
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
