# Notices for data/schema/target_schema.json

`target_schema.json` combines material from two sources. It is built by
`scripts/build_schema.py` from the files named, with checksums, in its `sources` block.

## schema.org (core field names and descriptions)

Descriptions of the `core.*` targets are taken from schema.org release 30.1
(<https://schema.org>), shortened to their first sentence. schema.org content is licensed
under the Creative Commons Attribution-ShareAlike 3.0 licence
(<https://creativecommons.org/licenses/by-sa/3.0/>). Because of this, `target_schema.json` is
shared under CC BY-SA 3.0 as well. The `rule` text on each core field is this project's own.

## Shopify Standard Product Taxonomy (categories and attributes)

Category names, attribute names, descriptions and values come from the Shopify Standard
Product Taxonomy, release 2026-08 (<https://github.com/Shopify/product-taxonomy>), under
the following licence:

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
