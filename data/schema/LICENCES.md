# Licences for the target schema

`target_schema.json` is built from two openly licensed sources by `scripts/build_target_schema.py`.
The sources, releases and SHA-256 hashes are pinned in `config/schema_subset.yaml`.

## Core fields: schema.org (CC BY-SA 3.0)

The 25 core fields (the entries with `"source": "schema.org"`) use property names and descriptions
from the schema.org vocabulary, release v30.1
(https://github.com/schemaorg/schemaorg/tree/v30.1). Descriptions are cut to their first
paragraph and stripped of HTML; nothing else is changed.

schema.org is licensed under the Creative Commons Attribution-ShareAlike 3.0 licence
(https://creativecommons.org/licenses/by-sa/3.0/), according to https://schema.org/docs/terms.html.
Because `target_schema.json` contains that text, the file as a whole is made available under
CC BY-SA 3.0.

## Category attributes: Shopify Standard Product Taxonomy (MIT)

The 11 categories and the 41 attributes (the entries with `"source": "shopify"`) are taken from
the Shopify Standard Product Taxonomy, release v2026-08
(https://github.com/Shopify/product-taxonomy/releases/tag/v2026-08). The subset keeps each
attribute's name, handle, description and value list unchanged. The licence below is copied from
the repository's `LICENSE` file at that release.

```
Copyright (c) Shopify

Permission is hereby granted, free of charge, to any person obtaining
a copy of this software and associated documentation files (the
"Software"), to deal in the Software without restriction, including
without limitation the rights to use, copy, modify, merge, publish,
distribute, sublicense, and/or sell copies of the Software, and to
permit persons to whom the Software is furnished to do so, subject to
the following conditions:

The above copyright notice and this permission notice shall be
included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE
LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION
OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION
WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```
