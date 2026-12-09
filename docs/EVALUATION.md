# Evaluation

How mappers are scored, and the results so far. Every figure below comes from a file in
`results/eval/`, named next to each table.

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
0.30: 30.0% · 0.35: 31.1% · 0.40: 31.9% · 0.45: 40.4% · 0.50: 45.4% · 0.55: 51.1% · 0.60: 47.7% · 0.65: 45.0% · 0.70: 40.8% · 0.75: 40.0% · 0.80: 35.4% · 0.85: 33.5% · 0.90: 33.5%. Chosen: **0.55**.

## 3. Baseline results on the development feeds

Source: `results/eval/baseline-dev.json`. Written by `uv run feedmapper evaluate baseline`. The
data fingerprint inside the file names the exact feeds and gold files scored. A test fails if
the committed file differs from a fresh run.

| Group | Correct | Rate | 95% interval |
|---|---|---|---|
| All development columns | 215/423 | 50.8% | 46.1%–55.6% |
| Tuning feeds (suppliers 1–5) | 133/260 | 51.2% | 45.1%–57.2% |
| Checking feeds (suppliers 6–8) | 82/163 | 50.3% | 42.7%–57.9% |

The checking feeds score about the same as the tuning feeds, so the threshold did not over-fit.

**By kind of mess:**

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

**By gold answer:**

| Group | Correct | Rate | 95% interval |
|---|---|---|---|
| no match | 105/111 | 94.6% | 88.7%–97.5% |
| one target | 110/299 | 36.8% | 31.5%–42.4% |
| several targets | 0/13 | 0.0% | 0.0%–22.8% |

**"No match":**

| Measure | Count | Rate | 95% interval |
|---|---|---|---|
| No-match precision | 114/254 | 44.9% | 38.9%–51.0% |
| No-match recall | 105/111 | 94.6% | 88.7%–97.5% |
| Partial overlap (never counted correct) | 6/423 | 1.4% | 0.7%–3.1% |

### What the baseline gets wrong

All 208 wrong answers were read by hand, looking for any that the gold file had wrongly marked.
None was found. The errors fall into three groups:
- **"No match" for a column that has a target (140).** These are headers that share no wording with
  the field name: `MOQ`, `Barcode`, `Search Terms`, `QOH`, `Marketing Copy`, `Fit` for target
  gender. Most of the baseline's score on no-target columns comes from this same habit.
- **The wrong target (62).** These are look-alike names: `Wt (g)` → width, `COO` → color,
  `Axle Material` → saddle material, `Bar Type` → battery type, `Brake System` → brake fluid base.
- **A target for a column that has none (6).** For example, `Trade Price` → price and
  `Valve mm` → valve type.

Merged columns can never be right: the baseline returns one target at most.

Reading the failures also showed one bug, now fixed. The unit list included the single letters `h`
and `m`, so the header `H mm` normalised to an empty string. The fix did not change any score.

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

**Settings.** Model `claude-opus-5-5` at effort `medium`, through the Message Batches API at half
price, with the system prompt cached. Every results file records the model, effort and a hash of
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
would be checked (H3). For comparison, the baseline's similarity score reaches 95% accuracy only
for the top 5.4% of columns, and 99% overall would need 91.7% of columns checked
(`results/eval/baseline-dev.json`).

**Failure handling.** A reply that errors, expires, is refused or is cut off is saved to read and
resubmitted on the next run of the same command. A column missing from a reply is scored as "no
match" with confidence 0 and counted in the file's `issues`.

## 5. Trial (9 Dec 2026)

Ten columns of supplier `s01-alder`, one standard call per variant, run by the owner. Files:
`results/eval/trial-{A,B,C}.json`; raw replies in `results/runs/trial-*/`.

| Variant | Right | Cost (£) | Output tokens |
|---|---|---|---|
| A | 9/10 | 0.0185 | 525 |
| B | 9/10 | 0.0248 | 849 |
| C | 9/10 | 0.0330 | 775 |

No reply was cut off, and none had missing, duplicated or invalid entries.

**Every wrong answer, read:**
- **A: `UOM` → no match (gold: weight).** With names only, "unit of measure" reads as a sales unit.
  B and C, which see the value `g`, both got it right.
- **B and C: `Vendor Part No` → sku (gold: mpn).** Both reasons say the column could be the
  manufacturer's part number. The trial showed the model only ten columns, so `Cat No`, the
  supplier's real code, was not in view. C's reason for `UOM` makes the same point about `Net
  Weight`. These two errors come from the trial's design, not the mapper: the full runs show every
  column. "Vendor part number" is still a genuinely ambiguous header, and it is watched in the full
  runs. The gold file is not changed after a run.

**Confidence.** The three wrong answers had confidence 0.55–0.60. Twenty-three of the 27 right
answers had 0.85 or more. That is an early sign for H2, from far too few columns to rely on.

**Decision: no change to the mapper before the full runs.** No failure pointed to a fault in the
prompt or the parser. Real token use was far below the estimate's thinking allowance, so the full
runs should cost about £1 per variant, against the £2.43–2.57 upper bound.
