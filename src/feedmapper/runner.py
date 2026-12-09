"""Paid runs of the AI mapper: the trial, the batched development runs, scoring and cost logging.

Everything is resumable. Every reply is saved under results/runs/ as soon as it is collected, the
batch id is saved before waiting, and running a command again only pays for what is missing.
"""

from __future__ import annotations

import json
import os
import time
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import Any

from feedmapper import ledger
from feedmapper.config import Settings
from feedmapper.evaluate import (
    RESULTS_DIR,
    ColumnResult,
    dev_suppliers,
    fingerprint,
    score_feed,
    summarise,
)
from feedmapper.feeds import DEV_DIR, Feed, load_feed
from feedmapper.gold import load_gold
from feedmapper.mappers.ai import VARIANT, parse_reply, prompt_fingerprint, request_params
from feedmapper.runstore import RunStore
from feedmapper.schema import TargetSchema, load_target_schema

REPEATS = 3
MAX_TOKENS = 32000
TRIAL_COLUMNS = 10
TRIAL_SUPPLIER = "s01-alder"
POLL_SECONDS = 60
NL = chr(10)

# Rough token estimate for the budget check: characters per token, and output per column plus a
# thinking allowance per call. Deliberately generous, so the check errs towards stopping.
CHARS_PER_TOKEN = 3.0
OUTPUT_TOKENS_PER_COLUMN = 80
THINKING_TOKENS_PER_CALL = 8000


def make_client() -> Any:
    import anthropic

    if not os.environ.get("ANTHROPIC_API_KEY"):
        raise SystemExit(
            "ANTHROPIC_API_KEY is not set in this process. Run this in your own PowerShell window "
            "(see docs/DECISIONS.md, E4)."
        )
    return anthropic.Anthropic()


def trial_columns(feed: Feed) -> tuple[str, ...]:
    """Ten columns spread evenly through the feed, so the trial is not all core fields."""
    step = max(1, len(feed.columns) // TRIAL_COLUMNS)
    return feed.columns[::step][:TRIAL_COLUMNS]


def estimate_all(settings: Settings, data_dir: Path = DEV_DIR) -> dict[str, float]:
    """Upper-bound estimates for the trial and the three development runs, before any is made."""
    schema = load_target_schema()
    sups = dev_suppliers(data_dir)
    feeds = [load_feed(data_dir / s["feed"]) for s in sups]
    trial_feed = load_feed(data_dir / next(s["feed"] for s in sups if s["slug"] == TRIAL_SUPPLIER))
    out = {}
    for k, v in VARIANT.items():
        tp = request_params(
            trial_feed,
            schema,
            v,
            model=settings.model,
            effort=settings.effort,
            max_tokens=MAX_TOKENS,
            columns=trial_columns(trial_feed),
        )
        out[f"trial {k}"] = estimate_gbp(settings, [tp], batch=False)
        ps = [
            request_params(f, schema, v, model=settings.model, effort=settings.effort, max_tokens=MAX_TOKENS)
            for f in feeds
        ]
        out[f"dev run {k} (x{REPEATS})"] = estimate_gbp(settings, ps * REPEATS, batch=True)
    return out


def estimate_gbp(settings: Settings, params: list[dict], batch: bool) -> float:
    """An upper-bound cost estimate for a list of requests, ignoring any prompt-cache saving."""
    total = 0.0
    for p in params:
        chars = sum(len(b["text"]) for b in p["system"]) + sum(len(m["content"]) for m in p["messages"])
        chars += len(json.dumps(p["output_config"]["format"]["schema"]))
        item = p["output_config"]["format"]["schema"]["properties"]["mappings"]["items"]
        n_cols = len(item["properties"]["column"]["enum"])
        tokens_in = int(chars / CHARS_PER_TOKEN)
        tokens_out = n_cols * OUTPUT_TOKENS_PER_COLUMN + THINKING_TOKENS_PER_CALL
        total += ledger.cost_gbp(settings, settings.model, tokens_in, tokens_out, batch=batch)
    return total


def usage_dict(u: Any) -> dict[str, int]:
    return {
        "input_tokens": u.input_tokens,
        "output_tokens": u.output_tokens,
        "cache_write_tokens": u.cache_creation_input_tokens or 0,
        "cache_read_tokens": u.cache_read_input_tokens or 0,
    }


def message_record(msg: Any) -> dict:
    text = next((b.text for b in msg.content if getattr(b, "type", "") == "text"), "")
    return {"model": msg.model, "stop_reason": msg.stop_reason, "text": text, "usage": usage_dict(msg.usage)}


def record_cost(settings: Settings, step: str, records: list[dict], batch: bool) -> None:
    if not records:
        return
    total = {k: sum(r["usage"][k] for r in records) for k in records[0]["usage"]}
    ledger.record(settings, step=step, model=records[0]["model"], calls=len(records), batch=batch, **total)


def score_items(
    variant: str,
    items: dict[str, dict],
    feeds: dict[str, Feed],
    schema: TargetSchema,
    gold_for: Callable[[str], dict],
    columns: dict[str, tuple[str, ...]] | None = None,
) -> tuple[list[ColumnResult], dict]:
    results: list[ColumnResult] = []
    issues = {"missing": 0, "duplicated": 0, "clamped": 0, "unusable_replies": 0}
    for slug, rec in items.items():
        feed = feeds[slug]
        cols = (columns or {}).get(slug)
        if rec["stop_reason"] != "end_turn":
            raise ValueError(f"{slug}: reply stopped with {rec['stop_reason']}; it should have been retried")
        mapping, iss = parse_reply(rec["text"], feed, schema, f"ai-{variant}", cols)
        issues["missing"] += len(iss.missing)
        issues["duplicated"] += len(iss.duplicated)
        issues["clamped"] += iss.clamped
        gold = gold_for(slug)
        if cols:
            gold = {c: gold[c] for c in cols}
        results += score_feed(mapping, gold)
    return results, issues


def write_report(name: str, report: dict, out_dir: Path | None = None) -> Path:
    out = (out_dir or RESULTS_DIR) / f"{name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    return out


def base_report(run: str, variant: str, settings: Settings, schema: TargetSchema, data_dir: Path) -> dict:
    manifest = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))
    return {
        "run": run,
        "mapper": f"ai-{variant}",
        "params": {
            "variant": variant,
            "model": settings.model,
            "effort": settings.effort,
            "max_tokens": MAX_TOKENS,
            "prompt_sha256_16": prompt_fingerprint(schema)[variant],
        },
        "data": {
            "dir": data_dir.name,
            "seed": manifest["seed"],
            "generator_version": manifest["generator_version"],
            "fingerprint": fingerprint(data_dir),
        },
    }


# ---------------------------------------------------------------- trial (standard calls, ~10 columns)


def trial(variant: str, settings: Settings, client: Any | None = None, data_dir: Path = DEV_DIR) -> dict:
    """One standard (non-batch) call on ten columns of one tuning feed, then a line per column."""
    v = VARIANT[variant]
    schema = load_target_schema()
    sup = next(s for s in dev_suppliers(data_dir) if s["slug"] == TRIAL_SUPPLIER)
    feed = load_feed(data_dir / sup["feed"])
    cols = trial_columns(feed)
    params = request_params(
        feed, schema, v, model=settings.model, effort=settings.effort, max_tokens=MAX_TOKENS, columns=cols
    )
    store = RunStore(settings.runs, f"trial-{variant}")
    if not store.done(feed.name):
        ledger.ensure_budget(settings, estimate_gbp(settings, [params], batch=False))
        client = client or make_client()
        with client.messages.stream(**params) as stream:
            rec = message_record(stream.get_final_message())
        record_cost(settings, f"trial {variant}", [rec], batch=False)
        if rec["stop_reason"] != "end_turn":
            fail = store.dir.parent / "failed.json"
            fail.write_text(json.dumps(rec, indent=1) + NL, encoding="utf-8", newline=NL)
            raise SystemExit(f"trial {variant}: reply stopped with {rec['stop_reason']}; saved to {fail}")
        store.put(feed.name, rec)
    rec = store.get(feed.name)
    results, issues = score_items(
        variant,
        {feed.name: rec},
        {feed.name: feed},
        schema,
        lambda s: load_gold(data_dir / sup["gold"]),
        {feed.name: cols},
    )
    report = base_report(f"trial-{variant}", variant, settings, schema, data_dir)
    report |= {
        "trial": {"supplier": feed.name, "columns": list(cols)},
        "usage": rec["usage"],
        "issues": issues,
        "summary": summarise(results, {feed.name: sup["split"]}),
        "columns": [asdict(r) for r in results],
    }
    write_report(f"trial-{variant}", report)
    return report


# ---------------------------------------------------------------- development runs (batch, x3)


def run_key(slug: str, repeat: int) -> str:
    return f"{slug}-r{repeat}"


def dev_run(
    variant: str,
    settings: Settings,
    client: Any | None = None,
    data_dir: Path = DEV_DIR,
    wait: bool = True,
    sleep: Callable[[float], None] = time.sleep,
) -> dict | None:
    """Submit every development feed three times in one batch, wait, collect, score.

    Safe to run again at any point: it resumes the saved batch, and only resubmits replies that are
    missing or unusable (errored, expired, refused or cut off)."""
    v = VARIANT[variant]
    schema = load_target_schema()
    suppliers = dev_suppliers(data_dir)
    feeds = {s["slug"]: load_feed(data_dir / s["feed"]) for s in suppliers}
    store = RunStore(settings.runs, f"dev-{variant}")
    state_path = store.dir.parent / "batches.json"
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {"batches": []}

    def params_for(key: str) -> dict:
        slug = key.rsplit("-r", 1)[0]
        return request_params(
            feeds[slug], schema, v, model=settings.model, effort=settings.effort, max_tokens=MAX_TOKENS
        )

    keys = [run_key(s["slug"], r) for r in range(1, REPEATS + 1) for s in suppliers]

    pending = [b for b in state["batches"] if not b.get("collected")]
    if not pending:
        todo = [k for k in keys if not store.done(k)]
        if todo:
            from anthropic.types.message_create_params import MessageCreateParamsNonStreaming
            from anthropic.types.messages.batch_create_params import Request

            ledger.ensure_budget(settings, estimate_gbp(settings, [params_for(k) for k in todo], batch=True))
            client = client or make_client()
            batch = client.messages.batches.create(
                requests=[Request(custom_id=k, params=MessageCreateParamsNonStreaming(**params_for(k))) for k in todo]
            )
            state["batches"].append({"id": batch.id, "keys": todo, "collected": False})
            state_path.write_text(json.dumps(state, indent=1) + "\n", encoding="utf-8", newline="\n")
            print(f"dev-{variant}: submitted batch {batch.id} with {len(todo)} requests")
            pending = [state["batches"][-1]]

    for b in pending:
        client = client or make_client()
        while True:
            status = client.messages.batches.retrieve(b["id"])
            if status.processing_status == "ended":
                break
            if not wait:
                print(f"dev-{variant}: batch {b['id']} is {status.processing_status}; run again later")
                return None
            c = status.request_counts
            print(f"dev-{variant}: waiting; {c.processing} processing, {c.succeeded} done")
            sleep(POLL_SECONDS)
        billed, failed = [], []
        for res in client.messages.batches.results(b["id"]):
            if res.result.type != "succeeded":
                failed.append(f"{res.custom_id}: {res.result.type}")
                continue
            rec = message_record(res.result.message)
            billed.append(rec)
            if rec["stop_reason"] == "end_turn":
                store.put(res.custom_id, rec)
            else:
                failed.append(f"{res.custom_id}: stopped with {rec['stop_reason']}")
                fail_dir = store.dir.parent / "failed"
                fail_dir.mkdir(exist_ok=True)
                (fail_dir / f"{res.custom_id}.json").write_text(
                    json.dumps(rec, indent=1) + "\n", encoding="utf-8", newline="\n"
                )
        record_cost(settings, f"dev run {variant}", billed, batch=True)
        b["collected"] = True
        b["failed"] = failed
        state_path.write_text(json.dumps(state, indent=1) + "\n", encoding="utf-8", newline="\n")
        if failed:
            print(f"dev-{variant}: {len(failed)} replies unusable and will be resubmitted: {failed}")

    if any(not store.done(k) for k in keys):
        print(f"dev-{variant}: some replies are missing; run the same command again to resubmit them")
        return None
    return score_dev_run(variant, settings, store, feeds, schema, suppliers, data_dir)


def score_dev_run(
    variant: str,
    settings: Settings,
    store: RunStore,
    feeds: dict[str, Feed],
    schema: TargetSchema,
    suppliers: list[dict],
    data_dir: Path,
) -> dict:
    golds = {s["slug"]: load_gold(data_dir / s["gold"]) for s in suppliers}
    splits = {s["slug"]: s["split"] for s in suppliers}
    repeats = []
    for r in range(1, REPEATS + 1):
        items = {s["slug"]: store.get(run_key(s["slug"], r)) for s in suppliers}
        results, issues = score_items(variant, items, feeds, schema, golds.__getitem__)
        usage = {k: sum(i["usage"][k] for i in items.values()) for k in next(iter(items.values()))["usage"]}
        report = base_report(f"dev-{variant}-r{r}", variant, settings, schema, data_dir)
        report |= {
            "repeat": r,
            "usage": usage,
            "issues": issues,
            "summary": summarise(results, splits),
            "columns": [asdict(x) for x in results],
        }
        write_report(f"dev-{variant}-r{r}", report)
        repeats.append(report)
    combined = base_report(f"dev-{variant}", variant, settings, schema, data_dir)
    combined |= {"repeats": [f"dev-{variant}-r{r}.json" for r in range(1, REPEATS + 1)], "range": ranges(repeats)}
    write_report(f"dev-{variant}", combined)
    return combined


def ranges(reports: list[dict]) -> dict:
    """Min and max over the repeats for the headline rates."""

    def span(get: Callable[[dict], float | None]) -> dict:
        vals = [get(r["summary"]) for r in reports]
        vals = [v for v in vals if v is not None]
        return {"min": min(vals), "max": max(vals), "runs": vals} if vals else {"min": None, "max": None, "runs": []}

    out = {
        "overall": span(lambda s: s["overall"]["rate"]),
        "tune": span(lambda s: s["by_split"]["tune"]["rate"]),
        "check": span(lambda s: s["by_split"]["check"]["rate"]),
        "no_match_precision": span(lambda s: s["no_match"]["precision"]["rate"]),
        "no_match_recall": span(lambda s: s["no_match"]["recall"]["rate"]),
        "h2_coverage": span(lambda s: s["confidence"]["h2_coverage_at_that_threshold"]),
        "h3_review_share": span(lambda s: s["confidence"]["h3_least_review_for_99pct"]),
    }
    out["by_mess"] = {k: span(lambda s, k=k: s["by_mess"][k]["rate"]) for k in reports[0]["summary"]["by_mess"]}
    return out
