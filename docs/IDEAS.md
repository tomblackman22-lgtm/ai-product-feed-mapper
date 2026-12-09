# Ideas (out of scope; not built)

- Value normalisation (units, ranges) beyond what validation needs.
- Category prediction for each product row.
- Generator v2 answer-key gaps found by the Phase 3 runs (not applied to v1, whose gold is fixed):
  accept "no match" for the gross figure in a gross/free stock pair; accept
  `drivetrain-speed-compatibility` for speed counts, as was done for the e-bike pair; state
  whether package dimensions count as product dimensions; decide whether a second size column
  maps to `size`.
- Harder development feeds written without a model, so development accuracy is less optimistic.
- **Product enrichment (owner, 9 Dec; the candidate next project).** Mapping moves a supplier's
  values into the right fields; it cannot supply values the supplier left out or got wrong. While
  writing the held-out answers the owner found many columns that need more than a mapping: sizes
  to split into separate dimensions, materials to confirm, gender and bundle fields with no target,
  each marketplace's own category tree. The proposal: an LLM takes everything known about a product,
  researches it (manufacturer site, other retailers), matches it to the same product elsewhere and
  fills or corrects its attributes, with sources. It needs web research and its own way of checking
  answers, so it is a separate project. Related needs from the same notes: more than one price
  field (RRP with a sale price, and the sale's dates), a cost-price field hidden from customers, and
  custom attributes for fields the schema lacks.

## A harder synthetic web (from the Phase 5 trial, 9 Dec 2026)
The research trial scored 51/51 with no decoy picked, so the test world may be too easy to separate
good agents from great ones. A harder version could hide some values only on retailer pages that
disagree with each other, leave the manufacturer page out for some products, or make decoy pages
rank first. The planned runs stay on the current world (agreed before any results), so this would be
a second, separately reported world.
