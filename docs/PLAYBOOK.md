# Playbook: taking on a new supplier

How a small e-commerce team would use this to list a new supplier's products. Nothing here was run
with a real team. It is the process the measurements support, with the checks the code already has.

## Roles

- **Catalogue lead:** owns the review threshold, signs off a supplier before its first products go
  live, and decides when to stop trusting the agent (below).
- **Reviewer:** clears the review queue. They need to know the product area, not the code. Most
  queued values arrive with the agent's proposal and a source, so most of the work is opening the
  page and confirming.
- **Whoever runs the job:** runs the agent and `feedmapper publish`, and watches cost.

## Step by step

1. **Load the supplier's file** as records: name, brand and category always, plus whatever details
   the supplier gives. Keep price, stock and SKU in a separate offers file: the agent does not
   research them.
2. **Trial on about ten products first.** Check the cost per product and read every answer. Look
   at each cited source to see whether the supplier's site, the manufacturer or a retailer is doing
   the work.
3. **Run the full file.** It is resumable, so a crash costs only the product in progress.
4. **Publish.** `feedmapper publish` writes the three platform files and the review queue. A
   validator problem in any file stops it.
5. **Clear the queue.** For each row, the reviewer writes `accept`, `reject` or the right value in
   `data/review/decisions.csv`, then publishes again. Use reject when the field should stay empty.
6. **Spot-check what was published,** not just the queue. For a new supplier, take about twenty
   published values at random and check each against its source. Every published value has one.
7. **Upload** to a draft or unpublished channel first, read the platform's own import report, then
   go live.

## The review threshold

- It is set in `config/settings.yaml` (`frozen.review_threshold`). Values at or above it are
  published; everything below goes to a person.
- It was chosen on synthetic development data, where every published value was right
  (docs/EVALUATION.md, section 9). Real suppliers will be harder, so treat it as a starting point.
- **Revisit it per supplier.** If the spot-check in step 6 finds a wrong published value, raise the
  threshold for that supplier and re-check. If a month of reviews shows the queue's proposals are
  nearly always right at some confidence below the threshold, it can come down there.
- **Keep the other gates whatever the threshold is.** A value must also be valid: a real weight, a
  barcode with a correct check digit, a country that can be coded, and a value the taxonomy lists.

## Before a feed goes live

- [ ] All three files pass their validators (`feedmapper publish` reports 0 problems).
- [ ] The review queue is empty, or what is left is deliberately left blank.
- [ ] The spot-check of published values found nothing wrong.
- [ ] Products the category rules could not place are fixed. They are written as drafts until then.
- [ ] Barcodes are real GS1 numbers. Google rejects restricted-range barcodes, so the Google feed
      leaves them out (D33).
- [ ] The platform's own import report, from a draft upload, is clean.

## When to stop trusting the agent

Stop publishing automatically for a supplier, and send everything to review, when any of these
happen:

- A spot-check finds a published value that is wrong. One wrong value at high confidence means the
  confidence is not reliable for this supplier.
- Most sources for a supplier are retailer pages rather than the manufacturer's. Retailers are where
  the synthetic tests put the errors.
- The supplier sells products with near-identical names or part numbers (sizes, years, colourways).
  The look-alike test here was too easy to prove the agent safe against them.
- The queue's proposals start being wrong more often than right.
- The model or its instructions change. Re-run the measured test (`feedmapper enrich run K`) before
  trusting the new version.

Start trusting it again only after a fresh trial and a clean spot-check.
