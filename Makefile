# Every target has a PowerShell equivalent in make.ps1 (e.g. `./make.ps1 check`).
.PHONY: check lint test personal commits preflight feeds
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
