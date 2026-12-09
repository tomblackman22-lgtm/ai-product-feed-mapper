"""Seeded generator of synthetic supplier feeds and their gold mappings.

All suppliers, brands, products, codes and prices are invented. Barcodes use GS1
restricted-circulation prefixes (GTIN-13 starting 2, GTIN-12 starting 2), which are never
assigned to traded products. The same seed always gives byte-identical files.

Outputs, for each supplier S:
  data/feeds/<split>/S.csv   header plus rows: the only thing a mapper may read
  data/gold/<split>/S.json   correct target set for every column, with mess kinds
  data/feeds/manifest.json   seed, splits and column counts
"""

from __future__ import annotations

import csv
import json
import random
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

from feedmapper.feeds import FEEDS_DIR
from feedmapper.gold import GOLD_DIR
from feedmapper.schema import Schema, load_schema

GENERATOR_VERSION = 1
DEFAULT_SEED = 20261209
ROWS = 24
SPLITS = {"dev": ["S01", "S02", "S03", "S04", "S05"], "check": ["S06", "S07", "S08"]}
MIN_COLS, MAX_COLS = 40, 70

KINDS = (
    "clean",
    "abbreviation",
    "unit_in_name",
    "merged",
    "split",
    "jargon",
    "no_target",
    "near_duplicate",
    "inconsistent_values",
)

# Category id -> (short label, attributes the generator fills for that category).
CATEGORIES: dict[str, tuple[str, tuple[str, ...]]] = {
    "sg-4-4-2-1-5": (
        "Brake Pads",
        ("bicycle-brake-type", "brake-pad-compound", "brake-pad-backing-plate-material", "compatible-bike-type"),
    ),
    "sg-4-4-2-1-3": (
        "Brake Rotors",
        (
            "bicycle-brake-type",
            "rotor-construction-type",
            "rotor-mounting-interface",
            "compatible-brake-pad",
            "compatible-bike-type",
            "color",
        ),
    ),
    "sg-4-4-2-4-2": ("Cassettes", ("cassette-speed-compatibility", "compatible-bike-type", "color")),
    "sg-4-4-2-4-4": ("Chains", ("chain-coating-finish", "chain-connection-type", "compatible-bike-type", "color")),
    "sg-4-4-2-21": (
        "Tyres",
        (
            "tire-bead-type",
            "tread-pattern-type",
            "cycling-style",
            "e-bike-certification-class",
            "compatible-bike-type",
            "color",
        ),
    ),
    "sg-4-4-2-22": ("Inner Tubes", ("valve-type", "tube-weight-category", "compatible-bike-type")),
    "sg-4-4-2-13": (
        "Saddles",
        (
            "saddle-design",
            "saddle-material",
            "saddle-mounting-type",
            "saddle-padding-material",
            "saddle-rail-material",
            "target-gender",
            "cycling-style",
            "color",
        ),
    ),
    "sg-4-4-2-4-7": (
        "Pedals",
        (
            "bicycle-pedal-type",
            "compatible-cleat-system",
            "material",
            "pedal-spindle-material",
            "pedal-spindle-thread-size",
            "compatible-bike-type",
            "color",
        ),
    ),
    "sg-4-4-1-30": ("Lights", ("battery-type", "battery-size", "compatible-bike-type", "color")),
    "sg-4-4-1-12-3": ("Grips", ("grip-shape", "material", "pattern", "compatible-bike-type", "color")),
}

# Values used instead of the taxonomy's full list, where the full list is implausible for
# cycling parts or names real companies.
VALUE_OVERRIDES = {
    "battery-size": ["AA", "AAA", "CR2032", "18650", "Built-in battery"],
    "compatible-cleat-system": ["2-bolt", "3-bolt", "4-hole", "Flat / no cleat", "Universal"],
    "material": ["Aluminum", "Carbon", "Nylon", "Rubber", "Silicone", "Steel", "Titanium"],
    "pattern": ["Logo", "Solid", "Geometric", "Diamond", "Waffle"],
}

# Messy header variants for attributes: (header, kinds). A clean variant built from the
# attribute name is always available too.
ATTR_HEADERS: dict[str, list[tuple[str, tuple[str, ...]]]] = {
    "brake-pad-compound": [("Compound", ("jargon",)), ("Pad Cmpd", ("abbreviation",)), ("Friction Mix", ("jargon",))],
    "brake-pad-backing-plate-material": [("Backplate", ("jargon",)), ("Back Plt Mat", ("abbreviation",))],
    "bicycle-brake-type": [("Brake Sys", ("abbreviation",)), ("Brake Style", ("clean",))],
    "rotor-mounting-interface": [("Bolt Pattern", ("jargon",)), ("Mount Std", ("abbreviation",))],
    "rotor-construction-type": [("Rotor Build", ("jargon",)), ("Constr.", ("abbreviation",))],
    "compatible-brake-pad": [("Pad Compat", ("abbreviation",)), ("Approved Pads", ("jargon",))],
    "cassette-speed-compatibility": [("Gears", ("jargon",)), ("Spd", ("abbreviation",)), ("No. of Speeds", ("clean",))],
    "chain-coating-finish": [("Plating", ("jargon",)), ("Chain Fin.", ("abbreviation",))],
    "chain-connection-type": [("Link Type", ("jargon",)), ("Joining Method", ("jargon",))],
    "tire-bead-type": [("Bead", ("jargon",)), ("Bead Typ", ("abbreviation",))],
    "tread-pattern-type": [("Tread", ("clean",)), ("Tread Pat", ("abbreviation",))],
    "e-bike-certification-class": [("E-Rating", ("jargon",)), ("EBike Cert", ("abbreviation",))],
    "valve-type": [("Valve", ("clean",)), ("Vlv", ("abbreviation",))],
    "tube-weight-category": [("Tube Class", ("jargon",)), ("Wt Category", ("abbreviation",))],
    "saddle-design": [("Saddle Shape", ("jargon",)), ("Relief Type", ("jargon",))],
    "saddle-material": [("Cover", ("jargon",)), ("Cover Mat", ("abbreviation", "jargon"))],
    "saddle-mounting-type": [("Seatpost Fit", ("jargon",)), ("Mount Type", ("clean",))],
    "saddle-padding-material": [("Padding", ("clean",)), ("Foam", ("jargon",))],
    "saddle-rail-material": [("Rails", ("jargon",)), ("Rail Mat", ("abbreviation",))],
    "target-gender": [("Gender", ("clean",)), ("Fit (M/W/U)", ("abbreviation",))],
    "cycling-style": [("Discipline", ("jargon",)), ("Riding Style", ("clean",))],
    "bicycle-pedal-type": [("Pedal System", ("jargon",)), ("Pdl Type", ("abbreviation",))],
    "compatible-cleat-system": [("Cleat Std", ("abbreviation",)), ("Cleat Compat", ("abbreviation",))],
    "material": [("Body Material", ("clean",)), ("Matl", ("abbreviation",))],
    "pedal-spindle-material": [("Axle Material", ("jargon",)), ("Spindle Mat", ("abbreviation",))],
    "pedal-spindle-thread-size": [("Thread", ("jargon",)), ("Axle Thread", ("jargon",))],
    "battery-type": [("Power Source", ("jargon",)), ("Batt Type", ("abbreviation",))],
    "battery-size": [("Cell", ("jargon",)), ("Batt Size", ("abbreviation",))],
    "grip-shape": [("Profile", ("jargon",)), ("Grip Prof.", ("abbreviation",))],
    "pattern": [("Graphic", ("jargon",)), ("Design", ("clean",))],
    "color": [("Colour", ("clean",)), ("Col", ("abbreviation",)), ("Clr", ("abbreviation",))],
    "compatible-bike-type": [("Bike Type", ("clean",)), ("Application", ("jargon",)), ("Use", ("jargon",))],
}

# Core header variants: target -> [(header, kinds)].
CORE_HEADERS: dict[str, list[tuple[str, tuple[str, ...]]]] = {
    "name": [("Product Name", ("clean",)), ("Title", ("clean",)), ("Prod Name", ("abbreviation",))],
    "description": [("Description", ("clean",)), ("Desc", ("abbreviation",)), ("Web Copy", ("jargon",))],
    "sku": [
        ("SKU", ("clean",)),
        ("Stock Code", ("jargon",)),
        ("Item No.", ("abbreviation",)),
        ("Our Ref", ("jargon",)),
    ],
    "mpn": [("MPN", ("clean",)), ("Mfr Part No", ("abbreviation",)), ("Manuf. Code", ("abbreviation",))],
    "gtin13": [("EAN", ("clean",)), ("EAN13", ("clean",)), ("Barcode", ("jargon",))],
    "gtin12": [("UPC", ("clean",)), ("UPC-A", ("clean",))],
    "brand": [("Brand", ("clean",)), ("Make", ("jargon",)), ("Brnd", ("abbreviation",))],
    "manufacturer": [("Manufacturer", ("clean",)), ("Mfr", ("abbreviation",))],
    "model": [("Model", ("clean",)), ("Range", ("jargon",)), ("Mdl", ("abbreviation",))],
    "category": [("Category", ("clean",)), ("Product Group", ("jargon",)), ("Cat.", ("abbreviation",))],
    "weight": [("Weight (g)", ("unit_in_name",)), ("Wt g", ("abbreviation", "unit_in_name")), ("Weight", ("clean",))],
    "countryOfOrigin": [("Country of Origin", ("clean",)), ("COO", ("abbreviation",)), ("Made In", ("jargon",))],
    "image": [("Image URL", ("clean",)), ("Img", ("abbreviation",)), ("Hero Shot", ("jargon",))],
    "url": [("Product URL", ("clean",)), ("Web Link", ("jargon",))],
    "itemCondition": [("Condition", ("clean",)), ("Cond.", ("abbreviation",))],
    "inProductGroupWithID": [("Parent SKU", ("jargon",)), ("Style Code", ("jargon",)), ("Variant Group", ("clean",))],
    "size": [("Size", ("clean",)), ("Sz", ("abbreviation",))],
    "keywords": [("Keywords", ("clean",)), ("Search Tags", ("jargon",))],
    "releaseDate": [("Launch Date", ("clean",)), ("Intro Dt", ("abbreviation",))],
    "price": [
        ("RRP", ("abbreviation",)),
        ("Retail Price", ("clean",)),
        ("SRP (GBP)", ("abbreviation", "unit_in_name")),
    ],
    "priceCurrency": [("Currency", ("clean",)), ("Ccy", ("abbreviation",))],
    "availability": [("Stock Status", ("clean",)), ("Avail.", ("abbreviation",))],
    "inventoryLevel": [("Free Stock", ("jargon",)), ("Qty Avail", ("abbreviation",)), ("Stock Qty", ("clean",))],
    "deliveryLeadTime": [("Lead Time (days)", ("unit_in_name",)), ("Disp. Days", ("abbreviation", "unit_in_name"))],
    "warranty": [("Warranty", ("clean",)), ("Guarantee (yrs)", ("jargon", "unit_in_name"))],
}
REQUIRED_CORE = ("name", "sku", "mpn", "brand", "category", "price", "image", "availability")

# Columns with no target. Some apply only when the supplier sells that category.
NO_TARGET: list[tuple[str, str | None, Callable[[random.Random, dict], str]]] = [
    ("Internal Bin Loc", None, lambda r, p: f"{r.choice('ABCDEF')}{r.randint(1, 40):02d}-{r.randint(1, 9)}"),
    ("Buyer Initials", None, lambda r, p: r.choice(["JK", "AM", "TR", "PL"])),
    ("Cost Price", None, lambda r, p: f"{p['price'] * 0.45:.2f}"),
    ("Trade Price", None, lambda r, p: f"{p['price'] * 0.55:.2f}"),
    ("Commodity Code", None, lambda r, p: f"8714{r.randint(100000, 999999)}"),
    ("Carton Qty", None, lambda r, p: str(r.choice([1, 5, 10, 20, 50]))),
    ("MOQ", None, lambda r, p: str(r.choice([1, 2, 5, 10]))),
    ("Last Updated", None, lambda r, p: f"2026-{r.randint(1, 11):02d}-{r.randint(1, 28):02d}"),
    ("Margin %", None, lambda r, p: f"{r.randint(18, 55)}"),
    ("Discontinued", None, lambda r, p: r.choice(["N", "N", "N", "Y"])),
    ("VAT Code", None, lambda r, p: "S"),
    ("Season Code", None, lambda r, p: r.choice(["SS26", "AW26", "CORE"])),
    ("Notes", None, lambda r, p: r.choice(["", "", "check stock", "new line"])),
    ("Lumens", "sg-4-4-1-30", lambda r, p: str(r.choice([100, 400, 800, 1200])) if p["cat"] == "sg-4-4-1-30" else ""),
    ("TPI", "sg-4-4-2-21", lambda r, p: str(r.choice([60, 120, 127])) if p["cat"] == "sg-4-4-2-21" else ""),
    (
        "Sprocket Range",
        "sg-4-4-2-4-2",
        lambda r, p: p.get("range", "") if p["cat"] == "sg-4-4-2-4-2" else "",
    ),
    ("Links", "sg-4-4-2-4-4", lambda r, p: str(r.choice([112, 116, 118, 126])) if p["cat"] == "sg-4-4-2-4-4" else ""),
    (
        "Valve Length (mm)",
        "sg-4-4-2-22",
        lambda r, p: str(r.choice([32, 40, 48, 60, 80])) if p["cat"] == "sg-4-4-2-22" else "",
    ),
]

SYLLABLES = ["kor", "va", "tren", "lix", "dar", "mo", "quel", "ost", "bri", "nax", "zel", "ru", "fen", "tal"]
COUNTRIES = [("GB", "United Kingdom", "UK"), ("TW", "Taiwan", "Taiwan"), ("DE", "Germany", "Germany")]


@dataclass
class OutColumn:
    header: str
    targets: tuple[str, ...]
    kinds: tuple[str, ...]
    render: Callable[[dict], str]
    accept: tuple[tuple[str, ...], ...] = ()
    required: bool = False


@dataclass
class Supplier:
    id: str
    split: str
    categories: list[str]
    style: str
    columns: list[OutColumn] = field(default_factory=list)


def gtin(rng: random.Random, length: int) -> str:
    """Valid check digit; restricted-circulation prefix '2' so it can never be a real product."""
    body = "2" + "".join(str(rng.randint(0, 9)) for _ in range(length - 2))
    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return body + str((10 - total % 10) % 10)


def brand_name(rng: random.Random) -> str:
    return "".join(rng.choice(SYLLABLES) for _ in range(rng.choice([2, 3]))).capitalize()


def style_header(header: str, style: str) -> str:
    if style == "upper":
        return header.upper()
    if style == "snake":
        for ch in "().%/":
            header = header.replace(ch, " ")
        return "_".join(header.lower().split())
    return header


def attr_values(schema: Schema, handle: str) -> list[str]:
    if handle in VALUE_OVERRIDES:
        return VALUE_OVERRIDES[handle]
    return [v for v in schema.get(f"attr.{handle}").values if v != "Other"]


def make_product(rng: random.Random, schema: Schema, cat: str, brands: list[str], sid: str, n: int) -> dict:
    label, attrs = CATEGORIES[cat]
    brand = rng.choice(brands)
    model = f"{rng.choice(['Pro', 'Sport', 'Trail', 'Race', 'Tour', 'Comp'])} {rng.randint(2, 9)}0"
    size = {
        "sg-4-4-2-1-3": rng.choice(["160 mm", "180 mm", "203 mm"]),
        "sg-4-4-2-21": rng.choice(["700x25c", "700x28c", "700x32c", "29x2.4", "27.5x2.3"]),
        "sg-4-4-2-22": rng.choice(["700x23-28c", "29x2.1-2.4", "26x1.9-2.1"]),
        "sg-4-4-2-13": rng.choice(["135 mm", "143 mm", "155 mm"]),
        "sg-4-4-1-12-3": rng.choice(["130 mm", "135 mm", "142 mm"]),
    }.get(cat, "")
    p = {
        "cat": cat,
        "label": label,
        "brand": brand,
        "maker": f"{brand} Components Ltd" if rng.random() < 0.5 else f"{brand_name(rng)} Industrial Co",
        "model": model,
        "name": f"{brand} {model} {label.rstrip('s')}" + (f" {size}" if size else ""),
        "sku": f"{sid}-{n:04d}",
        "mpn": f"{brand[:3].upper()}-{rng.randint(1000, 9999)}{rng.choice('ABCX')}",
        "ean": gtin(rng, 13),
        "upc": gtin(rng, 12),
        "weight_g": rng.randint(20, 900),
        "dims_cm": (rng.randint(5, 40), rng.randint(3, 25), rng.randint(1, 12)),
        "country": rng.choice(COUNTRIES),
        "price": round(rng.uniform(6, 180), 2),
        "stock": rng.choice([0, 0, 3, 12, 40, 150]),
        "lead": rng.choice([1, 2, 3, 5, 10]),
        "warranty": rng.choice([1, 2, 5]),
        "release": (rng.randint(2019, 2026), rng.randint(1, 12), rng.randint(1, 28)),
        "size": size,
        "group": f"{sid}-G{n // 3:03d}",
        "range": rng.choice(["11-34", "10-51", "11-28", "12-25"]),
        "attrs": {h: rng.choice(attr_values(schema, h)) for h in attrs},
    }
    p["desc1"] = f"{p['name']} for {rng.choice(['everyday riding', 'racing', 'trail use', 'commuting'])}."
    p["desc2"] = f"Synthetic product. Model year {p['release'][0]}."
    return p


def availability(p: dict) -> str:
    return "Out of stock" if p["stock"] == 0 else "In stock"


def inconsistent(rng: random.Random, options: list[Callable[[dict], str]]) -> Callable[[dict], str]:
    """Renderer that formats each row in one of several ways (chosen per row, seeded)."""
    picks: dict[str, int] = {}

    def render(p: dict) -> str:
        if p["sku"] not in picks:
            picks[p["sku"]] = rng.randrange(len(options))
        return options[picks[p["sku"]]](p)

    return render


def core_columns(rng: random.Random, s: Supplier) -> list[OutColumn]:
    cols: list[OutColumn] = []

    def pick(target: str) -> tuple[str, tuple[str, ...]]:
        return rng.choice(CORE_HEADERS[target])

    def add(target: str, render: Callable[[dict], str], required: bool = False, extra_kinds=()) -> None:
        header, kinds = pick(target)
        kinds = tuple(sorted((set(kinds) | set(extra_kinds)) - ({"clean"} if extra_kinds else set())))
        cols.append(OutColumn(header, (f"core.{target}",), kinds, render, required=required))

    add("name", lambda p: p["name"], True)
    add("sku", lambda p: p["sku"], True)
    add("mpn", lambda p: p["mpn"], True)
    add("category", lambda p: p["label"] if s.style != "upper" else p["label"].upper().replace(" ", "-"), True)

    # Brand and model: separate, or merged into one column.
    if rng.random() < 0.3:
        cols.append(
            OutColumn(
                "Brand / Model", ("core.brand", "core.model"), ("merged",), lambda p: f"{p['brand']} {p['model']}"
            )
        )
    else:
        add("brand", lambda p: p["brand"], True)
        if rng.random() < 0.6:
            add("model", lambda p: p["model"])

    # Description: single column, split over two lines, or long/short near-duplicates.
    mode = rng.choice(["single", "split", "near"])
    if mode == "single":
        add("description", lambda p: f"{p['desc1']} {p['desc2']}")
    elif mode == "split":
        cols.append(OutColumn("Desc Line 1", ("core.description",), ("abbreviation", "split"), lambda p: p["desc1"]))
        cols.append(OutColumn("Desc Line 2", ("core.description",), ("abbreviation", "split"), lambda p: p["desc2"]))
    else:
        cols.append(
            OutColumn(
                "Long Description", ("core.description",), ("near_duplicate",), lambda p: f"{p['desc1']} {p['desc2']}"
            )
        )
        cols.append(
            OutColumn(
                "Short Description",
                (),
                ("near_duplicate", "no_target"),
                lambda p: p["name"],
                accept=(("core.description",),),
            )
        )

    # Barcodes.
    if rng.random() < 0.8:
        add("gtin13", lambda p: p["ean"])
        if rng.random() < 0.4:
            cols.append(
                OutColumn("Outer Carton EAN", (), ("near_duplicate", "no_target"), lambda p: p["ean"][:-1] + "9")
            )
    else:
        add("gtin12", lambda p: p["upc"])

    # Weight: one column (sometimes with inconsistent units), or value + unit split.
    wmode = rng.choice(["grams", "mixed", "split"])
    if wmode == "grams":
        add("weight", lambda p: str(p["weight_g"]))
    elif wmode == "mixed":
        render = inconsistent(
            rng,
            [lambda p: f"{p['weight_g']}g", lambda p: f"{p['weight_g'] / 1000:.3f} kg", lambda p: f"{p['weight_g']} g"],
        )
        cols.append(OutColumn("Weight", ("core.weight",), ("inconsistent_values",), render))
    else:
        cols.append(OutColumn("Weight", ("core.weight",), ("split",), lambda p: f"{p['weight_g'] / 1000:.3f}"))
        cols.append(OutColumn("Weight UOM", ("core.weight",), ("abbreviation", "split"), lambda p: "KG"))
    if rng.random() < 0.35:
        cols.append(
            OutColumn(
                "Shipping Weight (g)",
                (),
                ("near_duplicate", "no_target", "unit_in_name"),
                lambda p: str(p["weight_g"] + 40),
            )
        )

    # Dimensions: merged, separate, or absent.
    dmode = rng.choice(["merged", "separate", "none"])
    if dmode == "merged":
        cols.append(
            OutColumn(
                "Dims LxWxH (cm)",
                ("core.depth", "core.height", "core.width"),
                ("abbreviation", "merged", "unit_in_name"),
                lambda p: "x".join(str(d) for d in p["dims_cm"]),
            )
        )
    elif dmode == "separate":
        for i, (t, h) in enumerate([("depth", "Length"), ("width", "Width"), ("height", "Height")]):
            cols.append(OutColumn(f"{h} (cm)", (f"core.{t}",), ("unit_in_name",), lambda p, i=i: str(p["dims_cm"][i])))

    # Price.
    pmode = rng.choice(["single", "near", "currency"])
    if pmode == "near":
        cols.append(
            OutColumn("RRP inc VAT", ("core.price",), ("abbreviation", "near_duplicate"), lambda p: f"{p['price']:.2f}")
        )
        cols.append(
            OutColumn(
                "RRP ex VAT", (), ("abbreviation", "near_duplicate", "no_target"), lambda p: f"{p['price'] / 1.2:.2f}"
            )
        )
    else:
        add("price", lambda p: f"{p['price']:.2f}", True)
        if pmode == "currency":
            add("priceCurrency", lambda p: "GBP")

    # Stock: merged status and quantity, or separate columns.
    if rng.random() < 0.3:
        cols.append(
            OutColumn(
                "Stock Status (Qty)",
                ("core.availability", "core.inventoryLevel"),
                ("merged",),
                lambda p: f"{availability(p)} ({p['stock']})",
            )
        )
    else:
        render = inconsistent(
            rng,
            [availability, lambda p: availability(p).lower().replace(" ", "-"), lambda p: "Y" if p["stock"] else "N"],
        )
        header, kinds = pick("availability")
        cols.append(
            OutColumn(
                header, ("core.availability",), tuple(sorted({*kinds, "inconsistent_values"} - {"clean"})), render
            )
        )
        if rng.random() < 0.7:
            add("inventoryLevel", lambda p: str(p["stock"]))
        if rng.random() < 0.4:
            cols.append(
                OutColumn("Stock on Order", (), ("near_duplicate", "no_target"), lambda p: str(p["stock"] // 2 + 5))
            )

    # Images: one URL, or base path + filename split.
    if rng.random() < 0.25:
        cols.append(OutColumn("Image Path", ("core.image",), ("split",), lambda p: "https://img.example.com/products/"))
        cols.append(OutColumn("Image File", ("core.image",), ("split",), lambda p: f"{p['sku'].lower()}.jpg"))
    else:
        add("image", lambda p: f"https://img.example.com/products/{p['sku'].lower()}.jpg", True)

    optional = {
        "manufacturer": lambda p: p["maker"],
        "countryOfOrigin": inconsistent(rng, [lambda p: p["country"][0], lambda p: p["country"][1]]),
        "url": lambda p: f"https://shop.example.com/p/{p['sku'].lower()}",
        "itemCondition": lambda p: "New",
        "inProductGroupWithID": lambda p: p["group"],
        "size": lambda p: p["size"],
        "keywords": lambda p: f"{p['label'].lower()}, {p['brand'].lower()}, cycling",
        "releaseDate": inconsistent(
            rng,
            [
                lambda p: "{:04d}-{:02d}-{:02d}".format(*p["release"]),
                lambda p: "{2:02d}/{1:02d}/{0:04d}".format(*p["release"]),
            ],
        ),
        "deliveryLeadTime": lambda p: str(p["lead"]),
        "warranty": lambda p: str(p["warranty"]),
    }
    mixed = {"countryOfOrigin", "releaseDate"}
    for target, render in optional.items():
        if rng.random() < 0.55:
            add(target, render, extra_kinds=("inconsistent_values",) if target in mixed else ())
    return cols


def attribute_columns(rng: random.Random, schema: Schema, s: Supplier) -> list[OutColumn]:
    handles: list[str] = []
    for cat in s.categories:
        for h in CATEGORIES[cat][1]:
            if h not in handles:
                handles.append(h)
    cols = []
    merged_size_colour = "color" in handles and rng.random() < 0.3
    for h in handles:
        if merged_size_colour and h == "color":
            cols.append(
                OutColumn(
                    "Size / Colour",
                    ("attr.color", "core.size"),
                    ("merged",),
                    lambda p: " / ".join(x for x in (p["size"], p["attrs"].get("color", "")) if x),
                )
            )
            continue
        clean = schema.get(f"attr.{h}").name.title()
        header, kinds = rng.choice([(clean, ("clean",)), *ATTR_HEADERS.get(h, [])])
        lower = s.style == "snake"
        cols.append(
            OutColumn(
                header,
                (f"attr.{h}",),
                kinds,
                lambda p, h=h, lower=lower: p["attrs"].get(h, "").lower() if lower else p["attrs"].get(h, ""),
            )
        )
    if "sg-4-4-2-4-2" in s.categories and rng.random() < 0.6:
        # Range written three ways; no target in this schema.
        cols.append(
            OutColumn(
                "Ratio",
                (),
                ("inconsistent_values", "jargon", "no_target"),
                inconsistent(
                    rng,
                    [
                        lambda p: p["range"] if p["cat"] == "sg-4-4-2-4-2" else "",
                        lambda p: p["range"].replace("-", "–") + "T" if p["cat"] == "sg-4-4-2-4-2" else "",
                        lambda p: p["range"].replace("-", "/") if p["cat"] == "sg-4-4-2-4-2" else "",
                    ],
                ),
            )
        )
    return cols


def no_target_columns(rng: random.Random, s: Supplier, taken: set[str], count: int) -> list[OutColumn]:
    pool = [c for c in NO_TARGET if (c[1] is None or c[1] in s.categories) and c[0] not in taken]
    rng.shuffle(pool)
    return [OutColumn(name, (), ("no_target",), seeded(f, random.Random(rng.random()))) for name, _, f in pool[:count]]


def seeded(f: Callable[[random.Random, dict], str], r: random.Random) -> Callable[[dict], str]:
    return lambda p: f(r, p)


FORCED_KINDS = ("merged", "split", "near_duplicate", "no_target", "inconsistent_values")


def build_supplier(rng: random.Random, schema: Schema, sid: str, split: str) -> tuple[Supplier, list[dict]]:
    """Draw suppliers until one shows every structural kind of mess (deterministic per seed)."""
    for _ in range(200):
        s, products = draw_supplier(rng, schema, sid, split)
        kinds = {k for c in s.columns for k in c.kinds}
        if all(k in kinds for k in FORCED_KINDS):
            return s, products
    raise RuntimeError(f"{sid}: no draw covered {FORCED_KINDS}")


def draw_supplier(rng: random.Random, schema: Schema, sid: str, split: str) -> tuple[Supplier, list[dict]]:
    cats = sorted(rng.sample(sorted(CATEGORIES), rng.randint(4, 7)))
    s = Supplier(id=sid, split=split, categories=cats, style=rng.choice(["title", "title", "upper", "snake"]))
    brands = sorted({brand_name(rng) for _ in range(5)})
    products = [make_product(rng, schema, cats[i % len(cats)], brands, sid, i + 1) for i in range(ROWS)]
    rng.shuffle(products)

    cols = core_columns(rng, s) + attribute_columns(rng, schema, s)
    taken = {c.header for c in cols}
    cols += no_target_columns(rng, s, taken, rng.randint(4, 9))
    # Fit the 40-70 range: drop optional columns or add more no-target ones.
    while len(cols) > MAX_COLS:
        optional = [i for i, c in enumerate(cols) if not c.required]
        cols.pop(rng.choice(optional))
    if len(cols) < MIN_COLS:
        cols += no_target_columns(rng, s, {c.header for c in cols}, MIN_COLS - len(cols))
    if len(cols) < MIN_COLS:
        raise RuntimeError(f"{sid}: only {len(cols)} columns available")

    # Unique headers after styling; local shuffle keeps related columns roughly together.
    seen: set[str] = set()
    for c in cols:
        c.header = style_header(c.header, s.style)
        if c.header in seen:
            raise RuntimeError(f"{sid}: duplicate header {c.header!r}")
        seen.add(c.header)
    keyed = [(i + rng.uniform(-6, 6), c) for i, c in enumerate(cols)]
    s.columns = [c for _, c in sorted(keyed, key=lambda kc: kc[0])]
    return s, products


def write_supplier(s: Supplier, products: list[dict], feeds_root: Path, gold_root: Path, seed: int) -> dict:
    feed = feeds_root / s.split / f"{s.id}.csv"
    gold = gold_root / s.split / f"{s.id}.json"
    feed.parent.mkdir(parents=True, exist_ok=True)
    gold.parent.mkdir(parents=True, exist_ok=True)
    with feed.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow([c.header for c in s.columns])
        for p in products:
            w.writerow([c.render(p) for c in s.columns])
    doc = {
        "synthetic": True,
        "supplier": s.id,
        "split": s.split,
        "seed": seed,
        "generator_version": GENERATOR_VERSION,
        "categories": s.categories,
        "fields": [
            {
                "column": c.header,
                "targets": sorted(c.targets),
                "kinds": sorted(c.kinds),
                **({"accept": [sorted(a) for a in c.accept]} if c.accept else {}),
            }
            for c in s.columns
        ],
    }
    with gold.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, indent=1, ensure_ascii=False)
        f.write("\n")
    return {"supplier": s.id, "split": s.split, "columns": len(s.columns), "rows": len(products)}


def generate(seed: int = DEFAULT_SEED, feeds_root: Path = FEEDS_DIR, gold_root: Path = GOLD_DIR) -> dict:
    schema = load_schema()
    rng = random.Random(seed)
    summary = []
    for split, ids in SPLITS.items():
        for sid in ids:
            s, products = build_supplier(random.Random(rng.random()), schema, sid, split)
            summary.append(write_supplier(s, products, feeds_root, gold_root, seed))
    manifest = {
        "synthetic": True,
        "note": "All suppliers, brands, products, codes and prices are invented.",
        "seed": seed,
        "generator_version": GENERATOR_VERSION,
        "splits": SPLITS,
        "feeds": summary,
    }
    feeds_root.mkdir(parents=True, exist_ok=True)
    with (feeds_root / "manifest.json").open("w", encoding="utf-8", newline="\n") as f:
        json.dump(manifest, f, indent=1)
        f.write("\n")
    return manifest
