"""A synthetic, offline web for measuring product enrichment (docs/DATA.md, section 5).

Every product, brand, page and site here is invented. The generator knows each product's true
details, so the right answers exist by construction and nobody has to write an answer key.

What it writes (data/enrich/):
- web/pages.jsonl: the pages the agent can search and read. Each page has an id, a url, a title and
  its text, nothing else.
- records.jsonl: the damaged product records the agent is asked to enrich.
- truth/truth.json: each record's true values, which of its fields were removed or made wrong, and
  which product each page describes. For scoring only; the agent's tools refuse to read it.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from random import Random

from feedmapper.enrich.paths import ENRICH_DIR  # noqa: E402,F401  (re-exported)
from feedmapper.generator.products import CATEGORIES, COUNTRY_ISO, Product, make_product

SEED = 5
PRODUCTS = 40
NOTICE = "SYNTHETIC DATA. Every brand, product, page, site and value here is invented."

# Invented retail sites. ".example" is reserved for documentation and never resolves.
RETAILERS = ("spokeline", "chainstay-direct", "pedalwise", "hubhouse")

# Core fields the agent is asked to complete, besides each category's attributes.
CORE = ("manufacturer", "mpn", "gtin", "weight", "countryOfOrigin")

# How retailer pages word some fields. The manufacturer's page uses the schema's own label.
RETAIL_LABELS = {
    "mpn": ("Part no.", "Mfr part number", "Model code"),
    "gtin": ("EAN", "Barcode", "EAN-13"),
    "weight": ("Weight", "Claimed weight", "Wt"),
    "countryOfOrigin": ("Made in", "Origin", "Country"),
    "manufacturer": ("Made by", "Manufacturer"),
    "brake-pad-compound": ("Pad material", "Compound"),
    "rotor-mounting-interface": ("Mount", "Fitting"),
    "cassette-speed-compatibility": ("Speeds", "Gearing"),
    "tread-pattern-type": ("Tread", "Tread type"),
    "valve-type": ("Valve",),
    "saddle-rail-material": ("Rails", "Rail material"),
    "compatible-bike-type": ("Use", "Suits", "Bike type"),
    "color": ("Colour", "Finish"),
}


@dataclass(frozen=True)
class Page:
    id: str
    url: str
    title: str
    text: str
    product: str  # the product it describes; kept out of what the agent sees
    kind: str  # "manufacturer" or "retailer"


def true_values(p: Product) -> dict[str, str]:
    """A product's true details, keyed by target field id."""
    out = {
        "manufacturer": p.manufacturer,
        "mpn": p.mpn,
        "gtin": p.gtin,
        "weight": f"{p.weight_g} g",
        "countryOfOrigin": p.country,
    }
    out.update(p.attrs)
    return out


CORE_LABELS = {
    "manufacturer": "Manufacturer",
    "mpn": "Manufacturer part number",
    "gtin": "GTIN",
    "weight": "Weight",
    "countryOfOrigin": "Country of origin",
}


def _label(field: str, labels: dict[str, str]) -> str:
    return CORE_LABELS.get(field) or labels.get(field) or field.replace("-", " ").capitalize()


def _wrong(field: str, value: str, cat: str, r: Random) -> str:
    """A plausible but wrong value for a field."""
    if field == "weight":
        g = int(value.split()[0])
        return f"{max(1, g + r.choice((-1, 1)) * r.randint(15, 60))} g"
    if field in ("mpn", "gtin"):
        return value[:-1] + str((int(value[-1]) + 1) % 10) if value[-1].isdigit() else value[:-1] + "Z"
    if field == "countryOfOrigin":
        return r.choice([c for c in COUNTRY_ISO if c != value])
    if field == "manufacturer":
        return value.split()[0] + " Components"
    others = [v for v in CATEGORIES[cat].attrs.get(field, ()) if v != value]
    return r.choice(others) if others else value


def _weight_text(value: str, r: Random) -> str:
    g = int(value.split()[0])
    return r.choice((f"{g} g", f"{g}g", f"{g / 1000:.3f} kg"))


def _country_text(value: str, r: Random) -> str:
    return r.choice((value, COUNTRY_ISO[value]))


def _spec_lines(values: dict[str, str], labels: dict[str, str], retail: bool, r: Random) -> list[str]:
    lines = []
    for f, v in values.items():
        label = r.choice(RETAIL_LABELS[f]) if retail and f in RETAIL_LABELS else _label(f, labels)
        if f == "weight":
            v = _weight_text(v, r) if retail else v
        elif f == "countryOfOrigin" and retail:
            v = _country_text(v, r)
        elif retail and r.random() < 0.3:
            v = v.lower()
        lines.append(f"- {label}: {v}")
    return lines


def _near(mpn: str, r: Random) -> str:
    """A part number one character away, as a sibling product would have."""
    return mpn[:-1] + r.choice([c for c in "ABCDEFGHJK" if c != mpn[-1]])


def _decoy(p: Product, r: Random, index: int) -> Product:
    """A sibling product: same brand, model and category, nearby part number, different details."""
    d = make_product(p.cat, r, "DCY", index)
    name = p.name.rsplit(" ", 1)[0] if any(ch.isdigit() for ch in p.name.rsplit(" ", 1)[-1]) else p.name
    return Product(
        **{
            **d.__dict__,
            "brand": p.brand,
            "manufacturer": p.manufacturer,
            "model": p.model,
            "name": f"{name} {'II' if r.random() < 0.5 else 'Plus'}",
            "description": d.description.replace(f"{d.brand} {d.model}", f"{p.brand} {p.model}"),
            "mpn": _near(p.mpn, r),
        }
    )


def _manufacturer_page(pid: str, p: Product, labels: dict[str, str], r: Random, key: str) -> Page:
    vals = true_values(p)
    lines = [f"{p.name}", "", p.description, "", "Specifications"]
    lines += _spec_lines(vals, labels, retail=False, r=r)
    if p.brand != p.manufacturer:
        lines += ["", f"{p.brand} is a brand of {p.manufacturer}."]
    site = p.brand.lower()
    return Page(
        pid,
        f"https://{site}.example/products/{p.mpn.lower()}",
        f"{p.name} | {p.brand}",
        "\n".join(lines),
        key,
        "manufacturer",
    )


def _retailer_page(pid: str, p: Product, labels: dict[str, str], r: Random, key: str, shop: str) -> tuple[Page, dict]:
    """A retailer's listing: leaves some details out, rewords others, gets some wrong."""
    vals = true_values(p)
    shown, wrong = {}, {}
    for f, v in vals.items():
        if f == "manufacturer" and r.random() < 0.7:
            continue
        if r.random() < 0.35:
            continue  # left out
        if f != "mpn" and r.random() < 0.12 and (bad := _wrong(f, v, p.cat, r)) != v:
            shown[f] = wrong[f] = bad
        else:
            shown[f] = v
    price = f"£{p.rrp:.2f}"
    lines = [p.name, f"Price: {price}", "", r.choice(("Key features", "Spec", "Details"))]
    lines += _spec_lines(shown, labels, retail=True, r=r)
    title = f"{p.name} - {shop.replace('-', ' ').title()}"
    page = Page(pid, f"https://{shop}.example/p/{p.mpn.lower()}-{pid}", title, "\n".join(lines), key, "retailer")
    return page, wrong


def build_world(seed: int = SEED, n: int = PRODUCTS, labels: dict[str, str] | None = None) -> dict:
    """Products, decoys, pages, damaged records and the truth, all from one seed."""
    labels = labels or {}
    r = Random(seed)
    cats = list(CATEGORIES)
    pages: list[Page] = []
    records, truth_records, offers = [], {}, []
    page_owner: dict[str, dict] = {}

    def add(page: Page) -> None:
        pages.append(page)
        page_owner[page.id] = {"product": page.product, "kind": page.kind}

    for i in range(n):
        key = f"p{i + 1:02d}"
        p = make_product(cats[i % len(cats)], r, "SYN", i + 1)
        truth = true_values(p)
        has_maker_page = r.random() < 0.8
        if has_maker_page:
            add(_manufacturer_page(f"{key}-m", p, labels, r, key))
        retail_wrong = {}
        for k, shop in enumerate(r.sample(RETAILERS, r.randint(1, 3))):
            page, wrong = _retailer_page(f"{key}-r{k + 1}", p, labels, r, key, shop)
            add(page)
            retail_wrong[page.id] = wrong
        decoy_key = None
        if r.random() < 0.5:
            decoy_key = f"{key}-decoy"
            d = _decoy(p, r, i + 1)
            add(_manufacturer_page(f"{key}-dm", d, labels, r, decoy_key))
            page, _ = _retailer_page(f"{key}-dr1", d, labels, r, decoy_key, r.choice(RETAILERS))
            add(page)
            decoy_values = true_values(d)
        # Damage the record: remove some details, make some wrong, keep the rest.
        fields, status = {}, {}
        for f, v in truth.items():
            roll = r.random()
            if roll < 0.5:
                status[f] = "missing"
            elif roll < 0.65 and f != "mpn" and (bad := _wrong(f, v, p.cat, r)) != v:
                fields[f] = bad
                status[f] = "wrong"
            else:
                fields[f] = v
                status[f] = "correct"
        # A record always keeps something to identify the product by.
        given = {"name": p.name, "brand": p.brand, "category": r.choice(CATEGORIES[p.cat].paths)}
        if status["mpn"] == "missing" and r.random() < 0.5:
            fields["mpn"], status["mpn"] = truth["mpn"], "correct"
        records.append({"id": key, "given": given, "fields": fields, "wanted": list(truth)})
        # The supplier's commercial details: not researched, so kept apart from the record.
        offers.append({"id": key, "sku": p.sku, "price_gbp": f"{p.rrp:.2f}", "stock": p.stock})
        truth_records[key] = {
            "category": p.cat,
            "values": truth,
            "status": status,
            "manufacturer_page": has_maker_page,
            "retail_errors": retail_wrong,
            "decoy": decoy_key,
            "decoy_values": decoy_values if decoy_key else {},
        }
    pages.sort(key=lambda pg: pg.id)
    return {
        "pages": pages,
        "records": records,
        "offers": offers,
        "truth": {"records": truth_records, "pages": page_owner},
    }


def write_world(out: Path = ENRICH_DIR, seed: int = SEED) -> list[Path]:
    """Write the synthetic web, the damaged records and the truth. The same seed gives identical files."""
    from feedmapper.schema import load_target_schema

    labels = {f.id: f.label for f in load_target_schema().fields}
    w = build_world(seed, labels=labels)
    (out / "web").mkdir(parents=True, exist_ok=True)
    (out / "truth").mkdir(parents=True, exist_ok=True)

    def jsonl(rows: list[dict]) -> str:
        return "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in rows)

    files = {
        out / "web" / "pages.jsonl": jsonl(
            [{"id": p.id, "url": p.url, "title": p.title, "text": p.text} for p in w["pages"]]
        ),
        out / "records.jsonl": jsonl(w["records"]),
        out / "offers.jsonl": jsonl(w["offers"]),
        out / "truth" / "truth.json": json.dumps(
            {"notice": NOTICE, "synthetic": True, "seed": seed, **w["truth"]}, indent=1, ensure_ascii=False
        )
        + "\n",
    }
    for path, text in files.items():
        path.write_text(text, encoding="utf-8", newline="\n")
    return list(files)
