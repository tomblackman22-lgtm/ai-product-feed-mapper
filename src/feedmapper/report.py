"""Every figure in the documents, rendered from the results files (measurement rule E7).

Documents mark generated blocks like this:

    <!-- auto:name -->
    ...generated markdown...
    <!-- /auto:name -->

`feedmapper report` rewrites every block from results/ and the cost ledger. A test fails if a
committed document differs from a fresh render, and another fails on figures written by hand
outside the blocks.
"""

from __future__ import annotations

import json
import re
from collections import defaultdict
from collections.abc import Callable
from pathlib import Path

from feedmapper.config import ROOT, Settings, load_settings

EVAL = ROOT / "results" / "eval"
DOCS = (ROOT / "docs" / "EVALUATION.md", ROOT / "README.md")
BLOCK = re.compile(r"(<!-- auto:([a-z0-9-]+) -->\n)(.*?)(<!-- /auto:\2 -->)", re.S)
VARIANTS = ("A", "B", "C")
REPEATS = (1, 2, 3)


def load(name: str) -> dict:
    return json.loads((EVAL / f"{name}.json").read_text(encoding="utf-8"))


def pct(x: float | None, digits: int = 1) -> str:
    return "–" if x is None else f"{x * 100:.{digits}f}%"


def span(vals: list[float | None], digits: int = 1) -> str:
    vs = [v for v in vals if v is not None]
    if not vs:
        return "–"
    lo, hi = min(vs), max(vs)
    return pct(lo, digits) if lo == hi else f"{pct(lo, digits)}–{pct(hi, digits)}"


def rate_row(label: str, x: dict) -> str:
    lo, hi = x["wilson95"]
    r = "–" if x["rate"] is None else pct(x["k"] / x["n"])
    return f"| {label} | {x['k']}/{x['n']} | {r} | {pct(lo)}–{pct(hi)} |"


RATE_HEAD = "| Group | Correct | Rate | 95% interval |\n|---|---|---|---|"


def repeats(v: str) -> list[dict]:
    return [load(f"dev-{v}-r{r}") for r in REPEATS]


def at_threshold(summary: dict, t: float) -> dict:
    return next(c for c in summary["confidence"]["curve"] if abs(c["threshold"] - t) < 1e-9)


def costs(settings: Settings) -> list[dict]:
    if not settings.ledger.exists():
        return []
    return [json.loads(x) for x in settings.ledger.read_text(encoding="utf-8").splitlines() if x.strip()]


# ---------------------------------------------------------------- baseline (Phase 2)


def baseline_grid(s: Settings) -> str:
    r = load("baseline-dev")
    grid = " · ".join(f"{g['threshold']:.2f}: {pct(g['rate'])}" for g in r["tuning"]["grid"])
    return f"{grid}.\n\nChosen: **{r['params']['threshold']}**."


def baseline_main(s: Settings) -> str:
    x = load("baseline-dev")["summary"]
    rows = [
        rate_row("All development columns", x["overall"]),
        rate_row("Tuning feeds (suppliers 1–5)", x["by_split"]["tune"]),
        rate_row("Checking feeds (suppliers 6–8)", x["by_split"]["check"]),
    ]
    return "\n".join([RATE_HEAD, *rows])


def baseline_mess(s: Settings) -> str:
    x = load("baseline-dev")["summary"]
    return "\n".join([RATE_HEAD] + [rate_row(k.replace("_", " "), v) for k, v in x["by_mess"].items()])


def baseline_size(s: Settings) -> str:
    x = load("baseline-dev")["summary"]
    return "\n".join([RATE_HEAD] + [rate_row(k, v) for k, v in x["by_gold_size"].items()])


def baseline_nomatch(s: Settings) -> str:
    x = load("baseline-dev")["summary"]
    return "\n".join(
        [
            "| Measure | Count | Rate | 95% interval |\n|---|---|---|---|",
            rate_row("No-match precision", x["no_match"]["precision"]),
            rate_row("No-match recall", x["no_match"]["recall"]),
            rate_row("Partial overlap (never counted correct)", x["partial"]),
        ]
    )


def baseline_errors(s: Settings) -> str:
    cols = load("baseline-dev")["columns"]
    wrong = [c for c in cols if not c["correct"]]
    said_none = sum(1 for c in wrong if not c["predicted"])
    invented = sum(1 for c in wrong if c["predicted"] and not c["gold"])
    other = len(wrong) - said_none - invented
    return (
        f"All {len(wrong)} wrong answers were read by hand. None revealed a wrongly marked gold file. "
        "They fall into three groups:\n"
        f'- **"No match" for a column that has a target ({said_none}).** Headers that share no wording '
        "with the field name: `MOQ`, `Barcode`, `Search Terms`, `QOH`, `Marketing Copy`, `Fit` for target "
        "gender. Most of the baseline's score on no-target columns comes from this same habit.\n"
        f"- **The wrong target ({other}).** Look-alike names: `Wt (g)` → width, `COO` → color, "
        "`Axle Material` → saddle material, `Bar Type` → battery type, `Brake System` → brake fluid base.\n"
        f"- **A target for a column that has none ({invented}).** For example `Trade Price` → price and "
        "`Valve mm` → valve type."
    )


def baseline_confidence(s: Settings) -> str:
    c = load("baseline-dev")["summary"]["confidence"]
    return (
        f"For comparison, the baseline's similarity score reaches 95% accuracy only for the top "
        f"{pct(c['h2_coverage_at_that_threshold'])} of columns, and 99% overall would need "
        f"{pct(c['h3_least_review_for_99pct'])} of columns checked (`results/eval/baseline-dev.json`)."
    )


# ---------------------------------------------------------------- trial


def trial_table(s: Settings) -> str:
    rows = ["| Variant | Right | Cost (£) | Output tokens |", "|---|---|---|---|"]
    by_step = {e["step"]: e for e in costs(s)}
    for v in VARIANTS:
        t = load(f"trial-{v}")
        o = t["summary"]["overall"]
        rows.append(
            f"| {v} | {o['k']}/{o['n']} | {by_step[f'trial {v}']['cost_gbp']:.4f} | {t['usage']['output_tokens']} |"
        )
    return "\n".join(rows)


def trial_confidence(s: Settings) -> str:
    cols = [c for v in VARIANTS for c in load(f"trial-{v}")["columns"]]
    wrong = [c["confidence"] for c in cols if not c["correct"]]
    right = [c["confidence"] for c in cols if c["correct"]]
    hi = sum(x >= 0.85 for x in right)
    return (
        f"**Confidence.** The {len(wrong)} wrong answers had confidence {min(wrong):.2f}–{max(wrong):.2f}; "
        f"{hi} of the {len(right)} right answers had 0.85 or more. An early sign for H2, from far too few "
        "columns to rely on."
    )


# ---------------------------------------------------------------- development runs


def dev_headline(s: Settings) -> str:
    b = load("baseline-dev")["summary"]
    rows = [
        "| Mapper | All columns | Tuning feeds | Checking feeds | No-match precision | No-match recall | Cost (£) |",
        "|---|---|---|---|---|---|---|",
        f"| Baseline (one run, no model) | {pct(b['overall']['rate'])} | {pct(b['by_split']['tune']['rate'])} | "
        f"{pct(b['by_split']['check']['rate'])} | {pct(b['no_match']['precision']['rate'])} | "
        f"{pct(b['no_match']['recall']['rate'])} | 0 |",
    ]
    by_step = {e["step"]: e for e in costs(s)}
    for v in VARIANTS:
        rs = [r["summary"] for r in repeats(v)]
        rows.append(
            f"| AI {v} (three runs) | {span([x['overall']['rate'] for x in rs])} | "
            f"{span([x['by_split']['tune']['rate'] for x in rs])} | "
            f"{span([x['by_split']['check']['rate'] for x in rs])} | "
            f"{span([x['no_match']['precision']['rate'] for x in rs])} | "
            f"{span([x['no_match']['recall']['rate'] for x in rs])} | {by_step[f'dev run {v}']['cost_gbp']:.2f} |"
        )
    n = b["overall"]["n"]
    return "\n".join(rows) + f"\n\nEach run maps the same {n} columns; ranges are the lowest and highest of the three."


def dev_mess(s: Settings) -> str:
    b = load("baseline-dev")["summary"]["by_mess"]
    rows = ["| Kind of mess | Columns | Baseline | AI A | AI B | AI C |", "|---|---|---|---|---|---|"]
    reps = {v: [r["summary"]["by_mess"] for r in repeats(v)] for v in VARIANTS}
    for k, x in b.items():
        cells = [span([r[k]["rate"] for r in reps[v]]) for v in VARIANTS]
        rows.append(f"| {k.replace('_', ' ')} | {x['n']} | {pct(x['rate'])} | " + " | ".join(cells) + " |")
    return "\n".join(rows)


def dev_errors(s: Settings) -> str:
    """Every column any AI run got wrong, with how often and the answers given."""
    seen: dict[tuple[str, str], list[tuple[str, dict]]] = defaultdict(list)
    for v in VARIANTS:
        for r, rep in zip(REPEATS, repeats(v), strict=True):
            for c in rep["columns"]:
                if not c["correct"]:
                    seen[(c["feed"], c["column"])].append((f"{v}{r}", c))
    rows = ["| Supplier | Column | Gold | Wrong in | Answers given | Confidence |", "|---|---|---|---|---|---|"]
    for (feed, col), xs in sorted(seen.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        gold = ", ".join(xs[0][1]["gold"]) or "no match"
        answers = sorted({", ".join(c["predicted"]) or "no match" for _, c in xs})
        confs = [c["confidence"] for _, c in xs]
        runs = " ".join(k for k, _ in xs)
        rows.append(
            f"| {feed} | `{col}` | {gold} | {runs} | {' / '.join(answers)} | {min(confs):.2f}–{max(confs):.2f} |"
        )
    return "\n".join(rows) + f"\n\n{len(seen)} distinct columns were wrong in at least one of the nine runs."


def dev_confidence(s: Settings) -> str:
    t = s.review_threshold
    rows = [
        f"| Run | Wrong answers: highest confidence | At or above {t}: share of columns | Accuracy there | "
        "Accuracy if the rest go to a person | Share a person checks |",
        "|---|---|---|---|---|---|",
    ]
    for v in VARIANTS:
        for r, rep in zip(REPEATS, repeats(v), strict=True):
            wrong = [c["confidence"] for c in rep["columns"] if not c["correct"]]
            c = at_threshold(rep["summary"], t)
            rows.append(
                f"| {v}{r} | {max(wrong):.2f} | {pct(c['coverage'])} | {pct(c['accuracy_above']['rate'])} | "
                f"{pct(c['accuracy_after_review'])} | {pct(c['reviewed_share'])} |"
            )
    return "\n".join(rows)


def dev_agreement(s: Settings) -> str:
    rows = [
        "| Variant | Columns where the three runs agree: correct in run 1 | Columns where they disagree: correct in "
        "run 1 | Run 1 errors flagged by disagreement | "
        f"Run 1 errors flagged by confidence below {s.review_threshold} |",
        "|---|---|---|---|---|",
    ]
    for v in VARIANTS:
        runs = [{(c["feed"], c["column"]): c for c in rep["columns"]} for rep in repeats(v)]
        keys = list(runs[0])
        agree = [k for k in keys if len({tuple(x[k]["predicted"]) for x in runs}) == 1]
        dis = [k for k in keys if k not in set(agree)]
        wrong = [k for k in keys if not runs[0][k]["correct"]]
        low = {k for k in keys if runs[0][k]["confidence"] < s.review_threshold}
        rows.append(
            f"| {v} | {sum(runs[0][k]['correct'] for k in agree)}/{len(agree)} | "
            f"{sum(runs[0][k]['correct'] for k in dis)}/{len(dis)} | "
            f"{sum(k in set(dis) for k in wrong)} of {len(wrong)} ({len(dis)} flagged) | "
            f"{sum(k in low for k in wrong)} of {len(wrong)} ({len(low)} flagged) |"
        )
    return "\n".join(rows)


def dev_hypotheses(s: Settings) -> str:
    v, t = s.frozen_variant, s.review_threshold
    base = load("baseline-dev")["summary"]["overall"]["rate"]
    rs = [r["summary"] for r in repeats(v)]
    gains = [x["overall"]["rate"] - base for x in rs]
    cs = [at_threshold(x, t) for x in rs]
    return (
        "| Hypothesis | Test | Development result (frozen mapper " + v + ", three runs) |\n|---|---|---|\n"
        f"| H1 | At least 20 points above the baseline | {min(gains) * 100:.1f}–{max(gains) * 100:.1f} points above "
        f"({span([x['overall']['rate'] for x in rs])} against {pct(base)}) |\n"
        f"| H2 | At confidence {t} or more: at least 95% correct, covering at least 60% of columns | "
        f"{span([c['accuracy_above']['rate'] for c in cs])} correct, covering "
        f"{span([c['coverage'] for c in cs])} |\n"
        f"| H3 | Columns below {t} checked by a person: at least 99% correct, with under 40% checked | "
        f"{span([c['accuracy_after_review'] for c in cs])} correct, with {span([c['reviewed_share'] for c in cs])} "
        "checked |"
    )


# ---------------------------------------------------------------- enrichment (Phase 5)

ENRICH_METRICS = (
    ("fill", "Missing values filled correctly"),
    ("fill_precision", "Filled values that are right"),
    ("correction", "Wrong given values corrected"),
    ("harm", "Correct given values damaged"),
    ("wrong_product", "Values taken from the look-alike product"),
    ("citation_valid", "Cited pages that state the value"),
)


def enrich(run: str, v: str) -> dict:
    return load(f"enrich-{run}-{v}")


def _kn(x: dict) -> str:
    return "–" if not x["n"] else f"{x['k']}/{x['n']}"


NL = chr(10)
ENRICH_VARIANTS = (("R", "Research"), ("K", "Research, keeping unconfirmed values"), ("N", "No research"))


def enrich_trial(s: Settings) -> str:
    rows = ["| Measure | " + " | ".join(label for _, label in ENRICH_VARIANTS) + " |", "|---|---|---|---|"]
    xs = [enrich("trial", v)["repeats"][0] for v, _ in ENRICH_VARIANTS]
    for key, label in ENRICH_METRICS:
        rows.append(f"| {label} | " + " | ".join(f"{_kn(x[key])} ({pct(x[key]['rate'])})" for x in xs) + " |")
    return NL.join(rows)


def enrich_headline(s: Settings) -> str:
    rows = [
        "| Measure | " + " | ".join(f"{label}, runs 1 / 2 / 3" for _, label in ENRICH_VARIANTS) + " |",
        "|---|---|---|---|",
    ]
    runs = [enrich("run", v)["repeats"] for v, _ in ENRICH_VARIANTS]
    for key, label in ENRICH_METRICS:
        cells = [" / ".join(_kn(x[key]) for x in rs) + f" ({span([x[key]['rate'] for x in rs])})" for rs in runs]
        rows.append(f"| {label} | " + " | ".join(cells) + " |")
    for key, label in (("model_calls", "Model calls"), ("tool_uses", "Searches and page reads")):
        cells = [" / ".join(str(x["run"][key]) for x in rs) for rs in runs]
        rows.append(f"| {label} | " + " | ".join(cells) + " |")
    return NL.join(rows)


def enrich_harm(s: Settings) -> str:
    rows = [
        "| Run | Correct value blanked | Correct value changed to a wrong one | Total damaged |",
        "|---|---|---|---|",
    ]
    for v in ("R", "K"):
        for i, x in enumerate(enrich("run", v)["repeats"], 1):
            o = x["outcomes"]
            rows.append(f"| {v}{i} | {o.get('lost', 0)} | {o.get('harmed', 0)} | {x['harm']['k']}/{x['harm']['n']} |")
    return NL.join(rows)


def _enrich_targets(s: Settings, v: str) -> list[tuple[str, bool]]:
    t = s.review_threshold
    r, n = enrich("run", v)["repeats"], enrich("run", "N")["repeats"]
    cs = [at_threshold(x, t) for x in r]
    acc = [c["accepted"]["rate"] for c in cs]
    cov = [c["fill_coverage"]["rate"] for c in cs]
    harm = [x["harm"]["rate"] for x in r]
    harm_hi = [x["harm"]["wilson95"][1] for x in r]
    wp = [x["wrong_product"]["rate"] for x in r]
    wp_hi = [x["wrong_product"]["wilson95"][1] for x in r]
    gaps = [a["fill"]["rate"] - b["fill"]["rate"] for a, b in zip(r, n, strict=True)]
    return [
        (f"{span(acc)} right, {span(cov)} of missing values filled", min(acc) >= 0.95 and min(cov) >= 0.80),
        (f"{span(harm)} (upper 95% bound up to {pct(max(harm_hi))})", max(harm) <= 0.01),
        (f"{span(wp)} (upper 95% bound up to {pct(max(wp_hi))})", max(wp) <= 0.02),
        (f"{min(gaps) * 100:.1f}–{max(gaps) * 100:.1f} points more", min(gaps) >= 0.20),
    ]


def enrich_hypotheses(s: Settings) -> str:
    t = s.review_threshold
    tests = [
        ("E1", f"At confidence {t} or more: at least 95% of values right, and at least 80% of missing values filled"),
        ("E2", "Harm at or below 1%"),
        ("E3", "Look-alike values at or below 2%"),
        ("E4", "At least 20 points more missing values filled correctly than with no research"),
    ]
    r, k = _enrich_targets(s, "R"), _enrich_targets(s, "K")

    def cell(res: tuple[str, bool]) -> str:
        return f"{res[0]}: {'**Met**' if res[1] else '**Not met**'}"

    rows = [
        "| Target | Test | Research (R), three runs | Research keeping unconfirmed values (K), three runs |",
        "|---|---|---|---|",
    ]
    for (name, test), a, b in zip(tests, r, k, strict=True):
        rows.append(f"| {name} | {test} | {cell(a)} | {cell(b)} |")
    return NL.join(rows)


# ---------------------------------------------------------------- platform outputs (Phase 6)


def publish_formats(s: Settings) -> str:
    d = load("publish")
    rows = ["| Platform file | Products | Problems found by its validator |", "|---|---|---|"]
    for f in d["formats"].values():
        rows.append(f"| `{f['file']}` | {f['rows']} | {len(f['problems'])} |")
    return NL.join(rows)


def publish_summary(s: Settings) -> str:
    d = load("publish")
    pub, cov, cat, q = d["published"], d["coverage"], d["category"], d["queue"]
    src = d["source"]
    return NL.join(
        [
            f"Source: `{src['run']}`, run {src['repeat']}; review threshold {src['threshold']}.",
            "",
            "| Measure | Result |",
            "|---|---|",
            f"| Published values that are right | {_kn(pub)} ({pct(pub['rate'])}; lower 95% bound "
            f"{pct(pub['wilson95'][0])}) |",
            f"| Wanted values published | {_kn(cov)} ({pct(cov['rate'])}) |",
            f"| Values sent to a person | {q['rows']} |",
            f"| Of those, the agent's proposal was right | {d['queue_proposed_right']} |",
            f"| Products put in the right category | {_kn(cat)} ({pct(cat['rate'])}) |",
            f"| Review decisions applied | {d['decisions_applied']} |",
        ]
    )


def publish_queue(s: Settings) -> str:
    rows = ["| Reason sent to a person | Values |", "|---|---|"]
    for reason, n in load("publish")["queue"]["reasons"].items():
        rows.append(f"| {reason} | {n} |")
    return NL.join(rows)


OUTCOME_WORDS = {
    "lost": "correct value blanked",
    "harmed": "correct value changed to a wrong one",
    "filled_wrong": "gap filled with a wrong value",
    "changed_wrong": "wrong value changed to another wrong one",
    "kept_wrong": "wrong value kept",
    "blanked": "wrong value blanked (not corrected)",
}


def _k_results() -> list[list]:
    from feedmapper.enrich.score import score_all
    from feedmapper.publish.prepare import load_answers

    out = []
    for r in REPEATS:
        answers = {k: {"record": k, "fields": v} for k, v in load_answers("enrich-run-K", r).items()}
        out.append(score_all(answers)[0])
    return out


def enrich_errors(s: Settings) -> str:
    """Every value variant K got wrong in any full run, and whether it cleared the review threshold."""
    names = {
        json.loads(x)["id"]: json.loads(x)["given"]["name"]
        for x in (ROOT / "data" / "enrich" / "records.jsonl").read_text(encoding="utf-8").splitlines()
        if x
    }
    seen: dict[tuple[str, str, str], list[tuple[int, float | None]]] = defaultdict(list)
    for r, results in zip(REPEATS, _k_results(), strict=True):
        for x in results:
            if x.outcome in OUTCOME_WORDS:
                seen[(x.record, x.field, x.outcome)].append((r, x.confidence))
    rows = [
        "| Product | Field | What went wrong | Runs | Confidence | Would it be published? |",
        "|---|---|---|---|---|---|",
    ]
    for (rec, f, o), xs in sorted(seen.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        confs = [c for _, c in xs if c is not None]
        lo, hi = (min(confs), max(confs)) if confs else (None, None)
        conf = "–" if lo is None else f"{lo:.2f}" if lo == hi else f"{lo:.2f}–{hi:.2f}"
        pub = (
            "yes"
            if any(c is not None and c >= s.review_threshold for c in confs) and o not in {"lost", "blanked"}
            else "no"
        )
        runs = " ".join(f"K{r}" for r, _ in xs)
        rows.append(f"| {names[rec]} | `{f}` | {OUTCOME_WORDS[o]} | {runs} | {conf} | {pub} |")
    return NL.join(rows)


def enrich_blanks(s: Settings) -> str:
    """Missing values variant K could not fill, by field, across the three full runs."""
    counts: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for results in _k_results():
        for x in results:
            if x.status == "missing":
                counts[x.field][1] += 1
                if x.outcome == "left_blank":
                    counts[x.field][0] += 1
    rows = ["| Field | Left blank / missing, three runs | Of those, the value was on a page |", "|---|---|---|"]
    findable: dict[str, int] = defaultdict(int)
    for results in _k_results():
        for x in results:
            if x.status == "missing" and x.outcome == "left_blank" and x.findable:
                findable[x.field] += 1
    for f, (k, n) in sorted(counts.items(), key=lambda kv: (-kv[1][0], kv[0])):
        if k:
            rows.append(f"| `{f}` | {k}/{n} | {findable[f]} |")
    return NL.join(rows)


def spend(s: Settings) -> str:
    es = costs(s)
    return (
        f"Spend so far: £{sum(e['cost_gbp'] for e in es):.2f} of the £{s.cap_gbp:.0f} cap, over {len(es)} logged steps."
    )


RENDERERS: dict[str, Callable[[Settings], str]] = {
    "baseline-grid": baseline_grid,
    "baseline-main": baseline_main,
    "baseline-mess": baseline_mess,
    "baseline-size": baseline_size,
    "baseline-nomatch": baseline_nomatch,
    "baseline-errors": baseline_errors,
    "baseline-confidence": baseline_confidence,
    "trial-table": trial_table,
    "trial-confidence": trial_confidence,
    "dev-headline": dev_headline,
    "dev-mess": dev_mess,
    "dev-errors": dev_errors,
    "dev-confidence": dev_confidence,
    "dev-agreement": dev_agreement,
    "dev-hypotheses": dev_hypotheses,
    "enrich-trial": enrich_trial,
    "enrich-headline": enrich_headline,
    "enrich-harm": enrich_harm,
    "enrich-hypotheses": enrich_hypotheses,
    "publish-formats": publish_formats,
    "publish-summary": publish_summary,
    "publish-queue": publish_queue,
    "enrich-errors": enrich_errors,
    "enrich-blanks": enrich_blanks,
    "spend": spend,
}


def render(text: str, settings: Settings | None = None) -> str:
    s = settings or load_settings()

    def sub(m: re.Match) -> str:
        name = m.group(2)
        if name not in RENDERERS:
            raise KeyError(f"unknown generated block {name!r}")
        return f"{m.group(1)}{RENDERERS[name](s).rstrip()}\n{m.group(4)}"

    return BLOCK.sub(sub, text)


def outside_blocks(text: str) -> str:
    return BLOCK.sub("", text)


def write_all(paths: tuple[Path, ...] = DOCS) -> list[Path]:
    changed = []
    for p in paths:
        old = p.read_text(encoding="utf-8")
        new = render(old)
        if new != old:
            p.write_text(new, encoding="utf-8", newline="\n")
            changed.append(p)
    return changed
