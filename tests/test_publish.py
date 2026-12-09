"""Phase 6: platform outputs and the review queue (acceptance tests P1 to P6). No network, no API."""

import ast
import csv
import json
from pathlib import Path

import pytest

import feedmapper
from feedmapper.config import ROOT, load_settings
from feedmapper.generator.products import CATEGORIES
from feedmapper.publish import DECISIONS, OUT_DIR, SUMMARY, publish
from feedmapper.publish.formats import FORMATS, google_rejects
from feedmapper.publish.prepare import clean, gtin_ok, load_answers, prepare, resolve_category
from feedmapper.schema import load_target_schema

SRC = Path(feedmapper.__file__).parent
SCHEMA = load_target_schema()
T = load_settings().review_threshold


@pytest.fixture(scope="module")
def out(tmp_path_factory):
    d = tmp_path_factory.mktemp("out")
    return d, publish(load_settings(), out_dir=d, decisions=None, summary=None)


# ------------------------------------------------------------------------- P1 valid files


def test_p1_every_file_has_every_product_and_passes_its_validator(out):
    d, r = out
    for key, (name, _, validate) in FORMATS.items():
        assert r["formats"][key]["rows"] == 40
        assert validate(d / name, SCHEMA) == [], key


# ------------------------------------------------------------------- P2 validators catch faults


def _rows(path, delim=","):
    with path.open(encoding="utf-8", newline="") as f:
        r = csv.DictReader(f, delimiter=delim)
        return list(r.fieldnames), list(r)


def _broken(src, dst, col, value, row=0):
    if src.suffix == ".tsv":
        lines = src.read_text(encoding="utf-8").split(chr(10))
        head = lines[0].split(chr(9))
        cells = lines[1 + row].split(chr(9))
        cells[head.index(col)] = value
        lines[1 + row] = chr(9).join(cells)
        dst.write_text(chr(10).join(lines), encoding="utf-8", newline="")
        return
    head, rows = _rows(src)
    rows[row][col] = value
    with dst.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, head, lineterminator=chr(10))
        w.writeheader()
        w.writerows(rows)


FAULTS = [
    ("shopify", "Title", "", "required"),
    ("shopify", "URL handle", "Bad Handle", "letters, numbers and dashes"),
    ("shopify", "Product category", "Bikes > Bits", "not in the Shopify taxonomy"),
    ("shopify", "Status", "live", "active, draft or archived"),
    ("shopify", "Published on online store", "yes", "true or false"),
    ("shopify", "Price", "£10.49", "two decimals"),
    ("shopify", "Inventory quantity", "-3", "whole number"),
    ("shopify", "Weight value (grams)", "54 g", "numbers only"),
    ("shopify", "Weight unit for display", "grams", "g, kg, lb or oz"),
    ("shopify", "Option1 name", "", "Option1 name and value"),
    ("shopify", "Barcodes", "gtin:2819303642621", "not a valid GTIN"),
    ("shopify", "Brake pad compound (product.metafields.shopify.brake-pad-compound)", "Cheese", "taxonomy lists"),
    ("woocommerce", "Name", "", "required"),
    ("woocommerce", "Type", "bike", "not a product type"),
    ("woocommerce", "SKU", "SYN00002", "duplicate SKU"),
    ("woocommerce", "GTIN, UPC, EAN, or ISBN", "123", "not a valid GTIN"),
    ("woocommerce", "Published", "yes", "1, 0, -1 or 2"),
    ("woocommerce", "In stock?", "true", "1 or 0"),
    ("woocommerce", "Stock", "lots", "whole number"),
    ("woocommerce", "Weight (kg)", "54 g", "numbers only"),
    ("woocommerce", "Regular price", "0.00", "above zero"),
    ("woocommerce", "Country of origin", "China", "two-letter"),
    ("woocommerce", "Attribute 1 visible", "yes", "1 or 0"),
    ("woocommerce", "Attribute 1 name", "", "needs an attribute name"),
    ("woocommerce", "Attribute 1 value(s)", "Disc, Rim", "comma"),
    ("google", "id", "", "required"),
    ("google", "id", "X" * 51, "50 characters"),
    ("google", "id", "SYN00002", "duplicate id"),
    ("google", "title", "T" * 151, "150 characters"),
    ("google", "link", "shop.example/p", "http or https"),
    ("google", "availability", "yes", "availability value"),
    ("google", "price", "10.49", "15.00 GBP"),
    ("google", "gtin", "2819303642620", "GTIN Google accepts"),
    ("google", "identifier_exists", "maybe", "yes or no"),
    ("google", "mpn", "", "needs a gtin or an mpn"),
    ("google", "condition", "mint", "new, refurbished or used"),
    ("google", "product_weight", "54", "number and a unit"),
    ("google", "product_detail", "Specs:Compound", "section:attribute:value"),
]


@pytest.mark.parametrize(("fmt", "col", "value", "message"), FAULTS)
def test_p2_validators_catch_each_fault(out, tmp_path, fmt, col, value, message):
    d, _ = out
    name, _, validate = FORMATS[fmt]
    bad = tmp_path / name
    _broken(d / name, bad, col, value)
    problems = validate(bad, SCHEMA)
    assert any(message in p[2] for p in problems), problems


def test_p2_validators_reject_unknown_columns(out, tmp_path):
    d, _ = out
    for fmt, col in (("shopify", "Colour"), ("woocommerce", "Colour")):
        name, _, validate = FORMATS[fmt]
        text = (d / name).read_text(encoding="utf-8").replace("Title,", "Colour,", 1) if fmt == "shopify" else None
        if fmt == "woocommerce":
            text = (d / name).read_text(encoding="utf-8").replace(",Type,", ",Colour,", 1)
        (tmp_path / name).write_text(text, encoding="utf-8", newline="")
        assert any(p[1] == col for p in validate(tmp_path / name, SCHEMA))


def test_google_drops_restricted_barcodes_but_keeps_the_part_number(out):
    d, _ = out
    head, rows = _rows(d / FORMATS["google"][0], chr(9))
    assert all(r["gtin"] == "" for r in rows)  # every synthetic barcode uses prefix 2 (D33)
    assert all(r["identifier_exists"] == "no" or r["mpn"] for r in rows)
    assert google_rejects("2819303642620") and not google_rejects("4006381333931")


# ----------------------------------------------------------------- P3 only checked values go out


def test_p3_published_values_are_confident_readable_and_never_also_queued():
    answers = load_answers()
    products, queue = prepare(answers, SCHEMA, T)
    queued = {(q.record, q.field) for q in queue}
    for p in products:
        for f, v in p.values.items():
            a = answers[p.id][f]
            assert float(a["confidence"]) >= T
            assert clean(f, a["value"], SCHEMA) == (v, "")
            assert (p.id, f) not in queued
    for q in queue:
        assert q.reason


@pytest.mark.parametrize(
    ("fid", "value", "expected"),
    [
        ("weight", "0.054 kg", ("54 g", "")),
        ("weight", "54g", ("54 g", "")),
        ("weight", "heavy", (None, "weight not readable")),
        ("gtin", "2819303642620", ("2819303642620", "")),
        ("gtin", "2819303642621", (None, "barcode check digit wrong")),
        ("countryOfOrigin", "TW", ("Taiwan", "")),
        ("countryOfOrigin", "Atlantis", (None, "country not recognised")),
        ("brake-pad-compound", "ceramic", ("Ceramic", "")),
        ("brake-pad-compound", "Cheese", (None, "not a value the taxonomy lists")),
        ("mpn", "", (None, "no value found")),
        ("mpn", "M" * 71, (None, "longer than 70 characters")),
    ],
)
def test_p3_values_are_checked_before_publishing(fid, value, expected):
    assert clean(fid, value, SCHEMA) == expected


def test_low_confidence_goes_to_review():
    answers = {"p01": {"mpn": {"value": "SKE-5039G", "confidence": T - 0.01, "source": "p01-m"}}}
    products, queue = prepare(answers, SCHEMA, T)
    assert "mpn" not in products[0].values
    assert any(q.record == "p01" and q.field == "mpn" and q.reason.startswith("confidence") for q in queue)


def test_categories_resolve_and_unknown_ones_go_to_review():
    for label, name in (("Tyres > Tubeless", "Tyre"), ("TYRES/TUBES", "Inner Tube"), ("Gears - Chainrings", "")):
        assert resolve_category({"category": label, "name": name}, SCHEMA) is not None
    tyres, tubes = CATEGORIES["tyres"].shopify_id, CATEGORIES["tubes"].shopify_id
    assert resolve_category({"category": "Tyres > Tubeless", "name": ""}, SCHEMA).id == tyres
    assert resolve_category({"category": "TYRES/TUBES", "name": ""}, SCHEMA).id == tubes
    assert resolve_category({"category": "Misc", "name": "Widget"}, SCHEMA) is None


def test_gtin_check_digit():
    assert gtin_ok("4006381333931") and not gtin_ok("4006381333932") and not gtin_ok("12345")


def test_publishing_code_never_reads_the_truth():
    for f in ("prepare.py", "formats.py"):
        tree = ast.parse((SRC / "publish" / f).read_text(encoding="utf-8"))
        names = {n.id for n in ast.walk(tree) if isinstance(n, ast.Name)}
        paths = {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
        assert not any("truth" in x for x in names), f
        assert not any(x in {"truth", "truth.json"} for x in paths), f


# ---------------------------------------------------------------- P4 a person's decisions apply


def test_p4_accept_reject_and_replace(tmp_path):
    _, queue = prepare(load_answers(), SCHEMA, T)
    with_value = [q for q in queue if q.proposed][:2]
    blank = next(q for q in queue if not q.proposed)
    accept, reject = with_value
    dec = tmp_path / "decisions.csv"
    rows = [
        ("record", "field", "decision"),
        (accept.record, accept.field, "accept"),
        (reject.record, reject.field, "reject"),
    ]
    fill = {"weight": "100 g", "gtin": "4006381333931", "countryOfOrigin": "Italy", "mpn": "ABC-1"}
    replacement = fill.get(blank.field) or SCHEMA.field(blank.field).values[0]
    rows.append((blank.record, blank.field, replacement))
    with dec.open("w", encoding="utf-8", newline="") as f:
        csv.writer(f, lineterminator=chr(10)).writerows(rows)
    r = publish(load_settings(), out_dir=tmp_path / "o", decisions=dec, summary=None)
    assert r["decisions_applied"] == 3
    from feedmapper.publish.prepare import load_decisions

    products, q2 = prepare(load_answers(), SCHEMA, T, load_decisions(dec))
    by_id = {p.id: p for p in products}
    left = {(q.record, q.field) for q in q2}
    assert by_id[accept.record].values[accept.field] == clean(accept.field, accept.proposed, SCHEMA)[0]
    assert reject.field not in by_id[reject.record].values and (reject.record, reject.field) not in left
    assert by_id[blank.record].values[blank.field] == clean(blank.field, replacement, SCHEMA)[0]
    assert len(q2) == len(queue) - 3


def test_p4_an_unusable_decision_stays_in_review():
    q = next(q for q in prepare(load_answers(), SCHEMA, T)[1] if q.field == "weight" or q.field == "gtin")
    _, q2 = prepare(load_answers(), SCHEMA, T, {(q.record, q.field): "not a number"})
    assert any(x.record == q.record and x.field == q.field and x.reason.startswith("decision not usable") for x in q2)


# ------------------------------------------------------------------------- P5 measured, P6 repeatable


def test_p5_committed_summary_and_outputs_are_fresh(out):
    d, r = out
    assert json.loads(SUMMARY.read_text(encoding="utf-8")) == json.loads(json.dumps(r)), "run `feedmapper publish`"
    for name in [x[0] for x in FORMATS.values()] + ["review-queue.csv"]:
        assert (d / name).read_bytes() == (OUT_DIR / name).read_bytes(), f"{name} is stale: run `feedmapper publish`"
    assert r["coverage"]["k"] + r["queue"]["rows"] >= r["coverage"]["n"]
    assert r["category"]["k"] == 40


def test_p6_two_publishes_are_byte_identical(tmp_path):
    for k in ("a", "b"):
        publish(load_settings(), out_dir=tmp_path / k, decisions=None, summary=None)
    for f in (tmp_path / "a").iterdir():
        assert f.read_bytes() == (tmp_path / "b" / f.name).read_bytes()


def test_committed_decisions_file_is_empty_and_outputs_are_synthetic():
    assert DECISIONS.read_text(encoding="utf-8").strip() == "record,field,decision"
    assert "Synthetic product for testing" in (OUT_DIR / "shopify-products.csv").read_text(encoding="utf-8")
    assert str(ROOT) not in SUMMARY.read_text(encoding="utf-8")
