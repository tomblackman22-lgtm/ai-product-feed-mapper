"""The harness, checked on a case worked out by hand (expected numbers are written out, not recomputed)."""

import pytest

from feedmapper.evaluate import accuracy, score_feed, summarise, wilson
from feedmapper.gold import GoldColumn
from feedmapper.mappers.base import ColumnMapping, FeedMapping


def g(column, targets, alts=(), mess=()):
    return GoldColumn(column, frozenset(targets), tuple(frozenset(a) for a in alts), tuple(mess), column)


GOLD = {
    "A": g("A", {"sku"}),
    "B": g("B", {"brand"}, alts=[{"manufacturer"}], mess=["abbreviation"]),
    "C": g("C", {"depth", "width", "height"}, mess=["unit_in_name", "merged"]),
    "D": g("D", set(), mess=["no_target"]),
    "E": g("E", {"gtin"}, mess=["abbreviation"]),
    "F": g("F", set(), mess=["jargon", "no_target"]),
    "G": g("G", {"size"}, alts=[set()], mess=["jargon"]),
}
ANSWERS = {
    "A": {"sku"},  # exact: correct
    "B": {"manufacturer"},  # an accepted alternative: correct
    "C": {"width"},  # one of three merged targets: wrong, partial
    "D": set(),  # no match where there is none: correct
    "E": set(),  # no match where there is one: wrong
    "F": {"price"},  # a target where there is none: wrong
    "G": set(),  # no match, accepted as an alternative: correct
}


def results():
    mapping = FeedMapping("hand", "test", tuple(ColumnMapping(c, frozenset(t), 0.5, "") for c, t in ANSWERS.items()))
    return score_feed(mapping, GOLD)


def test_correct_and_partial_by_hand():
    rs = {r.column: r for r in results()}
    assert [c for c, r in rs.items() if r.correct] == ["A", "B", "D", "G"]
    assert [c for c, r in rs.items() if r.partial] == ["C"]


def test_summary_by_hand():
    s = summarise(results(), {"hand": "tune"})
    assert (s["overall"]["k"], s["overall"]["n"]) == (4, 7)
    assert s["overall"]["rate"] == 0.5714
    # Predicted no match: D, E, G. Gold accepts no match for D and G: precision 2/3.
    assert (s["no_match"]["precision"]["k"], s["no_match"]["precision"]["n"]) == (2, 3)
    # Gold is no match: D, F. Predicted no match for D only: recall 1/2.
    assert (s["no_match"]["recall"]["k"], s["no_match"]["recall"]["n"]) == (1, 2)
    assert (s["partial"]["k"], s["partial"]["n"]) == (1, 7)
    sizes = {k: (v["k"], v["n"]) for k, v in s["by_gold_size"].items()}
    assert sizes == {"no match": (1, 2), "one target": (3, 4), "several targets": (0, 1)}
    mess = {k: (v["k"], v["n"]) for k, v in s["by_mess"].items() if v["n"]}
    assert mess == {
        "abbreviation": (1, 2),  # B right, E wrong
        "unit_in_name": (0, 1),
        "merged": (0, 1),
        "jargon": (1, 2),  # F wrong, G right
        "no_target": (1, 2),  # D right, F wrong
        "clean": (1, 1),  # A
    }
    assert s["by_split"]["check"]["n"] == 0 and s["by_split"]["check"]["rate"] is None


def test_wilson_matches_textbook_values():
    lo, hi = wilson(5, 10)
    assert (round(lo, 4), round(hi, 4)) == (0.2366, 0.7634)
    assert wilson(0, 20)[0] == 0.0 and wilson(20, 20)[1] == 1.0
    assert wilson(0, 0) == (0.0, 1.0)


def test_rate_carries_its_interval():
    a = accuracy(results())
    assert a["wilson95"][0] < a["rate"] < a["wilson95"][1]


def test_columns_must_match_the_gold_file():
    short = FeedMapping("hand", "test", (ColumnMapping("A", frozenset({"sku"}), 1.0, ""),))
    with pytest.raises(ValueError, match="missing"):
        score_feed(short, GOLD)
