"""Build the static demo page (docs/index.html) from the committed results. No model calls, no network.

Every figure on the page is read from a results file at build time, and a test rebuilds the page and
compares it with the committed copy, so the page cannot drift from the results.
"""

from __future__ import annotations

import csv
import json
from html import escape
from pathlib import Path

from feedmapper.config import ROOT, Settings, load_settings
from feedmapper.enrich.paths import ENRICH_DIR
from feedmapper.enrich.score import norm
from feedmapper.publish import OUT_DIR, SUMMARY
from feedmapper.publish.formats import FORMATS
from feedmapper.publish.prepare import SOURCE_REPEAT, SOURCE_RUN, clean, load_answers
from feedmapper.report import _enrich_targets, enrich, pct
from feedmapper.schema import load_target_schema

SITE = ROOT / "docs" / "index.html"
LIVE = ROOT / "results" / "live"
FEATURED = "p01"  # brake pads: two corrections, three fills, one value sent to review, a look-alike on the web
REPO = "https://github.com/tomblackman22-lgtm/ai-product-feed-mapper"
NL = chr(10)
LABELS = {
    "name": "Product name",
    "brand": "Brand",
    "category": "Category",
    "manufacturer": "Manufacturer",
    "mpn": "Part number (MPN)",
    "gtin": "Barcode (GTIN)",
    "weight": "Weight",
    "countryOfOrigin": "Country of origin",
}

CSS = """
:root{--fg:#1b1b1b;--muted:#555;--bg:#fff;--line:#d0d0d0;--soft:#f4f4f2;--ok:#1d6b35;--warn:#8a4b00;--bad:#a1121d}
@media (prefers-color-scheme:dark){:root{--fg:#ececec;--muted:#b0b0b0;--bg:#161616;--line:#3a3a3a;--soft:#222;
--ok:#7fd49a;--warn:#f0b35e;--bad:#ff8a8a}}
*{box-sizing:border-box}
body{margin:0;font:16px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;color:var(--fg);background:var(--bg)}
main{max-width:60rem;margin:0 auto;padding:1rem}
.notice{background:var(--soft);border:2px solid var(--fg);padding:.6rem .9rem;font-weight:600}
h1{font-size:1.6rem;margin:.8rem 0 .3rem}h2{font-size:1.25rem;margin-top:2rem;border-bottom:1px solid var(--line)}
h3{font-size:1.05rem}
.lede{color:var(--muted)}
.scroll{overflow-x:auto;max-width:100%;border:1px solid var(--line);margin:.5rem 0}
table{border-collapse:collapse;width:100%;font-size:.9rem}
th,td{border-bottom:1px solid var(--line);padding:.35rem .5rem;text-align:left;vertical-align:top}
th{background:var(--soft)}
td.num{text-align:right;white-space:nowrap}
code,pre{font-family:ui-monospace,Consolas,monospace;font-size:.85rem}
pre{white-space:pre-wrap;word-break:break-word;background:var(--soft);padding:.6rem;margin:.4rem 0}
.tag{display:inline-block;font-weight:600;white-space:nowrap}
.ok{color:var(--ok)}.warn{color:var(--warn)}.bad{color:var(--bad)}
details{margin:.4rem 0}summary{cursor:pointer;font-weight:600}
ol.steps li{margin:.2rem 0}
footer{color:var(--muted);font-size:.85rem;margin:2rem 0}
"""


def _e(x: object) -> str:
    return escape(str(x))


def _table(head: list[str], rows: list[list[str]], num: set[int] | None = None) -> str:
    """rows hold ready-made HTML; head is plain text."""
    num = num or set()
    th = "".join(f"<th>{_e(h)}</th>" for h in head)

    def cell(i: int, c: str) -> str:
        return f'<td class="num">{c}</td>' if i in num else f"<td>{c}</td>"

    body = "".join("<tr>" + "".join(cell(i, c) for i, c in enumerate(r)) + "</tr>" for r in rows)
    return f'<div class="scroll"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def _n(k: int, one: str, many: str | None = None) -> str:
    return f"{k} {one if k == 1 else many or one + 's'}"


def _tag(kind: str, text: str) -> str:
    mark = {"ok": "✔", "warn": "⚑", "bad": "✘"}[kind]
    return f'<span class="tag {kind}">{mark} {_e(text)}</span>'


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines() if x]


def _rows_of(path: Path) -> tuple[list[str], list[dict[str, str]]]:
    delim = chr(9) if path.suffix == ".tsv" else ","
    with path.open(encoding="utf-8", newline="") as f:
        r = csv.DictReader(f, delimiter=delim, quoting=csv.QUOTE_NONE if delim == chr(9) else csv.QUOTE_MINIMAL)
        return list(r.fieldnames or []), list(r)


# ------------------------------------------------------------------------------------- sections


def _headline(s: Settings) -> str:
    tests = [
        ("E1", f"At confidence {s.review_threshold} or more: at least 95% right and 80% of missing values filled"),
        ("E2", "Correct values damaged: 1% or less"),
        ("E3", "Values taken from a look-alike product: 2% or less"),
        ("E4", "At least 20 points more missing values filled than with no research"),
    ]
    rows = []
    for (name, test), (result, ok) in zip(tests, _enrich_targets(s, "K"), strict=True):
        rows.append([_e(name), _e(test), _e(result), _tag("ok", "Met") if ok else _tag("bad", "Not met")])
    p = json.loads(SUMMARY.read_text(encoding="utf-8"))
    pub, cov = p["published"], p["coverage"]
    files = "".join(
        f"<li><code>{_e(f['file'])}</code>: {f['rows']} products, {len(f['problems'])} validator problems</li>"
        for f in p["formats"].values()
    )
    return (
        "<h2>Results</h2>"
        "<p>Research agent with the keep-unconfirmed-values rule (variant K), 40 synthetic products, three runs "
        "each. Ranges are across the three runs.</p>"
        + _table(["Target", "Test", "Result", "Verdict"], rows)
        + "<p>Published to the three platforms (one run):</p><ul>"
        + f"<li>{pub['k']} of {pub['n']} published values right ({pct(pub['rate'])}; lower 95% bound "
        f"{pct(pub['wilson95'][0])})</li>"
        + f"<li>{cov['k']} of {cov['n']} wanted values published ({pct(cov['rate'])}); "
        f"{p['queue']['rows']} sent to a person</li>" + files + "</ul>"
    )


def _walkthrough(s: Settings) -> str:
    schema = load_target_schema()
    rec = next(r for r in _jsonl(ENRICH_DIR / "records.jsonl") if r["id"] == FEATURED)
    item_path = ROOT / "results" / "runs" / SOURCE_RUN / "items" / f"{FEATURED}-r{SOURCE_REPEAT}.json"
    item = json.loads(item_path.read_text(encoding="utf-8"))
    truth = json.loads((ENRICH_DIR / "truth" / "truth.json").read_text(encoding="utf-8"))["records"][FEATURED]
    pages = {p["id"]: p for p in _jsonl(ENRICH_DIR / "web" / "pages.jsonl")}
    answer = load_answers()[FEATURED]
    g = rec["given"]
    t = s.review_threshold

    def label(f: str) -> str:
        return _e(LABELS.get(f) or schema.field(f).label)

    given_rows = [[label(k), _e(v)] for k, v in g.items()] + [[label(f), _e(v)] for f, v in rec["fields"].items()]
    steps = []
    for c in item["tool_calls"]:
        if c["name"] == "search":
            steps.append(f"<li>Searched for <q>{_e(c['input'].get('query', ''))}</q></li>")
        else:
            pid = c["input"].get("page", "")
            title = pages[pid]["title"] if pid in pages else pid
            steps.append(f"<li>Read <code>{_e(pid)}</code>: {_e(title)}</li>")
    cited = sorted({a.get("source") for a in answer.values() if a.get("source")})
    page_text = "".join(
        f"<details><summary>{_e(pid)}: {_e(pages[pid]['title'])}</summary><pre>{_e(pages[pid]['text'])}</pre></details>"
        for pid in cited
        if pid in pages
    )

    rows = []
    for f in rec["wanted"]:
        a = answer.get(f, {})
        given = rec["fields"].get(f, "")
        value = a.get("value") or ""
        conf = a.get("confidence")
        ok_value, why = clean(f, value, schema)
        if ok_value is not None and conf is not None and float(conf) >= t:
            outcome = _tag("ok", "Published")
        else:
            outcome = _tag("warn", "To review: " + (why or f"confidence below {t}"))
        if not given:
            change = "Filled a gap"
        elif norm(f, given) == norm(f, value):
            change = "Confirmed"
        else:
            change = "Corrected"
        right = norm(f, value) == norm(f, truth["values"][f])
        check = _tag("ok", "Right") if right else _tag("bad", "Wrong")
        rows.append(
            [
                label(f),
                _e(given) or "<em>missing</em>",
                _e(value) or "<em>none</em>",
                _e("" if conf is None else f"{float(conf):.2f}"),
                f"<code>{_e(a.get('source') or '')}</code>",
                _e(change),
                outcome,
                check,
            ]
        )

    sku = next(o["sku"] for o in _jsonl(ENRICH_DIR / "offers.jsonl") if o["id"] == FEATURED)
    outputs = []
    for name, _, _ in FORMATS.values():
        head, rs = _rows_of(OUT_DIR / name)
        key = "id" if name.endswith(".tsv") else "SKU"
        row = next(r for r in rs if r.get(key) == sku)
        filled = [[f"<code>{_e(h)}</code>", _e(row[h])] for h in head if row.get(h)]
        outputs.append(f"<h4><code>{_e(name)}</code></h4>" + _table(["Column", "Value"], filled))

    decoy = truth["decoy_values"]["mpn"] if truth.get("decoy") else ""
    return (
        f"<h2>Walkthrough: {_e(g['name'])}</h2>"
        "<h3>1. What the supplier sent</h3>"
        "<p>Some details are missing and some are wrong, on purpose. The system is not told which.</p>"
        + _table(["Field", "Value"], given_rows)
        + "<h3>2. What the agent did</h3>"
        f"<p>Model <code>{_e(item['calls'][0]['model'])}</code>, {len(item['calls'])} calls. "
        "It has two tools: search the synthetic web, and read a page.</p>"
        f'<ol class="steps">{"".join(steps)}</ol>'
        + (
            f"<p>The web also has a look-alike product with part number <code>{_e(decoy)}</code>, one character "
            "away. The agent did not take its values.</p>"
            if decoy
            else ""
        )
        + "<p>The pages it cited (synthetic):</p>"
        + page_text
        + "<h3>3. Each value, and what happened to it</h3>"
        f"<p>Published only at confidence {t} or more and when the value is valid; otherwise sent to a person. "
        "The last column is the check against the synthetic truth, which the system never sees.</p>"
        + _table(
            ["Field", "Supplier said", "Agent's value", "Confidence", "Source", "Change", "Outcome", "Check"], rows
        )
        + "<h3>4. The product in each platform file</h3>"
        "<p>Only filled columns are shown. The Google feed has no barcode: the synthetic ones use a range Google "
        "rejects.</p>" + "".join(outputs)
    )


def _queue() -> str:
    p = json.loads(SUMMARY.read_text(encoding="utf-8"))
    rows = [[_e(r), str(n)] for r, n in p["queue"]["reasons"].items()]
    _, q = _rows_of(OUT_DIR / "review-queue.csv")
    sample = [
        [_e(r["product"]), _e(r["field"]), _e(r["given"]), _e(r["proposed"]), _e(r["confidence"]), _e(r["reason"])]
        for r in q[:8]
    ]
    return (
        "<h2>The review queue</h2>"
        f"<p>{p['queue']['rows']} values across all 40 products were held back for a person. In "
        f"{p['queue_proposed_right']} of them the agent's proposal was right, so most of the work is confirming. "
        "A person writes accept, reject or a replacement value, and the next publish applies it.</p>"
        + _table(["Reason", "Values"], rows, {1})
        + "<p>The first rows of the queue:</p>"
        + _table(["Product", "Field", "Supplier said", "Agent proposed", "Confidence", "Reason"], sample)
    )


def _live(s: Settings) -> str:
    files = sorted(LIVE.glob("*.json")) if LIVE.exists() else []
    if not files:
        return ""
    schema = load_target_schema()
    t = s.review_threshold
    out = [
        "<h2>Live demo: real products (unscored)</h2>",
        '<p class="notice">Real, publicly listed products, researched by the same agent with live web search. '
        "Not scored: there is no answer key. Check every value against its source. Values below the review "
        "threshold would go to a person.</p>",
    ]
    for f in files:
        d = json.loads(f.read_text(encoding="utf-8"))
        rows = []
        for fid, v in d["fields"].items():
            src = v.get("source") or ""
            link = f'<a href="{_e(src)}">{_e(src)}</a>' if src.startswith(("http://", "https://")) else _e(src)
            if not v.get("value"):
                outcome = _tag("warn", "Not found")
            elif v["confidence"] >= t and v.get("source_seen"):
                outcome = _tag("ok", "Would publish")
            elif not v.get("source_seen"):
                outcome = _tag("warn", "To review: source not among pages read")
            else:
                outcome = _tag("warn", f"To review: confidence below {t}")
            label = LABELS.get(fid) or schema.field(fid).label
            rows.append([_e(label), _e(v.get("value") or ""), _e(f"{v['confidence']:.2f}"), link, outcome])
        out.append(
            f"<h3>{_e(d['product'])}</h3><p>Researched {_e(d['date'])} with <code>{_e(d['model'])}</code>: "
            f"{_n(len(d['calls']), 'model call')}, {_n(d['searches'], 'web search', 'web searches')}.</p>"
        )
        out.append(_table(["Field", "Value", "Confidence", "Source", "Outcome"], rows))
    return "".join(out)


def build(settings: Settings | None = None) -> str:
    s = settings or load_settings()
    k = enrich("run", "K")
    calls = sum(x["run"]["model_calls"] for x in k["repeats"])
    body = (
        '<p class="notice" role="note">Sample data: every product, brand, page and value on this page is synthetic, '
        "made up for testing, except where a section says otherwise.</p>"
        "<h1>AI Product Feed Mapper</h1>"
        '<p class="lede">An AI agent researches each product a supplier sends, fills in missing details and '
        "corrects wrong ones, citing a page for each. It holds back anything it is unsure of for a person, then "
        "writes the result as Shopify, WooCommerce and Google Merchant import files.</p>"
        + _headline(s)
        + _walkthrough(s)
        + _queue()
        + _live(s)
        + f"<footer><p>Recorded results only: this page makes no model calls. Built from the files in "
        f"<code>results/</code> ({calls} recorded model calls across the three variant K runs). "
        f'Code and full write-up: <a href="{REPO}">{_e(REPO)}</a>.</p></footer>'
    )
    return (
        "<!DOCTYPE html>" + NL + '<html lang="en-GB"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        "<title>AI Product Feed Mapper: demo (sample data)</title>"
        f"<style>{CSS}</style></head><body><main>{body}</main></body></html>" + NL
    )


def write(path: Path = SITE) -> bool:
    html = build()
    old = path.read_text(encoding="utf-8") if path.exists() else None
    if old == html:
        return False
    path.write_text(html, encoding="utf-8", newline=NL)
    return True
