import json

import pytest

from feedmapper.evaluate import RESULTS_DIR, evaluate_baseline
from feedmapper.feeds import feed_paths, load_feed
from feedmapper.mappers.base import FeedMapping
from feedmapper.mappers.baseline import BaselineMapper, normalise, similarity
from feedmapper.schema import load_target_schema
from tests.gold_guard import gold_blocked

SCHEMA = load_target_schema()


@pytest.mark.parametrize(
    "header, expected",
    [
        ("Rotor Dia (mm)", "rotor dia"),
        ("priceCurrency", "price currency"),
        ("wt_g", "wt"),
        ("Weight kg", "weight"),
        ("BRAKE SYSTEM", "brake system"),
        ("Margin %", "margin"),
        ("Qty/Pk", "qty pk"),
    ],
)
def test_normalise(header, expected):
    assert normalise(header) == expected


def test_similarity_by_hand():
    assert similarity("price currency", "price currency") == 1.0
    assert similarity("pad compound", "brake pad compound") == pytest.approx(0.8)  # 24 of 30 characters
    assert similarity("", "x") == 0.0


def test_exact_and_spelling_variant_names_match():
    m = BaselineMapper(0.5)
    assert m.map_column("Weight (g)", SCHEMA).targets == {"weight"}
    assert m.map_column("Colour", SCHEMA).targets == {"color"}  # one letter apart
    assert m.map_column("valve_type", SCHEMA).targets == {"valve-type"}


def test_threshold_turns_weak_matches_into_no_match():
    weak = BaselineMapper(0.3).map_column("Bin Loc", SCHEMA)
    assert weak.targets and weak.confidence < 0.5  # a weak guess (best similarity 0.40)
    assert BaselineMapper(0.99).map_column("Bin Loc", SCHEMA).targets == frozenset()


def test_baseline_maps_every_feed_without_touching_gold():
    with gold_blocked():
        mappings = [BaselineMapper(0.5).map_feed(load_feed(p), SCHEMA) for p in feed_paths()]
    assert all(isinstance(m, FeedMapping) for m in mappings)
    assert all(len(m.columns) == len(load_feed(p).columns) for m, p in zip(mappings, feed_paths(), strict=True))


def test_baseline_returns_at_most_one_target():
    for p in feed_paths():
        assert all(len(c.targets) <= 1 for c in BaselineMapper(0.4).map_feed(load_feed(p), SCHEMA).columns)


def test_committed_results_file_matches_a_fresh_run(tmp_path):
    evaluate_baseline(out=tmp_path / "baseline-dev.json")
    committed = RESULTS_DIR / "baseline-dev.json"
    assert (tmp_path / "baseline-dev.json").read_bytes() == committed.read_bytes(), (
        "results/eval/baseline-dev.json is stale: run `feedmapper evaluate baseline` and commit"
    )
    assert json.loads(committed.read_text(encoding="utf-8"))["data"]["seed"] == 1


def test_single_letter_headers_are_not_stripped_to_nothing():
    assert normalise("H mm") == "h"
    assert BaselineMapper(0.0).map_column("H mm", SCHEMA).reason != "best name match  at 0.00"
