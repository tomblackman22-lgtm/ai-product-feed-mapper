# Data

**Everything under `data/feeds/` and `data/gold/` is synthetic.** All suppliers, brands,
products, codes and prices are invented by `src/feedmapper/generate.py`. Barcodes use GS1
restricted-circulation prefixes, so none can belong to a traded product. Nothing comes from a
real supplier, employer or customer.

| Path | What | Who may read it |
|---|---|---|
| `schema/target_schema.json` | Target marketplace schema (61 fields) | Anyone |
| `schema/NOTICE.md` | Source licences and attribution | Anyone |
| `feeds/<split>/S0n.csv` | Supplier feeds: column names and rows | Mappers and evaluation |
| `feeds/manifest.json` | Seed, splits, column counts | Anyone |
| `gold/<split>/S0n.json` | Correct target set for every column | **Evaluation only, never a mapper** |

Regenerate with `make feeds` (or `./make.ps1 feeds`). A test checks that the committed files
equal a fresh run with the default seed. See `docs/DATA.md` for the method.
