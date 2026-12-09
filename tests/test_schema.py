import hashlib
import re

import yaml

from feedmapper.config import ROOT
from feedmapper.schema import load_target_schema

CFG = yaml.safe_load((ROOT / "config" / "schema_subset.yaml").read_text(encoding="utf-8"))


def test_schema_has_the_planned_subset():
    s = load_target_schema()
    core = [f for f in s.fields if f.source == "schema.org"]
    attrs = [f for f in s.fields if f.source == "shopify"]
    assert [f.id for f in core] == CFG["core_fields"]
    assert [c.id for c in s.categories] == CFG["categories"]
    assert len(core) == 25 and len(attrs) == 41 and len(s.fields) == 66
    assert len(s.ids) == len(s.fields), "field ids must be unique"


def test_every_field_is_described_and_attributes_have_values():
    for f in load_target_schema().fields:
        assert f.description and "<" not in f.description, f.id
        if f.source == "shopify":
            assert f.values and f.categories, f.id


def test_sources_are_pinned_and_licensed():
    s = load_target_schema()
    for key, src in CFG["sources"].items():
        assert s.sources[key]["release"] == src["release"]
        assert s.sources[key]["licence"] == src["licence"]
        for spec in src["files"].values():
            assert re.fullmatch(r"[0-9a-f]{64}", spec["sha256"])
            assert src["release"] in spec["url"] or src["release"].lstrip("v") in spec["url"]
    licences = (ROOT / "data" / "schema" / "LICENCES.md").read_text(encoding="utf-8")
    assert "Copyright (c) Shopify" in licences and "Permission is hereby granted" in licences
    assert "CC BY-SA 3.0" in licences and "v30.1" in licences and "v2026-08" in licences


def test_schema_file_is_utf8_with_lf():
    raw = (ROOT / "data" / "schema" / "target_schema.json").read_bytes()
    raw.decode("utf-8")
    assert b"\r\n" not in raw
    assert hashlib.sha256(raw).hexdigest()  # readable as bytes, no BOM games
    assert not raw.startswith(b"\xef\xbb\xbf")
