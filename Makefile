# Every target has a PowerShell equivalent in make.ps1 (e.g. `./make.ps1 check`).
.PHONY: check lint test personal commits preflight feeds heldout world schema baseline estimate trial run report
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

report:
	$(UV) feedmapper report
