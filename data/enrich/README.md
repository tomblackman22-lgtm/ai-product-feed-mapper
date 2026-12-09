# Enrichment test data (synthetic)

**Everything in this folder is synthetic.** Every product, brand, page, site and value is invented by
`feedmapper world` (seed 5). Sites use the reserved `.example` domain, and barcodes use GS1's
restricted-circulation prefix 2.

- `web/pages.jsonl`: the offline web the enrichment agent searches. A page has an id, a url, a title
  and its text. Manufacturer pages are right. Retailer pages leave details out, word them
  differently and sometimes get them wrong. Some products have a sibling with a part number one
  character away.
- `records.jsonl`: 40 damaged product records. Each keeps its name, brand and category, but some
  details have been removed and some made wrong.
- `truth/truth.json`: the true values, what was done to each record, and which product each page
  describes. Only the scoring reads it; the agent's tools refuse to.

Because the truth is known by construction, nobody writes an answer key (`docs/DECISIONS.md`, D24).
