"""Build data/schema/target_schema.json from the pinned open sources.

Downloads each source file named in config/schema_subset.yaml into data/_cache/ (git-ignored), refuses
any file whose SHA-256 differs from the pinned value, and writes the subset. Needs the network; nothing
else in the project does. The output is committed, so a fresh clone never has to run this.

Usage: uv run python scripts/build_target_schema.py
"""

from __future__ import annotations

import csv
import gzip
import hashlib
import html
import json
import re
import sys
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CACHE = ROOT / "data" / "_cache"
OUT = ROOT / "data" / "schema" / "target_schema.json"


def fetch(name: str, spec: dict) -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / name
    if not path.exists():
        print(f"downloading {spec['url']}")
        with urllib.request.urlopen(spec["url"], timeout=60) as r:  # noqa: S310 - pinned https URL
            path.write_bytes(r.read())
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != spec["sha256"]:
        path.unlink()
        sys.exit(f"{name}: SHA-256 {digest} does not match the pinned {spec['sha256']}; refusing to use it")
    return path


def plain(text: str) -> str:
    """schema.org comments contain HTML; keep the first paragraph as plain text."""
    text = re.split(r"<br\s*/?>\s*<br\s*/?>", text)[0]
    text = re.sub(r"<[^>]+>", "", text)
    return re.sub(r"\s+", " ", html.unescape(text)).strip()


def main() -> int:
    cfg = yaml.safe_load((ROOT / "config" / "schema_subset.yaml").read_text(encoding="utf-8"))
    shop, sorg = cfg["sources"]["shopify"], cfg["sources"]["schemaorg"]
    cats_raw = json.loads(
        gzip.decompress(fetch("categories.en.json.gz", shop["files"]["categories.en.json.gz"]).read_bytes())
    )
    attrs_raw = json.loads(
        gzip.decompress(fetch("attributes.en.json.gz", shop["files"]["attributes.en.json.gz"]).read_bytes())
    )
    props_path = fetch(
        "schemaorg-current-https-properties.csv", sorg["files"]["schemaorg-current-https-properties.csv"]
    )
    props = {r["label"]: r for r in csv.DictReader(props_path.open(encoding="utf-8", newline=""))}

    all_cats = {c["id"].rsplit("/", 1)[-1]: c for v in cats_raw["verticals"] for c in v["categories"]}
    all_attrs = {a["handle"]: a for a in attrs_raw["attributes"]}

    fields: list[dict] = []
    for name in cfg["core_fields"]:
        p = props[name]
        fields.append(
            {
                "id": name,
                "label": name,
                "source": "schema.org",
                "description": plain(p["comment"]),
                "values": [],
                "categories": [],
            }
        )

    categories, attr_cats = [], {}
    for cid in cfg["categories"]:
        c = all_cats[cid]
        handles = [a["handle"] for a in c["attributes"] if not a.get("extended")]
        categories.append({"id": cid, "name": c["name"], "full_name": c["full_name"], "attributes": handles})
        for h in handles:
            attr_cats.setdefault(h, []).append(cid)

    core_ids = {f["id"] for f in fields}
    for h, cids in attr_cats.items():
        a = all_attrs[h]
        if h in core_ids:
            sys.exit(f"attribute {h!r} collides with a core field id")
        fields.append(
            {
                "id": h,
                "label": a["name"],
                "source": "shopify",
                "description": a["description"].strip(),
                "values": [v["name"] for v in a["values"]],
                "categories": cids,
            }
        )

    out = {
        "notice": (
            "Target schema for the feed mapper. Core fields: schema.org v30.1 (CC BY-SA 3.0). "
            "Category attributes: Shopify Standard Product Taxonomy v2026-08 (MIT, Copyright (c) Shopify). "
            "See data/schema/LICENCES.md."
        ),
        "sources": {
            k: {"name": s["name"], "release": s["release"], "licence": s["licence"], "repo": s["repo"]}
            for k, s in cfg["sources"].items()
        },
        "categories": categories,
        "fields": fields,
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    n_attr = sum(f["source"] == "shopify" for f in fields)
    print(f"wrote {OUT.relative_to(ROOT)}: {len(categories)} categories, {len(fields)} fields ({n_attr} attributes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
