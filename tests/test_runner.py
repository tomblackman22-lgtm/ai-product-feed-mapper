"""The paid-run machinery, driven by a fake client: no network, no key, no cost."""

import json
from types import SimpleNamespace as NS

import pytest

from feedmapper import ledger, runner
from feedmapper.evaluate import ColumnResult, confidence_analysis, dev_suppliers
from feedmapper.feeds import DEV_DIR
from feedmapper.gold import load_gold
from tests.test_config_ledger import settings_in

SUPPLIERS = dev_suppliers()
GOLD = {s["slug"]: load_gold(DEV_DIR / s["gold"]) for s in SUPPLIERS}


def perfect_reply(slug, columns, confidence=0.9):
    g = GOLD[slug]
    return json.dumps(
        {
            "mappings": [
                {"column": c, "targets": sorted(g[c].targets), "confidence": confidence, "reason": "fake"}
                for c in columns
            ]
        }
    )


def message(text, stop="end_turn"):
    usage = NS(input_tokens=1000, output_tokens=500, cache_creation_input_tokens=0, cache_read_input_tokens=200)
    return NS(model="claude-opus-5-5", stop_reason=stop, usage=usage, content=[NS(type="text", text=text)])


def columns_of(params):
    return params["output_config"]["format"]["schema"]["properties"]["mappings"]["items"]["properties"]["column"][
        "enum"
    ]


class FakeStream:
    def __init__(self, msg):
        self.msg = msg

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def get_final_message(self):
        return self.msg


class FakeBatches:
    def __init__(self, fail_first=()):
        self.created, self.fail = [], set(fail_first)
        self.polls = 0

    def create(self, requests):
        self.created.append(requests)
        return NS(id=f"batch_{len(self.created)}")

    def retrieve(self, bid):
        self.polls += 1
        status = "ended" if self.polls % 2 == 0 else "in_progress"
        return NS(processing_status=status, request_counts=NS(processing=1, succeeded=0))

    def results(self, bid):
        reqs = self.created[int(bid.split("_")[1]) - 1]
        for r in reqs:
            cid = r["custom_id"]
            if cid in self.fail:
                self.fail.discard(cid)
                yield NS(custom_id=cid, result=NS(type="errored"))
                continue
            slug = cid.rsplit("-r", 1)[0]
            msg = message(perfect_reply(slug, columns_of(r["params"])))
            yield NS(custom_id=cid, result=NS(type="succeeded", message=msg))


class FakeClient:
    def __init__(self, fail_first=()):
        self.calls = 0
        self.messages = NS(stream=self._stream, batches=FakeBatches(fail_first))

    def _stream(self, **params):
        self.calls += 1
        return FakeStream(message(perfect_reply(runner.TRIAL_SUPPLIER, columns_of(params))))


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "RESULTS_DIR", tmp_path / "eval")
    return settings_in(tmp_path)


def test_trial_scores_ten_columns_logs_cost_and_resumes(settings, tmp_path):
    client = FakeClient()
    r = runner.trial("B", settings, client=client)
    assert r["summary"]["overall"]["n"] == runner.TRIAL_COLUMNS
    assert r["summary"]["overall"]["rate"] == 1.0  # the fake answers with the gold sets
    assert (tmp_path / "eval" / "trial-B.json").exists()
    [entry] = ledger.entries(settings)
    assert entry["step"] == "trial B" and entry["batch"] is False and entry["calls"] == 1
    runner.trial("B", settings, client=client)  # second time: read from disk, no new call or charge
    assert client.calls == 1 and len(ledger.entries(settings)) == 1


def test_trial_refuses_when_budget_would_pass_the_cap(tmp_path, monkeypatch):
    monkeypatch.setattr(runner, "RESULTS_DIR", tmp_path / "eval")
    s = settings_in(tmp_path, **{"budget.cap_gbp": 0.0})
    with pytest.raises(ledger.BudgetExceeded):
        runner.trial("A", s, client=FakeClient())


def test_dev_run_batches_three_repeats_resubmits_failures_and_scores(settings, tmp_path):
    first = f"{SUPPLIERS[0]['slug']}-r2"
    client = FakeClient(fail_first=[first])
    out = runner.dev_run("A", settings, client=client, sleep=lambda s: None)
    assert out is None  # one reply errored, so the run is not complete
    assert len(client.messages.batches.created[0]) == len(SUPPLIERS) * runner.REPEATS
    out = runner.dev_run("A", settings, client=client, sleep=lambda s: None)
    assert [r["custom_id"] for r in client.messages.batches.created[1]] == [first]  # only the failure resent
    assert out["range"]["overall"] == {"min": 1.0, "max": 1.0, "runs": [1.0, 1.0, 1.0]}
    for r in (1, 2, 3):
        rep = json.loads((tmp_path / "eval" / f"dev-A-r{r}.json").read_text(encoding="utf-8"))
        assert rep["summary"]["overall"]["n"] == 423 and rep["params"]["variant"] == "A"
    entries = ledger.entries(settings)
    assert [e["calls"] for e in entries] == [23, 1] and all(e["batch"] for e in entries)
    calls = len(client.messages.batches.created)
    runner.dev_run("A", settings, client=client, sleep=lambda s: None)  # complete: nothing resubmitted
    assert len(client.messages.batches.created) == calls


def test_dev_run_no_wait_returns_after_submitting(settings):
    client = FakeClient()
    assert runner.dev_run("C", settings, client=client, wait=False) is None
    assert len(client.messages.batches.created) == 1


def test_batch_discount_halves_the_cost(tmp_path):
    s = settings_in(tmp_path)
    full = ledger.cost_gbp(s, s.model, 1_000_000, 100_000)
    assert ledger.cost_gbp(s, s.model, 1_000_000, 100_000, batch=True) == pytest.approx(full / 2)


def test_confidence_analysis_by_hand():
    confs = [0.9, 0.9, 0.9, 0.9, 0.8, 0.8, 0.7, 0.7, 0.3, 0.2]
    rs = [ColumnResult("f", str(i), (), (), (), i < 8, False, (), "", c, "") for i, c in enumerate(confs)]
    a = confidence_analysis(rs)
    # Above 0.35 sit the eight right answers: 100% correct on 80% of columns (H2).
    assert a["h2_lowest_threshold_at_95pct"] == 0.35 and a["h2_coverage_at_that_threshold"] == 0.8
    # Sending the two below to a person gives 100% with 20% checked (H3).
    assert a["h3_least_review_for_99pct"] == 0.2
    at = {c["threshold"]: c for c in a["curve"]}
    assert at[0.0]["accuracy_after_review"] == 0.8 and at[0.0]["reviewed_share"] == 0.0
