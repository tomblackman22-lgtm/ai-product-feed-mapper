"""Settings loader. Fails loudly on anything missing or malformed."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Settings:
    model: str
    effort: str
    use_batch: bool
    pricing: dict[str, dict[str, float]]
    gbp_per_usd: float
    cap_gbp: float
    ledger: Path
    costs_doc: Path
    runs: Path
    frozen_variant: str
    enrich_model: str
    enrich_effort: str
    review_threshold: float

    def price(self, model: str) -> dict[str, float]:
        if model not in self.pricing:
            raise ConfigError(f"no price configured for model {model!r}")
        return self.pricing[model]


def load_settings(path: Path | None = None, root: Path = ROOT) -> Settings:
    path = path or root / "config" / "settings.yaml"
    try:
        d = yaml.safe_load(path.read_text(encoding="utf-8"))
    except FileNotFoundError as e:
        raise ConfigError(f"settings file not found: {path}") from e
    except yaml.YAMLError as e:
        raise ConfigError(f"{path.name}: invalid YAML: {e}") from e
    try:
        s = Settings(
            model=str(d["model"]["name"]),
            effort=str(d["model"]["effort"]),
            use_batch=bool(d["model"]["use_batch"]),
            pricing={
                k: {"input": float(v["input"]), "output": float(v["output"])}
                for k, v in d["pricing_usd_per_mtok"].items()
            },
            gbp_per_usd=float(d["gbp_per_usd"]),
            cap_gbp=float(d["budget"]["cap_gbp"]),
            ledger=root / d["paths"]["ledger"],
            costs_doc=root / d["paths"]["costs_doc"],
            runs=root / d["paths"]["runs"],
            frozen_variant=str(d["frozen"]["variant"]),
            review_threshold=float(d["frozen"]["review_threshold"]),
            enrich_model=str(d["enrich"]["model"]),
            enrich_effort=str(d["enrich"]["effort"]),
        )
    except (KeyError, TypeError, ValueError) as e:
        raise ConfigError(f"{path.name}: missing or malformed setting: {e}") from e
    if not {s.effort, s.enrich_effort} <= {"low", "medium", "high", "xhigh", "max"}:
        raise ConfigError(f"{path.name}: effort {s.effort!r} is not a valid level")
    if s.frozen_variant not in {"A", "B", "C"} or not 0.0 <= s.review_threshold <= 1.0:
        raise ConfigError(f"{path.name}: frozen variant or review threshold is invalid")
    s.price(s.model)  # each configured model must have a price
    s.price(s.enrich_model)
    return s
