# Ideas (out of scope; not built)

- Value normalisation (units, ranges) beyond what validation needs.
- Category prediction for each product row.
- Generator v2 answer-key gaps found by the Phase 3 runs (not applied to v1, whose gold is fixed):
  accept "no match" for the gross figure in a gross/free stock pair; accept
  `drivetrain-speed-compatibility` for speed counts, as was done for the e-bike pair; state
  whether package dimensions count as product dimensions; decide whether a second size column
  maps to `size`.
- Harder development feeds written without a model, so development accuracy is less optimistic.
