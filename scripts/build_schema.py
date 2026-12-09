"""Build data/schema/target_schema.json from the two downloaded source files.

Usage: python scripts/build_schema.py SHOPIFY_DIR SCHEMAORG_JSONLD

SHOPIFY_DIR holds categories.en.json.gz and attributes.en.json.gz from the Shopify
product-taxonomy release named in config/schema_subset.yaml. SCHEMAORG_JSONLD is
schemaorg-current-https.jsonld from the schema.org release named there. Run by hand only;
tests use the committed output and never touch the network.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
SUBSET = ROOT / "config" / "schema_subset.yaml"
OUT = ROOT / "data" / "schema" / "target_schema.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def clean_comment(text: str) -> str:
    """First sentence of a schema.org comment, without wiki links or HTML entities."""
    text = re.sub(r"\[\[([^\]]+)\]\]", r"\1", text).replace("&#x2014;", "-")
    text = re.sub(r"\s+", " ", text.split("\\n")[0].split("\n")[0]).strip()
    first = re.split(r"(?<=[a-z]{2}\.)\s", text, maxsplit=1)[0]
    return first


def schemaorg_props(path: Path) -> dict[str, str]:
    graph = json.loads(path.read_text(encoding="utf-8"))["@graph"]
    props = {}
    for node in graph:
        types = node.get("@type")
        types = types if isinstance(types, list) else [types]
        if "rdf:Property" not in types:
            continue
        comment = node.get("rdfs:comment", "")
        if isinstance(comment, dict):
            comment = comment.get("@value", "")
        props[node["@id"].split(":")[-1]] = clean_comment(str(comment))
    return props


def build(subset: dict, categories: dict, attributes: dict, props: dict[str, str]) -> dict:
    """Pure selection step, tested with small fixtures."""
    targets = []
    for item in subset["core"]:
        targets.append(
            {
                "id": f"core.{item['prop']}",
                "name": item["prop"],
                "source": "schema.org",
                "description": props[item["prop"]],
                "rule": item["rule"],
            }
        )
    by_cat = {c["id"].split("/")[-1]: c for v in categories["verticals"] for c in v["categories"]}
    by_attr = {a["id"]: a for a in attributes["attributes"]}
    cats, attr_cats = [], {}
    for cid in subset["categories"]:
        cat = by_cat[cid]
        handles = sorted({by_attr[a["id"]]["handle"] for a in cat["attributes"]})
        cats.append({"id": cid, "name": cat["name"], "full_name": cat["full_name"], "attributes": handles})
        for a in cat["attributes"]:
            attr_cats.setdefault(by_attr[a["id"]]["handle"], (by_attr[a["id"]], set()))[1].add(cid)
    for handle in sorted(attr_cats):
        attr, used_by = attr_cats[handle]
        targets.append(
            {
                "id": f"attr.{handle}",
                "name": attr["name"],
                "source": "shopify-taxonomy",
                "description": attr["description"],
                "values": sorted(v["name"] for v in attr.get("values", [])),
                "categories": sorted(used_by),
            }
        )
    return {"categories": cats, "targets": targets}


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print(__doc__)
        return 2
    shop, jsonld = Path(argv[0]), Path(argv[1])
    subset = yaml.safe_load(SUBSET.read_text(encoding="utf-8"))
    cat_gz, attr_gz = shop / "categories.en.json.gz", shop / "attributes.en.json.gz"
    categories = json.loads(gzip.decompress(cat_gz.read_bytes()))
    attributes = json.loads(gzip.decompress(attr_gz.read_bytes()))
    if categories["version"] != subset["sources"]["shopify_taxonomy_release"]:
        raise SystemExit(f"taxonomy release is {categories['version']}, config expects another")
    body = build(subset, categories, attributes, schemaorg_props(jsonld))
    doc = {
        "synthetic_marketplace": "Fictional marketplace schema for a portfolio experiment.",
        "sources": [
            {
                "name": "schema.org",
                "release": subset["sources"]["schemaorg_release"],
                "file": jsonld.name,
                "sha256": sha256(jsonld),
                "licence": "CC BY-SA 3.0",
                "used_for": "core field names and descriptions",
            },
            {
                "name": "Shopify Standard Product Taxonomy",
                "release": categories["version"],
                "file": [cat_gz.name, attr_gz.name],
                "sha256": [sha256(cat_gz), sha256(attr_gz)],
                "licence": "MIT",
                "used_for": "categories, attribute names, descriptions and values",
            },
        ],
        **body,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, indent=1, ensure_ascii=False, sort_keys=False)
        f.write("\n")
    print(f"build_schema: {len(body['targets'])} targets, {len(body['categories'])} categories -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
