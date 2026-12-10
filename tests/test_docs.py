"""Phase 8: the documents the brief requires, in the order it asks, with no planning files and no
broken links. Figures are checked by tests/test_report.py."""

import re

from feedmapper.config import ROOT

REQUIRED = (
    "README.md",
    "docs/EVALUATION.md",
    "docs/DATA.md",
    "docs/ARCHITECTURE.md",
    "docs/DECISIONS.md",
    "docs/COSTS.md",
    "docs/IDEAS.md",
    "docs/PLAYBOOK.md",
    "docs/index.html",
)
README_ORDER = (
    "## Results",
    "## Demo",
    "## How it works",
    "## What it gets wrong",
    "## About the data",
    "## Run it yourself",
    "## How this was built",
    "## Limits, and what I would do next",
)
LINK = re.compile(r"\]\(([^)\s]+)\)")


def test_required_documents_exist():
    for f in REQUIRED:
        assert (ROOT / f).is_file(), f


def test_readme_sections_come_in_the_briefs_order():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    positions = [text.find(h + "\n") for h in README_ORDER]
    assert all(p > 0 for p in positions), dict(zip(README_ORDER, positions, strict=True))
    assert positions == sorted(positions)
    first = text.split("\n## ")[0]
    assert first.startswith("# AI Product Feed Mapper\n\nAn AI agent")
    assert "```mermaid" in text and "docs/screenshot.jpg" in text


def test_no_planning_files_remain():
    names = {p.name.lower() for p in ROOT.rglob("*.md") if ".venv" not in p.parts}
    assert "plan.md" not in names and "handback.md" not in names
    for p in [ROOT / "README.md", *(ROOT / "docs").glob("*.md")]:
        assert "docs/PLAN.md" not in p.read_text(encoding="utf-8"), p.name


def test_relative_links_resolve():
    for p in [ROOT / "README.md", *(ROOT / "docs").glob("*.md")]:
        for target in LINK.findall(p.read_text(encoding="utf-8")):
            if target.startswith(("http://", "https://", "#", "mailto:")):
                continue
            path = (p.parent / target.split("#")[0]).resolve()
            assert path.exists(), f"{p.name}: broken link {target}"


def test_documents_named_in_the_readme_exist():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    for name in set(re.findall(r"docs/[A-Z]+\.md", text)):
        assert (ROOT / name).is_file(), name
