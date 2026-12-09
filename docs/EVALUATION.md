# Evaluation

How mappers are scored, and the results so far. Every figure in this document is generated from
the files in `results/eval/` and the cost ledger by `uv run feedmapper report`, inside the marked
blocks. A test fails if a block differs from a fresh render, or if a percentage or a sum of money
is written by hand outside the blocks.

## 1. Scoring

The unit is one supplier column. For each column a mapper returns a set of target fields (an empty
set means "no match"), a confidence from 0 to 1, and a one-line reason. The harness is
`src/feedmapper/evaluate.py`.

- **Correct:** the answer equals the gold set, or one of the alternatives fixed in the gold file
  before any run (docs/DATA.md, section 3).
- **Partial:** the answer overlaps the gold set but is not accepted. For example, `{width}` for a
  `Dims LxWxH` column. Partial answers are counted and reported, never counted as correct.
- **"No match"** is an answer like any other. Its **precision** is the share of "no match" answers
  that the gold accepts. Its **recall** is the share of columns with no target that the mapper
  answered "no match". Both are reported because a mapper that answers "no match" too often would
  otherwise look fine on the no-target columns.
- **Breakdowns:** by split (tuning or checking feeds), by supplier, by kind of mess, and by gold size
  (no match, one target, several targets). A column with several kinds of mess counts towards each.
- **Intervals:** every rate has a Wilson 95% score interval. Model runs (from Phase 3) will also
  report the range over three repeats.

The harness was tested on a seven-column case worked out by hand (`tests/test_evaluate.py`). It
includes an accepted alternative, a partly matched merged column, and both kinds of wrong "no
match" answer. The Wilson interval is checked against the textbook value for 5 out of 10.

## 2. Baseline: name matching

`src/feedmapper/mappers/baseline.py`:
1. It sees only the column header.
2. It strips units and punctuation, splits camelCase, and compares the result with every target
   field's id and label. The similarity is the larger of character similarity and word overlap.
3. It returns the single best target, or "no match" when the best similarity is below a threshold.

It knows no synonyms and no abbreviations, and it never returns more than one target.

**Threshold.** The threshold was chosen on the tuning feeds only, from 0.30 to 0.90 in steps of
0.05, ties going to the lower value. The AI mapper gets the same tuning feeds, so the comparison is
fair. Accuracy on the tuning feeds at each threshold:

<!-- auto:baseline-grid -->
0.30: 30.0% · 0.35: 31.1% · 0.40: 31.9% · 0.45: 40.4% · 0.50: 45.4% · 0.55: 51.1% · 0.60: 47.7% · 0.65: 45.0% · 0.70: 40.8% · 0.75: 40.0% · 0.80: 35.4% · 0.85: 33.5% · 0.90: 33.5%.

Chosen: **0.55**.
<!-- /auto:baseline-grid -->

## 3. Baseline results on the development feeds

Source: `results/eval/baseline-dev.json`, written by `uv run feedmapper evaluate baseline`. The
data fingerprint inside the file names the exact feeds and gold files scored, and a test fails if
the committed file differs from a fresh run.

<!-- auto:baseline-main -->
| Group | Correct | Rate | 95% interval |
|---|---|---|---|
| All development columns | 215/423 | 50.8% | 46.1%–55.6% |
| Tuning feeds (suppliers 1–5) | 133/260 | 51.2% | 45.1%–57.2% |
| Checking feeds (suppliers 6–8) | 82/163 | 50.3% | 42.7%–57.9% |
<!-- /auto:baseline-main -->

The checking feeds score about the same as the tuning feeds, so the threshold did not over-fit.

**By kind of mess:**

<!-- auto:baseline-mess -->
| Group | Correct | Rate | 95% interval |
|---|---|---|---|
| abbreviation | 81/169 | 47.9% | 40.5%–55.4% |
| unit in name | 21/35 | 60.0% | 43.6%–74.5% |
| merged | 0/13 | 0.0% | 0.0%–22.8% |
| split | 14/27 | 51.9% | 34.0%–69.3% |
| jargon | 45/134 | 33.6% | 26.1%–41.9% |
| no target | 105/111 | 94.6% | 88.7%–97.5% |
| near duplicate | 4/18 | 22.2% | 9.0%–45.2% |
| inconsistent values | 8/20 | 40.0% | 21.9%–61.3% |
| clean | 53/80 | 66.2% | 55.4%–75.6% |
<!-- /auto:baseline-mess -->

**By gold answer:**

<!-- auto:baseline-size -->
| Group | Correct | Rate | 95% interval |
|---|---|---|---|
| no match | 105/111 | 94.6% | 88.7%–97.5% |
| one target | 110/299 | 36.8% | 31.5%–42.4% |
| several targets | 0/13 | 0.0% | 0.0%–22.8% |
<!-- /auto:baseline-size -->

**"No match":**

<!-- auto:baseline-nomatch -->
| Measure | Count | Rate | 95% interval |
|---|---|---|---|
| No-match precision | 114/254 | 44.9% | 38.9%–51.0% |
| No-match recall | 105/111 | 94.6% | 88.7%–97.5% |
| Partial overlap (never counted correct) | 6/423 | 1.4% | 0.7%–3.1% |
<!-- /auto:baseline-nomatch -->

### What the baseline gets wrong

<!-- auto:baseline-errors -->
All 208 wrong answers were read by hand. None revealed a wrongly marked gold file. They fall into three groups:
- **"No match" for a column that has a target (140).** Headers that share no wording with the field name: `MOQ`, `Barcode`, `Search Terms`, `QOH`, `Marketing Copy`, `Fit` for target gender. Most of the baseline's score on no-target columns comes from this same habit.
- **The wrong target (62).** Look-alike names: `Wt (g)` → width, `COO` → color, `Axle Material` → saddle material, `Bar Type` → battery type, `Brake System` → brake fluid base.
- **A target for a column that has none (6).** For example `Trade Price` → price and `Valve mm` → valve type.
<!-- /auto:baseline-errors -->

Merged columns can never be right: the baseline returns one target at most. Reading the failures
also showed one bug, now fixed: the unit list included the single letters `h` and `m`, so the
header `H mm` normalised to an empty string. The fix changed no score.

## 4. AI mapper: method

`src/feedmapper/mappers/ai.py` builds the request and parses the reply; `src/feedmapper/runner.py`
makes the calls, saves every reply, scores it and logs the cost.

**One call per feed.** The system prompt holds the task, the house conventions from
`docs/DATA.md` section 3, and the list of target fields. The user message lists the supplier's
columns. The reply is constrained by a JSON schema to one entry per column: a set of target ids
(empty for "no match"), a confidence from 0 to 1, and a one-line reason. The schema lists the
exact column names and target ids, so the model cannot invent either. The prompt never contains
the gold files or the table of accepted alternatives.

**Three variants, one change each** (brief, section H):

| Variant | Sees | Change from the one before |
|---|---|---|
| A | Column names, target ids and labels | – |
| B | As A, plus up to five sample values per column | Sample values |
| C | As B, plus each target field's description | Target descriptions |

A test checks that A and B share a system prompt, that B and C share a user message, and that
nothing else differs.

**Settings.** Model `claude-opus-5-5` at effort `medium`, through the Message Batches API (half
price), with the system prompt cached. Every results file records the model, effort and a hash of
the system prompt.

**Order of work** (measurement rules 1 to 4):
1. **Trial.** Each variant maps ten columns of one tuning feed in a single standard call. Every
   wrong answer is read before any full run.
2. **Runs.** Each variant maps all eight development feeds three times in one batch: 24 calls.
   Each repeat is scored on its own (`results/eval/dev-<variant>-r<n>.json`), and
   `dev-<variant>.json` holds the range over the three.
3. **Freeze.** The chosen mapper is tagged `mapper-v1` before any held-out feed exists. Its
   confidence threshold for H2 and H3 is chosen here, on development feeds only.

**Confidence analysis.** For each threshold from 0 to 1 in steps of 0.05, every results file
records how many columns sit at or above it and how many of those are right (H2). It also records
the accuracy if every column below it went to a person who is always right, and the share that
would be checked (H3).

<!-- auto:baseline-confidence -->
For comparison, the baseline's similarity score reaches 95% accuracy only for the top 5.4% of columns, and 99% overall would need 91.7% of columns checked (`results/eval/baseline-dev.json`).
<!-- /auto:baseline-confidence -->

**Failure handling.** A reply that errors, expires, is refused or is cut off is saved to read and
resubmitted on the next run of the same command. A column missing from a reply is scored as "no
match" with confidence 0 and counted in the file's `issues`.

## 5. Trial (9 Dec 2026)

Ten columns of supplier `s01-alder`, one standard call per variant, run by the owner. Files:
`results/eval/trial-{A,B,C}.json`; raw replies in `results/runs/trial-*/`.

<!-- auto:trial-table -->
| Variant | Right | Cost (£) | Output tokens |
|---|---|---|---|
| A | 9/10 | 0.0185 | 525 |
| B | 9/10 | 0.0248 | 849 |
| C | 9/10 | 0.0330 | 775 |
<!-- /auto:trial-table -->

No reply was cut off, and none had missing, duplicated or invalid entries.

**Every wrong answer, read:**
- **A: `UOM` → no match (gold: weight).** With names only, "unit of measure" reads as a sales unit.
  B and C, which see the value `g`, both got it right.
- **B and C: `Vendor Part No` → sku (gold: mpn).** Both reasons say the column could be the
  manufacturer's part number. The trial showed the model only ten columns, so `Cat No`, the
  supplier's real code, was not in view. C's reason for `UOM` makes the same point about `Net
  Weight`. These errors come from the trial's design, not the mapper: the full runs show every
  column. In the full runs below, `Vendor Part No` was right every time.

<!-- auto:trial-confidence -->
**Confidence.** The 3 wrong answers had confidence 0.55–0.60; 23 of the 27 right answers had 0.85 or more. An early sign for H2, from far too few columns to rely on.
<!-- /auto:trial-confidence -->

**Decision: no change to the mapper before the full runs.** No failure pointed to a fault in the
prompt or the parser, and real token use was far below the estimate's thinking allowance.

## 6. Development runs (9 Dec 2026)

Each variant mapped all eight development feeds three times, in one batch, run by the owner. Files:
`results/eval/dev-{A,B,C}-r{1,2,3}.json`, the range in `dev-{A,B,C}.json`, raw replies in
`results/runs/dev-*/`.

<!-- auto:dev-headline -->
| Mapper | All columns | Tuning feeds | Checking feeds | No-match precision | No-match recall | Cost (£) |
|---|---|---|---|---|---|---|
| Baseline (one run, no model) | 50.8% | 51.1% | 50.3% | 44.9% | 94.6% | 0 |
| AI A (three runs) | 97.6%–97.9% | 98.1%–98.5% | 96.9%–97.5% | 95.9%–96.7% | 98.2%–99.1% | 0.67 |
| AI B (three runs) | 97.9%–98.4% | 98.1%–98.5% | 97.5%–98.8% | 94.4%–95.8% | 99.1%–100.0% | 0.69 |
| AI C (three runs) | 97.9%–98.4% | 98.1% | 97.5%–98.8% | 92.9%–95.2% | 100.0% | 0.73 |

Each run maps the same 423 columns; ranges are the lowest and highest of the three.
<!-- /auto:dev-headline -->

All three variants are far above the baseline, and far closer to each other than to it. Sample
values (B) helped a little; descriptions (C) added nothing measurable over B. The checking feeds,
never used for any choice, score like the tuning feeds.

**By kind of mess** (baseline, then the range over three runs):

<!-- auto:dev-mess -->
| Kind of mess | Columns | Baseline | AI A | AI B | AI C |
|---|---|---|---|---|---|
| abbreviation | 169 | 47.9% | 97.6% | 99.4%–100.0% | 99.4% |
| unit in name | 35 | 60.0% | 97.1% | 97.1%–100.0% | 94.3%–97.1% |
| merged | 13 | 0.0% | 100.0% | 92.3%–100.0% | 92.3%–100.0% |
| split | 27 | 51.8% | 100.0% | 100.0% | 100.0% |
| jargon | 134 | 33.6% | 97.8%–98.5% | 98.5%–99.2% | 98.5%–99.2% |
| no target | 111 | 94.6% | 99.1% | 100.0% | 100.0% |
| near duplicate | 18 | 22.2% | 88.9% | 77.8% | 77.8% |
| inconsistent values | 20 | 40.0% | 100.0% | 100.0% | 100.0% |
| clean | 80 | 66.2% | 98.8% | 97.5%–98.8% | 98.8% |
<!-- /auto:dev-mess -->

### Every column an AI run got wrong

<!-- auto:dev-errors -->
| Supplier | Column | Gold | Wrong in | Answers given | Confidence |
|---|---|---|---|---|---|
| s03-coldharbour | `physical_stock` | inventoryLevel | A1 A2 A3 B1 B2 B3 C1 C2 C3 | no match | 0.55–0.60 |
| s07-grisedale | `PHYSICAL STOCK` | inventoryLevel | A1 A2 A3 B1 B2 B3 C1 C2 C3 | no match | 0.55–0.60 |
| s04-dunmore | `Stock Qty` | inventoryLevel | B1 B2 B3 C1 C2 C3 | no match | 0.45–0.55 |
| s05-elsworth | `gears` | cassette-speed-compatibility | A1 A2 A3 B1 B2 B3 | cassette-speed-compatibility, drivetrain-speed-compatibility / drivetrain-speed-compatibility | 0.40–0.55 |
| s05-elsworth | `stock qty` | inventoryLevel | B1 B2 B3 C1 C2 C3 | no match | 0.40–0.50 |
| s08-hartcliffe | `speeds` | cassette-speed-compatibility | A1 A2 A3 B1 B2 B3 | cassette-speed-compatibility, drivetrain-speed-compatibility / drivetrain-speed-compatibility | 0.45–0.60 |
| s08-hartcliffe | `rotor_size` | size | B2 B3 C1 C3 | no match | 0.45–0.55 |
| s08-hartcliffe | `size_in` | size | B2 B3 C1 C3 | no match | 0.40–0.45 |
| s02-brennick | `SPD` | cassette-speed-compatibility | A1 A2 A3 | drivetrain-speed-compatibility | 0.60–0.65 |
| s05-elsworth | `pkg height (mm)` | height | A1 A2 A3 | no match | 0.50–0.60 |
| s05-elsworth | `rotor dia (mm)` | size | C1 C2 C3 | no match | 0.40–0.50 |
| s06-farrowlane | `Supp Code` | no match | A1 A2 A3 | mpn | 0.40–0.55 |
| s08-hartcliffe | `p_p` | puncture-protection-technology | A1 A2 A3 | no match | 0.70–0.70 |
| s02-brennick | `DRIVETRAIN` | drivetrain-speed-compatibility | A1 A3 | no match | 0.35–0.40 |
| s04-dunmore | `Box Size LxWxH` | depth, height, width | B3 C2 | no match | 0.50–0.55 |
| s08-hartcliffe | `cogs` | size | A2 A3 | cassette-speed-compatibility | 0.40–0.50 |
| s03-coldharbour | `e_bike_ready` | e-bike-speed-rating | C1 | e-bike-certification-class, e-bike-speed-rating | 0.50–0.50 |
| s03-coldharbour | `moq` | eligibleQuantity | B1 | no match | 0.60–0.60 |
| s05-elsworth | `etrto` | size | C3 | no match | 0.50–0.50 |
| s08-hartcliffe | `e_bike_rating` | e-bike-speed-rating | C2 | e-bike-certification-class, e-bike-speed-rating | 0.60–0.60 |
| s08-hartcliffe | `folding_wire` | tire-bead-type | C3 | no match | 0.00–0.00 |

21 distinct columns were wrong in at least one of the nine runs.
<!-- /auto:dev-errors -->

Each was read. They fall into two groups.

**Answers the answer key arguably should have accepted.** Most repeated errors are cases where the
model made a defensible choice that the gold file, written before any run, did not allow for:
- **Stock pairs.** Where a feed has both a gross and a free figure (`PHYSICAL STOCK` with
  `FREE STOCK`, `Stock Qty` with `Avail Qty`), the gold maps both to `inventoryLevel`. The model
  maps only the sellable figure and gives the gross one no target, which is what a shop would
  want. This is why near-duplicate columns score lowest.
- **Speed counts.** `gears`, `speeds` and `SPD` are gold `cassette-speed-compatibility`. Shopify
  also has `drivetrain-speed-compatibility` for the same idea, and the model chose it or both. The
  e-bike pair was given an alternative in advance for exactly this kind of overlap; this pair was
  missed.
- **Second size columns.** In feeds that already have a size column, the model declined to map a
  second one (`rotor_size`, `size_in`, `etrto`) to `size` as well, calling it a duplicate.
- **Package dimensions.** `pkg height (mm)` and `Box Size LxWxH` are gold product dimensions; the
  model said they describe the packaging, not the product. The house conventions never said which.

**Real mapper errors.** These are rarer and mostly in variant A, which sees names only: `p_p`
read as postage and packing (it is puncture protection), `Supp Code` taken as a part number,
`DRIVETRAIN` and `cogs` misread, `moq` given no target once, both e-bike fields given together
once, and one column left out of one reply.

The gold files are not changed after a run (docs/DATA.md, section 3). The scores above stand as
measured, and these cases are listed in docs/IDEAS.md for the next version of the generator.

### Confidence

<!-- auto:dev-confidence -->
| Run | Wrong answers: highest confidence | At or above 0.75: share of columns | Accuracy there | Accuracy if the rest go to a person | Share a person checks |
|---|---|---|---|---|---|
| A1 | 0.70 | 77.1% | 100.0% | 100.0% | 22.9% |
| A2 | 0.70 | 76.4% | 100.0% | 100.0% | 23.6% |
| A3 | 0.70 | 74.7% | 100.0% | 100.0% | 25.3% |
| B1 | 0.60 | 86.8% | 100.0% | 100.0% | 13.2% |
| B2 | 0.60 | 87.2% | 100.0% | 100.0% | 12.8% |
| B3 | 0.60 | 86.1% | 100.0% | 100.0% | 14.0% |
| C1 | 0.60 | 87.7% | 100.0% | 100.0% | 12.3% |
| C2 | 0.60 | 88.2% | 100.0% | 100.0% | 11.8% |
| C3 | 0.60 | 88.4% | 100.0% | 100.0% | 11.6% |
<!-- /auto:dev-confidence -->

Every wrong answer had low confidence, so in these runs a confidence threshold separates right
from wrong almost perfectly. The model's errors are consistent rather than random, so agreement
between the three runs is a much weaker signal than stated confidence (the extra analysis planned
in docs/PLAN.md, section 5):

<!-- auto:dev-agreement -->
| Variant | Columns where the three runs agree: correct in run 1 | Columns where they disagree: correct in run 1 | Run 1 errors flagged by disagreement | Run 1 errors flagged by confidence below 0.75 |
|---|---|---|---|---|
| A | 412/420 | 2/3 | 1 of 9 (3 flagged) | 9 of 9 (97 flagged) |
| B | 407/412 | 9/11 | 2 of 7 (11 flagged) | 7 of 7 (56 flagged) |
| C | 408/413 | 7/10 | 3 of 8 (10 flagged) | 8 of 8 (52 flagged) |
<!-- /auto:dev-agreement -->

## 7. The frozen mapper: `mapper-v1`

**Variant C, with a review threshold of 0.75**, both set in `config/settings.yaml` and chosen on
development feeds only (decisions D19 and D20):
- **C over B.** Their accuracy ranges overlap completely. C was chosen because, at the same
  threshold, it sends fewer columns to a person in every run, and because target descriptions
  should matter more on unfamiliar layouts. That second reason is a judgement, not a measurement.
- **Threshold 0.75.** The lowest threshold above the confidence of every wrong answer in all nine
  development runs, of any variant. A lower value fits variant C's own runs, but held-out layouts
  are written by a different person and will be harder, so the margin is kept.

Development results for the frozen mapper, against the hypotheses:

<!-- auto:dev-hypotheses -->
| Hypothesis | Test | Development result (frozen mapper C, three runs) |
|---|---|---|
| H1 | At least 20 points above the baseline | 47.0–47.5 points above (97.9%–98.4% against 50.8%) |
| H2 | At confidence 0.75 or more: at least 95% correct, covering at least 60% of columns | 100.0% correct, covering 87.7%–88.4% |
| H3 | Columns below 0.75 checked by a person: at least 99% correct, with under 40% checked | 100.0% correct, with 11.6%–12.3% checked |
<!-- /auto:dev-hypotheses -->

### Why these numbers are likely too good

- **The same family wrote and read the feeds.** The generator, its mess and its answer key were
  written by Claude, and the mapper is a Claude model. The headers are the kind of thing a model
  would think of, so a model reads them easily. Real supplier files contain mess this generator
  lacks.
- **H2 is easy to meet here.** When overall accuracy is above 95%, any threshold passes the 95%
  test, so the development data cannot really test H2.
- **The held-out test decides.** The owner's own layouts (Phase 4) are written by a person who
  has read real supplier files, and the frozen mapper runs on them unchanged. The README will
  report those results as the headline, with these as the development figures.

<!-- auto:spend -->
Spend so far: £2.20 of the £15 cap, over 27 logged steps.
<!-- /auto:spend -->
