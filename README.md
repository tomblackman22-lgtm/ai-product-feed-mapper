# AI Product Feed Mapper

An AI agent that researches each product a supplier sends, fills in missing details and corrects
wrong ones, cites a page for each value, sends anything it is unsure of to a person, and writes the
result as Shopify, WooCommerce and Google Merchant import files.

**The problem.** Supplier product data arrives incomplete and partly wrong: no barcode, a weight in
the wrong unit, the wrong pad compound. Every gap or error has to be found and fixed by hand before a
product can be listed, and every marketplace wants the data in its own layout. This project measures
how much of that work a low-cost model can do on its own, and how safely: how often it fills a gap
correctly, how often it damages a value that was already right, and whether its confidence is good
enough to decide what a person must check.

**All product data here is synthetic,** apart from a small, clearly labelled live demo on five real
products.

## Results

The research agent (variant K: research, keeping given values it cannot confirm) on 40 synthetic
products, three full runs. Targets were set before any run.

<!-- auto:enrich-hypotheses -->
| Target | Test | Research (R), three runs | Research keeping unconfirmed values (K), three runs |
|---|---|---|---|
| E1 | At confidence 0.75 or more: at least 95% of values right, and at least 80% of missing values filled | 100.0% right, 86.4%–88.7% of missing values filled: **Met** | 100.0% right, 81.4%–86.4% of missing values filled: **Met** |
| E2 | Harm at or below 1% | 4.1%–4.7% (upper 95% bound up to 8.9%): **Not met** | 1.2%–1.7% (upper 95% bound up to 5.0%): **Not met** |
| E3 | Look-alike values at or below 2% | 0.0% (upper 95% bound up to 1.9%): **Met** | 0.0% (upper 95% bound up to 1.8%): **Met** |
| E4 | At least 20 points more missing values filled correctly than with no research | 84.3–87.0 points more: **Met** | 85.4–86.5 points more: **Met** |
<!-- /auto:enrich-hypotheses -->

**Verdict:** the agent fills and corrects well, and it avoided look-alike products. It still damages
more correct values than the target allows. Almost all of that damage is blanking a correct value it
could not confirm, which goes to a person rather than out wrong. Variant R is the first research agent;
K is R plus one rule, and it cut the damage by about two thirds (see docs/EVALUATION.md, section 8).

Published to the three platforms, from one run of K:

<!-- auto:publish-summary -->
Source: `enrich-run-K`, run 1; review threshold 0.75.

| Measure | Result |
|---|---|
| Published values that are right | 355/355 (100.0%; lower 95% bound 98.9%) |
| Wanted values published | 355/416 (85.3%) |
| Values sent to a person | 61 |
| Of those, the agent's proposal was right | 43 |
| Products put in the right category | 40/40 (100.0%) |
| Review decisions applied | 0 |
<!-- /auto:publish-summary -->

**Earlier work: column mapping.** The project started as an AI column mapper (supplier columns →
schema fields) and was switched to research and enrichment part-way through (decision D24). The mapper's
results are on development data only: the held-out test was not finished.

<!-- auto:dev-hypotheses -->
| Hypothesis | Test | Development result (frozen mapper C, three runs) |
|---|---|---|
| H1 | At least 20 points above the baseline | 47.0–47.5 points above (97.9%–98.4% against 50.8%) |
| H2 | At confidence 0.75 or more: at least 95% correct, covering at least 60% of columns | 100.0% correct, covering 87.7%–88.4% |
| H3 | Columns below 0.75 checked by a person: at least 99% correct, with under 40% checked | 100.0% correct, with 11.6%–12.3% checked |
<!-- /auto:dev-hypotheses -->

<!-- auto:spend -->
Spend so far: £2.63 of the £15 cap, over 402 logged steps.
<!-- /auto:spend -->

## Demo

[![The demo page: each value with its confidence, source and outcome](docs/screenshot.jpg)](https://tomblackman22-lgtm.github.io/ai-product-feed-mapper/)

**Demo: <https://tomblackman22-lgtm.github.io/ai-product-feed-mapper/>** (also `docs/index.html`,
which opens offline). It follows one synthetic product from the supplier's record through the agent's
searches, each value with its confidence and source, the review queue and the three platform files. It
also shows the live demo on five real products. It uses recorded results only and makes no model calls.

## How it works

```mermaid
flowchart LR
    A[Supplier record<br/>some details missing or wrong] --> B[Research agent<br/>search and read pages]
    B --> C[Each value with<br/>confidence and source]
    C -->|confident and valid| D[Publish]
    C -->|unsure, invalid or not found| E[Review queue]
    E -->|accept, reject or replace| D
    D --> F[Shopify CSV]
    D --> G[WooCommerce CSV]
    D --> H[Google Merchant feed]
```

1. A supplier record arrives with the product's name, brand and category and whatever details the
   supplier sent.
2. The agent (Claude, `claude-haiku-5-5`) searches the web, reads pages and returns every wanted
   field with a value, a confidence and the page that states it.
3. Values at or above the review threshold that are also valid (a real unit, a barcode with a
   correct check digit, a value the taxonomy lists) are published. Everything else is queued with
   the reason.
4. A person accepts, rejects or replaces queued values in one CSV, and the next publish applies them.
5. Plain code writes each platform's import file and checks it against that platform's documented
   rules.

More: docs/ARCHITECTURE.md.

## What it gets wrong

Every value variant K got wrong in any of its three full runs. None of them would have been
published: each was blank or below the review threshold.

<!-- auto:enrich-errors -->
| Product | Field | What went wrong | Runs | Confidence | Would it be published? |
|---|---|---|---|---|---|
| Corvane Clipper Elite Pedals | `weight` | wrong value kept | K1 K2 K3 | 0.30 | no |
| Skerrow Cradle Comp Saddle | `color` | correct value blanked | K1 K2 K3 | – | no |
| Skerrow Cradle Comp Saddle | `saddle-rail-material` | correct value blanked | K1 K2 K3 | – | no |
| Skerrow Cradle Comp Saddle | `weight` | wrong value kept | K1 K2 K3 | 0.30 | no |
| Tarnwick Ridge Pro Disc Rotor 180mm | `manufacturer` | wrong value kept | K1 K2 K3 | 0.30–0.40 | no |
| Pellow Loop S Inner Tube 700x28-35 | `tube-weight-category` | wrong value kept | K1 K3 | 0.35 | no |
| Tarnwick Halo Sport Chainring 42T | `compatible-bike-type` | gap filled with a wrong value | K3 | 0.60 | no |
| Corvane Clipper Elite Pedals | `compatible-cleat-system` | wrong value kept | K2 | 0.20 | no |
| Skerrow Torque S Chainring 36T | `drivetrain-speed-compatibility` | correct value changed to a wrong one | K2 | 0.40 | no |
| Skerrow Torque S Chainring 36T | `drivetrain-speed-compatibility` | correct value blanked | K1 | – | no |
| Tarnwick Ridge Pro Disc Rotor 180mm | `rotor-construction-type` | gap filled with a wrong value | K1 | 0.40 | no |
<!-- /auto:enrich-errors -->

- **It keeps wrong given values it cannot check.** The keep-unconfirmed rule (D30) keeps a supplier's
  value when no page confirms or contradicts it. When that value is wrong, it is kept, at low
  confidence, so it goes to review instead of out.
- **It still blanks some correct values,** despite the rule. That is the reason harm misses its
  target.
- **Materials and design attributes are the hardest gaps to fill.** Missing values it left blank,
  by field:

<!-- auto:enrich-blanks -->
| Field | Left blank / missing, three runs | Of those, the value was on a page |
|---|---|---|
| `material` | 6/12 | 3 |
| `rotor-construction-type` | 5/9 | 2 |
| `color` | 3/57 | 0 |
| `gtin` | 3/63 | 0 |
| `mpn` | 3/30 | 0 |
| `rotor-mounting-interface` | 3/12 | 0 |
| `saddle-design` | 3/6 | 3 |
| `saddle-material` | 3/9 | 3 |
| `compatible-cleat-system` | 1/3 | 0 |
<!-- /auto:enrich-blanks -->

Some blanks were on no page at all, which is the right answer. Others were on a page the agent did not
find or did not trust. On real products (the live demo), country of origin was the detail most often
not found.

## About the data

- **Synthetic products and a synthetic web.** 40 invented products in eleven cycling-component
  categories. Each has a manufacturer page (for most), retailer pages that leave details out or get
  them wrong, and for some a look-alike product whose part number is one character different. Records
  were damaged on purpose, so the right answer for every field is known by construction. Barcodes use
  GS1's restricted range, so they cannot match a real product. See docs/DATA.md.
- **An open target schema.** Core fields from schema.org (CC BY-SA) and category attributes with
  their allowed values from Shopify's Standard Product Taxonomy (MIT).
- **No held-out test of the final design.** The owner began writing held-out answers for the
  original column mapper, then switched the project's scope. The enrichment results come from the same
  synthetic world the agent was developed against, written by a Claude-built generator and read by a
  Claude model. That generosity is the main reason to expect real-world results to be lower. The live
  demo on real products is unscored: there is no answer key, so each value shows its source to check.

## Run it yourself

Needs Python (the version in `.python-version`) and [uv](https://docs.astral.sh/uv/). No API key for these three:

```
uv sync
uv run pytest
uv run feedmapper publish
```

`publish` rebuilds the three platform files and the review queue from the recorded run. `uv run
feedmapper site` rebuilds the demo page, and `uv run feedmapper report` the figures in the documents.
Every target has a `make` and a PowerShell (`.\make.ps1`) form.

**Paid steps need `ANTHROPIC_API_KEY`:** `feedmapper enrich trial|run R|N|K` (the measured runs) and
`feedmapper live run` (the real-product demo). Each checks the cost ledger against a spend cap
before it calls the model, and logs every charge to `docs/COSTS.md`. `feedmapper enrich estimate` is
free.

## How this was built

**The owner** wrote the brief and its rules, then approved the plan and each phase
before it merged. He made the project's key decisions:
- the switch from column mapping to research and enrichment (D24);
- the cheapest model (D28);
- the fix run that became variant K (D30);
- the live demo, including approving its product list (D34).

He started the held-out answers for the original mapper, ran every paid step in his own terminal, and
gives the final pre-publication check. The blind marking in the original brief was not done, because
the scope changed first.

**Claude Code** (Claude Opus, in the Claude desktop app) wrote all of it. That covers:
- the plan and the data generators, the synthetic web and its scoring;
- the agent and its variants, the publishing code and the validators;
- the demo page, the tests and these documents.

Each figure in the documents is generated from a results file, and a test fails if one is typed by
hand. Every decision and its reason is in docs/DECISIONS.md; every charge is in docs/COSTS.md.

## Limits, and what I would do next

**Limits:**
- **The test world is generous.** The look-alike products were never picked, which suggests they
  were not tempting enough.
- **One model family set the test and took it.**
- **Harm is still above target, and the sample cannot prove a rate that low.**
- **The import files have not been uploaded to live stores.** The validators cover the documented
  rules, not every check a platform runs.
- **The live demo is five products and unscored.**

**Next:**
1. **A harder synthetic web,** reported separately. Retailer pages would disagree with each other,
   some manufacturer pages would be missing, and look-alike pages would rank first (docs/IDEAS.md).
2. **A small scored real-product set,** with answers checked by a person.
3. **Test uploads** to sandbox Shopify and Merchant Center accounts.
4. **The full review loop with real reviewers,** measuring time per queued value (docs/PLAYBOOK.md).

Documents: docs/EVALUATION.md (every result), docs/ARCHITECTURE.md, docs/DATA.md,
docs/DECISIONS.md, docs/PLAYBOOK.md, docs/COSTS.md, docs/IDEAS.md.

## Licence

Code: MIT; see [LICENSE](LICENSE). The target schema (`data/schema/target_schema.json`) contains
schema.org text and is shared under the same Creative Commons Attribution-ShareAlike licence as schema.org. Its Shopify taxonomy parts are also MIT. See
[data/schema/LICENCES.md](data/schema/LICENCES.md).
