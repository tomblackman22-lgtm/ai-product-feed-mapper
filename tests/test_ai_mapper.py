"""The AI mapper's prompt and parser, offline."""

import json

import pytest

from feedmapper.feeds import feed_paths, load_feed
from feedmapper.mappers.ai import INSTRUCTIONS, VARIANT, parse_reply, request_params, system_prompt
from feedmapper.schema import load_target_schema

SCHEMA = load_target_schema()
FEED = load_feed(feed_paths()[0])


def params(v):
    return request_params(FEED, SCHEMA, VARIANT[v], model="m", effort="medium", max_tokens=1000)


def test_each_variant_changes_one_thing():
    a, b, c = params("A"), params("B"), params("C")
    # A -> B: only the user message changes (sample values added).
    assert a["system"] == b["system"] and a["messages"] != b["messages"]
    assert json.loads(json.dumps(b["messages"][0]["content"].splitlines()[1].split(": ", 1)[1]))
    # B -> C: only the system prompt changes (descriptions added).
    assert b["messages"] == c["messages"] and b["system"] != c["system"]
    assert a["output_config"] == b["output_config"] == c["output_config"]


def test_variant_a_sees_names_only_and_c_sees_descriptions():
    msg_a = params("A")["messages"][0]["content"]
    assert all(line.startswith("- ") and ": [" not in line for line in msg_a.splitlines()[1:])
    some = next(f for f in SCHEMA.fields if f.description)
    assert " ".join(some.description.split()) in system_prompt(SCHEMA, VARIANT["C"])
    assert " ".join(some.description.split()) not in system_prompt(SCHEMA, VARIANT["B"])


def test_prompt_never_mentions_the_alternatives():
    for v in VARIANT.values():
        text = system_prompt(SCHEMA, v).lower()
        assert "alternative" not in text and "gold" not in text


def test_system_prompt_is_cached_and_reply_is_constrained():
    p = params("B")
    assert p["system"][0]["cache_control"] == {"type": "ephemeral"}
    item = p["output_config"]["format"]["schema"]["properties"]["mappings"]["items"]
    assert item["properties"]["column"]["enum"] == list(FEED.columns)
    assert item["properties"]["targets"]["items"]["enum"] == list(SCHEMA.ids)
    assert INSTRUCTIONS in p["system"][0]["text"]


def test_trial_columns_restrict_the_request():
    cols = FEED.columns[:3]
    p = request_params(FEED, SCHEMA, VARIANT["A"], model="m", effort="low", max_tokens=1, columns=cols)
    assert p["messages"][0]["content"].count("\n- ") == 3


def reply(rows):
    return json.dumps(
        {"mappings": [dict(zip(["column", "targets", "confidence", "reason"], r, strict=True)) for r in rows]}
    )


def test_parse_handles_missing_duplicate_clamped_and_unknown():
    c0, c1, c2 = FEED.columns[:3]
    text = reply(
        [
            (c0, ["sku"], 0.9, "code"),
            (c0, ["gtin"], 0.5, "again"),  # duplicate: first kept
            (c1, ["brand", "not-a-field"], 1.7, "  two\n lines "),  # unknown id dropped, confidence clamped
        ]
    )
    mapping, issues = parse_reply(text, FEED, SCHEMA, "ai-A", (c0, c1, c2))
    by = {m.column: m for m in mapping.columns}
    assert by[c0].targets == {"sku"} and by[c0].confidence == 0.9
    assert by[c1].targets == {"brand"} and by[c1].confidence == 1.0 and by[c1].reason == "two lines"
    assert by[c2].targets == frozenset() and by[c2].confidence == 0.0  # missing -> no match, confidence 0
    assert issues.missing == (c2,) and issues.duplicated == (c0,) and issues.clamped == 1


def test_parse_rejects_non_json():
    with pytest.raises(json.JSONDecodeError):
        parse_reply("not json", FEED, SCHEMA, "ai-A")
