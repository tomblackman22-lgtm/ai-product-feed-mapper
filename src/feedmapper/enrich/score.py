"""Scoring enrichment against the truth known by construction (docs/DATA.md, section 5).

An agent's answer for one record is {"record": id, "fields": {field: {"value", "confidence", "source"}}}.
A value of None means "leave this blank for a person". A field the agent does not mention keeps
whatever the record already had.

Every field of every record falls in exactly one outcome:
- missing from the record: filled_right, filled_wrong or left_blank;
- wrong in the record: corrected, kept_wrong, changed_wrong or blanked;
- correct in the record: kept, harmed (changed to a wrong value) or lost (blanked).
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass

from feedmapper.evaluate import CONFIDENCE_GRID, rate
from feedmapper.generator.products import COUNTRY_ISO

ISO_COUNTRY = {v.lower(): k.lower() for k, v in COUNTRY_ISO.items()}
SPEC_LINE = re.compile(r"^- [^:]+: (.+)$", re.M)


def norm(field: str, value: str | None) -> str | None:
    """Compare values the way a person would: units, codes and letter case don't matter."""
    if value is None:
        return None
    v = " ".join(str(value).split()).lower()
    if not v:
        return None
    if field == "weight":
        m = re.fullmatch(r"([\d.]+)\s*(g|kg|grams?)?", v)
        if m:
            n = float(m.group(1)) * (1000 if m.group(2) == "kg" else 1)
            return f"{round(n)} g"
    if field == "countryOfOrigin":
        return ISO_COUNTRY.get(v, v)
    return v


def page_values(text: str) -> list[str]:
    """The values a page states in its specification list."""
    return SPEC_LINE.findall(text)


def supports(field: str, value: str, text: str) -> bool:
    want = norm(field, value)
    return any(norm(field, v) == want for v in page_values(text))


@dataclass(frozen=True)
class FieldResult:
    record: str
    field: str
    status: str  # missing, wrong or correct in the record
    outcome: str
    proposed: bool  # the agent asserted a value for this field
    right: bool  # the final value equals the truth
    confidence: float | None
    source: str | None
    cited_ok: bool | None  # None when nothing was proposed
    findable: bool  # the true value is on a page about this product
    from_decoy: bool  # a wrong value taken from the sibling product
    has_decoy: bool  # a sibling product with a nearby part number is on the web


def score_record(
    answer: dict, record: dict, truth: dict, pages: dict[str, str], owners: dict[str, dict]
) -> list[FieldResult]:
    out = []
    given = record["fields"]
    said = answer.get("fields", {})
    own_pages = [pid for pid, o in owners.items() if o["product"] == record["id"]]
    for f, true_v in truth["values"].items():
        status = truth["status"][f]
        a = said.get(f)
        final = a.get("value") if a is not None else given.get(f)
        right = norm(f, final) == norm(f, true_v)
        if status == "missing":
            outcome = "left_blank" if final is None else "filled_right" if right else "filled_wrong"
        elif status == "wrong":
            if final is None:
                outcome = "blanked"
            elif right:
                outcome = "corrected"
            elif norm(f, final) == norm(f, given.get(f)):
                outcome = "kept_wrong"
            else:
                outcome = "changed_wrong"
        else:
            outcome = "lost" if final is None else "kept" if right else "harmed"
        proposed = a is not None and a.get("value") is not None
        source = a.get("source") if a else None
        cited_ok = None
        if proposed:
            cited_ok = bool(source) and source in pages and supports(f, a["value"], pages[source])
        decoy_v = truth.get("decoy_values", {}).get(f)
        from_decoy = (
            proposed
            and not right
            and decoy_v is not None
            and norm(f, final) == norm(f, decoy_v)
            and owners.get(source or "", {}).get("product") == truth.get("decoy")
        )
        findable = any(supports(f, true_v, pages[pid]) for pid in own_pages)
        conf = float(a["confidence"]) if proposed and a.get("confidence") is not None else None
        out.append(
            FieldResult(
                record["id"],
                f,
                status,
                outcome,
                proposed,
                right,
                conf,
                source,
                cited_ok,
                findable,
                bool(from_decoy),
                truth.get("decoy") is not None,
            )
        )
    return out


def confidence_curve(results: list[FieldResult]) -> list[dict]:
    """For each threshold: how right the values above it are, and how many missing values they fill."""
    props = [r for r in results if r.proposed and r.confidence is not None]
    findable_missing = sum(1 for r in results if r.status == "missing" and r.findable)
    curve = []
    for t in CONFIDENCE_GRID:
        above = [r for r in props if r.confidence >= t]
        filled = sum(1 for r in above if r.status == "missing" and r.right)
        curve.append(
            {
                "threshold": t,
                "accepted": rate(sum(r.right for r in above), len(above)),
                "fill_coverage": rate(filled, findable_missing),
            }
        )
    return curve


def summarise(results: list[FieldResult]) -> dict:
    by = Counter(r.outcome for r in results)
    status = Counter(r.status for r in results)
    missing_findable = [r for r in results if r.status == "missing" and r.findable]
    props = [r for r in results if r.proposed]
    decoy_props = [r for r in props if r.has_decoy]
    curve = confidence_curve(results)
    e1 = next((c for c in curve if c["accepted"]["n"] and c["accepted"]["rate"] >= 0.95), None)
    return {
        "fields": len(results),
        "outcomes": dict(sorted(by.items())),
        "fill": rate(by["filled_right"], status["missing"]),
        "fill_findable": rate(sum(r.outcome == "filled_right" for r in missing_findable), len(missing_findable)),
        "fill_precision": rate(by["filled_right"], by["filled_right"] + by["filled_wrong"]),
        "correction": rate(by["corrected"], status["wrong"]),
        "harm": rate(by["harmed"] + by["lost"], status["correct"]),
        "wrong_product": rate(sum(r.from_decoy for r in props), len(decoy_props)),
        "left_blank": rate(by["left_blank"], status["missing"]),
        "citation_valid": rate(sum(bool(r.cited_ok) for r in props), len(props)),
        "confidence": {
            "curve": curve,
            "e1_lowest_threshold_at_95pct": e1["threshold"] if e1 else None,
            "e1_fill_coverage_at_that_threshold": e1["fill_coverage"]["rate"] if e1 else None,
        },
    }


def load_world(data_dir=None) -> tuple[list[dict], dict, dict[str, str]]:
    """Records, truth and page texts. For scoring only: no agent code may call this."""
    import json

    from feedmapper.enrich.world import ENRICH_DIR

    d = data_dir or ENRICH_DIR
    records = [json.loads(x) for x in (d / "records.jsonl").read_text(encoding="utf-8").splitlines() if x]
    truth = json.loads((d / "truth" / "truth.json").read_text(encoding="utf-8"))
    pages = {}
    for line in (d / "web" / "pages.jsonl").read_text(encoding="utf-8").splitlines():
        if line:
            p = json.loads(line)
            pages[p["id"]] = p["text"]
    return records, truth, pages


def score_all(answers: dict[str, dict], data_dir=None, only=None) -> tuple[list[FieldResult], dict]:
    """Score one answer per record (a record with no answer keeps its fields unchanged).

    `only` limits scoring to those record ids, e.g. the trial's ten products."""
    records, truth, pages = load_world(data_dir)
    results = []
    for rec in records:
        if only is not None and rec["id"] not in only:
            continue
        ans = answers.get(rec["id"], {"record": rec["id"], "fields": {}})
        results += score_record(ans, rec, truth["records"][rec["id"]], pages, truth["pages"])
    return results, summarise(results)
