"""Build the development feeds: one CSV per supplier, and its gold mapping in a separate file.

Everything is derived from one integer seed, so the same seed gives byte-identical files.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import re
from dataclasses import dataclass, replace
from pathlib import Path
from random import Random

from feedmapper.generator.columns import (
    ABBR,
    ALL,
    ATTRIBUTES,
    CORE,
    JARGON,
    MERGED,
    MESS_KINDS,
    NEAR_DUPLICATES,
    NO_TARGET,
    SIZES,
    SPLIT,
    Concept,
    Header,
    Part,
)
from feedmapper.generator.products import make_product
from feedmapper.generator.suppliers import SUPPLIERS, Supplier

GENERATOR_VERSION = "1"
DEV_SEED = 1
FIELD_LIMITS = (40, 70)  # brief, Phase 1: 40 to 70 fields per supplier
MIN_NO_TARGET = 3

# Which formatting key each part's value function consults, so a supplier's mixed-format columns are known.
FMT_KEYS = {
    "price": "price",
    "price_pair": "price",
    "weight": "weight",
    "size": "size",
    "cassette_range": "size",
    "tyre_size": "size",
    "size_colour": "size",
    "availability": "availability",
    "countryOfOrigin": "countryOfOrigin",
    "trade": "trade",
}


@dataclass(frozen=True)
class Column:
    concept: Concept
    part_index: int
    header: str
    mess: tuple[str, ...]
    fmt_key: str | None
    unit: str | None = None

    @property
    def part(self) -> Part:
        return self.concept.parts[self.part_index]


def rng_for(seed: int, label: str) -> Random:
    return Random(int(hashlib.sha256(f"{seed}:{label}".encode()).hexdigest()[:16], 16))


def styled(text: str, case: str) -> str:
    if case == "upper":
        return text.upper()
    if case == "lower":
        return text.lower()
    if case == "snake":
        t = text.replace("%", " pct").replace("£", " gbp").replace("#", " no").replace("&", " and")
        return re.sub(r"[^0-9a-zA-Z]+", "_", t).strip("_").lower()
    return text


def fmt_key(c: Concept, part_index: int) -> str | None:
    if c.kind == "attribute":
        return c.key
    if c.key == "weight_split":
        return "weight" if part_index == 0 else None
    return FMT_KEYS.get(c.key)


def eligible(c: Concept, s: Supplier) -> bool:
    return not c.cats or bool(set(c.cats) & set(s.categories))


def choose_concepts(s: Supplier, r: Random) -> list[Concept]:
    """Pick which concepts appear in this supplier's file, then trim or pad to its column count."""
    core = [c for c in CORE if not (s.specific_sizes and c.key == "size")]
    sizes = [c for c in SIZES if s.specific_sizes and eligible(c, s)]
    attrs = [c for c in ATTRIBUTES if eligible(c, s)]
    structural_pools = (
        (MERGED, 1, 2),
        (SPLIT, 1, 2),
        (NEAR_DUPLICATES, 1, 2),
    )

    chosen: list[Concept] = [c for c in core if c.required]
    chosen += sizes
    chosen += [c for c in attrs if r.random() < 0.85]
    chosen += [c for c in core if not c.required and r.random() < 0.55]

    replaced: set[str] = set()
    for pool, lo, hi in structural_pools:
        options = [c for c in pool if eligible(c, s) and not (c.key == "tyre_size_split" and not s.specific_sizes)]
        r.shuffle(options)
        for c in options[: r.randint(lo, hi)]:
            if replaced & set(c.replaces):
                continue  # two structural concepts may not stand in for the same column
            chosen.append(c)
            replaced |= set(c.replaces)
    chosen = [c for c in chosen if c.key not in replaced]

    no_target = [c for c in NO_TARGET if eligible(c, s)]
    r.shuffle(no_target)
    chosen += no_target[: r.randint(4, 8)]

    def width(cs: list[Concept]) -> int:
        return sum(len(c.parts) for c in cs)

    target = r.randint(*s.field_range)
    keys = {c.key for c in chosen}
    pool = [c for c in core + attrs + no_target if c.key not in keys and c.key not in replaced]
    r.shuffle(pool)
    while width(chosen) < target and pool:
        chosen.append(pool.pop())
    while width(chosen) > target:
        n_nt = sum(c.kind == "no_target" for c in chosen)
        removable = [
            c
            for c in chosen
            if not c.required
            and c.kind in ("single", "attribute", "no_target")
            and c.key not in {x.key for x in sizes}
            and not (c.kind == "no_target" and n_nt <= MIN_NO_TARGET)
        ]
        if not removable:
            break
        chosen.remove(r.choice(removable))
    return chosen


def pick_header(part: Part, s: Supplier, r: Random, used: set[str]) -> Header:
    weights = [
        1.0 + (3 * s.abbrev if ABBR in h.mess else 0) + (3 * s.jargon if JARGON in h.mess else 0) for h in part.headers
    ]
    first = r.choices(range(len(part.headers)), weights=weights)[0]
    order = [first] + [i for i in range(len(part.headers)) if i != first]
    for i in order:
        h = part.headers[i]
        if styled(h.text, s.case).casefold() not in used:
            return h
    raise ValueError(f"no unique header left for {[h.text for h in part.headers]}")


def build_supplier(s: Supplier, seed: int) -> tuple[str, dict]:
    r = rng_for(seed, s.slug)
    concepts = choose_concepts(s, r)

    present_keys = sorted({k for c in concepts for i in range(len(c.parts)) if (k := fmt_key(c, i))})
    s = replace(s, inconsistent=frozenset(r.sample(present_keys, min(s.n_inconsistent, len(present_keys)))))

    placed = sorted(concepts, key=lambda c: (c.order + r.uniform(-8, 8), c.key))
    columns: list[Column] = []
    used: set[str] = set()
    for c in placed:
        for i, part in enumerate(c.parts):
            h = pick_header(part, s, r, used)
            text = styled(h.text, s.case)
            used.add(text.casefold())
            k = fmt_key(c, i)
            mess = set(h.mess)
            if c.kind in ("merged", "split", "near_duplicate"):
                mess.add(c.kind)
            if not part.targets:
                mess.add("no_target")
            if k and s.messy(k):
                mess.add("inconsistent_values")
            columns.append(Column(c, i, text, tuple(m for m in MESS_KINDS if m in mess), k, h.unit))

    lo, hi = FIELD_LIMITS
    if not lo <= len(columns) <= hi:
        raise ValueError(f"{s.slug}: {len(columns)} columns, outside {lo}-{hi}")

    cats = list(s.categories)
    products = [
        make_product(cats[i] if i < len(cats) else r.choice(cats), r, s.code.split("-")[0][:3], i + 1)
        for i in range(s.rows)
    ]
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow([col.header for col in columns])
    # A header that names a unit ("Weight kg") gets its values in that unit.
    styles = [replace(s, weight_unit=col.unit) if col.unit else s for col in columns]
    for p in products:
        w.writerow([col.part.value(p, st, r) for col, st in zip(columns, styles, strict=True)])

    gold = {
        "supplier": s.slug,
        "synthetic": True,
        "seed": seed,
        "generator_version": GENERATOR_VERSION,
        "columns": [
            {
                "column": col.header,
                "targets": sorted(col.part.targets),
                "alternatives": [sorted(a) for a in col.part.alts],
                "mess": list(col.mess),
                "concept": col.concept.key,
            }
            for col in columns
        ],
    }
    return buf.getvalue(), gold


def generate(out_dir: Path, seed: int = DEV_SEED) -> dict:
    """Write feeds/, gold/ and manifest.json under out_dir. Returns the manifest."""
    feeds_dir, gold_dir = out_dir / "feeds", out_dir / "gold"
    feeds_dir.mkdir(parents=True, exist_ok=True)
    gold_dir.mkdir(parents=True, exist_ok=True)
    suppliers = []
    for s in SUPPLIERS:
        text, gold = build_supplier(s, seed)
        (feeds_dir / f"{s.slug}.csv").write_text(text, encoding="utf-8", newline="\n")
        (gold_dir / f"{s.slug}.json").write_text(
            json.dumps(gold, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n"
        )
        suppliers.append(
            {
                "slug": s.slug,
                "name": s.name,
                "split": s.split,
                "categories": list(s.categories),
                "rows": s.rows,
                "columns": len(gold["columns"]),
                "feed": f"feeds/{s.slug}.csv",
                "gold": f"gold/{s.slug}.json",
            }
        )
    manifest = {
        "notice": "SYNTHETIC DATA. Every supplier, brand, product, code and price here is invented.",
        "synthetic": True,
        "seed": seed,
        "generator_version": GENERATOR_VERSION,
        "concepts": len(ALL),
        "suppliers": suppliers,
    }
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8", newline="\n")
    return manifest
