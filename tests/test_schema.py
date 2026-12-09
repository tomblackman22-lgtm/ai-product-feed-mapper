import json

from feedmapper.schema import SCHEMA_PATH, load_schema
from scripts.build_schema import build, clean_comment


def test_committed_schema_loads_with_sources_and_licences():
    schema = load_schema()
    ids = [t.id for t in schema.targets]
    assert len(ids) == len(set(ids)) == 61
    assert sum(i.startswith("core.") for i in ids) == 28
    assert len(schema.categories) == 10
    assert all(t.description for t in schema.targets)
    assert all(t.rule for t in schema.targets if t.source == "schema.org")
    doc = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    licences = {s["name"]: s["licence"] for s in doc["sources"]}
    assert licences == {"schema.org": "CC BY-SA 3.0", "Shopify Standard Product Taxonomy": "MIT"}
    assert all(s["sha256"] for s in doc["sources"])


def test_every_category_attribute_is_a_target():
    schema = load_schema()
    for cat in schema.categories:
        for handle in cat["attributes"]:
            assert f"attr.{handle}" in schema.ids


def test_build_selects_subset_from_small_sources():
    subset = {"core": [{"prop": "sku", "rule": "Seller code."}], "categories": ["c-1"]}
    categories = {
        "verticals": [
            {
                "categories": [
                    {"id": "gid://x/c-1", "name": "Pads", "full_name": "A > Pads", "attributes": [{"id": "a1"}]},
                    {"id": "gid://x/c-2", "name": "Other", "full_name": "A > Other", "attributes": [{"id": "a2"}]},
                ]
            }
        ]
    }
    attributes = {
        "attributes": [
            {
                "id": "a1",
                "handle": "pad-compound",
                "name": "Pad compound",
                "description": "D",
                "values": [{"name": "Resin"}],
            },
            {"id": "a2", "handle": "unused", "name": "Unused", "description": "D", "values": []},
        ]
    }
    out = build(subset, categories, attributes, {"sku": "The SKU."})
    assert [t["id"] for t in out["targets"]] == ["core.sku", "attr.pad-compound"]
    assert out["targets"][1]["values"] == ["Resin"] and out["targets"][1]["categories"] == ["c-1"]


def test_clean_comment_keeps_first_sentence_and_abbreviations():
    assert clean_comment("The SKU, i.e. a code.  More [[Thing]] text.") == "The SKU, i.e. a code."
    assert clean_comment("Uses [[URL]] here.\\nSecond line") == "Uses URL here."
