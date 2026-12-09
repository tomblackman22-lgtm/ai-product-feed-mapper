import csv
import json
import re
from collections import Counter

import pytest

from feedmapper.feeds import DEV_DIR, feed_paths, load_feed
from feedmapper.generator import DEV_SEED, generate
from feedmapper.generator.columns import MESS_KINDS
from feedmapper.gold import load_gold
from feedmapper.schema import load_target_schema


def files(d):
    """Every generated file under d (the hand-written README is not generated)."""
    return {
        p.relative_to(d).as_posix(): p.read_bytes()
        for p in sorted(d.rglob("*"))
        if p.is_file() and p.name != "README.md"
    }


def test_same_seed_gives_identical_files(tmp_path):
    generate(tmp_path / "a", seed=7)
    generate(tmp_path / "b", seed=7)
    a, b = files(tmp_path / "a"), files(tmp_path / "b")
    assert a == b and len(a) == 17  # 8 feeds + 8 gold files + manifest


def test_different_seed_gives_different_feeds(tmp_path):
    generate(tmp_path / "a", seed=1)
    generate(tmp_path / "b", seed=2)
    assert files(tmp_path / "a")["feeds/s01-alder.csv"] != files(tmp_path / "b")["feeds/s01-alder.csv"]


def test_committed_dev_feeds_match_the_generator(tmp_path):
    generate(tmp_path, seed=DEV_SEED)
    assert files(tmp_path) == files(DEV_DIR), "data/dev is stale: run `feedmapper generate` and commit"


MANIFEST = json.loads((DEV_DIR / "manifest.json").read_text(encoding="utf-8"))
SUPPLIERS = MANIFEST["suppliers"]


def test_eight_suppliers_split_five_tune_three_check():
    assert len(SUPPLIERS) == 8
    assert Counter(s["split"] for s in SUPPLIERS) == {"tune": 5, "check": 3}
    assert len(feed_paths(split="tune")) == 5 and len(feed_paths(split="check")) == 3


@pytest.mark.parametrize("s", SUPPLIERS, ids=lambda s: s["slug"])
def test_feed_and_gold_agree(s):
    feed = load_feed(DEV_DIR / s["feed"])
    gold = load_gold(DEV_DIR / s["gold"])
    assert 40 <= len(feed.columns) <= 70
    assert len({c.casefold() for c in feed.columns}) == len(feed.columns), "headers must be unique"
    assert list(gold) == list(feed.columns), "gold must cover every column, in order"
    ids = load_target_schema().ids
    for g in gold.values():
        assert g.targets <= ids and all(a <= ids for a in g.alternatives), g.column
        assert set(g.mess) <= set(MESS_KINDS)
        assert ("no_target" in g.mess) == (not g.targets), g.column
    assert len(feed.rows) == s["rows"]


def test_every_mess_kind_occurs_in_the_development_set():
    seen = Counter(m for s in SUPPLIERS for g in load_gold(DEV_DIR / s["gold"]).values() for m in g.mess)
    assert set(seen) == set(MESS_KINDS), f"missing: {set(MESS_KINDS) - set(seen)}"


def test_gtins_are_valid_and_from_the_restricted_range():
    for s in SUPPLIERS:
        gold = load_gold(DEV_DIR / s["gold"])
        feed = load_feed(DEV_DIR / s["feed"])
        for col, g in gold.items():
            if g.targets == {"gtin"}:
                for v in feed.values(col):
                    body, check = v[:12], int(v[12])
                    total = sum(int(d) * (3 if i % 2 else 1) for i, d in enumerate(body))
                    assert v.startswith("2") and len(v) == 13 and check == (10 - total % 10) % 10


# Trade-marked values in the Shopify lists that the generator must never emit (see products.py).
TRADE_MARKS = (
    r"(Crankbrothers|Look|SPD|SPD-SL|Speedplay|Time ATAC|Wahoo|DoubleDown|EXO|HyperWall|ProTection"
    r"|SG2|SilkShield|SnakeSkin|PowerLock|Freeza|Ice-Tech|Shark fin)"
)


def test_no_real_trade_marks_in_the_feeds():
    for s in SUPPLIERS:
        text = (DEV_DIR / s["feed"]).read_text(encoding="utf-8")
        assert not re.search(TRADE_MARKS, text), s["slug"]


def test_feeds_are_labelled_synthetic():
    assert MANIFEST["synthetic"] is True and "SYNTHETIC" in MANIFEST["notice"]
    for s in SUPPLIERS:
        assert json.loads((DEV_DIR / s["gold"]).read_text(encoding="utf-8"))["synthetic"] is True
    assert "synthetic" in (DEV_DIR / "README.md").read_text(encoding="utf-8").lower()


def test_feeds_are_plain_csv():
    for s in SUPPLIERS:
        raw = (DEV_DIR / s["feed"]).read_bytes()
        assert b"\r\n" not in raw
        rows = list(csv.reader(raw.decode("utf-8").splitlines()))
        assert len({len(r) for r in rows}) == 1
