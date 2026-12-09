# PowerShell equivalent of the Makefile. Usage: ./make.ps1 <target>
param([Parameter(Position = 0)][string]$Target = "check", [Parameter(Position = 1)][string]$Variant = "")
$ErrorActionPreference = "Stop"

function Invoke-Step([string[]]$Cmd) {
    & uv run -q @Cmd
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

switch ($Target) {
    "lint"      { Invoke-Step @("ruff", "check", "."); Invoke-Step @("ruff", "format", "--check", ".") }
    "test"      { Invoke-Step @("pytest", "-q") }
    "personal"  { Invoke-Step @("python", "scripts/check_personal.py") }
    "commits"   { Invoke-Step @("python", "scripts/check_commits.py") }
    "preflight" { Invoke-Step @("feedmapper", "preflight") }
    "feeds"     { Invoke-Step @("feedmapper", "generate") }
    "heldout"   { Invoke-Step @("feedmapper", "heldout") }
    "world"     { Invoke-Step @("feedmapper", "world") }
    "schema"    { Invoke-Step @("python", "scripts/build_target_schema.py") }
    "baseline"  { Invoke-Step @("feedmapper", "evaluate", "baseline") }
    "estimate"  { Invoke-Step @("feedmapper", "estimate") }
    "trial"     { Invoke-Step @("feedmapper", "trial", $Variant) }
    "run"       { Invoke-Step @("feedmapper", "run", $Variant) }
    "publish"   { Invoke-Step @("feedmapper", "publish") }
    "live-estimate" { Invoke-Step @("feedmapper", "live", "estimate") }
    "live-run"  { Invoke-Step @("feedmapper", "live", "run") }
    "site"      { Invoke-Step @("feedmapper", "site") }
    "report"    { Invoke-Step @("feedmapper", "report") }
    "enrich-estimate" { Invoke-Step @("feedmapper", "enrich", "estimate") }
    "enrich-trial"    { Invoke-Step @("feedmapper", "enrich", "trial", $Variant) }
    "enrich-run"      { Invoke-Step @("feedmapper", "enrich", "run", $Variant) }
    "check"     { foreach ($t in "lint", "test", "personal", "commits") { & $PSCommandPath $t; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE } } }
    default     { Write-Error "Unknown target '$Target'. Use: check, lint, test, personal, commits, preflight, feeds, heldout, world, schema, baseline, estimate, trial <A|B|C>, run <A|B|C>, publish, live-estimate, live-run, site, report, enrich-estimate, enrich-trial <R|N|K>, enrich-run <R|N|K>"; exit 2 }
}
