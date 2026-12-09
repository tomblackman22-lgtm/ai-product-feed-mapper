"""Command line: `feedmapper <command>`; run `feedmapper --help` for the list."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="feedmapper")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("preflight", help="one minimal paid model call; logs its cost")
    g = sub.add_parser("generate", help="write the synthetic development feeds and their gold files")
    g.add_argument("--seed", type=int, default=None, help="default: the committed development seed")
    g.add_argument("--out", type=Path, default=None, help="default: data/dev")
    sub.add_parser("heldout", help="write the three held-out feeds (no gold: the owner writes it)")
    sub.add_parser("world", help="write the synthetic web, damaged records and truth for enrichment")
    en = sub.add_parser("enrich", help="enrichment agent: estimate (free), trial or run (PAID)")
    en.add_argument("action", choices=["estimate", "trial", "run"])
    en.add_argument(
        "variant",
        nargs="?",
        choices=["R", "N", "K"],
        help="R research, N no research, K research keeping unconfirmed given values",
    )
    sub.add_parser("schema", help="summarise the target schema")
    e = sub.add_parser("evaluate", help="score a mapper on the development feeds and write a results file")
    e.add_argument("mapper", choices=["baseline"])
    sub.add_parser("estimate", help="upper-bound cost of the trial and the development runs (no calls)")
    tr = sub.add_parser("trial", help="PAID: one standard call mapping ten columns, then a line per column")
    tr.add_argument("variant", choices=["A", "B", "C"])
    rn = sub.add_parser("run", help="PAID: every development feed three times in one batch; resumable")
    rn.add_argument("variant", choices=["A", "B", "C"])
    rn.add_argument("--no-wait", action="store_true", help="submit or check the batch, then exit")
    pb = sub.add_parser("publish", help="write the Shopify, WooCommerce and Google files and the review queue (free)")
    pb.add_argument("--decisions", help="a person's review decisions (default data/review/decisions.csv)")
    lv = sub.add_parser("live", help="live demo on real products: estimate (free) or run (PAID)")
    lv.add_argument("action", choices=["estimate", "run"])
    sub.add_parser("site", help="build the demo page docs/index.html from results/ (free)")
    sub.add_parser("report", help="regenerate every figure in the documents from results/")
    a = p.parse_args(argv)
    if a.cmd == "enrich":
        return _enrich(a)
    if a.cmd == "world":
        from feedmapper.config import ROOT
        from feedmapper.enrich.score import score_all
        from feedmapper.enrich.world import write_world

        for path in write_world():
            print(f"wrote {path.relative_to(ROOT).as_posix()}")
        _, s = score_all({})
        o = s["outcomes"]
        print(f"{s['fields']} fields: {s['fill']['n']} missing, {s['correction']['n']} wrong, {s['harm']['n']} correct")
        print(f"missing values findable on the web: {s['fill_findable']['n']}; unchanged records score {o}")
        return 0
    if a.cmd == "heldout":
        from feedmapper.config import ROOT
        from feedmapper.heldout import build

        for path in build():
            print(f"wrote {path.relative_to(ROOT).as_posix()}")
        return 0
    if a.cmd == "publish":
        from feedmapper.config import load_settings
        from feedmapper.publish import DECISIONS, OUT_DIR, publish

        r = publish(load_settings(), decisions=Path(a.decisions) if a.decisions else DECISIONS)
        for f in r["formats"].values():
            print(f"  {f['file']:<30} {f['rows']} products, {len(f['problems'])} problems")
            for row, col, msg in f["problems"][:10]:
                print(f"    row {row} {col}: {msg}")
        pub, cov, q = r["published"], r["coverage"], r["queue"]
        print(
            f"published {cov['k']}/{cov['n']} wanted values; {pub['k']}/{pub['n']} right; "
            f"{q['rows']} for review in {OUT_DIR.name}/review-queue.csv; {r['decisions_applied']} decisions applied"
        )
        return 1 if any(f["problems"] for f in r["formats"].values()) else 0
    if a.cmd == "live":
        from feedmapper import ledger
        from feedmapper.config import load_settings
        from feedmapper.enrich import live
        from feedmapper.schema import load_target_schema

        settings = load_settings()
        n = len(live.load_products())
        up = live.upper_bound_gbp(settings, settings.enrich_model)
        print(f"{n} products on {settings.enrich_model}: up to £{up:.2f} each, £{up * n:.2f} in all")
        print(f"spent so far £{ledger.total_gbp(settings):.4f}; cap £{settings.cap_gbp:.2f}")
        if a.action == "run":
            from feedmapper.runner import make_client

            for r in live.run(make_client(), settings, load_target_schema()):
                found = sum(1 for f in r["fields"].values() if f["value"])
                print(
                    f"  {r['product']}: {r['status']}, {found}/{len(r['fields'])} values, "
                    f"{r['searches']} searches, £{r['cost_gbp']:.4f}"
                )
            print(f"spent so far £{ledger.total_gbp(settings):.4f}; next: feedmapper site")
        return 0
    if a.cmd == "site":
        from feedmapper.site import SITE, write

        print(f"{'updated' if write() else 'already up to date'}: {SITE.name}")
        return 0
    if a.cmd == "report":
        from feedmapper.report import write_all

        changed = write_all()
        print("updated: " + ", ".join(x.name for x in changed) if changed else "documents already up to date")
        return 0
    if a.cmd in {"estimate", "trial", "run"}:
        from feedmapper import ledger, runner
        from feedmapper.config import load_settings

        settings = load_settings()
        if a.cmd == "estimate":
            est = runner.estimate_all(settings)
            for k, v in est.items():
                print(f"  {k:<18} up to £{v:.2f}")
            print(f"  {'all of the above':<18} up to £{sum(est.values()):.2f}")
            print(f"spent so far £{ledger.total_gbp(settings):.4f}; cap £{settings.cap_gbp:.2f}")
            return 0
        if a.cmd == "trial":
            r = runner.trial(a.variant, settings)
            for c in r["columns"]:
                mark = "RIGHT" if c["correct"] else "WRONG"
                got = ", ".join(c["predicted"]) or "no match"
                want = ", ".join(c["gold"]) or "no match"
                print(
                    f"  {mark}  {c['column']:<22} -> {got:<30} gold {want:<30} "
                    f"conf {c['confidence']:.2f}  {c['reason']}"
                )
            o = r["summary"]["overall"]
            print(f"trial {a.variant}: {o['k']}/{o['n']} right; cost so far £{ledger.total_gbp(settings):.4f}")
            return 0
        r = runner.dev_run(a.variant, settings, wait=not a.no_wait)
        if r:
            g = r["range"]
            print(
                f"dev {a.variant}: overall {g['overall']['min']:.1%}-{g['overall']['max']:.1%} over "
                f"{len(g['overall']['runs'])} runs; spent £{ledger.total_gbp(settings):.4f}"
            )
        return 0
    if a.cmd == "evaluate":
        from feedmapper.evaluate import RESULTS_DIR, evaluate_baseline

        r = evaluate_baseline()
        s = r["summary"]

        def show(label: str, x: dict) -> None:
            lo, hi = x["wilson95"]
            print(f"  {label:<22} {x['k']:>3}/{x['n']:<3} {x['k'] / x['n']:.1%}  (95% CI {lo:.1%}-{hi:.1%})")

        print(f"baseline, threshold {r['params']['threshold']} (chosen on the tuning feeds)")
        show("all columns", s["overall"])
        show("tuning feeds", s["by_split"]["tune"])
        show("checking feeds", s["by_split"]["check"])
        for k, v in s["by_mess"].items():
            show(k, v)
        show("no-match precision", s["no_match"]["precision"])
        show("no-match recall", s["no_match"]["recall"])
        print(f"wrote {RESULTS_DIR / 'baseline-dev.json'}")
        return 0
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


def _enrich(a: argparse.Namespace) -> int:
    from feedmapper import ledger
    from feedmapper.config import load_settings
    from feedmapper.enrich import run as er
    from feedmapper.runner import make_client

    settings = load_settings()
    if a.action == "estimate":
        for k, (typ, up) in er.estimate(settings).items():
            print(f"  {k:<26} about £{typ:.2f}, at most £{up:.2f}")
        print(f"spent so far £{ledger.total_gbp(settings):.4f}; cap £{settings.cap_gbp:.2f}")
        return 0
    if a.variant is None:
        raise SystemExit("give a variant: R (research), N (no research) or K (research, keeping given values)")
    trial = a.action == "trial"
    repeats = 1 if trial else er.REPEATS
    results = er.run_enrich(
        a.action, a.variant, settings, make_client(), repeats=repeats, products=er.TRIAL_PRODUCTS if trial else None
    )
    report = er.score_run(a.action, a.variant, results, repeats)
    for i, r in enumerate(report["repeats"], 1):
        print(
            f"{a.action} {a.variant} repeat {i}: filled {r['fill']['k']}/{r['fill']['n']} missing "
            f"(right when filled {r['fill_precision']['rate']}), "
            f"corrected {r['correction']['k']}/{r['correction']['n']}, "
            f"harmed {r['harm']['k']}/{r['harm']['n']}, wrong product {r['wrong_product']['k']}, "
            f"citations valid {r['citation_valid']['rate']}; {r['run']['submitted']}/{r['run']['products']} submitted"
        )
    print(f"spent so far £{ledger.total_gbp(settings):.4f}; cap £{settings.cap_gbp:.2f}")
    return 0
