"""Column concepts: the kinds of column a supplier feed can contain, and the correct mapping for each.

A concept has one or more parts. Each part becomes one column. The gold mapping for a part is a set of
target field ids (empty = no match), plus any alternative sets accepted in advance.

Mess kinds (docs/DATA.md section 2):
- Set on a header variant: abbreviation, unit_in_name, jargon.
- Set by the concept's kind: merged, split, near_duplicate, no_target.
- Set by the supplier: inconsistent_values, when it writes a column in mixed formats.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from random import Random
from typing import TYPE_CHECKING

from feedmapper.generator.products import COUNTRY_ISO, Product

if TYPE_CHECKING:
    from feedmapper.generator.suppliers import Supplier

ABBR, UNIT, JARGON = "abbreviation", "unit_in_name", "jargon"
MESS_KINDS = (
    ABBR,
    UNIT,
    "merged",
    "split",
    JARGON,
    "no_target",
    "near_duplicate",
    "inconsistent_values",
)

Value = Callable[[Product, "Supplier", Random], str]


@dataclass(frozen=True)
class Header:
    text: str
    mess: tuple[str, ...] = ()
    unit: str | None = None  # a unit the header names; the column's values are written in it


@dataclass(frozen=True)
class Part:
    headers: tuple[Header, ...]
    value: Value
    targets: tuple[str, ...]
    alts: tuple[tuple[str, ...], ...] = ()


@dataclass(frozen=True)
class Concept:
    key: str
    kind: str  # single | attribute | merged | split | near_duplicate | no_target
    parts: tuple[Part, ...]
    cats: tuple[str, ...] = ()  # categories this concept needs; empty = any supplier
    required: bool = False
    replaces: tuple[str, ...] = ()  # concept keys this one stands in for
    order: int = 50  # rough position in the file; identity columns come first


def H(*specs: str | tuple[str, ...]) -> tuple[Header, ...]:
    """H("Weight", ("Wt (g)", ABBR, UNIT)) -> header variants. "unit=kg" in a spec binds the unit."""
    out = []
    for s in specs:
        if isinstance(s, str):
            out.append(Header(s))
            continue
        units = [x[5:] for x in s[1:] if x.startswith("unit=")]
        out.append(Header(s[0], tuple(x for x in s[1:] if not x.startswith("unit=")), units[0] if units else None))
    return tuple(out)


# ---------------------------------------------------------------- value formatting


def money(v: float, s: Supplier, r: Random, key: str) -> str:
    style = r.choice(("£{:.2f}", "{:.2f}", "{:.2f} GBP", "{:,.2f}")) if s.messy(key) else s.price_format
    out = style.format(v)
    return out.replace(".", ",") if s.decimal_comma and not s.messy(key) else out


def weight(g: int, s: Supplier, r: Random, key: str, unit: str | None = None) -> str:
    unit = unit or s.weight_unit
    if s.messy(key):
        return r.choice((f"{g}", f"{g}g", f"{g / 1000:.3f}kg", f"{g} g"))
    if unit == "g":
        return f"{g}"
    kg = f"{g / 1000:.3f}"
    return kg.replace(".", ",") if s.decimal_comma else kg


def yes_no(b: bool, s: Supplier) -> str:
    return s.bool_style[0] if b else s.bool_style[1]


SYNONYMS: dict[str, dict[str, tuple[str, ...]]] = {
    "brake-pad-compound": {
        "Organic/resin": ("Resin", "Organic", "ORG"),
        "Sintered metal": ("Sintered", "Metal", "SIN"),
        "Semi-metallic": ("Semi-Met", "Semi Metallic"),
        "Ceramic": ("Ceramic", "CER"),
    },
    "bicycle-brake-type": {
        "Hydraulic disc": ("Hyd Disc", "Hydraulic"),
        "Disc": ("Mech Disc", "Disc"),
        "V-brake": ("V Brake", "V"),
        "Rim": ("Caliper", "Rim"),
    },
    "brake-pad-backing-plate-material": {
        "Steel": ("Steel", "St"),
        "Aluminum": ("Alloy", "Aluminium"),
        "Stainless steel": ("Stainless", "SS"),
        "Titanium": ("Ti", "Titanium"),
    },
    "rotor-mounting-interface": {
        "6-bolt": ("6 Bolt", "IS 6-Bolt", "6B"),
        "Center lock (external lockring)": ("Centrelock", "CL Ext"),
        "Center lock (internal lockring)": ("Centrelock (int)", "CL Int"),
    },
    "rotor-construction-type": {
        "Two-piece floating": ("Floating", "2-Piece"),
        "One-piece": ("Solid", "1-Piece"),
        "Vented": ("Vented", "Ventilated"),
        "Wave": ("Wave", "Petal"),
    },
    "compatible-brake-pad": {
        "All pad compounds": ("All", "Any"),
        "Metal/sintered and resin pads": ("Sintered & Resin", "Metal/Resin"),
        "Resin/organic pads only": ("Resin Only", "Organic only"),
    },
    "chain-connection-type": {
        "Quick link (reusable)": ("Reusable Link", "QL"),
        "Quick link (single-use)": ("Single-use link", "Missing link"),
        "Rivet": ("Pin", "Rivet Pin"),
        "Half-link (pre-installed)": ("Half Link", "HL"),
    },
    "chain-coating-finish": {
        "Nickel": ("Ni", "Nickel Plated"),
        "Hard chrome": ("Chrome", "HC"),
        "Diamond-like carbon (DLC)": ("DLC",),
        "Teflon/PTFE": ("PTFE",),
        "None": ("Plain", "Bare"),
    },
    "tire-bead-type": {"Folding": ("Folding", "Aramid Bead", "F"), "Rigid": ("Wire", "Wired", "W")},
    "valve-type": {"Presta": ("PV", "FV", "French"), "Schrader": ("AV", "Auto", "Car"), "Woods": ("DV", "Dunlop")},
    "target-gender": {"Male": ("Men's", "M"), "Female": ("Women's", "W", "Ladies"), "Unisex": ("U", "All")},
    "compatible-bike-type": {
        "Road": ("Road", "RD"),
        "Mountain": ("MTB", "Mountain"),
        "Hybrid": ("Hybrid", "Trekking"),
        "Electric": ("E-Bike", "EBike"),
        "Downhill": ("DH", "Gravity"),
    },
    "cycling-style": {
        "Road racing": ("Road", "Race"),
        "Cross-country cycling": ("XC",),
        "Mountain cycling": ("MTB", "Trail"),
        "City cycling": ("Urban", "Commute"),
        "Triathlon": ("Tri", "TT"),
    },
    "e-bike-speed-rating": {"E25": ("E-25", "25km/h"), "E50": ("E-50", "50km/h"), "Not rated": ("No", "N/A")},
    "color": {"Gray": ("Grey", "Gry"), "Silver": ("Silver", "Polished"), "Black": ("Black", "Blk", "BLK")},
    "battery-type": {
        "Rechargeable": ("USB Rechargeable", "Li-ion", "USB"),
        "Disposable": ("Batteries", "Alkaline"),
        "Contained-undetachable": ("Internal", "Built-in"),
    },
    "battery-size": {"Built-in battery": ("Internal Li-ion", "Built-in"), "CR2032": ("CR2032", "Coin cell")},
    "material": {"Aluminum": ("Alloy", "Aluminium", "Al"), "Nylon": ("Composite", "Nylon", "Plastic")},
    "pedal-spindle-material": {
        "Chromoly steel": ("CrMo", "Cro-Mo"),
        "Stainless steel": ("SS", "Stainless"),
        "Titanium": ("Ti",),
    },
    "saddle-rail-material": {
        "Chromoly steel": ("CrMo", "Cro-Mo"),
        "Titanium": ("Ti",),
        "Carbon fiber": ("Carbon", "Carbon Fibre"),
        "Manganese": ("Mn",),
    },
    "pedal-spindle-thread-size": {"9/16 inch": ('9/16"', "9/16"), "1/2 inch": ('1/2"',), "M14": ("M14x1.25",)},
    "actuation-mechanism": {
        "Hydraulic": ("Hyd", "Hydraulic"),
        "Mechanical cable": ("Cable", "Mech"),
        "Cable-actuated hydraulic": ("Cable/Hyd",),
    },
    "brake-lever-pull-type": {
        "Long pull": ("V-Brake Pull", "Long"),
        "Short pull": ("Road Pull", "Short"),
        "Dual pull": ("Dual", "Switchable"),
    },
    "hydraulic-fluid-type": {"Mineral oil": ("Mineral", "Min Oil")},
    "intended-handlebar-style": {"Flat bar": ("Flat", "22.2mm Flat"), "Drop bar": ("Drop", "Road")},
    "reach-adjustment-type": {
        "Not adjustable": ("No", "N"),
        "Tool-free": ("Yes - tool free", "TF"),
        "With tool": ("Yes - hex key", "Allen"),
    },
    "saddle-padding-material": {"EVA foam": ("EVA",), "Memory foam": ("Memory",), "PU foam": ("PU",)},
    "saddle-design": {
        "Central channel": ("Channel", "Relief channel"),
        "Cut-out": ("Cutout", "Open"),
        "Traditional": ("Standard", "Classic"),
        "Split-nose": ("Split",),
    },
    "saddle-material": {"Microfiber": ("Microfibre", "Synthetic"), "Vinyl": ("PVC", "Vinyl")},
    "tube-weight-category": {
        "Ultralight": ("UL", "Super Light"),
        "Lightweight": ("Light", "LW"),
        "Standard": ("Std", "Regular"),
        "Heavy duty": ("HD", "Thorn Resistant"),
    },
    "puncture-protection-technology": {"Kevlar belt": ("Aramid belt", "Aramid"), "Other": ("Nylon breaker", "Yes")},
}


def speed_text(v: str, s: Supplier, r: Random, key: str) -> str:
    n = v.split("-")[0]
    if v == "Single-speed":
        options = ("Single-speed", "1", "SS")
    else:
        options = (v, n, f"{n}sp", f"{n} Speed")
    return r.choice(options) if s.messy(key) else options[s.variant % len(options)]


def attr_value(handle: str) -> Value:
    def render(p: Product, s: Supplier, r: Random) -> str:
        v = p.attrs.get(handle)
        if v is None:
            return ""
        if handle in ("cassette-speed-compatibility", "drivetrain-speed-compatibility"):
            text = speed_text(v, s, r, handle)
            return text.upper() if s.upper_values and not s.messy(handle) else text
        options = (v,) + SYNONYMS.get(handle, {}).get(v, ())
        if s.messy(handle):
            return r.choice(options)
        text = options[1 + s.variant % (len(options) - 1)] if s.short_values and len(options) > 1 else v
        return text.upper() if s.upper_values else text

    return render


# ---------------------------------------------------------------- value functions for core fields


def size_text(p: Product, s: Supplier, r: Random) -> str:
    z = p.size
    if p.cat == "rotors":
        return (
            r.choice((f"{z['diameter_mm']}mm", z["diameter_mm"], f"{z['diameter_mm']} mm"))
            if s.messy("size")
            else f"{z['diameter_mm']}mm"
        )
    if p.cat == "cassettes":
        lo, hi = z["range"].split("-")
        return r.choice((f"{lo}-{hi}", f"{lo}–{hi}T", f"{lo}/{hi}")) if s.messy("size") else f"{lo}-{hi}T"
    if p.cat == "chainrings":
        return f"{z['teeth']}T"
    if p.cat == "chains":
        return f"{z['links']}L"
    if p.cat == "tyres":
        mm = z["system"] == "road"
        txt = f"{z['wheel']}x{z['width']}{'c' if mm else ''}"
        return r.choice((txt, z["etrto"], f"{z['wheel']} x {z['width']}")) if s.messy("size") else txt
    if p.cat == "tubes":
        return f"{z['wheel']}x{z['width']}{'c' if z['system'] == 'road' else ''}"
    if p.cat == "saddles":
        return f"{z['width_mm']}mm"
    return ""


def availability(p: Product, s: Supplier, r: Random) -> str:
    instock = p.stock > 0
    if s.messy("availability"):
        return (
            r.choice(("In Stock", "Y", "instock", "Available")) if instock else r.choice(("Out of Stock", "N", "OOS"))
        )
    return s.stock_words[0] if instock else s.stock_words[1]


def country(p: Product, s: Supplier, r: Random) -> str:
    if s.messy("countryOfOrigin"):
        return r.choice((p.country, COUNTRY_ISO[p.country], p.country.upper()))
    return COUNTRY_ISO[p.country] if s.iso_countries else p.country


def category_path(p: Product, s: Supplier, r: Random) -> str:
    from feedmapper.generator.products import CATEGORIES

    return CATEGORIES[p.cat].paths[s.variant % len(CATEGORIES[p.cat].paths)]


def desc_half(i: int) -> Value:
    def render(p: Product, s: Supplier, r: Random) -> str:
        first, _, rest = p.description.partition(". ")
        return first + "." if i == 0 else rest

    return render


def image(i: int) -> Value:
    return lambda p, s, r: f"https://img.example.com/{p.brand.lower()}/{p.mpn.lower()}_{i}.jpg"


def tyre_part(part: str) -> Value:
    def render(p: Product, s: Supplier, r: Random) -> str:
        if p.cat not in ("tyres", "tubes"):
            return ""
        z = p.size
        if part == "wheel":
            return z["wheel"] if z["system"] == "mtb" else f"{z['wheel']}c"
        return f"{z['width']}{'mm' if z['system'] == 'road' and p.cat == 'tyres' else ''}"

    return render


def only(cat: str, fn: Value) -> Value:
    return lambda p, s, r: fn(p, s, r) if p.cat == cat else ""


def single(key, headers, targets, value, alts=(), cats=(), required=False, order=50) -> Concept:
    return Concept(key, "single", (Part(headers, value, targets, alts),), cats, required, (), order)


# ---------------------------------------------------------------- the concepts

CORE: tuple[Concept, ...] = (
    single(
        "name",
        H("Product Name", "Title", "Item Name", "Product Title", ("Short Desc", ABBR, JARGON)),
        ("name",),
        lambda p, s, r: p.name,
        required=True,
        order=10,
    ),
    single(
        "description",
        H("Description", "Long Description", ("Desc", ABBR), ("Marketing Copy", JARGON), "Product Details"),
        ("description",),
        lambda p, s, r: p.description,
        order=60,
    ),
    single(
        "sku",
        H("SKU", "Stock Code", "Item No", "Product Code", ("Cat No", ABBR, JARGON)),
        ("sku",),
        lambda p, s, r: p.sku,
        required=True,
        order=1,
    ),
    single(
        "mpn",
        H("MPN", "Manufacturer Part No", ("Mfr Part #", ABBR), ("Manuf Ref", ABBR, JARGON), "Vendor Part No"),
        ("mpn",),
        lambda p, s, r: p.mpn,
        order=3,
    ),
    single(
        "gtin",
        H("EAN", "Barcode", "GTIN", ("EAN13", ABBR), ("UPC/EAN", ABBR)),
        ("gtin",),
        lambda p, s, r: p.gtin,
        required=True,
        order=4,
    ),
    single(
        "brand",
        H("Brand", ("Make", JARGON), "Brand Name", ("Mfr", ABBR)),
        ("brand",),
        lambda p, s, r: p.brand,
        alts=(("manufacturer",),),
        required=True,
        order=5,
    ),
    single(
        "manufacturer",
        H("Manufacturer", "Manufactured By", ("Manuf.", ABBR)),
        ("manufacturer",),
        lambda p, s, r: p.manufacturer,
        alts=(("brand",),),
        order=6,
    ),
    single(
        "model",
        H("Model", "Model Name", ("Series", JARGON), ("Mdl", ABBR)),
        ("model",),
        lambda p, s, r: p.model,
        order=7,
    ),
    single(
        "category",
        H("Category", "Product Group", ("Cat", ABBR), ("Dept > Category", JARGON), "Product Type"),
        ("category",),
        category_path,
        required=True,
        order=8,
    ),
    single(
        "url",
        H("Product URL", ("Web Link", JARGON), "URL"),
        ("url",),
        lambda p, s, r: f"https://www.example.com/p/{p.sku.lower()}",
        order=70,
    ),
    single(
        "image",
        H("Image URL", "Main Image", ("Img 1", ABBR), ("Hero Shot", JARGON)),
        ("image",),
        image(1),
        order=71,
    ),
    single(
        "keywords",
        H("Keywords", "Search Terms", "Tags"),
        ("keywords",),
        lambda p, s, r: ", ".join(
            dict.fromkeys(w.lower() for w in (p.brand, p.cat, p.attrs.get("compatible-bike-type", "")) if w)
        ),
        order=72,
    ),
    single(
        "weight",
        H(
            ("Weight (g)", UNIT, "unit=g"),
            ("Wt (g)", ABBR, UNIT, "unit=g"),
            ("Weight kg", UNIT, "unit=kg"),
            ("Net Wt", ABBR),
            "Weight",
        ),
        ("weight",),
        lambda p, s, r: weight(p.weight_g, s, r, "weight"),
        required=True,
        order=40,
    ),
    single(
        "width",
        H(("Width (mm)", UNIT), ("W mm", ABBR, UNIT), ("Pkg Width (mm)", ABBR, UNIT)),
        ("width",),
        lambda p, s, r: str(p.box_mm[1]),
        order=41,
    ),
    single(
        "height",
        H(("Height (mm)", UNIT), ("H mm", ABBR, UNIT), ("Pkg Height (mm)", ABBR, UNIT)),
        ("height",),
        lambda p, s, r: str(p.box_mm[2]),
        order=42,
    ),
    single(
        "depth",
        H(("Length (mm)", UNIT, JARGON), ("L mm", ABBR, UNIT, JARGON), ("Depth (mm)", UNIT)),
        ("depth",),
        lambda p, s, r: str(p.box_mm[0]),
        order=43,
    ),
    single(
        "size",
        H("Size", ("Sizing", JARGON), ("Spec", JARGON)),
        ("size",),
        size_text,
        order=30,
    ),
    single(
        "price",
        H("RRP", "Retail Price", ("SRP", ABBR), ("Selling Price (£)", UNIT), ("RRP inc VAT", ABBR)),
        ("price",),
        lambda p, s, r: money(p.rrp, s, r, "price"),
        required=True,
        order=20,
    ),
    single(
        "priceCurrency",
        H("Currency", ("Curr", ABBR), ("CCY", ABBR, JARGON)),
        ("priceCurrency",),
        lambda p, s, r: "GBP",
        order=21,
    ),
    single(
        "availability",
        H("Availability", "Stock Status", ("In Stock?", JARGON), ("Avail", ABBR)),
        ("availability",),
        availability,
        order=24,
    ),
    single(
        "inventoryLevel",
        H("Stock Qty", "Free Stock", ("QOH", ABBR, JARGON), ("Qty Avail", ABBR)),
        ("inventoryLevel",),
        lambda p, s, r: str(p.stock),
        required=True,
        order=23,
    ),
    single(
        "eligibleQuantity",
        H(("MOQ", ABBR), "Min Order Qty", ("Min Qty", ABBR)),
        ("eligibleQuantity",),
        lambda p, s, r: str(p.moq),
        order=25,
    ),
    single(
        "deliveryLeadTime",
        H(("Lead Time (days)", UNIT), "Lead Time", ("Despatch Days", JARGON)),
        ("deliveryLeadTime",),
        lambda p, s, r: str(p.lead_days),
        order=26,
    ),
    single(
        "itemCondition",
        H("Condition", ("Cond", ABBR)),
        ("itemCondition",),
        lambda p, s, r: s.condition_word,
        order=27,
    ),
    single(
        "countryOfOrigin",
        H("Country of Origin", ("COO", ABBR), "Origin"),
        ("countryOfOrigin",),
        country,
        order=28,
    ),
)


def attribute(handle: str, headers: tuple[Header, ...], cats: tuple[str, ...], alts=(), order=35) -> Concept:
    return Concept(handle, "attribute", (Part(headers, attr_value(handle), (handle,), alts),), cats, False, (), order)


ATTRIBUTES: tuple[Concept, ...] = (
    attribute("color", H("Colour", "Color", ("Col", ABBR), ("Colourway", JARGON)), ()),
    attribute(
        "compatible-bike-type",
        H("Bike Type", "Suitable For", ("Application", JARGON)),
        (),
    ),
    attribute(
        "bicycle-brake-type",
        H("Brake Type", "Brake System", ("Brk Type", ABBR)),
        ("pads", "rotors", "levers"),
    ),
    attribute(
        "brake-pad-compound",
        H("Pad Compound", ("Compound", JARGON), ("Friction Material", JARGON), ("Pad Cmpd", ABBR)),
        ("pads",),
    ),
    attribute(
        "brake-pad-backing-plate-material",
        H("Backing Plate Material", ("Backplate", JARGON), ("BP Mat.", ABBR)),
        ("pads",),
    ),
    attribute(
        "compatible-brake-pad",
        H("Pad Compatibility", "Compatible Pads", ("Pad Compat.", ABBR)),
        ("rotors",),
    ),
    attribute(
        "rotor-construction-type",
        H("Rotor Construction", "Rotor Type", ("Construction", JARGON)),
        ("rotors",),
    ),
    attribute(
        "rotor-mounting-interface",
        H("Rotor Mount", ("Mount", JARGON), ("Fixing", JARGON), "Hub Interface"),
        ("rotors",),
    ),
    attribute(
        "actuation-mechanism",
        H("Actuation", ("Hydraulic/Cable", JARGON), "Operation"),
        ("levers",),
    ),
    attribute(
        "brake-lever-pull-type",
        H("Pull Type", "Cable Pull", ("Pull Ratio", JARGON)),
        ("levers",),
    ),
    attribute(
        "hydraulic-fluid-type",
        H("Fluid Type", ("Fluid", JARGON), ("Hyd. Fluid", ABBR)),
        ("levers",),
        alts=(("brake-fluid-base",),),
    ),
    attribute(
        "intended-handlebar-style",
        H("Bar Type", "Handlebar Fit", ("For Bar", JARGON)),
        ("levers",),
    ),
    attribute(
        "reach-adjustment-type",
        H("Reach Adjust", ("Reach Adj.", ABBR), ("Tool-free Reach", JARGON)),
        ("levers",),
    ),
    attribute(
        "cassette-speed-compatibility",
        H("No. of Speeds", "Speeds", ("Gears", JARGON), ("Spd", ABBR)),
        ("cassettes",),
    ),
    attribute(
        "chainring-shape",
        H("Ring Shape", "Chainring Shape", ("Oval/Round", JARGON)),
        ("chainrings",),
    ),
    attribute(
        "drivetrain-speed-compatibility",
        H("Speed Compatibility", ("Spd Compat", ABBR), ("Drivetrain", JARGON)),
        ("chainrings",),
    ),
    attribute(
        "chain-coating-finish",
        H(("Finish", JARGON), "Coating", ("Plating", JARGON)),
        ("chains",),
    ),
    attribute(
        "chain-connection-type",
        H("Joining Method", ("Connector", JARGON), ("Joiner", JARGON)),
        ("chains",),
    ),
    attribute(
        "bicycle-pedal-type",
        H("Pedal Type", ("Pedal Style", JARGON)),
        ("pedals",),
    ),
    attribute(
        "compatible-cleat-system",
        H("Cleat System", ("Cleat", JARGON), "Cleat Compatibility"),
        ("pedals",),
    ),
    attribute(
        "material",
        H("Material", "Body Material", ("Mat'l", ABBR)),
        ("pedals",),
    ),
    attribute(
        "pedal-spindle-material",
        H("Spindle Material", ("Axle Material", JARGON), ("Spindle Mat.", ABBR)),
        ("pedals",),
    ),
    attribute(
        "pedal-spindle-thread-size",
        H("Spindle Thread", ("Axle Thread", JARGON), ("Thread", JARGON)),
        ("pedals",),
    ),
    attribute(
        "cycling-style",
        H("Riding Style", ("Discipline", JARGON), ("Intended Use", JARGON)),
        ("tyres", "saddles"),
    ),
    attribute(
        "e-bike-speed-rating",
        H("E-Bike Rating", ("E-bike Ready", JARGON), ("ECE-R75", JARGON)),
        ("tyres",),
        alts=(("e-bike-certification-class",),),
    ),
    attribute(
        "puncture-protection-technology",
        H("Puncture Protection", ("Breaker", JARGON), ("P/P", ABBR)),
        ("tyres",),
    ),
    attribute(
        "tire-bead-type",
        H("Bead Type", ("Bead", JARGON), ("Folding/Wire", JARGON)),
        ("tyres",),
    ),
    attribute(
        "tread-pattern-type",
        H("Tread Pattern", "Tread", ("Profile", JARGON)),
        ("tyres",),
    ),
    attribute(
        "tube-weight-category",
        H("Tube Weight", ("Weight Class", JARGON), ("Wall", JARGON)),
        ("tubes",),
    ),
    attribute("valve-type", H("Valve Type", ("Valve", JARGON), ("Vlv", ABBR)), ("tubes",)),
    attribute(
        "saddle-design",
        H("Saddle Design", ("Cut-Out", JARGON), ("Relief", JARGON)),
        ("saddles",),
    ),
    attribute(
        "saddle-material",
        H("Cover Material", ("Cover", JARGON), ("Upper", JARGON)),
        ("saddles",),
    ),
    attribute(
        "saddle-mounting-type",
        H("Mounting Type", ("Clamp", JARGON), "Seatpost Interface"),
        ("saddles",),
    ),
    attribute(
        "saddle-padding-material",
        H("Padding", ("Cushioning", JARGON), "Padding Material"),
        ("saddles",),
    ),
    attribute(
        "saddle-rail-material",
        H("Rail Material", ("Rails", JARGON), ("Rail Mat.", ABBR)),
        ("saddles",),
    ),
    attribute("target-gender", H("Gender", ("Men's/Women's", JARGON), ("Fit", JARGON)), ("saddles",)),
    attribute("battery-type", H("Battery", ("Power", JARGON), "Battery Type"), ("lights",)),
    attribute("battery-size", H("Battery Size", ("Cell Type", JARGON), ("Batt.", ABBR)), ("lights",)),
)

# Category-specific size columns. A supplier uses either these or the generic "size" concept.
SIZES: tuple[Concept, ...] = (
    single(
        "rotor_diameter",
        H(("Rotor Dia (mm)", ABBR, UNIT), "Rotor Size", ("Diameter", JARGON)),
        ("size",),
        only("rotors", lambda p, s, r: p.size["diameter_mm"]),
        cats=("rotors",),
        order=31,
    ),
    single(
        "cassette_range",
        H(("Sprocket Range", JARGON), "Range", ("Cogs", JARGON)),
        ("size",),
        only("cassettes", size_text),
        alts=((),),
        cats=("cassettes",),
        order=31,
    ),
    single(
        "chainring_teeth",
        H("Teeth", "Tooth Count", ("T", ABBR)),
        ("size",),
        only("chainrings", lambda p, s, r: p.size["teeth"]),
        alts=((),),
        cats=("chainrings",),
        order=31,
    ),
    single(
        "chain_links",
        H("Links", "Link Count", ("Lnks", ABBR)),
        ("size",),
        only("chains", lambda p, s, r: p.size["links"]),
        alts=((),),
        cats=("chains",),
        order=31,
    ),
    single(
        "tyre_size",
        H("Tyre Size", ("ETRTO", JARGON), ("Size (in)", UNIT)),
        ("size",),
        only("tyres", size_text),
        cats=("tyres",),
        order=31,
    ),
    single(
        "saddle_width",
        H(("Saddle Width (mm)", UNIT), ("Seat Width", JARGON)),
        ("width",),
        only("saddles", lambda p, s, r: p.size["width_mm"]),
        alts=(("size",),),
        cats=("saddles",),
        order=31,
    ),
)

MERGED: tuple[Concept, ...] = (
    Concept(
        "brand_model",
        "merged",
        (
            Part(
                H("Brand / Model", "Make & Model", "Brand-Model"),
                lambda p, s, r: f"{p.brand} / {p.model}",
                ("brand", "model"),
            ),
        ),
        replaces=("brand", "model"),
        order=5,
    ),
    Concept(
        "dims",
        "merged",
        (
            Part(
                H(("Dims LxWxH (mm)", ABBR, UNIT), ("Dimensions (mm)", UNIT), ("Box Size LxWxH", JARGON)),
                lambda p, s, r: "x".join(str(v) for v in p.box_mm),
                ("depth", "width", "height"),
            ),
        ),
        replaces=("width", "height", "depth"),
        order=41,
    ),
    Concept(
        "size_colour",
        "merged",
        (
            Part(
                H("Size/Colour", ("Variant", JARGON), "Size & Colour"),
                lambda p, s, r: f"{size_text(p, s, r)} / {p.attrs.get('color', '')}".strip(" /"),
                ("size", "color"),
            ),
        ),
        cats=("tyres", "saddles", "rotors"),
        replaces=("size", "color"),
        order=30,
    ),
    Concept(
        "speed_range",
        "merged",
        (
            Part(
                H("Speed & Range", ("Gearing", JARGON), "Speeds/Range"),
                lambda p, s, r: (
                    f"{p.attrs['cassette-speed-compatibility'].split('-')[0]}sp {p.size['range']}"
                    if p.cat == "cassettes"
                    else ""
                ),
                ("cassette-speed-compatibility", "size"),
            ),
        ),
        cats=("cassettes",),
        replaces=("cassette-speed-compatibility", "cassette_range"),
        order=31,
    ),
)

SPLIT: tuple[Concept, ...] = (
    Concept(
        "weight_split",
        "split",
        (
            Part(H("Weight", "Net Weight"), lambda p, s, r: weight(p.weight_g, s, r, "weight"), ("weight",)),
            Part(
                H("Weight Unit", ("UOM", ABBR, JARGON), "Wt Unit"),
                lambda p, s, r: "g" if s.weight_unit == "g" else "kg",
                ("weight",),
            ),
        ),
        replaces=("weight",),
        order=40,
    ),
    Concept(
        "desc_split",
        "split",
        (
            Part(H("Description 1", ("Desc Line 1", ABBR)), desc_half(0), ("description",)),
            Part(H("Description 2", ("Desc Line 2", ABBR)), desc_half(1), ("description",)),
        ),
        replaces=("description",),
        order=60,
    ),
    Concept(
        "images",
        "split",
        tuple(Part(H(f"Image {i}", (f"Img{i}", ABBR)), image(i), ("image",)) for i in (1, 2, 3)),
        replaces=("image",),
        order=71,
    ),
    Concept(
        "tyre_size_split",
        "split",
        (
            Part(H("Wheel Size", ("Rim Dia", ABBR, JARGON)), tyre_part("wheel"), ("size",)),
            Part(H("Tyre Width", ("Section", JARGON)), tyre_part("width"), ("size",)),
        ),
        cats=("tyres",),
        replaces=("tyre_size", "size"),
        order=31,
    ),
)

NEAR_DUPLICATES: tuple[Concept, ...] = (
    Concept(
        "gtin_pair",
        "near_duplicate",
        (
            Part(H("EAN", "EAN13"), lambda p, s, r: p.gtin, ("gtin",)),
            Part(H("Barcode", "Barcode No"), lambda p, s, r: p.gtin, ("gtin",)),
        ),
        replaces=("gtin",),
        order=4,
    ),
    Concept(
        "price_pair",
        "near_duplicate",
        (
            Part(H(("RRP inc VAT", ABBR), "Retail inc VAT"), lambda p, s, r: money(p.rrp, s, r, "price"), ("price",)),
            Part(
                H(("RRP ex VAT", ABBR), "Retail ex VAT"),
                lambda p, s, r: money(p.rrp / 1.2, s, r, "price"),
                ("price",),
                ((),),
            ),
        ),
        replaces=("price",),
        order=20,
    ),
    Concept(
        "stock_pair",
        "near_duplicate",
        (
            Part(H("Stock Qty", "Physical Stock"), lambda p, s, r: str(p.stock), ("inventoryLevel",)),
            Part(
                H("Free Stock", ("Avail Qty", ABBR)),
                lambda p, s, r: str(max(0, p.stock - (p.stock // 10))),
                ("inventoryLevel",),
            ),
        ),
        replaces=("inventoryLevel",),
        order=23,
    ),
    Concept(
        "weight_pair",
        "near_duplicate",
        (
            Part(
                H(("Net Weight (g)", UNIT), ("Nett Wt (g)", ABBR, UNIT)), lambda p, s, r: str(p.weight_g), ("weight",)
            ),
            Part(
                H(("Gross Weight (g)", UNIT), ("Gross Wt (g)", ABBR, UNIT)),
                lambda p, s, r: str(p.weight_g + 40),
                (),
                (("weight",),),
            ),
        ),
        replaces=("weight",),
        order=40,
    ),
    Concept(
        "name_pair",
        "near_duplicate",
        (
            Part(H("Product Name", "Item Name"), lambda p, s, r: p.name, ("name",)),
            Part(H("Web Title", ("Online Title", JARGON)), lambda p, s, r: f"{p.name} | {p.brand}", ("name",)),
        ),
        replaces=("name",),
        order=10,
    ),
)


def no_target(key, headers, value, cats=(), alts=(), order=90) -> Concept:
    return Concept(key, "no_target", (Part(headers, value, (), alts),), cats, False, (), order)


NO_TARGET: tuple[Concept, ...] = (
    no_target(
        "bin", H(("Bin Loc", ABBR), "Warehouse Location", ("Internal Bin Loc", ABBR)), lambda p, s, r: p.extra["bin"]
    ),
    no_target("buyer", H("Buyer", "Buyer Initials", ("Buyer Ref", JARGON)), lambda p, s, r: p.extra["buyer"]),
    no_target("updated", H("Last Updated", "Modified", ("Upd Date", ABBR)), lambda p, s, r: p.extra["updated"]),
    no_target("supplier_id", H("Supplier ID", ("Vendor No", JARGON), ("Supp Code", ABBR)), lambda p, s, r: s.code),
    no_target(
        "trade",
        H("Trade Price", ("Cost ex VAT", JARGON), ("Dealer Net", JARGON), ("Trd £", ABBR, UNIT)),
        lambda p, s, r: money(p.trade, s, r, "trade"),
        order=22,
    ),
    no_target(
        "margin",
        H(("Margin %", UNIT), ("GP%", ABBR, UNIT)),
        lambda p, s, r: f"{100 * (1 - p.trade * 1.2 / p.rrp):.0f}",
        order=22,
    ),
    no_target("pack_qty", H("Pack Qty", ("Qty/Pk", ABBR), "Units per Pack"), lambda p, s, r: p.extra["pack_qty"]),
    no_target(
        "carton_qty", H("Carton Qty", ("Outer Qty", JARGON), ("Ctn Qty", ABBR)), lambda p, s, r: p.extra["carton_qty"]
    ),
    no_target("hs_code", H("Commodity Code", ("HS Code", ABBR), "Tariff Code"), lambda p, s, r: p.extra["hs_code"]),
    no_target("vat", H("VAT Rate", ("VAT Code", JARGON)), lambda p, s, r: p.extra["vat"]),
    no_target(
        "discontinued",
        H("Discontinued", ("Disc Y/N", ABBR), ("EOL", ABBR, JARGON)),
        lambda p, s, r: yes_no(p.stock == 0 and p.moq > 2, s),
        alts=(("availability",),),
    ),
    no_target(
        "notes", H("Notes", "Comments", ("Int. Notes", ABBR)), lambda p, s, r: r.choice(("", "", "", "check stock"))
    ),
    no_target(
        "promo", H("Promo Flag", ("On Offer", JARGON), ("Promo Y/N", ABBR)), lambda p, s, r: yes_no(r.random() < 0.1, s)
    ),
    no_target(
        "lumens",
        H(("Lumens", UNIT), ("Output (lm)", UNIT, ABBR)),
        only("lights", lambda p, s, r: p.extra["lumens"]),
        cats=("lights",),
        order=36,
    ),
    no_target(
        "runtime",
        H(("Run Time (hrs)", UNIT, ABBR), ("Burn Time", JARGON)),
        only("lights", lambda p, s, r: p.extra["runtime_h"]),
        cats=("lights",),
        order=36,
    ),
    no_target(
        "tpi",
        H(("TPI", ABBR), ("Casing", JARGON)),
        only("tyres", lambda p, s, r: p.extra["tpi"]),
        cats=("tyres",),
        order=36,
    ),
    no_target(
        "max_psi",
        H(("Max PSI", UNIT), ("Max Pressure (psi)", UNIT)),
        only("tyres", lambda p, s, r: p.extra["max_psi"]),
        cats=("tyres",),
        order=36,
    ),
    no_target(
        "valve_len",
        H(("Valve Length (mm)", UNIT), ("Valve mm", UNIT, ABBR)),
        only("tubes", lambda p, s, r: p.extra["valve_len"]),
        cats=("tubes",),
        order=36,
    ),
)

ALL: tuple[Concept, ...] = CORE + ATTRIBUTES + SIZES + MERGED + SPLIT + NEAR_DUPLICATES + NO_TARGET
