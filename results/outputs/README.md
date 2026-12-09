# Platform outputs (synthetic)

**Every product here is synthetic.** Written by `feedmapper publish` from the variant K enrichment run
(decision D31) and the synthetic offers file. Do not edit by hand: run the command again.

- `shopify-products.csv`: Shopify product CSV.
- `woocommerce-products.csv`: WooCommerce product CSV.
- `google-merchant-products.tsv`: Google Merchant Center product data, tab-separated.
- `review-queue.csv`: values held back for a person, with the reason. Write decisions in
  `data/review/decisions.csv` (accept, reject or a replacement value), then publish again.

Format rules and sources: `docs/DECISIONS.md`, D32 and D33. Results: `docs/EVALUATION.md`, section 9.
