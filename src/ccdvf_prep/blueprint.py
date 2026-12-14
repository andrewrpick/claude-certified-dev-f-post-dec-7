"""Post-December 7, 2026 CCDV-F exam blueprint constants and taxonomy loader."""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_TAXONOMY_PATH = REPO_ROOT / "data" / "taxonomy.yaml"
DEFAULT_DB_PATH = REPO_ROOT / "ccdvf_prep.db"
DEFAULT_SEED_BANK_DIR = REPO_ROOT / "data" / "banks" / "seed_v1"
DEFAULT_NOTES_DIR = REPO_ROOT / "data" / "notes"

TOTAL_ITEMS = 70
SCORED_ITEMS = 60
UNSCORED_ITEMS = 10
TIME_LIMIT_SEC = 120 * 60
PASSING_SCORE = 720
TARGET_SCORE = 800
MIN_SCALED_SCORE = 100
MAX_SCALED_SCORE = 1000
TARGET_PACE_SEC = 103
GOAL_PACE_SEC = 95


@dataclass(frozen=True)
class SkillSpec:
    id: str
    name: str


@dataclass(frozen=True)
class DomainSpec:
    id: str
    number: int
    name: str
    weight: float
    scored_item_count: int
    skills: tuple[SkillSpec, ...]


@lru_cache(maxsize=4)
def load_taxonomy(path: Path = DEFAULT_TAXONOMY_PATH) -> tuple[DomainSpec, ...]:
    """Load the configured 8-domain / 24-skill blueprint taxonomy from YAML."""
    raw: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    domains: list[DomainSpec] = []
    for entry in raw["domains"]:
        skills = tuple(SkillSpec(id=skill["id"], name=skill["name"]) for skill in entry["skills"])
        domains.append(
            DomainSpec(
                id=entry["id"],
                number=int(entry["number"]),
                name=entry["name"],
                weight=float(entry["weight"]),
                scored_item_count=int(entry["scored_item_count"]),
                skills=skills,
            )
        )
    return tuple(domains)


def get_domain_map(path: Path = DEFAULT_TAXONOMY_PATH) -> dict[str, DomainSpec]:
    """Return a mapping of domain ID -> DomainSpec."""
    return {domain.id: domain for domain in load_taxonomy(path)}


def get_domain_skills_map(path: Path = DEFAULT_TAXONOMY_PATH) -> dict[str, dict[str, SkillSpec]]:
    """Return a nested mapping of domain ID -> {skill ID -> SkillSpec}."""
    return {
        domain.id: {skill.id: skill for skill in domain.skills} for domain in load_taxonomy(path)
    }
