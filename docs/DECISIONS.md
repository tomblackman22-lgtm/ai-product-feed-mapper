# Decisions

One entry per significant choice, including abandoned approaches. Newest last.

## Research

**R1 Target schema: Shopify Standard Product Taxonomy (8 Dec 2026).**
- **Licence:** MIT (repo `LICENSE`, "Copyright (c) Shopify").
- **Version:** stable releases are assets at
  `github.com/Shopify/product-taxonomy/releases/latest/download/<asset>.gz`. The repo's committed
  `dist/` is deprecated (README: removal 31 Oct 2026), and its `VERSION` reads `2027-01-unstable`.
  The latest stable release downloaded is **2026-08**.
- **Structure:** 26 verticals, 14,606 categories, 8,240 attributes. Every attribute has a description.
- **Cycling:** 310 categories, 104 of them under "Bicycle Parts" (brake pads, rotors, cassettes,
  chains, pedals, saddles…), and 232 distinct attributes.
- **Gap:** no core product fields (SKU, GTIN, price, weight, brand).

**R2 Core fields: schema.org.** The vocabulary is licensed CC BY-SA 3.0 by its sponsors
(https://schema.org/docs/terms.html, https://schema.org/docs/faq.html). It supplies `Product` /
`Offer` properties for the identity, price and logistics fields missing from R1. ShareAlike
applies to files carrying its text, so those files are marked CC BY-SA 3.0 with attribution.
schema.org was not reachable directly from this environment; the licence was confirmed by a
search restricted to schema.org.

**R3 Rejected targets.**
- **Google product taxonomy:** categories only, no attributes, and no clear reuse licence found.
- **GS1 GPC:** governed by the GS1 IP policy, not an open licence.

**R4 Model and price (8 Dec 2026).**
- **Default model:** `claude-opus-5-5`.
- **Prices per million tokens:**
  - Opus 5.5: $4 in, $20 out.
  - Sonnet 5.5: $2 in, $10 out.
  - Haiku 5.5: $0.10 in, $0.50 out.
- **Effort:** Opus 5.5's thinking cannot be disabled, so effort is the only control (default
  `medium`). `temperature` is rejected, so repeats vary through the model alone.
- **Sources:** Anthropic's current model and pricing reference.
- **SDK:** Python `anthropic` 2.18.0.

## Environment

**E1 API key.**
- **How it reaches the process:** the SDK reads `ANTHROPIC_API_KEY` from the process environment.
- **This cloud environment:** it is an environment variable on the owner's environment, loaded
  when a session starts, so a session started before the key was added cannot see it.
- **Correction, Windows (9 Dec 2026):** the desktop session's missing key was not a timing
  problem. See E4.
- **Windows:** sign in with `ant auth login`, which the SDK picks up, or set a user environment
  variable `ANTHROPIC_API_KEY`.
- **Safety:** the key is never read, printed or committed by project code. Network secrets
  cannot carry Anthropic keys in this environment.

**E2 Git identity.** Author and committer email is the owner's GitHub no-reply address
`296997766+tomblackman22-lgtm@users.noreply.github.com`, derived from the repository owner's
account id. Commits merged on the GitHub website use committer `noreply@github.com`, which CI
also allows.

## Design

**D1 Cost safety.** Every paid call is appended to `results/costs.jsonl` (tokens, rates, £) and
`docs/COSTS.md` is regenerated from it. Each paid step checks that its worst-case estimate
cannot take total spend past the £15 cap. Prompt-cache writes and reads are priced at 1.25×
and 0.1× the input rate.

**D2 Resumable paid runs.** Each item's result is written atomically as soon as it arrives. A
re-run skips finished items, so a failure part-way loses nothing and nothing is paid for twice.

**D3 Personal-details scan.**
- **Email addresses:** any email not on an allow-list (no-reply and example domains) fails.
  This catches the owner's address without writing it into the repo.
- **Windows paths:** user-profile paths fail.
- **Other owner details:** the employer's name and anything else are read from the encrypted
  repository secret `PERSONAL_PATTERNS`, so the patterns never appear in the repo. CI fails if
  the secret is missing.
- **Matching:** owner patterns are matched as whole words and case-sensitively, so a company
  name that is also an ordinary English word does not fail on normal prose.
- **Output:** hits are reported without echoing the pattern.

**D4 Commit check.** Every commit's author and committer must be a no-reply address, and no
message may start with "fix", "wip" or "update".

**D5 Tests never use the network.** An autouse fixture makes any socket connection raise.

**E3 Email privacy check (8 Dec 2026).** GitHub's temporary pull-request merge commit for
PR #1 was authored with the owner's personal address, showing that the account's email
privacy setting was off. CI's commit check now inspects a pull request's real commits, and
the owner turned the setting on before the first merge. On 9 Dec 2026 the owner also
confirmed that "Block command line pushes that expose my email" is ticked. The real merge
commit on `main` is checked by CI on push.

## Owner decisions (8 Dec 2026)

**O1 Plan approved** as written in the planning file (removed before publication; its lasting
content is in docs/DATA.md and docs/EVALUATION.md): a two-source target schema, sets of targets
per field, a confidence threshold frozen on development feeds, development feeds split 5 / 3,
and no new runs.

**O2 Model: Opus 5.5 through the Message Batches API** (50% off), with prompt caching of the
schema. Estimated total £5–8 against the £15 cap. Rejected: standard Opus calls (£10–15, too
close to the cap); Sonnet 5.5 (cheaper, but a weaker model for the headline result).

**O3 Marking method: the one-file offline page**, published to the owner as a private link so
it works on a phone. Rejected: a fixed chat template, which is error-prone over 120 fields and
cannot hide the model's verdict.

**O4 Credit.** Owner confirmed the Anthropic account holds more than £15 of credit.

## Environment findings (9 Dec 2026)

**E4 The Claude desktop app strips `ANTHROPIC_API_KEY`.** The key is set as a Windows user
environment variable, yet shells started by the Claude desktop app do not have it. The earlier
explanation in E1, that the session started before the key was added, was wrong. The owner ran
`.\make.ps1 preflight` in an ordinary PowerShell window instead:
`preflight: OK model=claude-opus-5-5 stop=end_turn reply='ready' cost=£0.0001`.
- **Consequence:** every paid step runs from the owner's own terminal, not from a Claude
  session. Claude prepares the command and the owner runs it and pastes the summary line.
- **Not done:** switching to a project-specific key variable, which would let Claude sessions run
  paid steps. Paid steps stay owner-run, so each spend gets a human look.

**E5 Text files are written as UTF-8 with LF on every platform.** The first Windows preflight
wrote `docs/COSTS.md` in cp1252 with CRLF, because Python's file calls used the platform
default. Every `£` became an invalid byte, and `ruff format` then refused to read the file. All
reads and writes in `src/` now name `encoding="utf-8"`, and writes use `newline="\n"`. Two
tests guard this: one checks the bytes of a generated `COSTS.md`, and one fails on any `read_text`,
`write_text` or `open` call in `src/` without `encoding=`.

## Phase 1: target schema and development feeds (9 Dec 2026)

**D6 Sources pinned by hash.**
- **Shopify v2026-08.** This is the release GitHub marks "Latest". v2026-10 and v2026-11 are
  pre-releases, so they are not used.
- **schema.org v30.1.** The properties file at the v30.1 tag is byte-identical to
  `schema.org/version/latest` as downloaded on 9 Dec 2026.
- **How the build works.** `scripts/build_target_schema.py` refuses any file whose SHA-256 differs
  from `config/schema_subset.yaml`. Its downloads go to `data/_cache/`, which git ignores. Its
  output is committed, so nothing else in the project, including CI and a fresh clone, needs the
  network.

**D7 Target schema: 11 categories, 66 fields (25 core, 41 attributes).** The plan proposed 8–10
categories. Brake levers were added for five attributes no other category has (actuation, pull
type, fluid, bar style, reach adjustment). Findings while building it:
- **No size attributes.** Shopify's cycling attributes are almost all lists of named values
  (compound, bead, valve). There is nothing for rotor diameter, tyre width or cassette range, so
  supplier columns like these can only map to schema.org's `size` or `width`.
- **Inherited attributes.** Shopify gives a category its parents' attributes, so brake levers carry
  pad compound and brake pads carry battery size. The subset keeps Shopify's lists as published
  rather than editing them.
- **Swapped descriptions.** The descriptions of `e-bike-certification-class` and
  `e-bike-speed-rating` each describe the other field. Both are accepted for an e-bike rating
  column (docs/DATA.md, section 3).
- **Extended attributes left out.** These are variants such as "Saddle seat color", which have no
  description of their own.
- **Colour, material and pattern come from Shopify, not schema.org,** because Shopify's versions
  have value lists.

**D8 No trade marks in generated values.** Some Shopify values are other companies' trade marks
(cleat systems, puncture-protection layers, rotor technologies, a chain connector). The generator
only draws generic values, and a test fails if any of these names appears in a feed.

**D9 Generator design.**
- **Column concepts.** Feeds are assembled from a library of column concepts. Each concept has
  several header spellings, tagged with mess kinds, and one fixed gold answer.
- **Alternatives are part of the generator's code.** They are written into the gold files before
  any mapper run. The full list is in docs/DATA.md.
- **Per-supplier seeds.** Each supplier gets its own random stream, from SHA-256 of "seed:slug", so
  adding a supplier does not change the others.
- **Units follow headers.** A header that names a unit ("Weight kg") forces that column's values
  into it. The first draft wrote grams under a "kg" header, and an inspection of the output caught
  this before any test existed.

**D10 Gold isolation.** Mappers live in `feedmapper.mappers`. Three tests enforce the boundary:
- no module in that package, nor anything it imports from the project, reaches `feedmapper.gold`
  or `feedmapper.generator`;
- no mapper module contains a string naming a gold path;
- every development feed loads while any read under a `gold/` directory is blocked.

Each check was shown to fail on a planted probe module before being trusted.

## Phase 2 (9 Dec 2026)

**D11 The baseline sees only headers, and its threshold is tuned on the tuning feeds.** A
name-matching baseline is the simplest honest comparison: it is what a person with a fuzzy-match
spreadsheet formula would do. Giving it no synonym list keeps it from encoding knowledge of the
generator. Its "no match" threshold is the one free choice, so it is chosen on the tuning feeds by
the same harness, as the AI mapper's prompt will be. Tuning-feed and checking-feed accuracy came
out at 51.2% and 50.3%, so the choice did not over-fit.

**D12 Correct means an exact set match; partial overlap is reported but never credited.** Crediting
partial answers would reward a mapper for splitting merged columns badly. The partial rate is in
every results file so the difference is visible.

**D13 Results files are committed and must match a fresh run.** Every figure in
`docs/EVALUATION.md` comes from `results/eval/baseline-dev.json`, which records the mapper,
its parameters and a SHA-256 fingerprint of the feeds and gold files it scored. A test fails if the
committed file differs from a fresh run, so a stale number cannot survive a change.

## Phase 3 (9 Dec 2026)

**D14 The prompt states the house conventions, not the alternatives.** A person given this job
would be told that `sku` is the supplier's code, that `price` includes VAT, and that trade prices
have no target. Those rules are in the prompt, identical for every variant. The alternatives
table is not: it records where the answer key accepts either reading, and giving it to the model
would leak the marking.

**D15 Structured output with enums.** The reply format is a JSON schema in `output_config.format`,
listing the feed's column names and the target ids. This removes a class of failure (invented
fields, misspelt columns) that would otherwise be scored as mapping errors. Missing and duplicate
columns can still occur, and are counted.

**D16 The trial uses one standard call per variant; the runs use batches.** The trial exists to be
read quickly, and a batch can take up to 24 hours. Its request is built by the same function as a
batch request, with ten columns. Server-side refusal fallbacks are not used, because the Batches
API does not accept them; a refused reply is resubmitted like any other failure.

**D17 Effort stays at `medium`.** It is the model's default, and changing it would be a fourth
variable. If the trial shows replies cut off by `max_tokens` (32,000), that is the first thing to
look at.

**D18 Cost estimate before any paid step.** `feedmapper estimate` gives an upper bound, ignoring
the cache saving: £0.15 per trial and £2.43–2.57 per variant for three runs, £7.92 in all. Every
paid command checks the ledger against the £15 cap before calling.

**D19 The frozen mapper is variant C.** B and C have identical accuracy ranges over three runs. C
was chosen because it sent fewer columns to review in every run at the frozen threshold, and
because descriptions should help most on unfamiliar layouts; the second reason is a judgement.
Recorded in `config/settings.yaml` (`frozen.variant`).

**D20 The review threshold is 0.75.** It is the lowest step of the 0.05 grid above the confidence
of every wrong answer in all nine development runs, of every variant. Variant C's own runs alone
would allow a lower value; the margin is kept because the held-out layouts are written by a
different person and are expected to be harder. One threshold serves both H2 and H3. Recorded in
`config/settings.yaml` (`frozen.review_threshold`), and fixed with the `mapper-v1` tag.

**D21 Gold files are not changed after the runs.** Reading the errors showed several cases where
the answer key arguably should have accepted the model's answer (docs/EVALUATION.md, section 6).
Changing the key now would be fitting the answers to the results, so the scores stand as measured
and the cases are listed in docs/IDEAS.md for a second generator version.

**D22 The figure check (rule E7) arrived late.** The brief asks for it from the first document. It
was built in Phase 3: `feedmapper report` renders every figure in `docs/EVALUATION.md` from the
results files, and tests fail on a stale block or on a percentage, decimal or sum of money written
by hand outside one. Both tests were shown to fail on planted figures. The README joins the check
when it is written.

## Phase 4 (9 Dec 2026)

**D23 The held-out layouts copy published export formats; the owner writes only the answers.** The
brief has the owner write three layouts (rule E6). The owner has no supplier files of their own and
may not use any from a real supplier or employer. The owner chose (9 Dec) to build the layouts from
the column headers of three published formats instead:

| Layout | Format | Header source (read 9 Dec 2026) | Products |
|---|---|---|---|
| h1-shopify | Shopify product CSV | help.shopify.com/en/manual/products/import-export/using-csv | saddles, pedals |
| h2-woocommerce | WooCommerce product CSV | woocommerce.com/document/product-csv-importer-exporter | cassettes, chains, chainrings |
| h3-google-merchant | Google Merchant Center product data | support.google.com/merchants/answer/7052112 | tyres, tubes, lights |

eBay's bulk-listing template was considered, but its field list could not be read from a public page.
The headers were written by people at those companies, not by the model being tested. Category
columns follow each format's own mechanism: Shopify custom metafields, WooCommerce numbered
attributes and `meta:` columns, Google's `product_detail`. Those names, and every value, were written
by Claude Code and are synthetic (`feedmapper heldout`, seed 4). The owner writes every correct answer
on the marking page, seeing only the column and the five samples the mapper sees, before any run.
WooCommerce's guide writes the unit in its dimension headers as a placeholder; `(kg)` and `(cm)` were
filled in.

Two weaknesses are accepted and will be reported with the results. Published formats are tidier
than most supplier spreadsheets, so accuracy may come out higher than on real files. The model may
also have seen these formats in training. D20's expectation that the held-out layouts would be
harder than the development ones no longer holds as written; the threshold stays at 0.75 regardless.

**D24 The project switches to research and enrichment (owner, 9 Dec 2026).** The owner's notes on
the held-out columns showed that most gaps need research rather than mapping. They chose to switch
the project now instead of finishing the held-out test. The new plan (in the planning file, removed
before publication) was approved on 9 Dec with the live demo on real products included. Enrichment is measured
against truth known by construction on a synthetic offline web, so no owner answer key is needed.
The development mapping results stand, labelled as development figures only. The 41 held-out
answers written before the switch are not used.

## Phase 5 (9 Dec 2026)

**D25 The agent's loop.** For each record the model gets two tools, `search` and `fetch`, over the
synthetic web, and submits through a third, `submit_enrichment`. That tool's schema is strict and
lists exactly the record's wanted fields. Opus 5.5 rejects forced tool choice, so the instructions
ask for the submit call, and a turn that ends without it gets up to two reminders. A product gets at
most 16 model calls. Each assistant turn goes back exactly as it came, thinking included.
Automatic prompt caching keeps the earlier turns cheap. The allowed values for each attribute are
in the prompt, as a person doing the job would be given them; the truth never is. A static test
checks that the agent and its tools import nothing that knows the truth.

**D26 The no-research baseline is the same agent without the two web tools.** The instructions,
record and submit tool are identical, so the only difference is looking things up (hypothesis E4,
rule E3).

**D27 The plan's cost estimate was too low.** `feedmapper enrich estimate`, using generous
assumptions (8 calls a product, 2,000 output tokens a call), puts the 10-product research trial at
about £3.81 and a full research run (40 products × 3) at about £46: far past the cap, against the
plan's £6–11. The plan underestimated output and thinking per call. The trial measures the real
figure. A decision on the full runs (fewer products or repeats, a cheaper model, or a higher cap)
waits for that measurement and the owner. Each product is checked against the cap before it is paid
for, using its upper bound.

**D28 Enrichment runs on Haiku 5.5 (owner, 9 Dec 2026).** After D27, the owner chose the cheapest
option. Haiku 5.5 costs $0.10 / $0.50 per million tokens against Opus 5.5's $4 / $20, so the same
estimate gives about £0.10 for the research trial and about £1.14 for a full research run (at most
£3.54). Enrichment has its own model setting (`enrich.model` in config/settings.yaml); the mapper
keeps Opus 5.5, so the Phase 1–3 mapping results are unchanged. The results are reported as Haiku
5.5 results: a weaker model may fill fewer fields or pick the decoy more often. That is part of
what the runs measure, not a reason to change the targets in PLAN §10.

**D29 The submit tool uses plain strings, with "" for unknown.** The first trial calls were
rejected with a 400. Strict tool schemas may have at most 16 union-typed parameters, and
`string | null` for each field's value and source gave a 10-field product 20. Records want up to 14
fields. Value and source are now plain strings, and an empty string means "not established".
`clean_answer` already turns blank strings into null, so scoring is unchanged. A test checks that
the schema for the largest record has no union types.

**D30 Variant K: keep given values that cannot be confirmed (owner, 9 Dec 2026).** The full runs
missed E2 (harm). Nearly all the harm was the research agent blanking correct given values that no
page confirms, because the instructions said to return "" whenever a value cannot be established
and said nothing about values already in the record. Variant K is R plus one paragraph: keep such
a value unchanged, with low confidence and no source, so the review threshold sends it to a person
instead of deleting it. That is the only change (rule E3; a test checks the prompts differ by exactly
that paragraph). K gets the same trial and full runs as R, and is reported next to R, not in place of
it. Expected side effect: kept values carry no source, so K's citation rate counts them as uncited
and will drop. That reflects the choice, not a fault.

**D31 Carry variant K forward (9 Dec 2026).** K cut harm by about two thirds against R, with fill,
correction and look-alike results unchanged, so later phases use K. E2 is still not met: a few
correct values are still blanked, and the sample is too small to prove a rate that low. Both are
reported as measured in docs/EVALUATION.md, section 8.

**D32 Platform files and their validators follow each platform's published import rules (9 Dec 2026).**
The three output files are written by plain code. Their columns and rules come from the import
documentation, read 9 Dec 2026: Shopify (help.shopify.com/en/manual/products/import-export/using-csv),
WooCommerce (woocommerce.com/document/product-csv-importer-exporter) and Google Merchant Center
(support.google.com/merchants/answer/7052112). Taxonomy attributes go into Shopify category metafields
(`product.metafields.shopify.<attribute>`), WooCommerce attributes and Google `product_detail`.
Manufacturer, part number and country of origin go into custom metafields or `meta:` columns where the
format has no column of its own. Choices the documents did not settle:
- the WooCommerce weight header, written as "Weight (kg)", the form its exporter uses;
- the Google file type, written as tab-separated text.

Categories come from keyword rules on the supplier's category label and product name. A product the
rules cannot place goes to review, and is written as a draft. Price, stock and SKU come from a synthetic
offers file that `feedmapper world` writes from the same seed, without disturbing the existing files.

**D33 The Google feed leaves the synthetic barcodes out (9 Dec 2026).** The synthetic barcodes use GS1
prefix 2 (restricted circulation) so that they can never match a real product (docs/DATA.md). Google does not
accept that prefix. The Google feed therefore leaves `gtin` empty and identifies each product by brand
and `mpn`. Shopify and WooCommerce still get the barcode. The validator rejects prefix-2 barcodes, so
the rule is enforced, not just assumed.

**D34 Demo page and live demo (9 Dec 2026).** The demo page (`docs/index.html`) is one static file,
built by `feedmapper site` from the committed results. It has no scripts and loads nothing from the
network, and a test rebuilds it and compares it with the committed copy. The walkthrough product is p01
(brake pads): it has a fill, a correction, a value sent to review and a look-alike product on the web.

The live demo (D24) runs the same agent, instructions and model on five real, publicly listed products,
using the API's server-side web search and web fetch. Each source must be a URL. A value counts as
checkable only if its source URL was among the pages the agent saw. Searches are capped at five and
fetches at six per product. Search fees (US$10 per 1,000) go in the cost ledger. Claude proposed the
products in `config/live_products.yaml`. Nothing runs until the owner sets `approved: true`. The results
are unscored, and the page labels them as real and sourced.

**D35 Pre-publication checks (10 Dec 2026).** Both CI scans now cover the full history, not just
the files as they stand:
- **Secrets:** Gitleaks 8.30.1, run as the release binary (`gitleaks git`). This matches the
  owner's other portfolio repos.
- **Personal details:** `scripts/check_personal.py --history` reads every file version and every
  commit message.

The code is under the MIT licence, as in the owner's other portfolio repos.
`data/schema/target_schema.json` keeps its own terms: CC BY-SA 3.0, with the Shopify parts also
under MIT (`data/schema/LICENCES.md`).
