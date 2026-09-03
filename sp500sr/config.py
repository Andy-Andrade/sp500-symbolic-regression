from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent


@dataclass
class UniverseConfig:
    source: str
    cache_path: Path
    refresh_days: int


@dataclass
class DataConfig:
    start_date: str
    end_date: str
    raw_dir: Path
    combined_path: Path
    max_retries: int


@dataclass
class Config:
    universe: UniverseConfig
    data: DataConfig
    raw: dict


def load_config(path: Path | str = REPO_ROOT / "config.yaml") -> Config:
    with open(path, "r") as f:
        raw = yaml.safe_load(f)

    universe = raw["universe"]
    data = raw["data"]

    return Config(
        universe=UniverseConfig(
            source=universe["source"],
            cache_path=REPO_ROOT / universe["cache_path"],
            refresh_days=int(universe["refresh_days"]),
        ),
        data=DataConfig(
            start_date=data["start_date"],
            end_date=data["end_date"],
            raw_dir=REPO_ROOT / data["raw_dir"],
            combined_path=REPO_ROOT / data["combined_path"],
            max_retries=int(data["max_retries"]),
        ),
        raw=raw,
    )
