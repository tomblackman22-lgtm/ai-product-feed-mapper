"""Eight fictional suppliers, each with its own house style. Names are invented."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Supplier:
    slug: str
    name: str
    code: str
    split: str  # "tune": used while developing the mapper; "check": only to check it (docs/DATA.md section 2)
    categories: tuple[str, ...]
    rows: int
    field_range: tuple[int, int]  # the feed's column count is drawn from this range (within 40-70)
    case: str = "as_is"  # as_is | upper | snake | lower
    abbrev: float = 0.3  # preference for abbreviated headers
    jargon: float = 0.3  # preference for trade-jargon headers
    specific_sizes: bool = True  # category-specific size columns rather than one "Size" column
    price_format: str = "{:.2f}"
    decimal_comma: bool = False
    weight_unit: str = "g"
    bool_style: tuple[str, str] = ("Y", "N")
    stock_words: tuple[str, str] = ("In Stock", "Out of Stock")
    condition_word: str = "New"
    iso_countries: bool = False
    short_values: bool = False  # writes attribute values in its own short form ("Sintered" for "Sintered metal")
    upper_values: bool = False
    variant: int = 0  # picks among equivalent spellings, so suppliers differ
    n_inconsistent: int = 2  # how many columns it writes in mixed formats
    inconsistent: frozenset[str] = field(default_factory=frozenset)  # filled in by the builder

    def messy(self, key: str) -> bool:
        return key in self.inconsistent


SUPPLIERS: tuple[Supplier, ...] = (
    Supplier(
        "s01-alder",
        "Alder Cycle Supply",
        "SUP-0141",
        "tune",
        ("pads", "rotors", "levers"),
        rows=48,
        field_range=(44, 52),
        abbrev=0.5,
        jargon=0.3,
        price_format="£{:.2f}",
        short_values=True,
        variant=0,
    ),
    Supplier(
        "s02-brennick",
        "Brennick Distribution",
        "BRN-22",
        "tune",
        ("cassettes", "chainrings", "chains"),
        rows=40,
        field_range=(40, 48),
        case="upper",
        abbrev=0.7,
        jargon=0.2,
        weight_unit="kg",
        bool_style=("1", "0"),
        iso_countries=True,
        upper_values=True,
        variant=1,
    ),
    Supplier(
        "s03-coldharbour",
        "Coldharbour Bike Parts",
        "CHB",
        "tune",
        ("tyres", "tubes"),
        rows=55,
        field_range=(46, 56),
        case="snake",
        abbrev=0.2,
        jargon=0.6,
        specific_sizes=False,
        stock_words=("instock", "outofstock"),
        short_values=True,
        variant=2,
        n_inconsistent=3,
    ),
    Supplier(
        "s04-dunmore",
        "Dunmore Trade Cycles",
        "DTC-7",
        "tune",
        ("saddles", "pedals"),
        rows=42,
        field_range=(54, 64),
        abbrev=0.3,
        jargon=0.5,
        price_format="{:.2f} GBP",
        bool_style=("Yes", "No"),
        stock_words=("Available", "Unavailable"),
        variant=1,
    ),
    Supplier(
        "s05-elsworth",
        "Elsworth Components",
        "ELS",
        "tune",
        ("pads", "rotors", "cassettes", "chains", "tyres", "lights"),
        rows=60,
        field_range=(60, 70),
        case="lower",
        abbrev=0.4,
        jargon=0.4,
        weight_unit="kg",
        decimal_comma=True,
        iso_countries=True,
        short_values=True,
        variant=3,
        n_inconsistent=3,
    ),
    Supplier(
        "s06-farrowlane",
        "Farrow Lane Cycles",
        "FLC-03",
        "check",
        ("lights", "tubes", "pads"),
        rows=45,
        field_range=(40, 46),
        abbrev=0.6,
        jargon=0.3,
        price_format="£{:.2f}",
        bool_style=("TRUE", "FALSE"),
        variant=2,
    ),
    Supplier(
        "s07-grisedale",
        "Grisedale Bike Co",
        "GBC",
        "check",
        ("chainrings", "pedals", "levers", "saddles"),
        rows=50,
        field_range=(52, 62),
        case="upper",
        abbrev=0.3,
        jargon=0.6,
        specific_sizes=False,
        iso_countries=True,
        short_values=True,
        upper_values=True,
        variant=0,
        n_inconsistent=3,
    ),
    Supplier(
        "s08-hartcliffe",
        "Hartcliffe Spares",
        "HS-900",
        "check",
        ("tyres", "rotors", "cassettes", "chains"),
        rows=52,
        field_range=(56, 66),
        case="snake",
        abbrev=0.5,
        jargon=0.5,
        weight_unit="kg",
        bool_style=("y", "n"),
        stock_words=("Y", "N"),
        variant=3,
    ),
)
