# Data: target schema and synthetic development feeds (Phase 1)

**All product data in this project is synthetic.** Suppliers, brands, products, codes and
prices are invented by a seeded generator. Nothing comes from a real supplier, employer or
customer, and no licensed automotive data standard is used.

## 1. Target schema

`data/schema/target_schema.json` holds **61 target fields**: 28 core fields and 33 category
attributes across 10 cycling categories. `scripts/build_schema.py` builds it from the subset
named in `config/schema_subset.yaml`.

| Part | Source | Release | Licence | Count |
|---|---|---|---|---|
| Core fields (`core.*`) | schema.org `Product` / `Offer` properties | 30.1 | CC BY-SA 3.0 | 28 |
| Category attributes (`attr.*`) | Shopify Standard Product Taxonomy | 2026-08 | MIT | 33 |

- **Recorded for each source:** the build records each source file's SHA-256 checksum in the
  schema file. Attribution and the full MIT notice are in `data/schema/NOTICE.md`.
- **Licence of the schema file:** because the core descriptions are schema.org text, the
  schema file is shared under CC BY-SA 3.0.
- **Where schema.org came from:** the schema.org website is blocked from the build
  environment, so the release file was taken from the schema.org project's own GitHub
  repository (`data/releases/30.1/`). That is the same file, with its checksum recorded.

**Core fields.** Every core field carries a `rule`, which is this project's own definition
for the fictional marketplace. The three rules that matter most for scoring:
- `core.price` is the consumer price **including VAT**.
- `core.weight` is the weight of the item itself, not the shipping weight.
- `core.sku` is the seller's own stock code, which is distinct from `core.mpn`.

**Categories:**

| Category | Taxonomy id |
|---|---|
| Brake pads | sg-4-4-2-1-5 |
| Brake rotors | sg-4-4-2-1-3 |
| Cassettes and freewheels | sg-4-4-2-4-2 |
| Chains | sg-4-4-2-4-4 |
| Tyres | sg-4-4-2-21 |
| Inner tubes | sg-4-4-2-22 |
| Saddles | sg-4-4-2-13 |
| Pedals | sg-4-4-2-4-7 |
| Lights | sg-4-4-1-30 |
| Handlebar grips | sg-4-4-1-12-3 |

**Changes from the Phase 0 plan:**
- **61 targets, not about 70; 33 attributes, not about 45.** Shopify gives each cycling
  category only 4 to 10 attributes, and most of those are shared (colour, pattern, bike type).
  Reaching 45 would have meant adding categories whose attributes duplicate ones already in
  the subset.
- **Categories left out because they duplicate attributes.** The taxonomy contains several
  fields that mean the same thing. For example, `cassette-speed-compatibility`,
  `drivetrain-speed-compatibility` and `compatible-drivetrain-speeds` all record speeds;
  `tread-pattern-type` and `bicycle-tire-tread-pattern` both record tread. Cranks,
  chainrings, calipers and tubeless tyres were left out so that every supplier column has one
  defensible answer. A real marketplace schema would have these overlaps; this experiment
  measures mapping, not schema clean-up.
- **No numeric attributes.** The taxonomy has no rotor diameter, cassette range, tyre TPI or
  light output. Supplier columns carrying these have **no target**, which is realistic: a
  marketplace schema never covers every column a supplier sends.

## 2. Synthetic supplier feeds

Run `make feeds` (or `./make.ps1 feeds`, or `feedmapper generate --seed N`). The default seed
is 20261209.

| Split | Suppliers | Use | Columns | No-target columns |
|---|---|---|---|---|
| dev | S01–S05 | Prompt development (Phase 3) | 233 | 38 |
| check | S06–S08 | Overfitting check only; never used to tune | 144 | 28 |

- **Each supplier:** sells 4 to 7 of the 10 categories. Its feed has 42 to 53 columns and
  24 product rows. A product leaves blank the attribute columns that don't apply to its
  category.
- **Header style:** each supplier uses one style (Title Case, UPPER or snake_case).
  Column order is shuffled locally.
- **Reproducibility:** the same seed gives byte-identical files. A test regenerates
  everything and compares it with the committed files.

**Mess kinds.** Each column is tagged with one or more kinds. A column can carry several, so
the counts below overlap:

| Kind | Example (synthetic) | dev | check |
|---|---|---|---|
| clean | `Brand`, `Valve` | 68 | 45 |
| abbreviation | `Mfr Part No`, `Pad Cmpd`, `Qty Avail` | 70 | 29 |
| jargon | `Compound`, `Bolt Pattern`, `Hero Shot`, `Make` | 43 | 25 |
| no_target | `Internal Bin Loc`, `Cost Price`, `Lumens` | 38 | 28 |
| split (several columns, one target) | `Weight` + `Weight UOM`; `Image Path` + `Image File` | 18 | 6 |
| near_duplicate | `RRP inc VAT` / `RRP ex VAT`; `Weight` / `Shipping Weight (g)` | 10 | 6 |
| merged (one column, several targets) | `Dims LxWxH (cm)`, `Stock Status (Qty)`, `Size / Colour` | 8 | 5 |
| unit_in_name | `Lead Time (days)`, `Weight (g)` | 7 | 7 |
| inconsistent_values | `250g` / `0.250 kg`; `11-34` / `11–34T` / `11/34` | 7 | 5 |

Every feed contains at least one merged, split, near-duplicate, no-target and
inconsistent-values column. A test checks this.

**Values.** Brands are invented from syllables. Model names, SKUs, part numbers, prices,
stock and dates are random within plausible ranges. Attribute values come from the
taxonomy's own value lists. Five lists were narrowed: battery size, material, pattern, and
cleat system (whose taxonomy values name real companies), plus a few others that make no
sense for cycling parts. Barcodes have valid check digits and start with 2, a GS1
restricted-circulation prefix.

## 3. Gold mappings

For each feed, `data/gold/<split>/S0n.json` lists every column, in feed order, with:
- **`targets`:** the exact set of correct targets. An empty set means "no match". Merged
  columns have 2 or 3 targets. Each part of a split column has its one target.
- **`kinds`:** the mess kinds above.
- **`accept`** (rare): alternative target sets, fixed in advance, that also count as
  correct. So far only `Short Description` has one: it may be mapped to `core.description`
  or to no match.

Rules that settle the hard cases:
- **Prices:** an ex-VAT price has no target, because `core.price` includes VAT. Cost and
  trade prices have no target.
- **Speeds:** a speeds column is filled only for cassettes and maps to
  `attr.cassette-speed-compatibility`.
- **Near-duplicates:** carton barcodes, shipping weight and stock on order have no target.
- **Brand and manufacturer:** `core.brand` and `core.manufacturer` are kept distinct. A
  `Make` column maps to brand.

**Isolation.** Only `src/feedmapper/gold.py` reads gold files. Only the generator writes
them, and only the evaluation (from Phase 2) may read them. `tests/test_gold_guard.py`
enforces this in two ways:
- **Static check:** it fails if any other module imports the gold reader, uses its names,
  or contains a gold path.
- **Runtime check:** an audit hook makes any file access under `data/gold/` raise an error.
  Mapper tests in later phases will run inside this guard.

## 4. Known limits

- **Small counts for some kinds.** merged has 8 dev columns, near_duplicate 10,
  inconsistent_values 7 and unit_in_name 7. Results broken down by these kinds will have
  wide intervals, and the reports will show those intervals.
- **One author wrote both the generator and the gold.** The mess is what one person thought
  of, and the gold follows rules written by that same person. The held-out layouts written
  by the owner in Phase 4 are the real test of whether results carry over.
- **The generator has its own habits.** For example, every `Image Path` holds the same URL
  base. A mapper tuned on the dev feeds may learn such habits. The check split exists to
  catch this before the held-out test.
