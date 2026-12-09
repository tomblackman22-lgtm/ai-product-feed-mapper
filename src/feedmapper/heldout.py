"""Held-out feeds: three supplier layouts the mapper has never seen (Phase 4).

Each layout copies the column headers of a published shop or channel export format, written by
people at those companies rather than by a model (docs/DECISIONS.md, D23). Every product value is
synthetic. There is no gold here: the owner writes the correct mapping for every column on the
marking page (tools/marking.html), without seeing any mapper's answer.

Header sources, read 9 Dec 2026:
- Shopify product CSV: https://help.shopify.com/en/manual/products/import-export/using-csv
- WooCommerce product CSV: https://woocommerce.com/document/product-csv-importer-exporter/
- Google Merchant Center product data: https://support.google.com/merchants/answer/7052112
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from random import Random

from feedmapper.config import ROOT
from feedmapper.feeds import load_feed
from feedmapper.generator.products import gtin13
from feedmapper.mappers.ai import INSTRUCTIONS, SAMPLES_PER_COLUMN
from feedmapper.schema import load_target_schema

HELDOUT_DIR = ROOT / "data" / "heldout"
MARKING_TEMPLATE = ROOT / "tools" / "marking_template.html"
MARKING_PAGE = ROOT / "tools" / "marking.html"
SEED = 4
NOTICE = "SYNTHETIC DATA. Every brand, product, code and price here is invented."

# Invented brand names, none of them used in the development feeds.
BRANDS = ("Kestrin", "Mardale", "Tollby", "Vexley", "Orrisdale", "Fellgate", "Lunesdale", "Hobbart")


def _pick(r: Random, xs):
    return xs[r.randrange(len(xs))]


def _money(x: float) -> str:
    return f"{x:.2f}"


def _price(r: Random, lo: float, hi: float) -> float:
    return round(r.uniform(lo, hi)) - 0.01


# ---------------------------------------------------------------- h1: Shopify, saddles and pedals

SHOPIFY_COLUMNS = (
    "Title",
    "URL handle",
    "Description",
    "Vendor",
    "Product category",
    "Type",
    "Tags",
    "Published on online store",
    "Status",
    "SKU",
    "Barcodes",
    "Option1 name",
    "Option1 value",
    "Price",
    "Compare-at price",
    "Cost per item",
    "Charge tax",
    "Inventory tracker",
    "Inventory quantity",
    "Continue selling when out of stock",
    "Weight value (grams)",
    "Weight unit for display",
    "Packed product length",
    "Packed product width",
    "Packed product height",
    "Packed product dimension unit",
    "Requires shipping",
    "Fulfillment service",
    "Product image URL",
    "Image position",
    "Image alt text",
    "SEO title",
    "SEO description",
    "Google Shopping / MPN",
    "Google Shopping / Condition",
    "Google Shopping / Gender",
    "Google Shopping / Custom Label 0",
    "Rail material (product.metafields.custom.rail_material)",
    "Shell (product.metafields.custom.shell)",
    "Padding (product.metafields.custom.padding)",
    "Cut-out (product.metafields.custom.cutout)",
    "Pedal style (product.metafields.custom.pedal_style)",
    "Cleat (product.metafields.custom.cleat)",
    "Axle (product.metafields.custom.axle)",
    "Thread (product.metafields.custom.thread)",
)


def _shopify_rows(r: Random) -> list[dict[str, str]]:
    rows = []
    for i in range(16):
        saddle = i % 2 == 0
        brand = _pick(r, BRANDS)
        model = _pick(r, ("Arc", "Ridge", "Strand", "Tarn", "Scar", "Gill", "Beck", "Howe"))
        price = _price(r, 35, 160) if saddle else _price(r, 25, 140)
        d: dict[str, str] = dict.fromkeys(SHOPIFY_COLUMNS, "")
        if saddle:
            width = _pick(r, ("135mm", "143mm", "145mm", "155mm"))
            style = _pick(r, ("Road", "Gravel", "MTB", "Commuter"))
            name = f"{brand} {model} {style} Saddle"
            d.update(
                {
                    "Product category": "Sporting Goods > Outdoor Recreation > Cycling > Bicycle Parts > "
                    "Bicycle Saddles",
                    "Type": "Saddle",
                    "Tags": f"saddle, {style.lower()}, {_pick(r, ('comfort', 'race', 'endurance'))}",
                    "Option1 name": "Width",
                    "Option1 value": width,
                    "Weight value (grams)": str(r.randint(165, 330)),
                    "Packed product length": str(r.randint(28, 31)),
                    "Packed product width": str(r.randint(15, 18)),
                    "Packed product height": str(r.randint(8, 11)),
                    "Google Shopping / Gender": _pick(r, ("unisex", "unisex", "female", "male")),
                    "Rail material (product.metafields.custom.rail_material)": _pick(
                        r, ("Cr-Mo", "Ti alloy", "Carbon", "Manganese steel")
                    ),
                    "Shell (product.metafields.custom.shell)": _pick(
                        r, ("Nylon composite", "Carbon-reinforced nylon", "Full carbon")
                    ),
                    "Padding (product.metafields.custom.padding)": _pick(
                        r, ("Memory foam", "Gel inserts", "EVA foam", "3D-printed lattice")
                    ),
                    "Cut-out (product.metafields.custom.cutout)": _pick(
                        r, ("Full cut-out", "Pressure-relief channel", "None", "Short nose")
                    ),
                }
            )
            desc = f"{name}, {width} wide."
        else:
            style = _pick(r, ("Flat", "Clipless (SPD)", "Clipless road", "Dual-sided"))
            colour = _pick(r, ("Black", "Silver", "Oil slick", "Red"))
            name = f"{brand} {model} {style} Pedals"
            d.update(
                {
                    "Product category": "Sporting Goods > Outdoor Recreation > Cycling > Bicycle Parts > "
                    "Bicycle Drivetrain Parts > Bicycle Pedals",
                    "Type": "Pedals",
                    "Tags": f"pedals, {_pick(r, ('mtb', 'road', 'gravel', 'commuter'))}",
                    "Option1 name": "Colour",
                    "Option1 value": colour,
                    "Weight value (grams)": str(r.randint(230, 470)),
                    "Packed product length": str(r.randint(14, 17)),
                    "Packed product width": str(r.randint(10, 12)),
                    "Packed product height": str(r.randint(5, 8)),
                    "Google Shopping / Gender": "unisex",
                    "Pedal style (product.metafields.custom.pedal_style)": style,
                    "Cleat (product.metafields.custom.cleat)": "N/A"
                    if style == "Flat"
                    else _pick(r, ("SPD", "SPD-SL", "Look Keo", "Crank Bros")),
                    "Axle (product.metafields.custom.axle)": _pick(r, ("Cr-Mo", "Titanium", "Stainless steel")),
                    "Thread (product.metafields.custom.thread)": _pick(r, ('9/16"', '9/16"', '1/2"')),
                }
            )
            desc = f"{name} in {colour.lower()}, sold as a pair."
        handle = name.lower().replace(" ", "-").replace("(", "").replace(")", "")
        d.update(
            {
                "Title": name,
                "URL handle": handle,
                "Description": f"<p>{desc} Synthetic product for testing.</p>",
                "Vendor": brand,
                "Published on online store": "true",
                "Status": _pick(r, ("active", "active", "active", "draft")),
                "SKU": f"KS-{'SAD' if saddle else 'PED'}-{1100 + i * 7}",
                "Barcodes": f"gtin:{gtin13(r)}",
                "Price": _money(price),
                "Compare-at price": _money(price + 15) if r.random() < 0.3 else "",
                "Cost per item": _money(price * r.uniform(0.38, 0.52)),
                "Charge tax": "true",
                "Inventory tracker": "shopify",
                "Inventory quantity": str(r.randint(0, 60)),
                "Continue selling when out of stock": _pick(r, ("deny", "deny", "continue")),
                "Weight unit for display": "g",
                "Packed product dimension unit": "cm",
                "Requires shipping": "true",
                "Fulfillment service": "manual",
                "Product image URL": f"https://cdn.example.com/shop/{handle}-1.jpg",
                "Image position": "1",
                "Image alt text": f"{name} side view",
                "SEO title": f"{name} | Free UK delivery",
                "SEO description": f"Buy the {name}. {desc}",
                "Google Shopping / MPN": f"{brand[:3].upper()}-{r.randint(1000, 9999)}{_pick(r, 'ABCDEFGH')}",
                "Google Shopping / Condition": "new",
                "Google Shopping / Custom Label 0": _pick(r, ("AW26", "SS27", "clearance", "")),
            }
        )
        rows.append(d)
    return rows


# ---------------------------------------------------------- h2: WooCommerce, cassettes, chains, chainrings

WOO_COLUMNS = (
    "ID",
    "Type",
    "SKU",
    "GTIN, UPC, EAN, or ISBN",
    "Name",
    "Published",
    "Is featured?",
    "Visibility in catalog",
    "Short description",
    "Description",
    "Date sale price starts",
    "Date sale price ends",
    "Tax status",
    "In stock?",
    "Stock",
    "Low stock amount",
    "Backorders allowed?",
    "Sold individually?",
    "Commodity code (HS code)",
    "Country of origin",
    "Customs description",
    "Weight (kg)",
    "Length (cm)",
    "Width (cm)",
    "Height (cm)",
    "Allow customer reviews?",
    "Purchase note",
    "Sale price",
    "Regular price",
    "Categories",
    "Tags",
    "Shipping class",
    "Images",
    "Upsells",
    "Attribute 1 name",
    "Attribute 1 value(s)",
    "Attribute 1 visible",
    "Attribute 1 global",
    "Attribute 2 name",
    "Attribute 2 value(s)",
    "Attribute 3 name",
    "Attribute 3 value(s)",
    "meta:mpn",
    "meta:brand",
    "meta:chain_finish",
    "meta:ring_shape",
)


def _woo_rows(r: Random) -> list[dict[str, str]]:
    rows = []
    kinds = ("cassette", "chain", "chainring")
    for i in range(18):
        kind = kinds[i % 3]
        brand = _pick(r, BRANDS)
        speeds = _pick(r, ("10", "11", "12", "12", "13"))
        ride = _pick(r, ("Road", "Gravel", "MTB", "Road, Gravel", "E-MTB"))
        d: dict[str, str] = dict.fromkeys(WOO_COLUMNS, "")
        if kind == "cassette":
            rng = _pick(r, ("11-34", "10-45", "11-30", "10-51", "11-36"))
            name = f"{brand} {speeds}-Speed Cassette {rng}"
            price = _price(r, 45, 260)
            d.update(
                {
                    "Categories": "Drivetrain > Cassettes",
                    "Customs description": "Bicycle cassette",
                    "Weight (kg)": f"{r.uniform(0.22, 0.48):.3f}",
                    "Attribute 3 name": "Range",
                    "Attribute 3 value(s)": rng,
                    "Purchase note": "Check your freehub body before fitting.",
                }
            )
        elif kind == "chain":
            name = f"{brand} {speeds}-Speed Chain"
            price = _price(r, 18, 75)
            d.update(
                {
                    "Categories": "Drivetrain > Chains",
                    "Customs description": "Bicycle chain",
                    "Weight (kg)": f"{r.uniform(0.23, 0.29):.3f}",
                    "Attribute 3 name": "Joining link",
                    "Attribute 3 value(s)": _pick(r, ("Quick link", "Connecting pin", "Quick link x2")),
                    "meta:chain_finish": _pick(r, ("Nickel plated", "Ti-nitride", "Anti-rust", "Plain steel")),
                }
            )
        else:
            teeth = _pick(r, ("32T", "34T", "38T", "40T", "42T", "50/34T"))
            name = f"{brand} {teeth} Chainring"
            price = _price(r, 25, 140)
            d.update(
                {
                    "Categories": "Drivetrain > Chainrings",
                    "Customs description": "Bicycle chainring",
                    "Weight (kg)": f"{r.uniform(0.05, 0.16):.3f}",
                    "Attribute 3 name": "Teeth",
                    "Attribute 3 value(s)": teeth,
                    "meta:ring_shape": _pick(r, ("Round", "Oval", "Round")),
                }
            )
        sku = f"TB-{kind[:2].upper()}-{2040 + i * 3}"
        on_sale = r.random() < 0.3
        stock = r.randint(0, 40)
        d.update(
            {
                "ID": str(3100 + i),
                "Type": "simple",
                "SKU": sku,
                "GTIN, UPC, EAN, or ISBN": gtin13(r),
                "Name": name,
                "Published": "1",
                "Is featured?": _pick(r, ("0", "0", "0", "1")),
                "Visibility in catalog": "visible",
                "Short description": f"{speeds}-speed {kind} for {ride.lower()} bikes.",
                "Description": f"{name}. Synthetic product for testing.",
                "Date sale price starts": "2026-11-27" if on_sale else "",
                "Date sale price ends": "2026-12-01" if on_sale else "",
                "Tax status": "taxable",
                "In stock?": "1" if stock else "0",
                "Stock": str(stock),
                "Low stock amount": _pick(r, ("2", "3", "5")),
                "Backorders allowed?": _pick(r, ("0", "0", "notify")),
                "Sold individually?": "0",
                "Commodity code (HS code)": "87149990" if kind != "cassette" else "87149300",
                "Country of origin": _pick(r, ("TW", "CN", "JP", "IT", "TW")),
                "Length (cm)": str(r.randint(10, 22)),
                "Width (cm)": str(r.randint(8, 16)),
                "Height (cm)": str(r.randint(2, 7)),
                "Allow customer reviews?": "1",
                "Sale price": _money(price * 0.85) if on_sale else "",
                "Regular price": _money(price),
                "Tags": f"{kind}, {speeds}-speed",
                "Shipping class": _pick(r, ("small-parcel", "large-letter")),
                "Images": f"https://shop.example.com/wp-content/uploads/{sku.lower()}-1.jpg, "
                f"https://shop.example.com/wp-content/uploads/{sku.lower()}-2.jpg",
                "Upsells": f"TB-{_pick(r, ('CA', 'CH'))}-{2040 + r.randrange(18) * 3}" if r.random() < 0.4 else "",
                "Attribute 1 name": "Speeds",
                "Attribute 1 value(s)": speeds,
                "Attribute 1 visible": "1",
                "Attribute 1 global": "1",
                "Attribute 2 name": "Ride type",
                "Attribute 2 value(s)": ride,
                "meta:mpn": f"{brand[:2].upper()}{r.randint(10000, 99999)}",
                "meta:brand": brand,
            }
        )
        rows.append(d)
    return rows


# --------------------------------------------------------------- h3: Google Merchant, tyres, tubes, lights

GMC_COLUMNS = (
    "id",
    "title",
    "description",
    "link",
    "image_link",
    "additional_image_link",
    "availability",
    "availability_date",
    "price",
    "sale_price",
    "sale_price_effective_date",
    "cost_of_goods_sold",
    "google_product_category",
    "product_type",
    "brand",
    "gtin",
    "mpn",
    "identifier_exists",
    "condition",
    "color",
    "material",
    "pattern",
    "size",
    "gender",
    "age_group",
    "item_group_id",
    "multipack",
    "is_bundle",
    "product_length",
    "product_width",
    "product_height",
    "product_weight",
    "shipping_weight",
    "ships_from_country",
    "min_handling_time",
    "max_handling_time",
    "shipping_label",
    "custom_label_0",
    "custom_label_1",
    "product_highlight",
    "product_detail",
)


def _gmc_rows(r: Random) -> list[dict[str, str]]:
    rows = []
    kinds = ("tyre", "tyre", "tube", "light", "tyre", "tube")
    for i in range(18):
        kind = kinds[i % len(kinds)]
        brand = _pick(r, BRANDS)
        d: dict[str, str] = dict.fromkeys(GMC_COLUMNS, "")
        if kind == "tyre":
            size = _pick(r, ("700x28c", "700x32c", "700x40c", "29x2.4", "27.5x2.6", "650bx47"))
            tread = _pick(r, ("Slick", "File tread", "Knobbly", "Semi-slick"))
            name = f"{brand} {tread} Tyre {size}"
            price = _price(r, 28, 70)
            d.update(
                {
                    "google_product_category": "Sporting Goods > Outdoor Recreation > Cycling > Bicycle Parts > "
                    "Bicycle Tires",
                    "product_type": f"Tyres > {_pick(r, ('Road', 'Gravel', 'MTB', 'E-bike'))}",
                    "size": size,
                    "material": "Rubber",
                    "pattern": _pick(r, ("Black wall", "Tan wall", "Skinwall")),
                    "product_weight": f"{r.randint(260, 1150)} g",
                    "product_highlight": _pick(
                        r, ("Tubeless ready", "E-25 rated for e-bikes", "Puncture belt under the tread", "Folding bead")
                    ),
                    "product_detail": f"Tyre:Bead:{_pick(r, ('Folding', 'Wire'))}",
                }
            )
        elif kind == "tube":
            size = _pick(r, ("700x23-28c", "700x28-35c", "29x2.1-2.4", "27.5x1.9-2.3"))
            valve = _pick(r, ("Presta 48mm", "Presta 60mm", "Schrader", "Presta 80mm"))
            name = f"{brand} Inner Tube {size} {valve}"
            price = _price(r, 6, 32)
            d.update(
                {
                    "google_product_category": "Sporting Goods > Outdoor Recreation > Cycling > Bicycle Parts > "
                    "Bicycle Inner Tubes",
                    "product_type": "Tubes",
                    "size": size,
                    "material": _pick(r, ("Butyl", "Butyl", "TPU", "Latex")),
                    "multipack": _pick(r, ("", "", "2")),
                    "product_weight": f"{r.randint(38, 190)} g",
                    "product_highlight": _pick(r, ("Lightweight", "Standard weight", "Thorn resistant")),
                    "product_detail": f"Tube:Valve:{valve}",
                }
            )
        else:
            lumens = _pick(r, ("200", "400", "800", "1200", "60"))
            front = lumens != "60"
            name = f"{brand} {lumens}lm {'Front' if front else 'Rear'} Light"
            price = _price(r, 15, 110)
            d.update(
                {
                    "google_product_category": "Sporting Goods > Outdoor Recreation > Cycling > Bicycle Accessories > "
                    "Bicycle Lights",
                    "product_type": "Lights > Front" if front else "Lights > Rear",
                    "material": _pick(r, ("Aluminium", "Polycarbonate")),
                    "product_weight": f"{r.randint(30, 220)} g",
                    "product_highlight": f"{_pick(r, ('USB-C rechargeable', 'Runs on 2 x AAA', 'USB-C rechargeable'))}",
                    "product_detail": f"Light:Battery:{_pick(r, ('Built-in Li-ion', 'AAA', 'Built-in Li-ion'))}",
                }
            )
        gid = f"GM-{kind[:2].upper()}-{200 + i}"
        avail = _pick(r, ("in_stock", "in_stock", "in_stock", "out_of_stock", "preorder"))
        sale = r.random() < 0.3
        slug = name.lower().replace(" ", "-")
        d.update(
            {
                "id": gid,
                "title": name,
                "description": f"{name}. Synthetic product for testing.",
                "link": f"https://shop.example.com/products/{slug}",
                "image_link": f"https://shop.example.com/img/{gid.lower()}.jpg",
                "additional_image_link": f"https://shop.example.com/img/{gid.lower()}-b.jpg"
                if r.random() < 0.5
                else "",
                "availability": avail,
                "availability_date": "2027-01-15T09:00+0000" if avail == "preorder" else "",
                "price": f"{_money(price)} GBP",
                "sale_price": f"{_money(price * 0.8)} GBP" if sale else "",
                "sale_price_effective_date": "2026-12-26T00:00+0000/2027-01-05T23:59+0000" if sale else "",
                "cost_of_goods_sold": f"{_money(price * r.uniform(0.4, 0.55))} GBP",
                "brand": brand,
                "gtin": gtin13(r),
                "mpn": f"{brand[:3].upper()}{r.randint(100, 999)}-{r.randint(10, 99)}",
                "identifier_exists": "yes",
                "condition": "new",
                "color": _pick(r, ("Black", "Black", "Tan", "Grey", "Red")),
                "gender": "unisex",
                "age_group": "adult",
                "item_group_id": f"GRP-{kind[:2].upper()}-{r.randint(1, 5)}",
                "is_bundle": "no",
                "product_length": f"{r.randint(8, 32)} cm",
                "product_width": f"{r.randint(5, 30)} cm",
                "product_height": f"{r.randint(2, 12)} cm",
                "shipping_weight": f"{r.uniform(0.1, 1.3):.2f} kg",
                "ships_from_country": "GB",
                "min_handling_time": "1",
                "max_handling_time": _pick(r, ("2", "3", "5")),
                "shipping_label": _pick(r, ("small_parcel", "letterbox")),
                "custom_label_0": _pick(r, ("winter-sale", "", "core-range")),
                "custom_label_1": _pick(r, ("margin-high", "margin-low", "margin-mid")),
            }
        )
        rows.append(d)
    return rows


LAYOUTS = (
    {
        "slug": "h1-shopify",
        "format": "Shopify product CSV",
        "source": "https://help.shopify.com/en/manual/products/import-export/using-csv",
        "categories": ["saddles", "pedals"],
        "columns": SHOPIFY_COLUMNS,
        "rows": _shopify_rows,
    },
    {
        "slug": "h2-woocommerce",
        "format": "WooCommerce product CSV",
        "source": "https://woocommerce.com/document/product-csv-importer-exporter/",
        "categories": ["cassettes", "chains", "chainrings"],
        "columns": WOO_COLUMNS,
        "rows": _woo_rows,
    },
    {
        "slug": "h3-google-merchant",
        "format": "Google Merchant Center product data",
        "source": "https://support.google.com/merchants/answer/7052112",
        "categories": ["tyres", "tubes", "lights"],
        "columns": GMC_COLUMNS,
        "rows": _gmc_rows,
    },
)


def build(out: Path = HELDOUT_DIR, seed: int = SEED, page: Path = MARKING_PAGE) -> list[Path]:
    """Write the three held-out feeds and their manifest. The same seed gives identical files."""
    (out / "feeds").mkdir(parents=True, exist_ok=True)
    written, suppliers = [], []
    for n, lay in enumerate(LAYOUTS):
        r = Random(seed * 100 + n)
        rows = lay["rows"](r)
        path = out / "feeds" / f"{lay['slug']}.csv"
        with path.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow(lay["columns"])
            for row in rows:
                w.writerow([row[c] for c in lay["columns"]])
        written.append(path)
        suppliers.append(
            {
                "slug": lay["slug"],
                "format": lay["format"],
                "header_source": lay["source"],
                "categories": lay["categories"],
                "split": "heldout",
                "rows": len(rows),
                "columns": len(lay["columns"]),
                "feed": f"feeds/{lay['slug']}.csv",
                "gold": f"gold/{lay['slug']}.json",
            }
        )
    manifest = {"notice": NOTICE, "synthetic": True, "seed": seed, "suppliers": suppliers}
    mpath = out / "manifest.json"
    mpath.write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    written.append(mpath)
    written.append(build_marking(out, page))
    return written


def house_rules() -> list[str]:
    """The bullet points of the mapper's instructions, so the owner marks by the same rules."""
    rules: list[str] = []
    for line in INSTRUCTIONS.splitlines():
        if line.startswith("- "):
            rules.append(line[2:].strip())
        elif line.startswith("  ") and rules:
            rules[-1] += " " + line.strip()
    return [r for r in rules if not r.startswith(("confidence:", "reason:"))]


def marking_data(data_dir: Path = HELDOUT_DIR) -> dict:
    """What the marking page shows: each column with exactly the samples the mapper sees (E2)."""
    schema = load_target_schema()
    manifest = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))
    layouts = []
    for n, s in enumerate(manifest["suppliers"], 1):
        feed = load_feed(data_dir / s["feed"])
        layouts.append(
            {
                "slug": s["slug"],
                "label": f"Layout {n}",
                "format": s["format"],
                "columns": [{"name": c, "samples": feed.samples(c, SAMPLES_PER_COLUMN)} for c in feed.columns],
            }
        )
    return {
        "layouts": layouts,
        "targets": [
            {
                "id": f.id,
                "label": f.label,
                "description": " ".join(f.description.split()),
                "categories": list(f.categories),
            }
            for f in schema.fields
        ],
        "groups": [{"id": c.id, "name": c.name} for c in schema.categories],
        "rules": house_rules(),
    }


def build_marking(data_dir: Path = HELDOUT_DIR, out: Path = MARKING_PAGE) -> Path:
    """Write the one-file marking page with its data embedded. No answers or mapper output in it."""
    page = MARKING_TEMPLATE.read_text(encoding="utf-8")
    blob = json.dumps(marking_data(data_dir), ensure_ascii=False).replace("</", "<\\/")
    if "/*DATA*/null" not in page:
        raise ValueError(f"{MARKING_TEMPLATE.name} has no /*DATA*/null placeholder")
    out.write_text(page.replace("/*DATA*/null", blob), encoding="utf-8", newline="\n")
    return out
