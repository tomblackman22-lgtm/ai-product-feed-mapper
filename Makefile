# Every target has a PowerShell equivalent in make.ps1 (e.g. `./make.ps1 check`).
.PHONY: enrich-estimate enrich-trial enrich-run check lint test personal commits preflight feeds heldout world schema baseline estimate trial run publish live-estimate live-run site report
UV := uv run -q

check: lint test personal commits

lint:
	$(UV) ruff check .
	$(UV) ruff format --check .

test:
	$(UV) pytest -q

personal:
	$(UV) python scripts/check_personal.py

commits:
	$(UV) python scripts/check_commits.py

preflight:
	$(UV) feedmapper preflight

feeds:
	$(UV) feedmapper generate

# Held-out feeds and the marking page (no gold: the owner writes it).
heldout:
	$(UV) feedmapper heldout

# Synthetic web, damaged records and truth for the enrichment test.
world:
	$(UV) feedmapper world

# Needs the network: rebuilds data/schema/target_schema.json from the pinned sources.
schema:
	$(UV) python scripts/build_target_schema.py

baseline:
	$(UV) feedmapper evaluate baseline

estimate:
	$(UV) feedmapper estimate

# Paid. Usage: make trial V=A, make run V=A
trial:
	$(UV) feedmapper trial $(V)

run:
	$(UV) feedmapper run $(V)

# Enrichment. Estimate is free; trial and run are PAID. Usage: make enrich-trial V=R (R, N or K)
enrich-estimate:
	$(UV) feedmapper enrich estimate

enrich-trial:
	$(UV) feedmapper enrich trial $(V)

enrich-run:
	$(UV) feedmapper enrich run $(V)

publish:
	$(UV) feedmapper publish

live-estimate:
	$(UV) feedmapper live estimate

live-run:
	$(UV) feedmapper live run

site:
	$(UV) feedmapper site

report:
	$(UV) feedmapper report
