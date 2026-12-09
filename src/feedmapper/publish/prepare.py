"""Turn an enrichment run into products ready to publish, and a queue of what a person must check.

A value is published only when the agent gave it with confidence at or above the review threshold
and it is readable and allowed: a real weight, a barcode with a valid check digit, a country we can
code, a value the taxonomy lists. Everything else goes to the review queue with the reason. A
person's decisions (accept, reject or a replacement value) are applied on the next publish.

Nothing here reads the synthetic truth: that is only for measuring (see measure.py).
"""

from __future__ import annotations

import csv
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from feedmapper.config import ROOT
from feedmapper.enrich.paths import ENRICH_DIR
from feedmapper.generator.products import CATEGORIES, COUNTRY_ISO
from feedmapper.schema import Category, TargetSchema

# D31: variant K carries forward; its first full run is the input.
SOURCE_RUN = "enrich-run-K"
SOURCE_REPEAT = 1

# Words in a supplier's category label or product name, checked in this order (D32). "Tubeless"
# comes first because it contains "tube" but names a tyre; "chainring" before "chain"; "pad" before
# "disc", because pad names can mention disc brakes.
CATEGORY_WORDS = (
    ("tubeless", "tyres"),
    ("chainring", "chainrings"),
    ("cassette", "cassettes"),
    ("chain", "chains"),
    ("pad", "pads"),
    ("rotor", "rotors"),
    ("disc", "rotors"),
    ("lever", "levers"),
    ("pedal", "pedals"),
    ("tube", "tubes"),
    ("tyre", "tyres"),
    ("tire", "tyres"),
    ("saddle", "saddles"),
    ("light", "lights"),
)

ISO_OF = {**COUNTRY_ISO, **{v: v for v in COUNTRY_ISO.values()}}
NAME_OF = {iso: name for name, iso in COUNTRY_ISO.items()}


def resolve_category(given: dict, schema: TargetSchema) -> Category | None:
    """The taxonomy category for a supplier's label, or None when no rule matches (sent to review)."""
    by_id = {c.id: c for c in schema.categories}
    for text in (given.get("category", ""), given.get("name", "")):
        t = text.lower()
        for word, key in CATEGORY_WORDS:
            if word in t:
                return by_id[CATEGORIES[key].shopify_id]
    return None


def gtin_ok(v: str) -> bool:
    if not re.fullmatch(r"\d{8}|\d{12,14}", v):
        return False
    body, check = v[:-1], int(v[-1])
    s = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return (10 - s % 10) % 10 == check


def clean(fid: str, value: str, schema: TargetSchema) -> tuple[str | None, str]:
    """(canonical value, "") if the value can be published, else (None, the reason)."""
    v = " ".join(str(value).split())
    if not v:
        return None, "no value found"
    if fid == "weight":
        m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*(g|grams?|kg)", v.lower())
        if not m:
            return None, "weight not readable"
        grams = float(m.group(1)) * (1000 if m.group(2) == "kg" else 1)
        if not 0 < grams <= 50_000:
            return None, "weight out of range"
        return f"{round(grams)} g", ""
    if fid == "gtin":
        d = v.replace(" ", "").replace("-", "")
        return (d, "") if gtin_ok(d) else (None, "barcode check digit wrong")
    if fid == "countryOfOrigin":
        iso = ISO_OF.get(v) or ISO_OF.get(v.title()) or ISO_OF.get(v.upper())
        return (NAME_OF[iso], "") if iso else (None, "country not recognised")
    allowed = schema.field(fid).values
    if allowed:
        match = next((a for a in allowed if a.lower() == v.lower()), None)
        return (match, "") if match else (None, "not a value the taxonomy lists")
    if len(v) > 70:
        return None, "longer than 70 characters"
    return v, ""


@dataclass
class Product:
    id: str
    name: str
    brand: str
    sku: str
    price_gbp: str
    stock: int
    category: Category | None
    values: dict[str, str] = field(default_factory=dict)  # field id -> canonical value

    @property
    def handle(self) -> str:
        return re.sub(r"[^a-z0-9]+", "-", self.name.lower()).strip("-")


@dataclass(frozen=True)
class QueueRow:
    record: str
    product: str
    field: str
    given: str
    proposed: str
    confidence: str
    source: str
    reason: str


QUEUE_COLUMNS = ("record", "product", "field", "given", "proposed", "confidence", "source", "reason", "decision")


def load_answers(run: str = SOURCE_RUN, repeat: int = SOURCE_REPEAT, runs: Path | None = None) -> dict[str, dict]:
    """Each record's submitted answer from one repeat of an enrichment run ({} if it did not finish)."""
    items = (runs or ROOT / "results" / "runs") / run / "items"
    out = {}
    for p in sorted(items.glob(f"*-r{repeat}.json")):
        d = json.loads(p.read_text(encoding="utf-8"))
        out[d["record"]] = d.get("answer", {}).get("fields", {}) if d.get("status") == "submitted" else {}
    return out


def load_decisions(path: Path | None) -> dict[tuple[str, str], str]:
    """A person's decisions: (record, field) -> "accept", "reject" or a replacement value."""
    if path is None or not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as f:
        return {
            (r["record"], r["field"]): r["decision"].strip() for r in csv.DictReader(f) if r.get("decision", "").strip()
        }


def prepare(
    answers: dict[str, dict],
    schema: TargetSchema,
    threshold: float,
    decisions: dict[tuple[str, str], str] | None = None,
    data_dir: Path = ENRICH_DIR,
) -> tuple[list[Product], list[QueueRow]]:
    decisions = decisions or {}
    read = lambda name: [json.loads(x) for x in (data_dir / name).read_text(encoding="utf-8").splitlines() if x]  # noqa: E731
    offers = {o["id"]: o for o in read("offers.jsonl")}
    products, queue = [], []
    for rec in read("records.jsonl"):
        g, o = rec["given"], offers[rec["id"]]
        cat = resolve_category(g, schema)
        p = Product(rec["id"], g["name"], g["brand"], o["sku"], o["price_gbp"], int(o["stock"]), cat)
        ans = answers.get(rec["id"], {})

        def ask(fid: str, given: str, proposed: str, conf: str, source: str, reason: str, r=rec["id"], n=g["name"]):
            queue.append(QueueRow(r, n, fid, given, proposed, conf, source, reason))

        if cat is None:
            ask("category", g.get("category", ""), "", "", "", "category not recognised")
        for fid in rec["wanted"]:
            given = str(rec["fields"].get(fid, ""))
            a = ans.get(fid) or {}
            proposed, conf, source = str(a.get("value") or ""), a.get("confidence"), str(a.get("source") or "")
            conf_s = "" if conf is None else f"{float(conf):.2f}"
            decision = decisions.get((rec["id"], fid))
            if decision == "reject":
                continue
            if decision is not None:
                value, why = clean(fid, proposed if decision == "accept" else decision, schema)
                if value is None:
                    ask(fid, given, proposed, conf_s, source, f"decision not usable: {why}")
                else:
                    p.values[fid] = value
                continue
            if not a:
                ask(fid, given, "", "", "", "agent gave no answer")
                continue
            value, why = clean(fid, proposed, schema)
            if value is None:
                ask(fid, given, proposed, conf_s, source, why)
            elif float(conf or 0) < threshold:
                ask(fid, given, proposed, conf_s, source, f"confidence below {threshold}")
            else:
                p.values[fid] = value
        products.append(p)
    return products, queue


def write_queue(rows: list[QueueRow], path: Path) -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(QUEUE_COLUMNS)
        for r in rows:
            w.writerow([r.record, r.product, r.field, r.given, r.proposed, r.confidence, r.source, r.reason, ""])
