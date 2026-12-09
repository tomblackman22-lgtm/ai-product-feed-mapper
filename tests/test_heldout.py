import csv
import json

from feedmapper.feeds import load_feed
from feedmapper.heldout import HELDOUT_DIR, LAYOUTS, MARKING_PAGE, SEED, build, house_rules, marking_data
from feedmapper.mappers.ai import SAMPLES_PER_COLUMN


def files(d):
    return {
        p.relative_to(d).as_posix(): p.read_bytes()
        for p in sorted(d.rglob("*"))
        if p.is_file() and p.name != "README.md"
    }


def test_committed_heldout_files_match_the_builder(tmp_path):
    page = tmp_path / "marking.html"
    build(tmp_path / "heldout", seed=SEED, page=page)
    assert files(tmp_path / "heldout") == files(HELDOUT_DIR), "data/heldout is stale: run `feedmapper heldout`"
    assert page.read_bytes() == MARKING_PAGE.read_bytes(), "tools/marking.html is stale: run `feedmapper heldout`"


def test_three_layouts_of_about_forty_columns_with_unique_headers():
    manifest = json.loads((HELDOUT_DIR / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["synthetic"] is True and len(manifest["suppliers"]) == 3
    for s in manifest["suppliers"]:
        feed = load_feed(HELDOUT_DIR / s["feed"])
        assert 38 <= len(feed.columns) <= 48
        assert len(set(feed.columns)) == len(feed.columns)
        assert all(feed.samples(c) for c in feed.columns), "a column with no values gives the owner nothing to judge"


def test_no_gold_is_committed_before_the_owner_writes_it():
    assert not (HELDOUT_DIR / "gold").exists() or not any((HELDOUT_DIR / "gold").iterdir())


def test_marking_page_shows_exactly_what_the_mapper_sees():
    data = marking_data()
    for lay in data["layouts"]:
        feed = load_feed(HELDOUT_DIR / "feeds" / f"{lay['slug']}.csv")
        assert [c["name"] for c in lay["columns"]] == list(feed.columns)
        for c in lay["columns"]:
            assert c["samples"] == feed.samples(c["name"], SAMPLES_PER_COLUMN)
    assert len(data["targets"]) == 66


def test_marking_page_carries_no_answers():
    page = MARKING_PAGE.read_text(encoding="utf-8")
    for word in ('"gold"', '"alternatives": [[', "confidence", '"predicted"'):
        assert word not in page


def test_house_rules_match_the_mapper_instructions():
    rules = house_rules()
    assert any("`price` is the consumer selling price including VAT" in r for r in rules)
    assert any("A length maps to `depth`" in r for r in rules)
    assert not any(r.startswith(("confidence", "reason")) for r in rules)


def test_values_are_synthetic():
    for lay in LAYOUTS:
        with (HELDOUT_DIR / "feeds" / f"{lay['slug']}.csv").open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        text = " ".join(" ".join(r.values()) for r in rows)
        assert "Synthetic product for testing" in text
        assert "https://" not in text.replace("https://shop.example.com", "").replace("https://cdn.example.com", "")
