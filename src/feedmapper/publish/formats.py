"""Write the three platform files with plain code (no model), and check each against its format's rules.

The rules come from each platform's import documentation, read 9 Dec 2026 (decision D32):
- Shopify product CSV: help.shopify.com/en/manual/products/import-export/using-csv
- WooCommerce product CSV: woocommerce.com/document/product-csv-importer-exporter
- Google Merchant Center product data: support.google.com/merchants/answer/7052112

Each validator reads the written file back, so it checks what a platform would receive.
"""

from __future__ import annotations

import csv
import re
from collections.abc import Callable
from pathlib import Path

from feedmapper.generator.products import COUNTRY_ISO
from feedmapper.publish.prepare import Product, gtin_ok
from feedmapper.schema import TargetSchema

NL = chr(10)
TAB = chr(9)
SHOP = "https://shop.example"  # ".example" is reserved for documentation and never resolves
CORE = ("manufacturer", "mpn", "gtin", "weight", "countryOfOrigin")
Problem = tuple[int, str, str]  # (row number, from 1; 0 for the header), column, message


def _attributes(p: Product) -> list[str]:
    """The product's published category attributes, in the taxonomy's order."""
    if p.category is None:
        return []
    return [f for f in p.category.attributes if f in p.values]


def _write_csv(path: Path, header: list[str], rows: list[dict[str, str]], delimiter: str = ",") -> None:
    with path.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, header, delimiter=delimiter, lineterminator=NL, extrasaction="raise")
        w.writeheader()
        w.writerows(rows)


def _read(path: Path, delimiter: str = ",") -> tuple[list[str], list[dict[str, str]]]:
    with path.open(encoding="utf-8", newline="") as f:
        r = csv.DictReader(f, delimiter=delimiter)
        return list(r.fieldnames or []), list(r)


def _money(v: str) -> bool:
    return bool(re.fullmatch(r"\d+\.\d{2}", v)) and float(v) > 0


# ------------------------------------------------------------------------------------- Shopify

SHOPIFY_BASE = [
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
    "Inventory quantity",
    "Weight value (grams)",
    "Weight unit for display",
    "Requires shipping",
]
SHOPIFY_CUSTOM = {
    "manufacturer": "Manufacturer (product.metafields.custom.manufacturer)",
    "mpn": "MPN (product.metafields.custom.mpn)",
    "countryOfOrigin": "Country of origin (product.metafields.custom.country_of_origin)",
}
METAFIELD = re.compile(r"(.+) \(product\.metafields\.(shopify|custom)\.([a-z0-9_-]+)\)")


def shopify(products: list[Product], schema: TargetSchema, path: Path) -> None:
    attrs = sorted({f for p in products for f in _attributes(p)})
    header = SHOPIFY_BASE + list(SHOPIFY_CUSTOM.values())
    header += [f"{schema.field(f).label} (product.metafields.shopify.{f})" for f in attrs]
    rows = []
    for p in products:
        v = p.values
        d = dict.fromkeys(header, "")
        d.update(
            {
                "Title": p.name,
                "URL handle": p.handle,
                "Description": f"{p.name}. Synthetic product for testing.",
                "Vendor": p.brand,
                "Product category": p.category.full_name if p.category else "",
                "Type": p.category.name if p.category else "",
                "Published on online store": "true",
                # Without a category the product cannot be listed properly: kept as a draft for review.
                "Status": "active" if p.category else "draft",
                "SKU": p.sku,
                "Barcodes": f"gtin:{v['gtin']}" if "gtin" in v else "",
                "Option1 name": "Title",
                "Option1 value": "Default Title",
                "Price": p.price_gbp,
                "Inventory quantity": str(p.stock),
                "Weight value (grams)": v["weight"].split()[0] if "weight" in v else "",
                "Weight unit for display": "g",
                "Requires shipping": "true",
            }
        )
        for fid, col in SHOPIFY_CUSTOM.items():
            d[col] = v.get(fid, "")
        for f in _attributes(p):
            d[f"{schema.field(f).label} (product.metafields.shopify.{f})"] = v[f]
        rows.append(d)
    _write_csv(path, header, rows)


def validate_shopify(path: Path, schema: TargetSchema) -> list[Problem]:
    header, rows = _read(path)
    out: list[Problem] = []
    if "Barcode" in header and "Barcodes" in header:
        out.append((0, "Barcodes", "a file cannot have both Barcode and Barcodes"))
    for col in header:
        m = METAFIELD.fullmatch(col)
        if col not in SHOPIFY_BASE and not m:
            out.append((0, col, "not a known column or metafield header"))
        elif m and m.group(2) == "shopify" and m.group(3) not in schema.ids:
            out.append((0, col, "not a taxonomy attribute"))
    cats = {c.full_name for c in schema.categories} | {c.id for c in schema.categories}
    seen: set[str] = set()
    for i, r in enumerate(rows, 1):
        if not r.get("Title"):
            out.append((i, "Title", "required"))
        h = r.get("URL handle", "")
        if not re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", h):
            out.append((i, "URL handle", "letters, numbers and dashes only"))
        elif h in seen:
            out.append((i, "URL handle", "duplicate handle"))
        seen.add(h)
        if r.get("Product category") and r["Product category"] not in cats:
            out.append((i, "Product category", "not in the Shopify taxonomy"))
        if r.get("Status") not in {"active", "draft", "archived"}:
            out.append((i, "Status", "must be active, draft or archived"))
        if r.get("Published on online store") not in {"true", "false"}:
            out.append((i, "Published on online store", "must be true or false"))
        if not _money(r.get("Price", "")):
            out.append((i, "Price", "a number above zero with two decimals, no currency"))
        if not re.fullmatch(r"\d+", r.get("Inventory quantity", "")):
            out.append((i, "Inventory quantity", "a whole number"))
        if r.get("Weight value (grams)") and not re.fullmatch(r"\d+(\.\d+)?", r["Weight value (grams)"]):
            out.append((i, "Weight value (grams)", "numbers only"))
        if r.get("Weight unit for display") not in {"g", "kg", "lb", "oz"}:
            out.append((i, "Weight unit for display", "must be g, kg, lb or oz"))
        if (r.get("SKU") or r.get("Weight value (grams)")) and not (r.get("Option1 name") and r.get("Option1 value")):
            out.append((i, "Option1 name", "SKU and weight need Option1 name and value"))
        for b in filter(None, (x.strip() for x in r.get("Barcodes", "").split(";"))):
            kind, _, num = b.partition(":")
            if kind == "gtin" and not gtin_ok(num):
                out.append((i, "Barcodes", f"{b}: not a valid GTIN"))
        for col, val in r.items():
            m = METAFIELD.fullmatch(col)
            if val and m and m.group(2) == "shopify" and m.group(3) in schema.ids:
                allowed = schema.field(m.group(3)).values
                if allowed and val not in allowed:
                    out.append((i, col, f"{val!r} is not a value the taxonomy lists"))
    return out


# ----------------------------------------------------------------------------------- WooCommerce

WOO_BASE = [
    "ID",
    "Type",
    "SKU",
    "GTIN, UPC, EAN, or ISBN",
    "Name",
    "Published",
    "Short description",
    "Description",
    "In stock?",
    "Stock",
    "Weight (kg)",
    "Regular price",
    "Categories",
    "Country of origin",
]
WOO_META = {"brand": "meta:brand", "manufacturer": "meta:manufacturer", "mpn": "meta:mpn"}


def _woo_attr_cols(n: int) -> list[str]:
    cols = []
    for k in range(1, n + 1):
        cols += [f"Attribute {k} name", f"Attribute {k} value(s)", f"Attribute {k} visible", f"Attribute {k} global"]
    return cols


def woocommerce(products: list[Product], schema: TargetSchema, path: Path) -> None:
    n = max((len(_attributes(p)) for p in products), default=0)
    header = WOO_BASE + _woo_attr_cols(n) + list(WOO_META.values())
    rows = []
    for p in products:
        v = p.values
        d = dict.fromkeys(header, "")
        cat = " > ".join(p.category.full_name.split(" > ")[-2:]) if p.category else ""
        d.update(
            {
                "Type": "simple",
                "SKU": p.sku,
                "GTIN, UPC, EAN, or ISBN": v.get("gtin", ""),
                "Name": p.name,
                "Published": "1" if p.category else "-1",  # -1 is a draft
                "Short description": p.name,
                "Description": f"{p.name}. Synthetic product for testing.",
                "In stock?": "1" if p.stock > 0 else "0",
                "Stock": str(p.stock),
                "Weight (kg)": f"{int(v['weight'].split()[0]) / 1000:g}" if "weight" in v else "",
                "Regular price": p.price_gbp,
                "Categories": cat,
                "Country of origin": COUNTRY_ISO[v["countryOfOrigin"]] if "countryOfOrigin" in v else "",
                "meta:brand": p.brand,
                "meta:manufacturer": v.get("manufacturer", ""),
                "meta:mpn": v.get("mpn", ""),
            }
        )
        for k, f in enumerate(_attributes(p), 1):
            d[f"Attribute {k} name"] = schema.field(f).label
            d[f"Attribute {k} value(s)"] = v[f]
            d[f"Attribute {k} visible"] = "1"
            d[f"Attribute {k} global"] = "0"
        rows.append(d)
    _write_csv(path, header, rows)


def validate_woocommerce(path: Path, schema: TargetSchema) -> list[Problem]:
    header, rows = _read(path)
    out: list[Problem] = []
    attr = re.compile(r"Attribute (\d+) (name|value\(s\)|visible|global)")
    for col in header:
        if col not in WOO_BASE and not attr.fullmatch(col) and not col.startswith("meta:"):
            out.append((0, col, "not a known column"))
    skus: set[str] = set()
    for i, r in enumerate(rows, 1):
        if not r.get("Name"):
            out.append((i, "Name", "required"))
        if r.get("Type") not in {"simple", "variable", "grouped", "external", "variation", "virtual", "downloadable"}:
            out.append((i, "Type", "not a product type"))
        s = r.get("SKU", "")
        if s and s in skus:
            out.append((i, "SKU", "duplicate SKU"))
        skus.add(s)
        g = r.get("GTIN, UPC, EAN, or ISBN", "")
        if g and not gtin_ok(g):
            out.append((i, "GTIN, UPC, EAN, or ISBN", "not a valid GTIN"))
        if r.get("Published") not in {"1", "0", "-1", "2"}:
            out.append((i, "Published", "must be 1, 0, -1 or 2"))
        if r.get("In stock?") not in {"1", "0"}:
            out.append((i, "In stock?", "must be 1 or 0"))
        if r.get("Stock") and not re.fullmatch(r"\d+", r["Stock"]):
            out.append((i, "Stock", "a whole number"))
        if r.get("Weight (kg)") and not re.fullmatch(r"\d+(\.\d+)?", r["Weight (kg)"]):
            out.append((i, "Weight (kg)", "numbers only"))
        if not _money(r.get("Regular price", "")):
            out.append((i, "Regular price", "a number above zero with two decimals"))
        c = r.get("Country of origin", "")
        if c and not re.fullmatch(r"[A-Z]{2}", c):
            out.append((i, "Country of origin", "a two-letter country code"))
        for col, val in r.items():
            m = attr.fullmatch(col)
            if not m:
                continue
            k, part = m.groups()
            if part in {"visible", "global"} and val not in {"", "1", "0"}:
                out.append((i, col, "must be 1 or 0"))
            if part == "value(s)" and val and not r.get(f"Attribute {k} name"):
                out.append((i, col, "a value needs an attribute name"))
            if part == "value(s)" and "," in val:
                out.append((i, col, "a comma would split the value in two"))
    return out


# ------------------------------------------------------------------------------- Google Merchant

GOOGLE_HEADER = [
    "id",
    "title",
    "description",
    "link",
    "image_link",
    "availability",
    "price",
    "brand",
    "gtin",
    "mpn",
    "identifier_exists",
    "condition",
    "product_type",
    "product_weight",
    "color",
    "product_detail",
]
GOOGLE_REQUIRED = ("id", "title", "description", "link", "image_link", "availability", "price")
# GTIN prefixes Google does not accept (restricted circulation and coupons). The synthetic barcodes
# use prefix 2 on purpose so they can never match a real product, so they are left out (D33).
GOOGLE_BAD_PREFIX = ("2", "02", "04", "98", "99")


def google_rejects(gtin: str) -> bool:
    """True for a GTIN Google will not take: a bad check digit or a restricted prefix."""
    as13 = gtin[1:] if len(gtin) == 14 else gtin.zfill(13)
    return not gtin_ok(gtin) or as13.startswith(GOOGLE_BAD_PREFIX)


def google(products: list[Product], schema: TargetSchema, path: Path) -> None:
    rows = []
    for p in products:
        v = p.values
        details = [f"Specifications:{schema.field(f).label}:{v[f]}" for f in _attributes(p) if f != "color"]
        if "countryOfOrigin" in v:
            details.append(f"Specifications:Country of origin:{v['countryOfOrigin']}")
        if "manufacturer" in v:
            details.append(f"Specifications:Manufacturer:{v['manufacturer']}")
        gtin = v.get("gtin", "")
        if gtin and google_rejects(gtin):
            gtin = ""
        rows.append(
            {
                "id": p.sku,
                "title": p.name,
                "description": f"{p.name}. Synthetic product for testing.",
                "link": f"{SHOP}/products/{p.handle}",
                "image_link": f"{SHOP}/images/{p.handle}.jpg",
                "availability": "in_stock" if p.stock > 0 else "out_of_stock",
                "price": f"{p.price_gbp} GBP",
                "brand": p.brand,
                "gtin": gtin,
                "mpn": v.get("mpn", ""),
                "identifier_exists": "yes" if gtin or v.get("mpn") else "no",
                "condition": "new",
                "product_type": p.category.full_name if p.category else "",
                "product_weight": v.get("weight", ""),
                "color": v.get("color", "") if "color" in _attributes(p) else "",
                "product_detail": ",".join(details),
            }
        )
    with path.open("w", encoding="utf-8", newline="") as f:
        f.write(TAB.join(GOOGLE_HEADER) + NL)
        for r in rows:
            f.write(TAB.join(r[c] for c in GOOGLE_HEADER) + NL)


def validate_google(path: Path, schema: TargetSchema) -> list[Problem]:
    lines = path.read_text(encoding="utf-8").split(NL)
    header = lines[0].split(TAB)
    out: list[Problem] = [(0, c, "not a known attribute") for c in header if c not in GOOGLE_HEADER]
    ids: set[str] = set()
    for i, line in enumerate([x for x in lines[1:] if x], 1):
        cells = line.split(TAB)
        if len(cells) != len(header):
            out.append((i, "", "wrong number of cells (a tab or line break inside a value?)"))
            continue
        r = dict(zip(header, cells, strict=True))
        for c in GOOGLE_REQUIRED:
            if not r.get(c):
                out.append((i, c, "required"))
        if len(r.get("id", "")) > 50:
            out.append((i, "id", "longer than 50 characters"))
        if r.get("id") in ids:
            out.append((i, "id", "duplicate id"))
        ids.add(r.get("id", ""))
        if len(r.get("title", "")) > 150:
            out.append((i, "title", "longer than 150 characters"))
        if len(r.get("description", "")) > 5000:
            out.append((i, "description", "longer than 5000 characters"))
        for c in ("link", "image_link"):
            if r.get(c) and not r[c].startswith(("http://", "https://")):
                out.append((i, c, "must start with http or https"))
        if r.get("availability") not in {"in_stock", "out_of_stock", "preorder", "backorder"}:
            out.append((i, "availability", "not an availability value"))
        m = re.fullmatch(r"(\d+\.\d{2}) ([A-Z]{3})", r.get("price", ""))
        if not m or float(m.group(1)) <= 0:
            out.append((i, "price", "like 15.00 GBP, above zero"))
        for c in ("brand", "mpn"):
            if len(r.get(c, "")) > 70:
                out.append((i, c, "longer than 70 characters"))
        g = r.get("gtin", "")
        if g and google_rejects(g):
            out.append((i, "gtin", "not a GTIN Google accepts"))
        if r.get("identifier_exists") not in {"yes", "no"}:
            out.append((i, "identifier_exists", "must be yes or no"))
        if r.get("identifier_exists") == "yes" and not (g or r.get("mpn")):
            out.append((i, "identifier_exists", "yes needs a gtin or an mpn"))
        if r.get("condition") not in {"new", "refurbished", "used"}:
            out.append((i, "condition", "must be new, refurbished or used"))
        w = r.get("product_weight", "")
        if w and not re.fullmatch(r"\d+(\.\d+)? (lb|oz|g|kg)", w):
            out.append((i, "product_weight", "a number and a unit (lb, oz, g, kg)"))
        if len(r.get("product_type", "")) > 750:
            out.append((i, "product_type", "longer than 750 characters"))
        details = [d for d in r.get("product_detail", "").split(",") if d]
        if len(details) > 100:
            out.append((i, "product_detail", "more than 100 entries"))
        for d in details:
            parts = d.split(":")
            if len(parts) != 3 or not all(parts) or len(parts[0]) > 140 or len(parts[1]) > 140 or len(parts[2]) > 1000:
                out.append((i, "product_detail", f"{d!r}: must be section:attribute:value"))
    return out


Writer = Callable[[list[Product], TargetSchema, Path], None]
Validator = Callable[[Path, TargetSchema], list[Problem]]
FORMATS: dict[str, tuple[str, Writer, Validator]] = {
    "shopify": ("shopify-products.csv", shopify, validate_shopify),
    "woocommerce": ("woocommerce-products.csv", woocommerce, validate_woocommerce),
    "google": ("google-merchant-products.tsv", google, validate_google),
}
