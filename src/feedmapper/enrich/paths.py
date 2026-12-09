"""Where the enrichment data lives. Kept apart so the agent's tools need not import the world builder."""

from feedmapper.config import ROOT

ENRICH_DIR = ROOT / "data" / "enrich"
