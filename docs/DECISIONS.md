# Decisions

One entry per significant choice, including abandoned approaches. Newest last.

## Research

**R1 Target schema: Shopify Standard Product Taxonomy (8 Dec 2026).**
- **Licence:** MIT (repo `LICENSE`, "Copyright (c) Shopify").
- **Version:** stable releases are assets at
  `github.com/Shopify/product-taxonomy/releases/latest/download/<asset>.gz`. The repo's committed
  `dist/` is deprecated (README: removal 31 Oct 2026), and its `VERSION` reads `2027-01-unstable`.
  The latest stable release downloaded is **2026-08**.
- **Structure:** 26 verticals, 14,606 categories, 8,240 attributes. Every attribute has a description.
- **Cycling:** 310 categories, 104 of them under "Bicycle Parts" (brake pads, rotors, cassettes,
  chains, pedals, saddles…), and 232 distinct attributes.
- **Gap:** no core product fields (SKU, GTIN, price, weight, brand).

**R2 Core fields: schema.org.** The vocabulary is licensed CC BY-SA 3.0 by its sponsors
(https://schema.org/docs/terms.html, https://schema.org/docs/faq.html). It supplies `Product` /
`Offer` properties for the identity, price and logistics fields missing from R1. ShareAlike
applies to files carrying its text, so those files are marked CC BY-SA 3.0 with attribution.
schema.org was not reachable directly from this environment; the licence was confirmed by a
search restricted to schema.org.

**R3 Rejected targets.**
- **Google product taxonomy:** categories only, no attributes, and no clear reuse licence found.
- **GS1 GPC:** governed by the GS1 IP policy, not an open licence.

**R4 Model and price (8 Dec 2026).**
- **Default model:** `claude-opus-5-5`.
- **Prices per million tokens:**
  - Opus 5.5: $4 in, $20 out.
  - Sonnet 5.5: $2 in, $10 out.
  - Haiku 5.5: $0.10 in, $0.50 out.
- **Effort:** Opus 5.5's thinking cannot be disabled, so effort is the only control (default
  `medium`). `temperature` is rejected, so repeats vary through the model alone.
- **Sources:** Anthropic's current model and pricing reference.
- **SDK:** Python `anthropic` 2.18.0.

## Environment

**E1 API key.**
- **How it reaches the process:** the SDK reads `ANTHROPIC_API_KEY` from the process environment.
- **This cloud environment:** it is an environment variable on the owner's environment, loaded
  when a session starts, so a session started before the key was added cannot see it.
- **Windows:** sign in with `ant auth login`, which the SDK picks up, or set a user environment
  variable `ANTHROPIC_API_KEY`.
- **Safety:** the key is never read, printed or committed by project code. Network secrets
  cannot carry Anthropic keys in this environment.

**E2 Git identity.** Author and committer email is the owner's GitHub no-reply address
`296997766+tomblackman22-lgtm@users.noreply.github.com`, derived from the repository owner's
account id. Commits merged on the GitHub website use committer `noreply@github.com`, which CI
also allows.

## Design

**D1 Cost safety.** Every paid call is appended to `results/costs.jsonl` (tokens, rates, £) and
`docs/COSTS.md` is regenerated from it. Each paid step checks that its worst-case estimate
cannot take total spend past the £15 cap. Prompt-cache writes and reads are priced at 1.25×
and 0.1× the input rate.

**D2 Resumable paid runs.** Each item's result is written atomically as soon as it arrives. A
re-run skips finished items, so a failure part-way loses nothing and nothing is paid for twice.

**D3 Personal-details scan.**
- **Email addresses:** any email not on an allow-list (no-reply and example domains) fails.
  This catches the owner's address without writing it into the repo.
- **Windows paths:** user-profile paths fail.
- **Other owner details:** the employer's name and anything else are read from the encrypted
  repository secret `PERSONAL_PATTERNS`, so the patterns never appear in the repo. CI fails if
  the secret is missing.
- **Matching:** owner patterns are matched as whole words and case-sensitively, so a company
  name that is also an ordinary English word does not fail on normal prose.
- **Output:** hits are reported without echoing the pattern.

**D4 Commit check.** Every commit's author and committer must be a no-reply address, and no
message may start with "fix", "wip" or "update".

**D5 Tests never use the network.** An autouse fixture makes any socket connection raise.

**E3 Email privacy check (8 Dec 2026).** GitHub's temporary pull-request merge commit for
PR #1 was authored with the owner's personal address, showing that the account's email
privacy setting was off. CI's commit check now inspects a pull request's real commits, and
the owner turned the setting on before the first merge. The real merge commit on `main` is
checked by CI on push.

## Owner decisions (8 Dec 2026)

**O1 Plan approved** as written in `docs/PLAN.md`: a two-source target schema, sets of targets
per field, a confidence threshold frozen on development feeds, development feeds split 5 / 3,
and no new runs.

**O2 Model: Opus 5.5 through the Message Batches API** (50% off), with prompt caching of the
schema. Estimated total £5–8 against the £15 cap. Rejected: standard Opus calls (£10–15, too
close to the cap); Sonnet 5.5 (cheaper, but a weaker model for the headline result).

**O3 Marking method: the one-file offline page**, published to the owner as a private link so
it works on a phone. Rejected: a fixed chat template, which is error-prone over 120 fields and
cannot hide the model's verdict.

**O4 Credit.** Owner confirmed the Anthropic account holds more than £15 of credit.
