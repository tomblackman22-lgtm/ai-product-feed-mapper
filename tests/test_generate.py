import csv
import json
from pathlib import Path

import pytest

from feedmapper import generate as gen
from feedmapper.feeds import FEEDS_DIR
from feedmapper.gold import GOLD_DIR
from feedmapper.schema import load_schema


def all_files(root: Path) -> dict[str, bytes]:
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


@pytest.fixture(scope="module")
def run_a(tmp_path_factory):
    root = tmp_path_factory.mktemp("a")
    gen.generate(seed=gen.DEFAULT_SEED, feeds_root=root / "feeds", gold_root=root / "gold")
    return root


def test_same_seed_gives_identical_files(run_a, tmp_path):
    gen.generate(seed=gen.DEFAULT_SEED, feeds_root=tmp_path / "feeds", gold_root=tmp_path / "gold")
    assert all_files(run_a) == all_files(tmp_path)


def test_committed_feeds_match_the_default_seed(run_a):
    assert all_files(run_a / "feeds") == all_files(FEEDS_DIR)
    assert all_files(run_a / "gold") == all_files(GOLD_DIR)


def test_different_seed_gives_different_feeds(run_a, tmp_path):
    gen.generate(seed=gen.DEFAULT_SEED + 1, feeds_root=tmp_path / "feeds", gold_root=tmp_path / "gold")
    assert all_files(run_a / "feeds") != all_files(tmp_path / "feeds")


def feeds_and_gold(root: Path):
    for split, ids in gen.SPLITS.items():
        for sid in ids:
            with (root / "feeds" / split / f"{sid}.csv").open(encoding="utf-8", newline="") as f:
                rows = list(csv.reader(f))
            gold = json.loads((root / "gold" / split / f"{sid}.json").read_text(encoding="utf-8"))
            yield sid, rows, gold


def test_feed_shape_and_gold_alignment(run_a):
    ids = load_schema().ids
    for sid, rows, gold in feeds_and_gold(run_a):
        header = rows[0]
        assert gen.MIN_COLS <= len(header) <= gen.MAX_COLS, sid
        assert len(set(header)) == len(header), sid
        assert len(rows) == gen.ROWS + 1 and all(len(r) == len(header) for r in rows), sid
        assert [f["column"] for f in gold["fields"]] == header, sid
        assert gold["synthetic"] is True
        for f in gold["fields"]:
            assert set(f["targets"]) <= ids, (sid, f)
            assert set(f["kinds"]) <= set(gen.KINDS) and f["kinds"], (sid, f)
            assert (not f["targets"]) == ("no_target" in f["kinds"]), (sid, f)
            for alt in f.get("accept", []):
                assert set(alt) <= ids


def test_every_feed_has_each_structural_kind_of_mess(run_a):
    for sid, _, gold in feeds_and_gold(run_a):
        kinds = {k for f in gold["fields"] for k in f["kinds"]}
        assert set(gen.FORCED_KINDS) <= kinds, sid
    every = {k for _, _, g in feeds_and_gold(run_a) for f in g["fields"] for k in f["kinds"]}
    assert every == set(gen.KINDS)


def test_split_and_merged_fields_are_written_as_sets(run_a):
    for _, _, gold in feeds_and_gold(run_a):
        for f in gold["fields"]:
            if "merged" in f["kinds"]:
                assert len(f["targets"]) >= 2
    splits = [f for _, _, g in feeds_and_gold(run_a) for f in g["fields"] if "split" in f["kinds"]]
    assert splits and all(len(f["targets"]) == 1 for f in splits)


def check_digit_ok(code: str) -> bool:
    body, check = code[:-1], int(code[-1])
    total = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(body)))
    return (10 - total % 10) % 10 == check


def test_barcodes_are_valid_restricted_circulation_numbers():
    import random

    rng = random.Random(1)
    for length in (12, 13):
        for _ in range(200):
            code = gen.gtin(rng, length)
            assert len(code) == length and code[0] == "2" and check_digit_ok(code)
