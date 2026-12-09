"""Synthetic products. Every brand, model, code and price here is invented.

Attribute values are drawn from the Shopify value lists, but only from generic values: values that are
other companies' trade marks (named cleat systems, puncture-protection brands and so on) are left out so
the synthetic data names no real company.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from random import Random

# Fictional brands. Any resemblance to a real company is accidental.
BRANDS = ("Veloran", "Corvane", "Tarnwick", "Pellow", "Skerrow", "Quenby", "Halvard", "Morrack", "Brightling")
# Some brands are made by a differently named company, so brand and manufacturer differ.
MAKERS = {"Veloran": "Veloran Ltd", "Pellow": "Arden Precision Co", "Quenby": "Quenby Cycle Works"}
COUNTRIES = ("Taiwan", "China", "Italy", "Germany", "Vietnam", "Portugal", "United Kingdom")
COUNTRY_ISO = {
    "Taiwan": "TW",
    "China": "CN",
    "Italy": "IT",
    "Germany": "DE",
    "Vietnam": "VN",
    "Portugal": "PT",
    "United Kingdom": "GB",
}


@dataclass(frozen=True)
class CategorySpec:
    key: str
    shopify_id: str
    noun: str
    paths: tuple[str, ...]  # how suppliers label the category in their own files
    weight_g: tuple[int, int]
    box_mm: tuple[tuple[int, int], tuple[int, int], tuple[int, int]]  # (length, width, height) ranges
    rrp: tuple[float, float]
    attrs: dict[str, tuple[str, ...]]  # Shopify handle -> generic values used by the generator
    models: tuple[str, ...]


COLOURS = ("Black", "Silver", "Gray", "Red", "Blue", "White")
BIKE_TYPES = ("Road", "Mountain", "Hybrid", "Electric", "Downhill")

CATEGORIES: dict[str, CategorySpec] = {
    c.key: c
    for c in (
        CategorySpec(
            "pads",
            "sg-4-4-2-1-5",
            "Brake Pads",
            ("Brakes > Pads", "Brake Pads", "BRAKES/PADS", "Brakes - Pads"),
            (30, 60),
            ((40, 70), (30, 50), (10, 20)),
            (7.99, 29.99),
            {
                "bicycle-brake-type": ("Disc", "Hydraulic disc", "V-brake", "Rim"),
                "brake-pad-compound": ("Organic/resin", "Sintered metal", "Semi-metallic", "Ceramic"),
                "brake-pad-backing-plate-material": ("Steel", "Aluminum", "Stainless steel", "Titanium"),
                "compatible-bike-type": BIKE_TYPES,
                "color": ("Black", "Silver", "Gray"),
            },
            ("Grip", "Stopper", "Bite", "Trail", "Endure"),
        ),
        CategorySpec(
            "rotors",
            "sg-4-4-2-1-3",
            "Disc Rotor",
            ("Brakes > Rotors", "Disc Rotors", "BRAKES/ROTORS", "Brakes - Discs"),
            (90, 220),
            ((210, 240), (210, 240), (5, 15)),
            (14.99, 69.99),
            {
                "bicycle-brake-type": ("Disc", "Hydraulic disc"),
                "compatible-brake-pad": (
                    "All pad compounds",
                    "Metal/sintered and resin pads",
                    "Resin/organic pads only",
                ),
                "rotor-construction-type": ("One-piece", "Two-piece floating", "Vented", "Wave"),
                "rotor-mounting-interface": (
                    "6-bolt",
                    "Center lock (external lockring)",
                    "Center lock (internal lockring)",
                ),
                "compatible-bike-type": BIKE_TYPES,
                "color": ("Silver", "Black"),
            },
            ("Cirrus", "Halo", "Ridge", "Flux", "Orbit"),
        ),
        CategorySpec(
            "levers",
            "sg-4-4-2-1-2",
            "Brake Lever",
            ("Brakes > Levers", "Brake Levers", "BRAKES/LEVERS", "Controls - Levers"),
            (80, 200),
            ((150, 200), (60, 90), (40, 60)),
            (19.99, 119.99),
            {
                "actuation-mechanism": ("Mechanical cable", "Hydraulic", "Cable-actuated hydraulic"),
                "brake-lever-pull-type": ("Short pull", "Long pull", "Dual pull"),
                "hydraulic-fluid-type": ("Mineral oil", "DOT 4", "DOT 5.1"),
                "intended-handlebar-style": ("Flat bar", "Drop bar", "MTB", "Universal"),
                "reach-adjustment-type": ("Not adjustable", "Tool-free", "With tool"),
                "bicycle-brake-type": ("Hydraulic disc", "Disc", "V-brake", "Rim"),
                "color": COLOURS,
            },
            ("Command", "Pivot", "Reach", "Clasp", "Trigger"),
        ),
        CategorySpec(
            "cassettes",
            "sg-4-4-2-4-2-1",
            "Cassette",
            ("Drivetrain > Cassettes", "Cassettes", "TRANSMISSION/CASSETTES", "Gears - Cassettes"),
            (220, 480),
            ((140, 160), (140, 160), (50, 70)),
            (24.99, 189.99),
            {
                "cassette-speed-compatibility": ("9-speed", "10-speed", "11-speed", "12-speed"),
                "compatible-bike-type": BIKE_TYPES,
                "color": ("Silver", "Black"),
            },
            ("Climb", "Range", "Cadence", "Summit", "Ladder"),
        ),
        CategorySpec(
            "chainrings",
            "sg-4-4-2-4-3",
            "Chainring",
            ("Drivetrain > Chainrings", "Chainrings", "TRANSMISSION/RINGS", "Gears - Chainrings"),
            (40, 160),
            ((120, 160), (120, 160), (10, 20)),
            (19.99, 99.99),
            {
                "chainring-shape": ("Round", "Oval"),
                "drivetrain-speed-compatibility": ("Single-speed", "10-speed", "11-speed", "12-speed"),
                "compatible-bike-type": BIKE_TYPES,
                "color": ("Black", "Silver", "Red", "Blue"),
            },
            ("Narrow-Wide", "Halo", "Torque", "Spoke", "Crest"),
        ),
        CategorySpec(
            "chains",
            "sg-4-4-2-4-4",
            "Chain",
            ("Drivetrain > Chains", "Chains", "TRANSMISSION/CHAINS", "Gears - Chains"),
            (230, 320),
            ((90, 120), (70, 90), (25, 40)),
            (12.99, 69.99),
            {
                "chain-coating-finish": ("Nickel", "Hard chrome", "Diamond-like carbon (DLC)", "Teflon/PTFE", "None"),
                "chain-connection-type": (
                    "Quick link (reusable)",
                    "Quick link (single-use)",
                    "Rivet",
                    "Half-link (pre-installed)",
                ),
                "compatible-bike-type": BIKE_TYPES,
                "color": ("Silver", "Black", "Gold"),
            },
            ("Link", "Strand", "Drive", "Pulse", "Tensor"),
        ),
        CategorySpec(
            "pedals",
            "sg-4-4-2-4-7",
            "Pedals",
            ("Components > Pedals", "Pedals", "PEDALS", "Contact Points - Pedals"),
            (250, 480),
            ((120, 160), (100, 130), (40, 70)),
            (19.99, 149.99),
            {
                "bicycle-pedal-type": (
                    "Platform/flat",
                    "Clipless (dual-sided)",
                    "Clipless with platform",
                    "Toe clip and strap",
                ),
                "compatible-cleat-system": ("Flat / no cleat", "Universal", "Other"),
                "material": ("Aluminum", "Nylon", "Steel", "Carbon"),
                "pedal-spindle-material": ("Chromoly steel", "Stainless steel", "Titanium", "Steel"),
                "pedal-spindle-thread-size": ("9/16 inch", "1/2 inch", "M14"),
                "compatible-bike-type": BIKE_TYPES,
                "color": COLOURS,
            },
            ("Stomp", "Grip", "Ledge", "Clipper", "Stance"),
        ),
        CategorySpec(
            "tyres",
            "sg-4-4-2-21-2",
            "Tubeless Ready Tyre",
            ("Tyres > Tubeless", "Tyres", "TYRES/TUBELESS", "Wheels - Tyres"),
            (280, 1100),
            ((300, 360), (300, 360), (60, 90)),
            (24.99, 74.99),
            {
                "cycling-style": ("Road racing", "Cross-country cycling", "Mountain cycling", "City cycling"),
                "e-bike-speed-rating": ("E25", "E50", "Not rated"),
                "puncture-protection-technology": ("Kevlar belt", "Other"),
                "tire-bead-type": ("Folding", "Rigid"),
                "tread-pattern-type": ("Slick", "Semi-slick", "Knobby", "File tread", "All-terrain"),
                "compatible-bike-type": BIKE_TYPES,
                "color": ("Black",),
            },
            ("Roam", "Trace", "Gravelline", "Scree", "Tempo"),
        ),
        CategorySpec(
            "tubes",
            "sg-4-4-2-22",
            "Inner Tube",
            ("Tyres > Tubes", "Inner Tubes", "TYRES/TUBES", "Wheels - Tubes"),
            (70, 260),
            ((100, 130), (80, 100), (30, 50)),
            (4.99, 14.99),
            {
                "valve-type": ("Presta", "Schrader", "Woods"),
                "tube-weight-category": ("Ultralight", "Lightweight", "Standard", "Heavy duty"),
                "compatible-bike-type": BIKE_TYPES,
                "color": ("Black",),
            },
            ("Airline", "Seal", "Core", "Loop", "Basic"),
        ),
        CategorySpec(
            "saddles",
            "sg-4-4-2-13",
            "Saddle",
            ("Contact Points > Saddles", "Saddles", "SADDLES", "Seating - Saddles"),
            (170, 380),
            ((270, 300), (130, 170), (60, 90)),
            (24.99, 159.99),
            {
                "saddle-design": ("Central channel", "Cut-out", "Traditional", "Split-nose"),
                "saddle-material": ("Microfiber", "Leather", "Vinyl", "Nylon"),
                "saddle-mounting-type": ("Standard rails", "Other"),
                "saddle-padding-material": ("EVA foam", "Gel", "Memory foam", "PU foam"),
                "saddle-rail-material": ("Chromoly steel", "Titanium", "Carbon fiber", "Manganese", "Alloy"),
                "target-gender": ("Male", "Female", "Unisex"),
                "cycling-style": ("Road racing", "Mountain cycling", "City cycling", "Triathlon"),
                "compatible-bike-type": BIKE_TYPES,
                "color": ("Black", "White", "Gray", "Brown"),
            },
            ("Comfort", "Perch", "Saddleback", "Arc", "Cradle"),
        ),
        CategorySpec(
            "lights",
            "sg-4-4-1-30",
            "Light",
            ("Accessories > Lights", "Lights", "ACCESSORIES/LIGHTS", "Lighting"),
            (40, 220),
            ((80, 140), (40, 70), (30, 50)),
            (9.99, 89.99),
            {
                "battery-type": ("Rechargeable", "Disposable", "Contained-undetachable"),
                "battery-size": ("Built-in battery", "AA", "AAA", "CR2032"),
                "compatible-bike-type": BIKE_TYPES,
                "color": ("Black", "Red", "White"),
            },
            ("Beacon", "Lumen", "Glow", "Flare", "Lantern"),
        ),
    )
}


# Commodity codes by category (UK tariff headings for cycle parts, tyres, tubes and lamps).
HS_CODES = {
    "pads": "8714 94 90",
    "rotors": "8714 94 90",
    "levers": "8714 94 90",
    "cassettes": "8714 93 90",
    "chainrings": "8714 96 90",
    "chains": "7315 11 10",
    "pedals": "8714 96 10",
    "tyres": "4011 50 00",
    "tubes": "4013 20 00",
    "saddles": "8714 95 00",
    "lights": "8512 10 00",
}


@dataclass
class Product:
    """One synthetic product, in canonical form. Suppliers render it in their own style."""

    cat: str
    brand: str
    manufacturer: str
    model: str
    name: str
    description: str
    sku: str
    mpn: str
    gtin: str
    weight_g: int
    box_mm: tuple[int, int, int]  # length, width, height
    rrp: float  # selling price inc VAT, GBP
    trade: float  # cost to the retailer, ex VAT
    stock: int
    moq: int
    lead_days: int
    country: str
    size: dict[str, str]  # category-specific size parts, e.g. {"diameter_mm": "160"}
    attrs: dict[str, str]  # Shopify handle -> canonical value
    extra: dict[str, str] = field(default_factory=dict)  # values with no target


def gtin13(r: Random) -> str:
    """A 13-digit GTIN with a valid check digit. Prefix 2 is GS1's restricted-circulation range,
    used for in-store numbers, so no real product carries it."""
    body = "2" + "".join(str(r.randint(0, 9)) for _ in range(11))
    s = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(body))
    return body + str((10 - s % 10) % 10)


def _size(cat: str, r: Random) -> dict[str, str]:
    if cat == "rotors":
        return {"diameter_mm": r.choice(("140", "160", "180", "203", "220"))}
    if cat == "cassettes":
        lo = r.choice((10, 11, 12))
        return {"range": f"{lo}-{r.choice((28, 30, 32, 34, 36, 42, 46, 50))}"}
    if cat == "chainrings":
        return {"teeth": str(r.choice((30, 32, 34, 36, 38, 40, 42, 50, 52)))}
    if cat == "chains":
        return {"links": r.choice(("114", "116", "118", "120", "126"))}
    if cat == "tyres":
        return r.choice(
            (
                {"wheel": "700", "width": "25", "etrto": "25-622", "system": "road"},
                {"wheel": "700", "width": "28", "etrto": "28-622", "system": "road"},
                {"wheel": "700", "width": "32", "etrto": "32-622", "system": "road"},
                {"wheel": "29", "width": "2.40", "etrto": "61-622", "system": "mtb"},
                {"wheel": "27.5", "width": "2.30", "etrto": "58-584", "system": "mtb"},
            )
        )
    if cat == "tubes":
        return r.choice(
            (
                {"wheel": "700", "width": "23-28", "system": "road"},
                {"wheel": "700", "width": "28-35", "system": "road"},
                {"wheel": "29", "width": "2.10-2.40", "system": "mtb"},
                {"wheel": "26", "width": "1.75-2.125", "system": "mtb"},
            )
        )
    if cat == "saddles":
        return {"width_mm": str(r.choice((132, 138, 143, 145, 150, 155, 168)))}
    return {}


def make_product(cat_key: str, r: Random, sku_prefix: str, index: int) -> Product:
    c = CATEGORIES[cat_key]
    brand = r.choice(BRANDS)
    model = f"{r.choice(c.models)} {r.choice(('S', 'Pro', 'Comp', 'Sport', 'Elite', 'X'))}"
    size = _size(cat_key, r)
    attrs = {h: r.choice(v) for h, v in c.attrs.items()}
    size_txt = {
        "rotors": f" {size.get('diameter_mm', '')}mm",
        "cassettes": f" {size.get('range', '')}T",
        "chainrings": f" {size.get('teeth', '')}T",
        "chains": f" {size.get('links', '')}L",
        "tyres": f" {size.get('wheel', '')}x{size.get('width', '')}",
        "tubes": f" {size.get('wheel', '')}x{size.get('width', '')}",
    }.get(cat_key, "")
    name = f"{brand} {model} {c.noun}{size_txt}".strip()
    detail = ", ".join(f"{v.lower()}" for h, v in attrs.items() if h not in ("color", "compatible-bike-type"))
    description = (
        f"{brand} {model} {c.noun.lower()} for {attrs.get('compatible-bike-type', 'Road').lower()} bikes. "
        f"Features: {detail}. Synthetic product for testing."
    )
    rrp = round(r.uniform(*c.rrp) // 1 + r.choice((0.99, 0.49, 0.0)), 2)
    lo_w, hi_w = c.weight_g
    return Product(
        cat=cat_key,
        brand=brand,
        manufacturer=MAKERS.get(brand, brand),
        model=model,
        name=name,
        description=description,
        sku=f"{sku_prefix}{index:05d}",
        mpn=f"{brand[:3].upper()}-{r.randint(1000, 9999)}{r.choice('ABCDEFGHJK')}",
        gtin=gtin13(r),
        weight_g=r.randint(lo_w, hi_w),
        box_mm=tuple(r.randint(*rng) for rng in c.box_mm),
        rrp=rrp,
        trade=round(rrp / 1.2 * r.uniform(0.5, 0.65), 2),
        stock=r.choice((0, r.randint(1, 15), r.randint(1, 15), r.randint(15, 250), r.randint(15, 250))),
        moq=r.choice((1, 1, 1, 2, 5, 10)),
        lead_days=r.choice((1, 2, 3, 5, 7, 14)),
        country=r.choice(COUNTRIES),
        size=size,
        attrs=attrs,
        extra={
            "bin": f"{r.choice('ABCDEFG')}{r.randint(1, 30):02d}-{r.randint(1, 6)}",
            "buyer": r.choice(("JH", "MP", "SK", "AR", "TB")),
            "updated": f"2026-{r.randint(1, 11):02d}-{r.randint(1, 28):02d}",
            "pack_qty": str(r.choice((1, 1, 1, 2, 4))),
            "carton_qty": str(r.choice((10, 20, 25, 50, 100))),
            "hs_code": HS_CODES[cat_key],
            "vat": r.choice(("20%", "S", "Standard")),
            "lumens": str(r.choice((20, 50, 100, 400, 800, 1200))),
            "runtime_h": str(r.choice((1.5, 3, 5, 10, 40))),
            "tpi": str(r.choice((60, 120, 127))),
            "max_psi": str(r.choice((35, 50, 80, 100, 110))),
            "valve_len": str(r.choice((32, 40, 48, 60, 80))),
        },
    )
