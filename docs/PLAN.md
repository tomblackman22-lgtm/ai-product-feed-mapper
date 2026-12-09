# Phase 0 plan (approved by the owner, 8 Dec 2026)

Planning file: deleted before publication (Phase 8). Evidence and sources are in
`docs/DECISIONS.md`.

## 1. Target schema

Two openly licensed sources, combined:

| Part | Source | Licence | Version |
|---|---|---|---|
| Category attributes (pad compound, rotor size, chain speed…) | Shopify Standard Product Taxonomy | MIT | release 2026-08 |
| Core product fields (name, SKU, GTIN, brand, price, weight, dimensions…) | schema.org `Product` / `Offer` properties | CC BY-SA 3.0 | latest at fetch time, recorded |

**Why two sources.** The Shopify taxonomy has categories and category attributes only. It
has no SKU, barcode, price, weight or brand fields, yet those are half of every supplier
feed. schema.org supplies them under an open licence.

**Compared and rejected:**
- **Google product taxonomy:** categories only, no attributes, and I found no clear reuse licence.
- **GS1 GPC:** has attributes, but it is governed by GS1's IP policy rather than an open licence.
- **schema.org alone:** very thin on category attributes.

**Licence handling.** The target-schema data file carries schema.org text, so it is licensed
CC BY-SA 3.0 with attribution. The Shopify-derived part keeps its MIT notice. Code is MIT.

## 2. Product area and subset

Keep **cycling components and accessories**. The taxonomy covers them well:
- 104 "Bicycle Parts" categories, including brake pads, rotors, cassettes, chains, saddles and pedals.
- 232 distinct cycling attributes, every one with a description, which Mapper C needs.

Proposed subset:
- **Categories:** 8 to 10 (for example brake pads, brake rotors, cassettes, chains, tyres,
  saddles, pedals, lights).
- **Core fields:** about 25.
- **Attributes:** about 45 category attributes.
- **Total:** roughly 70 target fields.

The exact list is fixed in Phase 1 and recorded in `docs/DATA.md`.

## 3. Mess the generator will produce

Each supplier field is tagged with one or more mess kinds, so results can be broken down by kind:

| Kind | Example (synthetic) |
|---|---|
| Abbreviation | `Desc`, `Qty/Pk`, `RRP` |
| Unit in the name | `Wt (g)`, `Rotor Dia mm` |
| Merged field (one column, several targets) | `Dims LxWxH cm` |
| Split field (several columns, one target) | `Weight` + `Weight Unit` |
| Supplier jargon | `Compound` for pad material, `Sprocket Range` for cassette range |
| No target | `Internal Bin Loc`, `Buyer Initials` |
| Near-duplicate | `RRP` and `RRP inc VAT` |
| Inconsistent sample values | `11-34`, `11–34T`, `11/34` |

Every feed is generated from a seed, and the same seed gives identical output.

## 4. What counts as correct

- **Gold mapping.** For each supplier field, the gold mapping is a *set* of target fields.
  An empty set means "no match". Each set is written before any run that is scored against it.
- **Mapper output.** For each supplier field the mapper returns a set of targets. An empty set
  means "no match". This changes the brief, which allows only one target, so that merged
  fields can be expressed.
- **Correct = the sets are exactly equal.** Partial overlap is reported separately and never
  counted as correct.
- **Split fields.** Each part is scored on its own. `Weight Unit` → {weight} is correct.
- **Near-duplicates.** The gold may list accepted alternatives, fixed in advance.
  Nothing is added after a run.
- **"No match"** is scored like any other answer. Its precision and recall are also reported
  separately, because a mapper that says "no match" too often is otherwise hidden.

## 5. Measurement design: proposed changes

1. **Fix the confidence threshold before the held-out test.** The threshold for H2 and the
   routing rule for H3 are chosen on development feeds and frozen with `mapper-v1`. Held-out
   results are reported at that frozen threshold. A threshold re-fitted on held-out data
   would be shown separately and clearly labelled. Without this, H2 and H3 are tuned on the
   test data.
2. **Split the development feeds.** 5 suppliers are used for prompt iteration and 3 only for
   checking. This catches overfitting to the generator's quirks before the held-out test,
   and costs no extra model calls.
3. **Report intervals.** 3 held-out layouts × 40 fields is about 120 fields. Every rate gets a
   Wilson 95% interval as well as the min–max over the 3 runs. "99% correct" on 120 fields
   allows at most one error, so the H3 verdict will be fragile, and the report will say so.
4. **No new runs.** The section H table stands. One extra analysis reuses the 3 runs already
   made: whether agreement between runs predicts correctness better than stated confidence.

## 6. Model and cost

Estimate, assuming each call maps one whole feed:
- **Per call:** about 6,000–9,000 tokens in and about 2,500 out, plus thinking.
- **Number of calls:** about 96 (72 development runs, about 15 trial calls, 9 held-out runs).

| Option | Estimated total | Within the £15 cap? |
|---|---|---|
| Opus 5.5, standard calls | £10–15 | Barely |
| **Opus 5.5 via Batch API (50% off) + prompt caching (recommended)** | **£5–8** | Yes |
| Sonnet 5.5 via Batch API | £3–4 | Yes, with a weaker model |

Batch results can take up to 24 hours, usually under 1, and the resumable runner handles the wait.

## 7. Marking method (Phase 4)

**Recommended: one offline HTML page** (`tools/marking.html`). I would publish it to you as a
private claude.ai link so it works on your phone. It has two modes:
- **Write layouts:** add a supplier field (header plus 3 sample values), then pick its correct
  target(s), or "no match", from the target list.
- **Blind marking:** shows the supplier field, its samples, and the proposed target with its
  description. It hides the confidence, the reason and the gold. Answers are Right, Wrong or
  Unsure, with a trial of 5 first.

Either way it exports your answers as JSON (a download, or "copy" and paste into chat), and
nothing has to be edited in a CSV.

**Alternative:** a fixed chat template. It's quicker to set up but error-prone over 120 fields
and gives no blind view.

---

# Revised plan: research and enrich, then map (approved by the owner, 9 Dec 2026, with the live demo)

The owner decided on 9 Dec 2026 to switch the project from measuring column mapping to
**research and enrichment**. New or changed product records are researched by an LLM, which fills
missing attributes and corrects wrong ones, each with a source and a confidence. The enriched record
is then mapped to several platforms' formats, and low-confidence values go to a person.

## 8. What stays and what goes

- **Stays:** the target schema, the development feeds, the baseline, `mapper-v1` and its development
  results. Those results are reported as development figures only: the held-out mapping test was
  not run, and the write-up says so.
- **Goes:** the owner-written held-out answers, and H1 to H3 as held-out claims.
- **Reused:** the three published export formats (Shopify, WooCommerce, Google Merchant) become
  the output platforms.

## 9. How results are checked without anyone writing answers

The generator already knows every synthetic product's true attributes, so the answers exist by
construction.

1. **A synthetic web, offline.** For each product: a manufacturer page that is right, one to three
   retailer pages that leave values out, word them differently or get some wrong, and decoy pages
   for similar products with nearby part numbers. These are plain files in the repo.
2. **Damaged input records.** Each record has some attributes removed and some made wrong (wrong
   unit, wrong value, swapped fields), as supplier data often is.
3. **The agent's tools:** `search(query)` over the synthetic web, and `fetch(page)`. The same two
   tools can later be pointed at the real web.
4. **Scores**, each with a 95% interval:
   - share of missing values filled correctly;
   - share of wrong values corrected;
   - **harm:** correct values made wrong;
   - **wrong product:** values taken from a decoy;
   - share left blank for a person;
   - whether each cited page really says the value;
   - whether confidence is high only when right, which sets the review threshold.

## 10. Hypotheses (to approve)

- **E1:** above the review threshold, at least 95% of filled values are correct, and at least 80%
  of missing values are filled.
- **E2:** harm stays at or below 1%.
- **E3:** with decoys present, values from the wrong product stay at or below 2%.
- **E4:** research beats a no-research baseline (the same model guessing from the record alone)
  by at least 20 points.

## 11. Output to platforms

The enriched record is written as a Shopify CSV, a WooCommerce CSV and a Google Merchant feed by
plain code, not the model. Each output is checked against its format's rules.

## 12. Real products (owner's call)

The measured test uses the synthetic web only. Optionally, the same agent could also run live web
search on a handful of real, publicly listed products as an unscored demonstration with sources.
This would relax the rule "nothing from any real supplier", so it is built only if the owner says
yes.

## 13. Phases and cost

| Phase | Work | Paid? |
|---|---|---|
| 4 | Synthetic web, damaged records, scoring, tests | No |
| 5 | Agent trial on 10 products, then 3 runs each with and without research | Yes |
| 6 | Platform outputs and review queue | No |
| 7 | Demo page | No |
| 8 | Docs | No |
| 9 | Pre-publication check (owner), HANDBACK.md | No |

**Cost.** Each product takes several model turns, so runs cost more than mapping did. The first
estimate here (£6–11 on Opus 5.5) was far too low: `feedmapper enrich estimate` put a full research
run on Opus at about £46 (D27). Enrichment therefore runs on Haiku 5.5, the cheapest current model
(D28): about £0.10 for the research trial and £1.14 for a full research run (40 products × 3). The
10-product trial measures the real cost before any full run. If the runs would take total spend past
£15, I stop and ask.

## 14. Phase 6: platform outputs and review queue (acceptance tests)

Input: the variant K enrichment (run 1 of 3, D31) plus a synthetic supplier offers file (price, stock,
SKU) written by `feedmapper world`. No model calls; nothing paid.

- **P1 Valid files.** `feedmapper publish` writes a Shopify product CSV, a WooCommerce product CSV
  and a Google Merchant product feed for all 40 products. Each passes its own validator with no
  errors. The validators encode the rules read from each platform's documentation (D32).
- **P2 Validators catch faults.** For every rule, a test feeds a broken row and the validator flags
  it.
- **P3 Only checked values go out.** A value is published only if the agent gave it with confidence
  at or above the review threshold, and it is readable and allowed (a real unit, a valid barcode, a
  value the taxonomy lists). Everything else goes to the review queue, with the reason. No value is
  both published and queued.
- **P4 A person's decisions are applied.** Accept, reject or replace in a decisions file changes the
  next publish, and a test proves each one.
- **P5 Measured end to end.** Against the synthetic truth: the share of published values that are
  right, the share of wanted values published, the queue size and the category match rate. All
  reported through auto blocks (rule E7).
- **P6 Repeatable and offline.** Two publishes give byte-identical files; tests make no network or
  API calls.

## 15. Phase 7: demo page (acceptance tests)

A static page at `docs/index.html`, for GitHub Pages, built by `feedmapper site` from the committed
results only. It walks through one synthetic product end to end: the damaged supplier record, what the
agent searched and read, each value with its confidence and source, what went to review and why, and
the product's rows in the three platform files. Then the measured results. The approved live demo on
real products (D24) is added as recorded examples once it has been run; the page never calls a model.

- **S1 Built from results.** The committed page equals a fresh build, and every figure on it comes
  from a results file (a test rebuilds it and compares).
- **S2 Offline.** No script, stylesheet, image or font from the network. It opens from the file system
  with the network off and logs no console errors.
- **S3 Phone and accessibility.** It works at phone width with no sideways page scroll (wide tables
  scroll inside their box). Every outcome has a text label, not just a colour.
- **S4 Notice.** A sample-data notice at the top of the page. The live-demo section, when present, is
  labelled real, unscored and sourced.
