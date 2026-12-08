"""Preflight with a fake client: no network, no key, no cost."""

from types import SimpleNamespace

import pytest

from feedmapper import ledger, preflight
from tests.test_config_ledger import settings_in


class FakeClient:
    def __init__(self):
        self.messages = self
        self.kwargs = None

    def create(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(
            model=kwargs["model"],
            stop_reason="end_turn",
            content=[SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text="ready")],
            usage=SimpleNamespace(
                input_tokens=20, output_tokens=30, cache_creation_input_tokens=None, cache_read_input_tokens=None
            ),
        )


def test_preflight_reports_model_cost_and_logs(tmp_path):
    s = settings_in(tmp_path)
    fake = FakeClient()
    r = preflight.run(s, client=fake)
    assert r["ok"] and r["model"] == s.model and r["reply"] == "ready"
    assert fake.kwargs["model"] == s.model
    assert r["cost_gbp"] == pytest.approx((20 * 4 + 30 * 20) / 1e6 * 0.8)
    assert ledger.entries(s)[0]["step"] == "preflight"


def test_preflight_respects_cap(tmp_path):
    s = settings_in(tmp_path, **{"budget.cap_gbp": 0.0})
    with pytest.raises(ledger.BudgetExceeded):
        preflight.run(s, client=FakeClient())


def test_preflight_without_key_explains(tmp_path, monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with pytest.raises(SystemExit, match="ANTHROPIC_API_KEY"):
        preflight.run(settings_in(tmp_path))
