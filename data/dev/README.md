# Development feeds (synthetic)

**All data in this folder is synthetic.** Every supplier, brand, product, code and price is invented
by `feedmapper generate` (seed 1). Barcodes use GS1's restricted-circulation prefix 2, which no real
product carries.

- `feeds/`: one CSV per fictional supplier. This is all a mapper may read.
- `gold/`: the correct mapping for every column of every feed. Only the evaluation reads these.
- `manifest.json`: the seed, the suppliers, and which are used for tuning (5) and which only for checking (3).

Regenerate with `uv run feedmapper generate`. A test fails if these files differ from what the generator
produces. See `docs/DATA.md`.
