"""Measurement rule E7: every figure in the documents traces to a results file."""

import re

from feedmapper.config import load_settings
from feedmapper.report import DOCS, RENDERERS, outside_blocks, render

FIGURE = re.compile(r"£\s?\d[\d.,]*|\d+(?:\.\d+)?\s?%|\b\d+\.\d+\b")
# Figures that are rules or settings, not results: the Wilson interval level, the hypotheses'
# targets, the baseline's threshold grid, and the frozen review threshold.
ALLOWED = {"95%", "99%", "60%", "80%", "1%", "2%", "0.05", "0.30", "0.90", f"{load_settings().review_threshold:.2f}"}


def test_documents_match_a_fresh_render():
    for p in DOCS:
        text = p.read_text(encoding="utf-8")
        assert render(text) == text, f"{p.name} is stale: run `uv run feedmapper report` and commit"


def test_no_hand_written_results_outside_generated_blocks():
    for p in DOCS:
        loose = set(FIGURE.findall(outside_blocks(p.read_text(encoding="utf-8")))) - ALLOWED
        assert not loose, f"{p.name}: figures written by hand outside a generated block: {sorted(loose)}"


def test_every_block_in_the_documents_has_a_renderer():
    for p in DOCS:
        names = re.findall(r"<!-- auto:([a-z0-9-]+) -->", p.read_text(encoding="utf-8"))
        assert names and set(names) <= set(RENDERERS)


def test_render_fills_a_block():
    out = render("x\n<!-- auto:spend -->\nold\n<!-- /auto:spend -->\ny\n")
    assert "Spend so far: £" in out and "old" not in out
