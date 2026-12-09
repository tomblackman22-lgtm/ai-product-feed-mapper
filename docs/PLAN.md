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
