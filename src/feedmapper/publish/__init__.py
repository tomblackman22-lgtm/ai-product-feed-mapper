"""Phase 6: publish enriched products to Shopify, WooCommerce and Google Merchant, with a review queue.

`publish()` writes the three platform files and the review queue to results/outputs/, checks each
file with its validator, and measures the published values against the synthetic truth.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from feedmapper.config import ROOT, Settings
from feedmapper.enrich.paths import ENRICH_DIR
from feedmapper.enrich.score import norm
from feedmapper.evaluate import rate
from feedmapper.publish.formats import FORMATS
from feedmapper.publish.prepare import (
    CATEGORIES,
    SOURCE_REPEAT,
    SOURCE_RUN,
    Product,
    QueueRow,
    load_answers,
    load_decisions,
    prepare,
    write_queue,
)
from feedmapper.schema import load_target_schema

OUT_DIR = ROOT / "results" / "outputs"
DECISIONS = ROOT / "data" / "review" / "decisions.csv"
SUMMARY = ROOT / "results" / "eval" / "publish.json"


def measure(products: list[Product], queue: list[QueueRow], data_dir: Path = ENRICH_DIR) -> dict:
    """Published values against the synthetic truth. Only this function reads the truth."""
    truth = json.loads((data_dir / "truth" / "truth.json").read_text(encoding="utf-8"))["records"]
    shopify_id = {k: c.shopify_id for k, c in CATEGORIES.items()}
    published = right = wanted = 0
    wrong = []
    for p in products:
        t = truth[p.id]
        wanted += len(t["values"])
        for f, v in sorted(p.values.items()):
            published += 1
            if norm(f, v) == norm(f, t["values"][f]):
                right += 1
            else:
                wrong.append({"record": p.id, "field": f, "published": v, "true": t["values"][f]})
    queued_right = sum(
        1
        for q in queue
        if q.field in truth[q.record]["values"]
        and q.proposed
        and norm(q.field, q.proposed) == norm(q.field, truth[q.record]["values"][q.field])
    )
    cats = sum(1 for p in products if p.category and p.category.id == shopify_id[truth[p.id]["category"]])
    return {
        "products": len(products),
        "wanted": wanted,
        "published": rate(right, published),
        "coverage": rate(published, wanted),
        "queue": {"rows": len(queue), "reasons": dict(sorted(Counter(q.reason for q in queue).items()))},
        "queue_proposed_right": queued_right,
        "category": rate(cats, len(products)),
        "wrong": wrong,
    }


def publish(
    settings: Settings,
    out_dir: Path = OUT_DIR,
    decisions: Path | None = DECISIONS,
    runs: Path | None = None,
    summary: Path | None = SUMMARY,
) -> dict:
    schema = load_target_schema()
    answers = load_answers(SOURCE_RUN, SOURCE_REPEAT, runs)
    products, queue = prepare(answers, schema, settings.review_threshold, load_decisions(decisions))
    out_dir.mkdir(parents=True, exist_ok=True)
    files = {}
    for key, (name, write, validate) in FORMATS.items():
        path = out_dir / name
        write(products, schema, path)
        problems = validate(path, schema)
        files[key] = {"file": name, "rows": len(products), "problems": [list(x) for x in problems]}
    write_queue(queue, out_dir / "review-queue.csv")
    result = {
        "source": {"run": SOURCE_RUN, "repeat": SOURCE_REPEAT, "threshold": settings.review_threshold},
        "decisions_applied": len(load_decisions(decisions)),
        "formats": files,
        **measure(products, queue),
    }
    if summary is not None:
        summary.parent.mkdir(parents=True, exist_ok=True)
        summary.write_text(
            json.dumps(result, indent=1, ensure_ascii=False) + chr(10), encoding="utf-8", newline=chr(10)
        )
    return result
