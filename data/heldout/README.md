# Held-out feeds (synthetic)

**All product data in this folder is synthetic.** Every brand, product, code and price is invented by
`feedmapper heldout` (seed 4). Barcodes use GS1's restricted-circulation prefix 2.

The column headers copy three published export formats (Shopify product CSV, WooCommerce product CSV,
Google Merchant Center product data); sources and reasons are in `docs/DECISIONS.md`, D23.

- `feeds/`: one CSV per layout. This is all a mapper may read.
- `gold/`: the owner's correct mapping for every column, written on the marking page
  (`tools/marking.html`) before any mapper run on these feeds.
- `manifest.json`: the seed, the layouts and the header source of each.

None of these feeds was used to build or tune the mapper, which was frozen as `mapper-v1` first.
