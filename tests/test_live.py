"""The live demo command, with a fake client: no network, no API, no spend."""

import dataclasses
import json
from types import SimpleNamespace as NS

import pytest

from feedmapper import ledger, site
from feedmapper.config import load_settings
from feedmapper.enrich import live
from feedmapper.schema import load_target_schema

SCHEMA = load_target_schema()
URL = "https://maker.example/kmc-x11"


class Block(NS):
    def model_dump(self):
        return {k: (v.model_dump() if hasattr(v, "model_dump") else v) for k, v in vars(self).items()}


def msg(stop, content, searches=0):
    usage = NS(
        input_tokens=1000,
        output_tokens=200,
        cache_creation_input_tokens=0,
        cache_read_input_tokens=0,
        server_tool_use=NS(web_search_requests=searches),
    )
    return NS(stop_reason=stop, model="claude-haiku-5-5", content=content, usage=usage)


class FakeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.requests = []
        self.messages = self

    def create(self, **kw):
        self.requests.append(kw)
        return self.responses.pop(0)


def products_file(tmp_path, approved=True):
    p = tmp_path / "live.yaml"
    p.write_text(
        f"approved: {str(approved).lower()}\nproducts:\n"
        "  - name: KMC X11 chain\n    brand: KMC\n    category: chains\n",
        encoding="utf-8",
    )
    return p


def script(record):
    fields = {f: {"value": "", "confidence": 0.0, "source": ""} for f in record["wanted"]}
    fields["manufacturer"] = {"value": "KMC", "confidence": 0.9, "source": URL}
    fields["weight"] = {"value": "257 g", "confidence": 0.8, "source": "https://never-read.example/x"}
    return [
        msg(
            "pause_turn",
            [
                Block(type="server_tool_use", name="web_search", input={"query": "KMC X11 chain"}),
                Block(type="web_search_tool_result", content=[{"url": URL, "title": "X11"}]),
            ],
            searches=1,
        ),
        msg("tool_use", [Block(type="tool_use", name="submit_enrichment", id="t1", input={"fields": fields})]),
    ]


@pytest.fixture
def settings(tmp_path):
    return dataclasses.replace(
        load_settings(), ledger=tmp_path / "costs.jsonl", runs=tmp_path / "runs", costs_doc=tmp_path / "COSTS.md"
    )


def test_the_owner_must_approve_the_product_list(tmp_path):
    with pytest.raises(SystemExit, match="approved"):
        live.load_products(products_file(tmp_path, approved=False))
    assert live.load_products(products_file(tmp_path))[0]["brand"] == "KMC"


def test_every_approved_product_has_a_recorded_result():
    # The owner approved the list on 9 Dec 2026 and ran the demo; each product's result is committed.
    for p in live.load_products():
        d = json.loads((live.LIVE_DIR / f"{live.slug(p['name'])}.json").read_text(encoding="utf-8"))
        assert d["status"] == "submitted" and d["product"] == p["name"]
        assert all(f["source_seen"] for f in d["fields"].values() if f["value"]), p["name"]


def test_run_resumes_a_paused_turn_checks_sources_and_logs_search_fees(tmp_path, settings):
    rec = live.record_for(live.load_products(products_file(tmp_path))[0])
    client = FakeClient(script(rec))
    done = live.run(client, settings, SCHEMA, out=tmp_path / "live", products=products_file(tmp_path))
    assert len(client.requests) == 2  # the paused turn was sent back, not nudged
    assert client.requests[1]["messages"][-1]["role"] == "assistant"
    r = done[0]
    assert r["status"] == "submitted" and r["searches"] == 1
    assert r["fields"]["manufacturer"]["source_seen"] is True
    assert r["fields"]["weight"]["source_seen"] is False
    tools = {t.get("type", t["name"]): t for t in client.requests[0]["tools"]}
    assert tools["web_search_20260318"]["max_uses"] == live.SEARCHES
    e = ledger.entries(settings)[0]
    assert e["web_searches"] == 1
    assert e["cost_gbp"] > ledger.cost_gbp(settings, "claude-haiku-5-5", 2000, 400)
    again = live.run(FakeClient([]), settings, SCHEMA, out=tmp_path / "live", products=products_file(tmp_path))
    assert again == []  # already done: nothing paid twice


def test_instructions_ask_for_urls_not_page_ids():
    text = live.instructions()
    assert "the URL of the page that states the value" in text and "the id of the page" not in text


def test_budget_guard_stops_before_spending(tmp_path, settings):
    settings = dataclasses.replace(settings, cap_gbp=0.01)
    with pytest.raises(ledger.BudgetExceeded):
        live.run(FakeClient([]), settings, SCHEMA, out=tmp_path / "live", products=products_file(tmp_path))


def test_site_shows_recorded_live_results_with_labels(tmp_path, settings, monkeypatch):
    rec = live.record_for(live.load_products(products_file(tmp_path))[0])
    live.run(FakeClient(script(rec)), settings, SCHEMA, out=tmp_path / "live", products=products_file(tmp_path))
    monkeypatch.setattr(site, "LIVE", tmp_path / "live")
    html = site.build()
    assert "Live demo: real products (unscored)" in html and "KMC X11 chain" in html
    assert f'<a href="{URL}">' in html
    assert "Would publish" in html and "source not among pages read" in html and "Not found" in html
    assert json.loads((tmp_path / "live" / f"{rec['id']}.json").read_text(encoding="utf-8"))["notice"].startswith(
        "Real"
    )
