import ast
import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
import yaml

from feedmapper import ledger
from feedmapper.config import ROOT, ConfigError, load_settings
from feedmapper.runstore import RunStore

BASE = yaml.safe_load((ROOT / "config" / "settings.yaml").read_text())


def settings_in(tmp_path: Path, **changes):
    d = json.loads(json.dumps(BASE))
    for path, value in changes.items():
        node = d
        *parents, last = path.split(".")
        for p in parents:
            node = node[p]
        if value is None:
            node.pop(last)
        else:
            node[last] = value
    p = tmp_path / "settings.yaml"
    p.write_text(yaml.safe_dump(d))
    return load_settings(p, root=tmp_path)


def test_repo_settings_load():
    s = load_settings()
    assert s.model in s.pricing and s.cap_gbp == 15.0


@pytest.mark.parametrize(
    "change, match",
    [
        ({"model.name": "claude-unknown"}, "no price"),
        ({"model.effort": "extreme"}, "effort"),
        ({"budget": None}, "missing"),
        ({"gbp_per_usd": "lots"}, "malformed"),
    ],
)
def test_bad_settings_fail_loudly(tmp_path, change, match):
    with pytest.raises(ConfigError, match=match):
        settings_in(tmp_path, **change)


def test_cost_arithmetic(tmp_path):
    s = settings_in(tmp_path)  # opus 5.5: $4 in, $20 out; £0.80 per $
    # 1M input + 100k output = $4 + $2 = $6 = £4.80
    assert ledger.cost_gbp(s, "claude-opus-5-5", 1_000_000, 100_000) == pytest.approx(4.80)
    # cache: 1M written at 1.25x ($5) + 1M read at 0.1x ($0.40) = $5.40 = £4.32
    assert ledger.cost_gbp(s, "claude-opus-5-5", 0, 0, 1_000_000, 1_000_000) == pytest.approx(4.32)


def test_ledger_records_running_total_and_doc(tmp_path):
    s = settings_in(tmp_path)
    when = datetime(2026, 12, 8, tzinfo=UTC)
    ledger.record(s, step="a", model="claude-opus-5-5", input_tokens=1000, output_tokens=1000, now=when)
    ledger.record(s, step="b", model="claude-opus-5-5", input_tokens=1000, output_tokens=1000, now=when)
    assert ledger.total_gbp(s) == pytest.approx(2 * (1000 * 4 + 1000 * 20) / 1e6 * 0.8)
    doc = s.costs_doc.read_text()
    assert "| 2026-12-08 | b |" in doc and "Running total" in doc


def test_budget_cap_refuses(tmp_path):
    s = settings_in(tmp_path, **{"budget.cap_gbp": 0.01})
    ledger.ensure_budget(s, 0.005)
    with pytest.raises(ledger.BudgetExceeded):
        ledger.ensure_budget(s, 0.02)


def test_runstore_resumes_without_repeating_work(tmp_path):
    calls = []

    def work(k):
        calls.append(k)
        if k == "b" and calls.count("b") == 1:
            raise RuntimeError("simulated failure part-way")
        return {"k": k}

    store = RunStore(tmp_path, "run1")
    with pytest.raises(RuntimeError):
        store.run(["a", "b", "c"], work)
    assert store.done("a") and not store.done("b")
    out = store.run(["a", "b", "c"], work)
    assert out == {"a": {"k": "a"}, "b": {"k": "b"}, "c": {"k": "c"}}
    assert calls == ["a", "b", "b", "c"]  # "a" was not paid for twice


def test_costs_doc_is_utf8_with_lf(tmp_path):
    # Windows defaults to cp1252 and CRLF; the preflight run on 9 Dec 2026 wrote "£" as an
    # invalid byte. The doc must be the same bytes on every platform.
    s = settings_in(tmp_path)
    ledger.record(s, step="preflight", model=s.model, input_tokens=18, output_tokens=4)
    raw = s.costs_doc.read_bytes()
    assert "£".encode() in raw and b"\r\n" not in raw
    raw.decode("utf-8")


def test_text_io_names_its_encoding():
    # Catches a new read_text/write_text/open call that relies on the platform default.
    for path in (ROOT / "src").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr in {"read_text", "write_text", "open"}
            ):
                keywords = {k.arg for k in node.keywords}
                assert "encoding" in keywords, f"{path.name}:{node.lineno} has no encoding="
