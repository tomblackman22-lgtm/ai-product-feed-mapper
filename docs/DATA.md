# Data

**All product data in this project is synthetic.** Every supplier, brand, product, code and price is
invented. The target schema comes from two openly licensed sources. This file describes both, and
the rules for what counts as a correct mapping.

## 1. Target schema

`data/schema/target_schema.json`, built by `scripts/build_target_schema.py` from the sources pinned
(with SHA-256 hashes) in `config/schema_subset.yaml`. Licence notices: `data/schema/LICENCES.md`.

| Part | Source | Release | Licence | Fields |
|---|---|---|---|---|
| Core product fields | schema.org `Product` / `Offer` properties | v30.1 | CC BY-SA 3.0 | 25 |
| Category attributes | Shopify Standard Product Taxonomy | v2026-08 | MIT | 41 |

**Core fields (25):** name, description, sku, gtin, mpn, brand, manufacturer, model, category, url,
image, keywords, weight, width, height, depth, size, price, priceCurrency, availability,
inventoryLevel, eligibleQuantity, deliveryLeadTime, itemCondition, countryOfOrigin.
schema.org's `color`, `material` and `pattern` are left out because Shopify's attributes of the same
names come with value lists.

**Categories (11) and their attributes.** Every non-extended attribute of these categories is a
target field. The lists are Shopify's own, including attributes it gives a category by inheritance
(battery fields on brake pads, for example).

| Category | Shopify id | Attributes |
|---|---|---|
| Bicycle Brake Pads | `sg-4-4-2-1-5` | battery-size, battery-type, bicycle-brake-type, brake-fluid-base, brake-pad-backing-plate-material, brake-pad-compound, color, compatible-bike-type, pattern |
| Bicycle Brake Rotors | `sg-4-4-2-1-3` | bicycle-brake-type, brake-fluid-base, brake-pad-backing-plate-material, brake-pad-compound, color, compatible-bike-type, compatible-brake-pad, pattern, rotor-construction-type, rotor-mounting-interface |
| Bicycle Brake Levers | `sg-4-4-2-1-2` | actuation-mechanism, bicycle-brake-type, brake-fluid-base, brake-lever-pull-type, brake-pad-backing-plate-material, brake-pad-compound, color, compatible-bike-type, hydraulic-fluid-type, intended-handlebar-style, pattern, reach-adjustment-type |
| Bicycle Cassettes | `sg-4-4-2-4-2-1` | cassette-speed-compatibility, color, compatible-bike-type, pattern |
| Bicycle Chainrings | `sg-4-4-2-4-3` | chainring-shape, color, compatible-bike-type, drivetrain-speed-compatibility, pattern |
| Bicycle Chains | `sg-4-4-2-4-4` | chain-coating-finish, chain-connection-type, color, compatible-bike-type, pattern |
| Bicycle Pedals | `sg-4-4-2-4-7` | battery-size, battery-type, bicycle-pedal-type, color, compatible-bike-type, compatible-cleat-system, material, pattern, pedal-spindle-material, pedal-spindle-thread-size |
| Tubeless Ready Tires | `sg-4-4-2-21-2` | color, compatible-bike-type, cycling-style, e-bike-certification-class, e-bike-speed-rating, pattern, puncture-protection-technology, tire-bead-type, tread-pattern-type |
| Bicycle Tubes | `sg-4-4-2-22` | color, compatible-bike-type, pattern, tube-weight-category, valve-type |
| Bicycle Saddles | `sg-4-4-2-13` | compatible-bike-type, cycling-style, saddle-design, saddle-material, saddle-mounting-type, saddle-padding-material, saddle-rail-material, target-gender |
| Bicycle Lights | `sg-4-4-1-30` | battery-size, battery-type, color, compatible-bike-type, pattern |

**Left out, with reasons:**
- **Extended attributes** such as "Saddle seat color" (a variant of "Color") have no description of
  their own, and the AI mapper's third version relies on descriptions.
- **Size measurements.** Shopify has no attribute for rotor diameter, tyre width or cassette range,
  so those columns can only map to schema.org's `size`, `width` and so on.

## 2. Development feeds

`data/dev/`, written by `uv run feedmapper generate` (seed 1). The same seed always gives
byte-identical files, and a test fails if the committed files differ from the generator's output.

- `feeds/*.csv`: what a mapper sees, i.e. headers and rows.
- `gold/*.json`: the correct mapping for every column. Only the evaluation reads these.
- `manifest.json`: the seed and the supplier list.

| Supplier (fictional) | File | Used for | Categories | Columns | Rows |
|---|---|---|---|---|---|
| Alder Cycle Supply | `feeds/s01-alder.csv` | tuning | Brake pads, Brake rotors, Brake levers | 49 | 48 |
| Brennick Distribution | `feeds/s02-brennick.csv` | tuning | Cassettes, Chainrings, Chains | 47 | 40 |
| Coldharbour Bike Parts | `feeds/s03-coldharbour.csv` | tuning | Tubeless-ready tyres, Inner tubes | 46 | 55 |
| Dunmore Trade Cycles | `feeds/s04-dunmore.csv` | tuning | Saddles, Pedals | 54 | 42 |
| Elsworth Components | `feeds/s05-elsworth.csv` | tuning | Brake pads, Brake rotors, Cassettes, Chains, Tubeless-ready tyres, Lights | 64 | 60 |
| Farrow Lane Cycles | `feeds/s06-farrowlane.csv` | checking only | Lights, Inner tubes, Brake pads | 45 | 45 |
| Grisedale Bike Co | `feeds/s07-grisedale.csv` | checking only | Chainrings, Pedals, Brake levers, Saddles | 60 | 50 |
| Hartcliffe Spares | `feeds/s08-hartcliffe.csv` | checking only | Tubeless-ready tyres, Brake rotors, Cassettes, Chains | 58 | 52 |

**Tuning and checking.** Suppliers 1–5 are used while the mapper is developed. Suppliers 6–8 are
only used to check it, to catch over-fitting to the generator before the held-out test
(decision O1).

### How the generator works

Each supplier has a house style: header case, a liking for abbreviations or jargon, price and
weight formats, how it writes yes/no and stock status, and whether it shortens attribute values
("Sintered" for "Sintered metal"). From its seed, each supplier draws:
1. its products, from the categories it sells;
2. its columns, from a library of column concepts (`src/feedmapper/generator/columns.py`). Each
   concept has several header spellings and a fixed correct mapping;
3. a column count within its range, inside the brief's 40–70.

**Products are invented.** Brands, models, part numbers and prices are made up. Barcodes are valid
13-digit GTINs in GS1's restricted-circulation range (prefix 2), which no real product uses.
Attribute values come from Shopify's value lists, but values that are other companies' trade marks
(named cleat systems, puncture-protection and rotor technologies, a chain connector brand) are never
used. A test checks for them.

### Kinds of mess

Each column is tagged with every kind that applies. Across the 423 development columns, 80
have no mess at all.

| Kind | Columns | Meaning |
|---|---|---|
| abbreviation | 169 | Shortened header, e.g. `Qty/Pk`, `Mfr Part #`, `COO` |
| jargon | 134 | Trade wording instead of the schema's, e.g. `Compound` for pad compound, `Fixing` for rotor mount, `Length` for depth |
| no_target | 111 | No field in the target schema, e.g. `Bin Loc`, `Trade Price`, `HS Code` |
| unit_in_name | 35 | The header carries a unit, e.g. `Wt (g)`, `Rotor Dia (mm)` |
| split | 27 | One target spread over several columns, e.g. `Weight` + `Weight Unit`, `Image 1`–`Image 3` |
| inconsistent_values | 20 | The supplier writes the column in mixed formats, e.g. `11-34`, `11–34T`, `11/34` |
| near_duplicate | 18 | Two similar columns in one file, e.g. `EAN` and `Barcode`, `Net Weight` and `Gross Weight` |
| merged | 13 | One column holding several targets, e.g. `Dims LxWxH (mm)`, `Brand / Model` |

## 3. What counts as correct

These rules are from the approved plan (decision O1).

- **Gold is a set.** Each column's gold is a set of target fields, and an empty set means "no
  match". A merged column's gold is all its targets, e.g. `Dims LxWxH (mm)` maps to
  {depth, width, height}. Each part of a split column maps to its own target: `Weight Unit` maps
  to {weight}.
- **Correct means exactly equal.** An answer is correct if it equals the gold set, or one of that
  column's alternatives. Alternatives are written into the gold file by the generator, before any
  run. Partial overlap is never correct.

**Conventions behind the gold files:**
- The supplier's own product code is `sku`, and the manufacturer's part number is `mpn`.
- `price` is the consumer selling price. Trade, cost and dealer-net prices have no target, and
  margin has none either.
- `Length` maps to `depth`, because schema.org has no length.

**Alternatives accepted in advance (every case):**

| Column concept | Gold | Also accepted | Why |
|---|---|---|---|
| Brand (`Brand`, `Make`, `Mfr`) | brand | manufacturer | The two are often the same company |
| Manufacturer | manufacturer | brand | As above |
| Hydraulic fluid (`Fluid Type`) | hydraulic-fluid-type | brake-fluid-base | Shopify has two attributes for the same thing |
| E-bike rating | e-bike-speed-rating | e-bike-certification-class | Shopify's two descriptions describe each other's field |
| Cassette range, chainring teeth, chain links | size | no match | A reasonable person could argue either way |
| Saddle width | width | size | Saddle width is sold as a size |
| RRP ex VAT | price | no match | A UK shop lists prices with VAT included |
| Gross weight | no match | weight | Shipping weight, not product weight |
| Discontinued flag | no match | availability | Related to availability, but not the same thing |

## 4. Limits

- The mess is designed. It covers the kinds in section 2, as written by one person
  (Claude Code), and real supplier files will contain mess it lacks. The owner's held-out layouts
  (Phase 4) exist to test that.
- Values are generated per category, so a pad's "Brake Type" is drawn independently of its name.
  The mapper is judged on columns, not on whether each row makes physical sense.

## 5. Enrichment: the synthetic web (Phases 4 to 7)

`data/enrich/`, written by `uv run feedmapper world` (one seed; the same seed gives byte-identical
files, and a test compares them with the committed copies). Everything in it is invented. The web's
addresses use the reserved `.example` domain, which never resolves.

- `records.jsonl`: 40 damaged supplier records, one per product. Each has the product's name, brand and
  category (in a supplier's own wording), the details the record still has, and the fields wanted.
  About half of each record's details were removed, and some were made wrong (a wrong value, a wrong
  unit). The rest are kept as they were.
- `web/pages.jsonl`: the synthetic web.
  - Most products have a manufacturer page, which is right.
  - Every product has one to three retailer pages, which word details differently, leave some out
    and get some wrong.
  - About half the products have a look-alike: a sibling with the same brand and model name and a part
    number one character different, with its own manufacturer and retailer pages.
- `offers.jsonl`: the supplier's price, stock and SKU for each product. They are kept apart from the
  record because they are not researched; publishing needs them.
- `truth/truth.json`: every product's true details, what was done to each field of its record, and which
  pages belong to which product. Only the scoring code and the publish measurements read it.

**How results are checked without anyone writing answers.** The truth is known because the generator
made the damage. Each answer is scored field by field:
- missing values filled correctly;
- wrong values corrected;
- harm, meaning correct values blanked or changed;
- values taken from a look-alike;
- values left blank for a person;
- whether each cited page really states the value.

Every rate gets a Wilson 95% interval and a range over three runs.

**Real products (the live demo).** `config/live_products.yaml` lists five real, publicly listed cycling
products, proposed by Claude and approved by the owner. `results/live/` holds what the agent found,
with the source URL for each value. These are the only real-product data in the repository. They are
unscored and labelled as real on the demo page (D24, D34).
