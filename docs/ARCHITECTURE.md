# Architecture

One Python package, `feedmapper`, with one command line (`uv run feedmapper <command>`). Every step
writes files, and the next step reads them. Committed results can therefore be re-scored, re-published
and re-reported without calling a model again.

```mermaid
flowchart TD
    subgraph data [Synthetic data, from a seed]
        W[feedmapper world] --> R[records.jsonl<br/>damaged supplier records]
        W --> P[web/pages.jsonl<br/>synthetic web]
        W --> O[offers.jsonl<br/>price, stock, SKU]
        W --> T[truth/truth.json<br/>scoring only]
    end
    R --> AG[enrich agent<br/>search + fetch + submit]
    P --> AG
    AG --> RUNS[results/runs/enrich-*<br/>one file per product and repeat]
    RUNS --> SC[enrich score]
    T --> SC
    SC --> EV[results/eval/enrich-*.json]
    RUNS --> PUB[feedmapper publish]
    O --> PUB
    PUB --> OUT[results/outputs<br/>3 platform files + review queue]
    PUB --> PJ[results/eval/publish.json]
    T --> PJ
    EV --> REP[feedmapper report<br/>docs figures]
    PJ --> REP
    EV --> SITE[feedmapper site<br/>docs/index.html]
    OUT --> SITE
    LIVE[feedmapper live<br/>real products, real web] --> LR[results/live]
    LR --> SITE
```

## Modules

| Module | What it does |
|---|---|
| `schema.py` | Loads the target schema: schema.org core fields plus Shopify taxonomy categories and attribute value lists. |
| `enrich/world.py` | Builds the synthetic world from one seed: products, a manufacturer page for most and retailer pages with omissions and errors, look-alike products, damaged records, the supplier offers file and the truth. |
| `enrich/tools.py` | The agent's `search` and `fetch` over the synthetic web. It cannot reach the truth, and a test checks that. |
| `enrich/agent.py` | The agent loop and its variants: R (research), N (no research, the baseline) and K (research, keeping given values it cannot confirm). |
| `enrich/run.py` | Paid trial and full runs: resumable, budget-checked, every charge logged. |
| `enrich/score.py` | Scores answers against the truth: fill, correction, harm, look-alike values, citations, confidence. |
| `enrich/live.py` | The same agent on real products, using the API's server-side web search and fetch. |
| `publish/prepare.py` | Turns one run into publishable values and a review queue. It never reads the truth, and a test checks that. |
| `publish/formats.py` | Writes the Shopify, WooCommerce and Google Merchant files, and validates each against its documented rules. |
| `publish/__init__.py` | `publish()`: writes the files and the queue, runs the validators, and measures the published values against the truth. |
| `site.py` | Builds the static demo page from results. |
| `report.py` | Fills the `<!-- auto:... -->` blocks in the documents from results. |
| `ledger.py` | The cost ledger and the spend cap. |
| `generator/`, `mappers/`, `evaluate.py`, `runner.py`, `heldout.py` | The original column-mapping project (Phases 1 to 4): the synthetic supplier feeds, the baseline and AI mappers, and their scoring. |

## Rules the code enforces

- **No answer leaks.** Only the scoring code and `publish.measure` read the truth. Tests parse the
  agent, tools and publishing modules and fail if any of them touches it.
- **Every figure traces to a file.** `report.py` renders each figure in the documents from `results/`.
  Tests fail if a document is stale or has a figure typed outside a generated block.
- **Rebuilds are exact.** The world, the platform files and the demo page are rebuilt byte for byte
  from committed inputs, and tests compare them with the committed copies.
- **Spend is capped.** Before any paid call, the ledger's total plus a generous upper bound for the
  step is checked against the cap in `config/settings.yaml`. Every charge goes to
  `results/costs.jsonl` and `docs/COSTS.md`.
- **Tests are offline.** No test calls the network or the API; the agent is tested with a fake client.

## Commands

| Command | Paid? | What it does |
|---|---|---|
| `feedmapper world` | No | Writes the synthetic web, records, offers and truth (`data/enrich/`). |
| `feedmapper enrich estimate` | No | Cost estimate for the trial and the full runs. |
| `feedmapper enrich trial\|run R\|N\|K` | Yes | Trial on 10 products, or the full 40 × 3 runs, then scores them. |
| `feedmapper publish` | No | Platform files and review queue from the recorded K run; applies `data/review/decisions.csv`. |
| `feedmapper live estimate\|run` | Run is paid | The real-product demo; runs only once `config/live_products.yaml` is approved. |
| `feedmapper site` | No | Rebuilds `docs/index.html`. |
| `feedmapper report` | No | Rebuilds the figures in the documents. |
| `feedmapper generate\|evaluate\|estimate\|trial\|run\|heldout` | Trial and run are paid | The original column-mapping work. |
