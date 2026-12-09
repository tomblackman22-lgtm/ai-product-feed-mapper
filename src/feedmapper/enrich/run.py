"""Paid enrichment runs: the 10-product trial and the full runs, with scoring and cost logging.

Resumable: each product's result is saved the moment its loop ends, and running a command again
only pays for products not yet done. Before each product, the ledger is checked against the cap
using a generous per-product upper bound; past it, the run stops and asks.
"""

from __future__ import annotations

import json
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from feedmapper import ledger
from feedmapper.config import Settings
from feedmapper.enrich.agent import MAX_CALLS, VARIANT, request_params, run_agent, user_message
from feedmapper.enrich.paths import ENRICH_DIR
from feedmapper.enrich.score import score_all
from feedmapper.enrich.tools import SyntheticWeb
from feedmapper.evaluate import RESULTS_DIR
from feedmapper.runstore import RunStore
from feedmapper.schema import TargetSchema, load_target_schema

TRIAL_PRODUCTS = 10
REPEATS = 3
WORKERS = 4

# Estimate assumptions, deliberately generous. A typical research loop: 8 calls, each adding about
# 1,200 tokens of tool results, 2,000 output tokens per call (thinking included), cache reads for
# the earlier turns. The upper bound used by the budget check: every call allowed, 3,000 out each.
CHARS_PER_TOKEN = 3.0
TYPICAL_CALLS = {"R": 8, "K": 8, "N": 1}
GROWTH_TOKENS = 1200
OUT_TYPICAL, OUT_UPPER = 2000, 3000


def load_records(data_dir: Path = ENRICH_DIR) -> list[dict]:
    return [json.loads(x) for x in (data_dir / "records.jsonl").read_text(encoding="utf-8").splitlines() if x]


def _loop_cost(settings: Settings, base_tokens: int, calls: int, out_tokens: int) -> float:
    total = 0.0
    for k in range(calls):
        context = base_tokens + k * (GROWTH_TOKENS + out_tokens)
        fresh = base_tokens if k == 0 else GROWTH_TOKENS + out_tokens
        total += ledger.cost_gbp(
            settings,
            settings.enrich_model,
            input_tokens=0,
            output_tokens=out_tokens,
            cache_write_tokens=fresh,
            cache_read_tokens=context - fresh,
        )
    return total


def base_tokens(variant: str, record: dict, schema: TargetSchema, settings: Settings) -> int:
    p = request_params(
        VARIANT[variant],
        record,
        [{"role": "user", "content": user_message(record, schema)}],
        model=settings.enrich_model,
        effort=settings.enrich_effort,
    )
    chars = len(p["system"]) + len(json.dumps(p["tools"])) + len(p["messages"][0]["content"])
    return int(chars / CHARS_PER_TOKEN)


def per_product(settings: Settings, variant: str, record: dict, schema: TargetSchema) -> tuple[float, float]:
    """(typical, upper bound) cost in GBP of one product's loop."""
    b = base_tokens(variant, record, schema, settings)
    typical = _loop_cost(settings, b, TYPICAL_CALLS[variant], OUT_TYPICAL)
    upper = _loop_cost(settings, b, MAX_CALLS if VARIANT[variant].research else 3, OUT_UPPER)
    return typical, upper


def estimate(settings: Settings, data_dir: Path = ENRICH_DIR) -> dict[str, tuple[float, float]]:
    schema = load_target_schema()
    recs = load_records(data_dir)
    out = {}
    for v in VARIANT:
        each = [per_product(settings, v, r, schema) for r in recs]
        trial = each[:TRIAL_PRODUCTS]
        out[f"trial {v} ({len(trial)} products)"] = (sum(t for t, _ in trial), sum(u for _, u in trial))
        out[f"run {v} ({len(recs)} x {REPEATS})"] = (
            REPEATS * sum(t for t, _ in each),
            REPEATS * sum(u for _, u in each),
        )
    return out


def run_enrich(
    run: str,
    variant: str,
    settings: Settings,
    client: Any,
    *,
    repeats: int = 1,
    products: int | None = None,
    data_dir: Path = ENRICH_DIR,
    runs_dir: Path | None = None,
    workers: int = WORKERS,
) -> dict[str, dict]:
    """Run the agent on each record (and repeat), saving each result. Returns every result by key."""
    schema = load_target_schema()
    recs = load_records(data_dir)[:products]
    web = SyntheticWeb(data_dir / "web" / "pages.jsonl") if VARIANT[variant].research else None
    store = RunStore(runs_dir or settings.runs, f"enrich-{run}-{variant}")
    lock = threading.Lock()
    jobs = [(r, k) for k in range(1, repeats + 1) for r in recs]

    def key(rec: dict, k: int) -> str:
        return f"{rec['id']}-r{k}"

    def work(job: tuple[dict, int]) -> None:
        rec, k = job
        if store.done(key(rec, k)):
            return
        _, upper = per_product(settings, variant, rec, schema)
        with lock:
            ledger.ensure_budget(settings, upper)
        res = run_agent(
            client, VARIANT[variant], rec, schema, web, model=settings.enrich_model, effort=settings.enrich_effort
        )
        with lock:
            if res.calls:
                total = {u: sum(c["usage"][u] for c in res.calls) for u in res.calls[0]["usage"]}
                ledger.record(
                    settings, step=f"enrich {run} {variant}", model=res.calls[0]["model"], calls=len(res.calls), **total
                )
            store.put(key(rec, k), res.to_dict())
            print(f"  {key(rec, k)}: {res.status}, {len(res.calls)} calls, {len(res.tool_calls)} tool uses")

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        list(pool.map(work, jobs))  # list() re-raises the first failure, e.g. BudgetExceeded
    return {key(r, k): store.get(key(r, k)) for r, k in jobs if store.done(key(r, k))}


def score_run(
    run: str,
    variant: str,
    results: dict[str, dict],
    repeats: int,
    data_dir: Path = ENRICH_DIR,
    out_dir: Path | None = None,
) -> dict:
    """Score each repeat and write results/eval/enrich-<run>-<variant>.json."""
    reports = []
    for k in range(1, repeats + 1):
        answers = {v["record"]: v["answer"] for key, v in results.items() if key.endswith(f"-r{k}") and v.get("answer")}
        mine = [v for key, v in results.items() if key.endswith(f"-r{k}")]
        _, summary = score_all(answers, data_dir, only={v["record"] for v in mine})
        summary["run"] = {
            "products": len(mine),
            "submitted": sum(v["status"] == "submitted" for v in mine),
            "model_calls": sum(len(v["calls"]) for v in mine),
            "tool_uses": sum(len(v["tool_calls"]) for v in mine),
        }
        reports.append(summary)
    report = {"run": run, "variant": variant, "repeats": reports}
    out = (out_dir or RESULTS_DIR) / f"enrich-{run}-{variant}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return report
