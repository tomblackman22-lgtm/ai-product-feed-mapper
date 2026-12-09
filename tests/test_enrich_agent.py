"""Phase 5: the enrichment agent and its runner, driven by a scripted fake client. No network, no API."""

import ast
import dataclasses
import json
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

import feedmapper
from feedmapper import ledger
from feedmapper.config import load_settings
from feedmapper.enrich import run as er
from feedmapper.enrich.agent import (
    KEEP_GIVEN,
    MAX_CALLS,
    VARIANT,
    clean_answer,
    request_params,
    run_agent,
    submit_tool,
    system_prompt,
    user_message,
)
from feedmapper.enrich.tools import SyntheticWeb
from feedmapper.schema import load_target_schema

SRC = Path(feedmapper.__file__).parent
SCHEMA = load_target_schema()
RECORDS = er.load_records()


def usage(i=1000, o=500, cw=0, cr=0):
    return NS(input_tokens=i, output_tokens=o, cache_creation_input_tokens=cw, cache_read_input_tokens=cr)


def tool_use(name, inp, uid):
    return NS(type="tool_use", name=name, input=inp, id=uid)


def msg(*blocks, stop="tool_use"):
    return NS(content=list(blocks), stop_reason=stop, model="claude-opus-5-5", usage=usage())


class FakeClient:
    """Plays back a script of replies per record, keyed by the record id in the first user message."""

    def __init__(self, script):
        self.script = script
        self.requests = []
        self.messages = NS(create=self._create)

    def _create(self, **params):
        self.requests.append(json.loads(json.dumps(params, default=lambda o: o.__dict__)))
        rid = json.loads(params["messages"][0]["content"].split("\n\n", 1)[1])["record"]
        replies = self.script(rid)
        n = sum(1 for m in params["messages"] if m["role"] == "assistant")
        return replies[min(n, len(replies) - 1)]


def truthful_submit(record, value="x"):
    return {"fields": {f: {"value": value, "confidence": 0.9, "source": None} for f in record["wanted"]}}


# --------------------------------------------------------------------------- prompts and isolation


def test_variants_differ_only_in_research():
    r, n = system_prompt(VARIANT["R"]), system_prompt(VARIANT["N"])
    assert r != n and "search and fetch" in r and "no way to look anything up" in n
    rec = RECORDS[0]
    pr = request_params(VARIANT["R"], rec, [], model="m", effort="medium")
    pn = request_params(VARIANT["N"], rec, [], model="m", effort="medium")
    assert [t["name"] for t in pr["tools"]] == ["search", "fetch", "submit_enrichment"]
    assert [t["name"] for t in pn["tools"]] == ["submit_enrichment"]
    assert pr["cache_control"] == {"type": "ephemeral"} and "tool_choice" not in pr  # Opus 5.5 rejects forcing


def test_k_is_r_plus_one_rule():
    r, k = system_prompt(VARIANT["R"]), system_prompt(VARIANT["K"])
    assert "keep that value" in k and "keep that value" not in r
    assert k.replace("\n\n" + KEEP_GIVEN, "") == r  # exactly one change from R (rule E3)
    rec = RECORDS[0]
    pk = request_params(VARIANT["K"], rec, [], model="m", effort="medium")
    assert [t["name"] for t in pk["tools"]] == ["search", "fetch", "submit_enrichment"]


def test_prompt_carries_no_truth():
    for rec in RECORDS:
        text = user_message(rec, SCHEMA) + system_prompt(VARIANT["R"])
        assert "truth" not in text.lower() and "decoy" not in text.lower()


def test_submit_schema_is_strict_and_covers_every_wanted_field():
    rec = RECORDS[0]
    t = submit_tool(rec)
    props = t["input_schema"]["properties"]["fields"]
    assert t["strict"] and set(props["required"]) == set(rec["wanted"]) and props["additionalProperties"] is False


def test_submit_schema_has_no_union_types_for_the_biggest_record():
    # The API rejects strict schemas with more than 16 union-typed parameters (400 seen in the trial).
    rec = max(RECORDS, key=lambda r: len(r["wanted"]))
    text = json.dumps(submit_tool(rec))
    assert len(rec["wanted"]) >= 9 and '"anyOf"' not in text and '"null"' not in text


def test_agent_modules_import_nothing_that_knows_the_truth():
    for mod in ("agent.py", "tools.py"):
        tree = ast.parse((SRC / "enrich" / mod).read_text(encoding="utf-8"))
        names = {n.module for n in ast.walk(tree) if isinstance(n, ast.ImportFrom) and n.module}
        assert not names & {"feedmapper.enrich.world", "feedmapper.enrich.score"}, mod


# --------------------------------------------------------------------------- the loop


def test_loop_runs_tools_then_submits_and_sends_history_back_unchanged():
    rec = RECORDS[0]

    def script(rid):
        return [
            msg(NS(type="thinking", thinking="plan"), tool_use("search", {"query": rec["given"]["name"]}, "t1")),
            msg(tool_use("fetch", {"page": "p01-m"}, "t2")),
            msg(tool_use("submit_enrichment", truthful_submit(rec), "t3")),
        ]

    client = FakeClient(script)
    res = run_agent(client, VARIANT["R"], rec, SCHEMA, SyntheticWeb(), model="m", effort="medium")
    assert res.status == "submitted" and len(res.calls) == 3
    assert [t["name"] for t in res.tool_calls] == ["search", "fetch"]
    last = client.requests[-1]["messages"]
    assert last[1]["content"][0]["type"] == "thinking"  # the assistant turn went back as it came
    fetched = json.loads(last[4]["content"][0]["content"])
    assert fetched["id"] == "p01-m" and "text" in fetched
    assert set(res.answer["fields"]) == set(rec["wanted"])


def test_no_submit_is_nudged_then_given_up():
    rec = RECORDS[0]
    client = FakeClient(lambda rid: [msg(NS(type="text", text="done"), stop="end_turn")])
    res = run_agent(client, VARIANT["N"], rec, SCHEMA, None, model="m", effort="medium")
    assert res.status == "no_submit" and len(res.calls) == 3  # first try and two nudges
    assert "submit_enrichment" in client.requests[-1]["messages"][-1]["content"]


def test_loop_stops_at_the_call_cap():
    rec = RECORDS[0]
    client = FakeClient(lambda rid: [msg(tool_use("search", {"query": "x"}, "t"))])
    res = run_agent(client, VARIANT["R"], rec, SCHEMA, SyntheticWeb(), model="m", effort="medium")
    assert res.status == "no_submit" and len(res.calls) == MAX_CALLS


def test_clean_answer_clamps_blanks_and_drops_unwanted():
    rec = {"id": "p", "wanted": ["a", "b", "c"]}
    out = clean_answer(
        rec,
        {
            "fields": {
                "a": {"value": " 182 g ", "confidence": 1.7, "source": "p-m"},
                "b": {"value": "  ", "confidence": -1, "source": ""},
                "zz": {"value": "x", "confidence": 1, "source": None},
            }
        },
    )
    assert out["fields"] == {
        "a": {"value": "182 g", "confidence": 1.0, "source": "p-m"},
        "b": {"value": None, "confidence": 0.0, "source": None},
    }


# --------------------------------------------------------------------------- the runner


@pytest.fixture
def settings(tmp_path):
    return dataclasses.replace(
        load_settings(), ledger=tmp_path / "costs.jsonl", runs=tmp_path / "runs", costs_doc=tmp_path / "COSTS.md"
    )


def test_trial_runs_ten_products_records_cost_and_resumes(settings, tmp_path):
    def script(rid):
        rec = next(r for r in RECORDS if r["id"] == rid)
        return [msg(tool_use("submit_enrichment", truthful_submit(rec), "t"))]

    client = FakeClient(script)
    res = er.run_enrich("trial", "N", settings, client, products=er.TRIAL_PRODUCTS, workers=2)
    assert len(res) == 10 and len(client.requests) == 10
    assert len(ledger.entries(settings)) == 10 and ledger.total_gbp(settings) > 0
    assert {r["model"] for r in client.requests} == {settings.enrich_model} == {"claude-haiku-5-5"}
    er.run_enrich("trial", "N", settings, client, products=er.TRIAL_PRODUCTS, workers=2)
    assert len(client.requests) == 10  # nothing paid twice
    report = er.score_run("trial", "N", res, 1, out_dir=tmp_path)
    assert report["repeats"][0]["run"]["submitted"] == 10
    assert report["repeats"][0]["fields"] == sum(len(r["wanted"]) for r in RECORDS[:10])


def test_budget_guard_stops_before_paying(settings):
    ledger.record(settings, step="earlier", model=settings.enrich_model, input_tokens=10**9, output_tokens=0)
    client = FakeClient(lambda rid: [msg(tool_use("submit_enrichment", {"fields": {}}, "t"))])
    with pytest.raises(ledger.BudgetExceeded):
        er.run_enrich("trial", "R", settings, client, products=2, workers=1)
    assert client.requests == []


def test_estimate_is_positive_and_research_costs_more():
    est = er.estimate(load_settings())
    assert all(t > 0 and u >= t for t, u in est.values())
    assert est["trial R (10 products)"][0] > est["trial N (10 products)"][0]
