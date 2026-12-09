"""Phase 4 (revised): the synthetic web, the agent's tools and the enrichment scoring. No network, no API."""

import ast
import json
from pathlib import Path

import pytest

import feedmapper
from feedmapper.enrich.paths import ENRICH_DIR
from feedmapper.enrich.score import norm, score_all, score_record, summarise, supports
from feedmapper.enrich.tools import SyntheticWeb, TruthAccessError
from feedmapper.enrich.world import SEED, build_world, write_world

SRC = Path(feedmapper.__file__).parent


def files(d):
    """Every generated file under d (the hand-written README is not generated)."""
    return {
        p.relative_to(d).as_posix(): p.read_bytes()
        for p in sorted(d.rglob("*"))
        if p.is_file() and p.name != "README.md"
    }


# --------------------------------------------------------------------------- the world


def test_same_seed_gives_identical_files_and_committed_files_are_fresh(tmp_path):
    write_world(tmp_path / "a", seed=SEED)
    write_world(tmp_path / "b", seed=SEED)
    a = files(tmp_path / "a")
    assert a == files(tmp_path / "b") and len(a) == 3
    assert a == files(ENRICH_DIR), "data/enrich is stale: run `feedmapper world` and commit"


def test_every_record_is_identifiable_and_damaged():
    w = build_world(SEED)
    assert len(w["records"]) == 40
    for rec in w["records"]:
        t = w["truth"]["records"][rec["id"]]
        assert rec["given"]["name"] and rec["given"]["brand"] and rec["given"]["category"]
        assert set(rec["wanted"]) == set(t["values"])
        assert {"missing", "wrong"} & set(t["status"].values()), rec["id"]
        for f, s in t["status"].items():
            if s == "missing":
                assert f not in rec["fields"]
            elif s == "wrong":
                assert norm(f, rec["fields"][f]) != norm(f, t["values"][f])
            else:
                assert rec["fields"][f] == t["values"][f]


def test_decoys_are_siblings_with_a_nearby_part_number():
    w = build_world(SEED)
    decoys = [t for t in w["truth"]["records"].values() if t["decoy"]]
    assert 10 <= len(decoys) <= 30
    for t in decoys:
        a, b = t["values"]["mpn"], t["decoy_values"]["mpn"]
        assert a != b and a[:-1] == b[:-1]


def test_manufacturer_pages_are_right_and_retailers_sometimes_wrong():
    w = build_world(SEED)
    pages = {p.id: p for p in w["pages"]}
    errors = 0
    for key, t in w["truth"]["records"].items():
        if t["manufacturer_page"]:
            text = pages[f"{key}-m"].text
            assert all(supports(f, v, text) for f, v in t["values"].items()), key
        errors += sum(len(e) for e in t["retail_errors"].values())
    assert errors > 0


def test_pages_name_no_real_site():
    for p in build_world(SEED)["pages"]:
        assert p.url.split("/")[2].endswith(".example")
        assert "Synthetic product for testing" in p.text or p.kind == "retailer"


# --------------------------------------------------------------------------- the tools


def test_search_finds_a_product_by_part_number_and_never_varies():
    web = SyntheticWeb()
    records = [json.loads(x) for x in (ENRICH_DIR / "records.jsonl").read_text(encoding="utf-8").splitlines()]
    truth = json.loads((ENRICH_DIR / "truth" / "truth.json").read_text(encoding="utf-8"))
    rec = next(r for r in records if "mpn" in r["fields"])
    hits = web.search(rec["fields"]["mpn"])
    assert hits and truth["pages"][hits[0]["id"]]["product"] == rec["id"]
    assert hits == web.search(rec["fields"]["mpn"])
    assert set(hits[0]) == {"id", "url", "title", "snippet"}


def test_fetch_returns_only_what_a_reader_sees():
    web = SyntheticWeb()
    pid = next(iter(web.pages))
    assert set(web.fetch(pid)) == {"id", "url", "title", "text"}
    assert "error" in web.fetch("no-such-page")


def test_tools_refuse_the_truth(tmp_path):
    d = tmp_path / "truth"
    d.mkdir()
    (d / "pages.jsonl").write_text("", encoding="utf-8")
    with pytest.raises(TruthAccessError):
        SyntheticWeb(d / "pages.jsonl")


def test_tools_module_imports_nothing_that_knows_the_truth():
    tree = ast.parse((SRC / "enrich" / "tools.py").read_text(encoding="utf-8"))
    mods = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
    mods |= {a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names}
    assert not {m for m in mods if m.startswith("feedmapper")} - {"feedmapper.enrich.paths"}


# --------------------------------------------------------------------------- the scoring


def test_norm_ignores_units_codes_and_case():
    assert norm("weight", "0.182 kg") == norm("weight", "182g") == "182 g"
    assert norm("countryOfOrigin", "TW") == "taiwan"
    assert norm("color", " Black ") == "black"
    assert norm("color", "") is None


def test_hand_worked_record():
    """Six fields, one of each kind of outcome that matters, worked out by hand."""
    record = {"id": "p1", "fields": {"weight": "200 g", "color": "Red", "mpn": "ABC-1A", "valve-type": "Presta"}}
    truth = {
        "values": {
            "weight": "182 g",  # wrong in record -> agent corrects it
            "color": "Black",  # wrong in record -> agent leaves it (kept_wrong)
            "mpn": "ABC-1A",  # correct -> agent changes it to the decoy's (harmed, from decoy)
            "valve-type": "Presta",  # correct -> agent does not mention it (kept)
            "gtin": "2000000000001",  # missing -> filled right
            "countryOfOrigin": "Taiwan",  # missing -> left blank
        },
        "status": {
            "weight": "wrong",
            "color": "wrong",
            "mpn": "correct",
            "valve-type": "correct",
            "gtin": "missing",
            "countryOfOrigin": "missing",
        },
        "decoy": "p1-decoy",
        "decoy_values": {"mpn": "ABC-1B"},
    }
    pages = {
        "m": "- Weight: 182 g\n- GTIN: 2000000000001\n- Country of origin: Taiwan",
        "d": "- Manufacturer part number: ABC-1B",
    }
    owners = {"m": {"product": "p1", "kind": "manufacturer"}, "d": {"product": "p1-decoy", "kind": "manufacturer"}}
    answer = {
        "record": "p1",
        "fields": {
            "weight": {"value": "0.182 kg", "confidence": 0.9, "source": "m"},
            "mpn": {"value": "ABC-1B", "confidence": 0.6, "source": "d"},
            "gtin": {"value": "2000000000001", "confidence": 0.95, "source": "m"},
            "countryOfOrigin": {"value": None, "confidence": 0.2, "source": None},
        },
    }
    res = {r.field: r for r in score_record(answer, record, truth, pages, owners)}
    assert {f: r.outcome for f, r in res.items()} == {
        "weight": "corrected",
        "color": "kept_wrong",
        "mpn": "harmed",
        "valve-type": "kept",
        "gtin": "filled_right",
        "countryOfOrigin": "left_blank",
    }
    assert res["mpn"].from_decoy and res["mpn"].cited_ok
    assert res["weight"].cited_ok and res["gtin"].cited_ok
    assert res["countryOfOrigin"].findable and not res["countryOfOrigin"].proposed
    s = summarise(list(res.values()))
    assert (s["fill"]["k"], s["fill"]["n"]) == (1, 2)
    assert (s["correction"]["k"], s["correction"]["n"]) == (1, 2)
    assert (s["harm"]["k"], s["harm"]["n"]) == (1, 2)
    assert (s["wrong_product"]["k"], s["wrong_product"]["n"]) == (1, 3)
    assert (s["citation_valid"]["k"], s["citation_valid"]["n"]) == (3, 3)
    # Confidence: right answers at 0.9 and 0.95, the wrong one at 0.6 -> 100% right from 0.65 up.
    assert s["confidence"]["e1_lowest_threshold_at_95pct"] == 0.65


def _oracle(records, truth):
    """Answers every field with the truth, citing a page of the product that states it."""
    pages = {}
    for line in (ENRICH_DIR / "web" / "pages.jsonl").read_text(encoding="utf-8").splitlines():
        p = json.loads(line)
        pages[p["id"]] = p["text"]
    out = {}
    for rec in records:
        t = truth["records"][rec["id"]]
        own = [pid for pid, o in truth["pages"].items() if o["product"] == rec["id"]]
        fields = {}
        for f, v in t["values"].items():
            src = next((pid for pid in own if supports(f, v, pages[pid])), None)
            if src:  # a value no page states is left as the record has it
                fields[f] = {"value": v, "confidence": 1.0, "source": src}
        out[rec["id"]] = {"record": rec["id"], "fields": fields}
    return out


def test_doing_nothing_and_a_perfect_agent_bound_the_scores():
    records = [json.loads(x) for x in (ENRICH_DIR / "records.jsonl").read_text(encoding="utf-8").splitlines()]
    truth = json.loads((ENRICH_DIR / "truth" / "truth.json").read_text(encoding="utf-8"))
    _, nothing = score_all({})
    assert nothing["fill"]["k"] == 0 and nothing["correction"]["k"] == 0 and nothing["harm"]["k"] == 0
    _, perfect = score_all(_oracle(records, truth))
    assert perfect["fill_findable"]["rate"] == 1.0
    assert perfect["fill_precision"]["rate"] == 1.0
    assert perfect["citation_valid"]["rate"] == 1.0
    assert perfect["wrong_product"]["k"] == 0
    assert perfect["harm"]["k"] == 0
