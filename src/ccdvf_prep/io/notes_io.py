"""Markdown study guide loader, skill-section extractor, and full-text search."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from ccdvf_prep.blueprint import DEFAULT_NOTES_DIR

_FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?)\n---\s*\n", re.DOTALL)
_MARKER_RE = re.compile(r"^<!--\s*(skill|section):\s*([a-zA-Z0-9_\-]+)\s*-->$", re.MULTILINE)
_H1_RE = re.compile(r"^#\s+(.+)$", re.MULTILINE)


@dataclass(frozen=True)
class SkillGuideSection:
    domain: str | None
    skill_id: str
    title: str
    body_md: str
    source_path: Path


@dataclass(frozen=True)
class StudyGuide:
    slug: str
    title: str
    domain: str | None
    summary: str
    body_md: str
    skill_sections: dict[str, SkillGuideSection]
    source_path: Path


@dataclass(frozen=True)
class StudyGuideMatch:
    guide: StudyGuide
    snippet: str


def _parse_frontmatter(raw_text: str) -> tuple[dict[str, Any], str]:
    match = _FRONTMATTER_RE.match(raw_text)
    if not match:
        return {}, raw_text
    meta = yaml.safe_load(match.group(1)) or {}
    if not isinstance(meta, dict):
        meta = {}
    return meta, raw_text[match.end() :]


def _extract_skill_sections(
    body_md: str,
    *,
    domain: str | None,
    source_path: Path,
) -> dict[str, SkillGuideSection]:
    matches = list(_MARKER_RE.finditer(body_md))
    sections: dict[str, SkillGuideSection] = {}
    for idx, marker in enumerate(matches):
        kind = marker.group(1)
        ident = marker.group(2).strip()
        if kind != "skill":
            continue
        start = marker.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(body_md)
        chunk = body_md[start:end].strip()
        heading_match = re.search(r"^##+\s+(.+)$", chunk, re.MULTILINE)
        title = heading_match.group(1).strip() if heading_match else ident.replace("_", " ").title()
        sections[ident] = SkillGuideSection(
            domain=domain,
            skill_id=ident,
            title=title,
            body_md=chunk,
            source_path=source_path,
        )
    return sections


def load_study_guide_file(path: Path) -> StudyGuide:
    """Parse a single Markdown study guide file with optional YAML frontmatter."""
    raw = path.read_text(encoding="utf-8")
    meta, body = _parse_frontmatter(raw)
    body = body.strip()

    h1 = _H1_RE.search(body)
    default_title = h1.group(1).strip() if h1 else path.stem.replace("_", " ").title()
    title = str(meta.get("title") or default_title).strip()
    domain_raw = meta.get("domain")
    domain = str(domain_raw).strip() if domain_raw else None
    summary = str(meta.get("summary") or "").strip()

    skill_sections = _extract_skill_sections(body, domain=domain, source_path=path)
    clean_body = re.sub(r"\n{3,}", "\n\n", _MARKER_RE.sub("", body)).strip()
    return StudyGuide(
        slug=path.stem,
        title=title,
        domain=domain,
        summary=summary,
        body_md=clean_body,
        skill_sections=skill_sections,
        source_path=path,
    )


def load_study_guides(notes_dir: Path = DEFAULT_NOTES_DIR) -> list[StudyGuide]:
    """Load all Markdown study guides in `notes_dir` (sorted by relative path)."""
    if not notes_dir.exists():
        return []
    files = sorted(p for p in notes_dir.rglob("*.md") if p.is_file())
    return [load_study_guide_file(p) for p in files]


def get_domain_study_guide(
    domain_id: str,
    notes_dir: Path = DEFAULT_NOTES_DIR,
) -> StudyGuide | None:
    """Find the study guide associated with a blueprint domain ID."""
    for guide in load_study_guides(notes_dir):
        if guide.domain == domain_id:
            return guide
    return None


def get_skill_study_section(
    domain_id: str,
    skill_id: str,
    notes_dir: Path = DEFAULT_NOTES_DIR,
) -> SkillGuideSection | None:
    """Retrieve the specific skill section for contextual post-answer review."""
    guide = get_domain_study_guide(domain_id, notes_dir)
    if guide is not None and skill_id in guide.skill_sections:
        return guide.skill_sections[skill_id]
    # Fallback scan across all guides in case a custom guide tagged the skill
    for g in load_study_guides(notes_dir):
        if skill_id in g.skill_sections:
            return g.skill_sections[skill_id]
    return None


def search_study_guides(
    query: str,
    notes_dir: Path = DEFAULT_NOTES_DIR,
) -> list[StudyGuideMatch]:
    """Case-insensitive keyword search across study guide titles, summaries, and Markdown bodies."""
    needle = query.strip().lower()
    if not needle:
        return []

    results: list[StudyGuideMatch] = []
    for guide in load_study_guides(notes_dir):
        haystack = f"{guide.title}\n{guide.summary}\n{guide.body_md}"
        lower = haystack.lower()
        pos = lower.find(needle)
        if pos == -1:
            continue
        start = max(0, pos - 90)
        end = min(len(haystack), pos + len(needle) + 150)
        snippet = haystack[start:end].replace("\n", " ").strip()
        if start > 0:
            snippet = "…" + snippet
        if end < len(haystack):
            snippet = snippet + "…"
        results.append(StudyGuideMatch(guide=guide, snippet=snippet))
    return results
