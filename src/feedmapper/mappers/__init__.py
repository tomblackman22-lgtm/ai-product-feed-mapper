"""Mappers: the name-matching baseline (Phase 2) and the AI mapper (Phase 3).

A mapper gets a feed (feedmapper.feeds) and the target schema (feedmapper.schema), and nothing else.
It must not import feedmapper.gold or feedmapper.generator, or open anything under a gold/ directory.
tests/test_gold_isolation.py checks every module in this package, and everything it imports.
"""
