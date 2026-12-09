"""The evaluation harness: score a mapper's output against the gold mappings.

Rules (docs/DATA.md section 3, docs/EVALUATION.md):
- An answer is correct when it equals the gold set or one of the alternatives fixed in the gold file.
- Partial overlap with the gold set is counted separately and is never correct.
- "No match" is scored like any other answer, and its precision and recall are reported as well.
- Every rate carries a Wilson 95% interval.

This module reads gold files. Mappers never import it.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Iterable
from dataclasses import asdict, dataclass
from pathlib import Path

from feedmapper.feeds import DEV_DIR, load_feed
from feedmapper.generator.columns import MESS_KINDS
from feedmapper.gold import GoldColumn, load_gold
from feedmapper.mappers.base import FeedMapping, Mapper
from feedmapper.mappers.baseline import BaselineMapper
from feedmapper.schema import TargetSchema, load_target_schema

RESULTS_DIR = Path(__file__).resolve().parents[2] / "results" / "eval"
THRESHOLD_GRID = tuple(round(0.30 + 0.05 * i, 2) for i in range(13))  # 0.30 to 0.90


@dataclass(frozen=True)
class ColumnResult:
    feed: str
    column: str
    predicted: tuple[str, ...]
    gold: tuple[str, ...]
    alternatives: tuple[tuple[str, ...], ...]
    correct: bool
    partial: bool  # overlaps the gold set without being accepted
    mess: tuple[str, ...]
    concept: str
    confidence: float
    reason: str


def score_feed(mapping: FeedMapping, gold: dict[str, GoldColumn]) -> list[ColumnResult]:
    mapped = {c.column: c for c in mapping.columns}
    if set(mapped) != set(gold):
        missing, extra = sorted(set(gold) - set(mapped)), sorted(set(mapped) - set(gold))
        raise ValueError(f"{mapping.feed}: columns differ from gold; missing {missing}, unexpected {extra}")
    out = []
    for name, g in gold.items():  # gold order = file order
        m = mapped[name]
        correct = g.accepts(m.targets)
        out.append(
            ColumnResult(
                feed=mapping.feed,
                column=name,
                predicted=tuple(sorted(m.targets)),
                gold=tuple(sorted(g.targets)),
                alternatives=tuple(tuple(sorted(a)) for a in g.alternatives),
                correct=correct,
                partial=not correct and bool(m.targets & g.targets),
                mess=g.mess,
                concept=g.concept,
                confidence=m.confidence,
                reason=m.reason,
            )
        )
    return out


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for k successes in n trials."""
    if n == 0:
        return (0.0, 1.0)
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return (max(0.0, centre - half), min(1.0, centre + half))


def rate(k: int, n: int) -> dict:
    lo, hi = wilson(k, n)
    return {"k": k, "n": n, "rate": round(k / n, 4) if n else None, "wilson95": [round(lo, 4), round(hi, 4)]}


def accuracy(results: Iterable[ColumnResult]) -> dict:
    rs = list(results)
    return rate(sum(r.correct for r in rs), len(rs))


def summarise(results: list[ColumnResult], splits: dict[str, str]) -> dict:
    def accepts_none(r: ColumnResult) -> bool:
        return not r.gold or () in r.alternatives

    predicted_none = [r for r in results if not r.predicted]
    gold_none = [r for r in results if not r.gold]
    by_mess = {k: accuracy(r for r in results if k in r.mess) for k in MESS_KINDS}
    by_mess["clean"] = accuracy(r for r in results if not r.mess)
    return {
        "overall": accuracy(results),
        "by_split": {s: accuracy(r for r in results if splits[r.feed] == s) for s in ("tune", "check")},
        "by_supplier": {f: accuracy(r for r in results if r.feed == f) for f in splits},
        "by_mess": by_mess,
        "by_gold_size": {
            "no match": accuracy(r for r in results if len(r.gold) == 0),
            "one target": accuracy(r for r in results if len(r.gold) == 1),
            "several targets": accuracy(r for r in results if len(r.gold) > 1),
        },
        "no_match": {
            "precision": rate(sum(accepts_none(r) for r in predicted_none), len(predicted_none)),
            "recall": rate(sum(not r.predicted for r in gold_none), len(gold_none)),
        },
        "partial": rate(sum(r.partial for r in results), len(results)),
        "confidence": confidence_analysis(results),
    }


CONFIDENCE_GRID = tuple(round(0.05 * i, 2) for i in range(21))  # 0.00 to 1.00


def confidence_analysis(results: list[ColumnResult]) -> dict:
    """For each threshold: how many columns sit at or above it, and how many of those are correct
    (H2); and, sending the rest to a person who is assumed always right, the overall accuracy and
    the share a person checks (H3)."""
    n = len(results)
    curve = []
    for t in CONFIDENCE_GRID:
        above = [r for r in results if r.confidence >= t]
        k = sum(r.correct for r in above)
        curve.append(
            {
                "threshold": t,
                "above": len(above),
                "coverage": round(len(above) / n, 4) if n else None,
                "accuracy_above": rate(k, len(above)),
                "reviewed_share": round((n - len(above)) / n, 4) if n else None,
                "accuracy_after_review": round((k + n - len(above)) / n, 4) if n else None,
            }
        )
    h2 = [c for c in curve if c["accuracy_above"]["n"] and c["accuracy_above"]["rate"] >= 0.95]
    h3 = [c for c in curve if c["accuracy_after_review"] is not None and c["accuracy_after_review"] >= 0.99]
    return {
        "curve": curve,
        "h2_lowest_threshold_at_95pct": min(h2, key=lambda c: c["threshold"])["threshold"] if h2 else None,
        "h2_coverage_at_that_threshold": min(h2, key=lambda c: c["threshold"])["coverage"] if h2 else None,
        "h3_least_review_for_99pct": min(c["reviewed_share"] for c in h3) if h3 else None,
    }


def dev_suppliers(data_dir: Path = DEV_DIR) -> list[dict]:
    return json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))["suppliers"]


def fingerprint(data_dir: Path = DEV_DIR) -> str:
    """SHA-256 over the manifest, feeds and gold files, so a result names the exact data it scored."""
    h = hashlib.sha256()
    for p in sorted(data_dir.rglob("*")):
        if p.is_file() and p.suffix in (".csv", ".json"):
            h.update(p.relative_to(data_dir).as_posix().encode())
            h.update(p.read_bytes())
    return h.hexdigest()


def run_mapper(mapper: Mapper, schema: TargetSchema, suppliers: list[dict], data_dir: Path) -> list[ColumnResult]:
    results: list[ColumnResult] = []
    for s in suppliers:
        mapping = mapper.map_feed(load_feed(data_dir / s["feed"]), schema)
        results += score_feed(mapping, load_gold(data_dir / s["gold"]))
    return results


def tune_baseline(schema: TargetSchema, suppliers: list[dict], data_dir: Path) -> tuple[float, list[dict]]:
    """Pick the baseline's no-match threshold on the tuning feeds only. Ties go to the lower threshold."""
    tune = [s for s in suppliers if s["split"] == "tune"]
    curve = []
    for t in THRESHOLD_GRID:
        acc = accuracy(run_mapper(BaselineMapper(t), schema, tune, data_dir))
        curve.append({"threshold": t, **acc})
    best = max(curve, key=lambda c: (c["rate"], -c["threshold"]))
    return best["threshold"], curve


def evaluate_baseline(data_dir: Path = DEV_DIR, out: Path | None = None) -> dict:
    """Tune the baseline on the tuning feeds, score it on every development feed, write the results file."""
    schema = load_target_schema()
    suppliers = dev_suppliers(data_dir)
    threshold, curve = tune_baseline(schema, suppliers, data_dir)
    results = run_mapper(BaselineMapper(threshold), schema, suppliers, data_dir)
    manifest = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))
    report = {
        "run": "baseline-dev",
        "mapper": "baseline",
        "params": {"threshold": threshold},
        "data": {
            "dir": data_dir.name,
            "seed": manifest["seed"],
            "generator_version": manifest["generator_version"],
            "fingerprint": fingerprint(data_dir),
        },
        "tuning": {"split": "tune", "grid": curve, "chosen_threshold": threshold},
        "summary": summarise(results, {s["slug"]: s["split"] for s in suppliers}),
        "columns": [asdict(r) for r in results],
    }
    out = out or RESULTS_DIR / "baseline-dev.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return report
