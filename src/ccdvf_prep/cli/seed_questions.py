"""Optional CLI for LLM-assisted CCDV-F question drafting.

Uses the optional `seed` extra (`uv sync --extra seed`) and `ANTHROPIC_API_KEY`
to draft scenario/code/trace questions via Claude structured tool use, validates
every item through Pydantic v2 (`Question`), and writes JSON to `data/banks/`
for manual human review before import. Never mutates SQLite directly.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from ccdvf_prep.blueprint import get_domain_map, get_domain_skills_map
from ccdvf_prep.models import Question, QuestionBank, utc_now_iso

DEFAULT_MODEL = "claude-opus-5-5"

DRAFT_TOOL_SCHEMA: dict[str, Any] = {
    "name": "emit_question_bank",
    "description": "Emit validated CCDV-F Version 1.1 practice questions.",
    "input_schema": {
        "type": "object",
        "required": ["questions"],
        "properties": {
            "questions": {
                "type": "array",
                "items": {
                    "type": "object",
                    "required": [
                        "id",
                        "domain",
                        "skill",
                        "difficulty",
                        "select_count",
                        "stem_md",
                        "options",
                        "correct_indices",
                        "rationales",
                    ],
                    "properties": {
                        "id": {"type": "string"},
                        "domain": {"type": "string"},
                        "skill": {"type": "string"},
                        "difficulty": {"type": "string", "enum": ["easy", "medium", "hard"]},
                        "select_count": {"type": "integer", "minimum": 1, "maximum": 3},
                        "stem_md": {"type": "string"},
                        "artifact_md": {"type": ["string", "null"]},
                        "options": {"type": "array", "items": {"type": "string"}, "minItems": 4},
                        "correct_indices": {
                            "type": "array",
                            "items": {"type": "integer", "minimum": 0},
                            "minItems": 1,
                        },
                        "rationales": {"type": "array", "items": {"type": "string"}, "minItems": 4},
                        "is_unscored_eligible": {"type": "boolean"},
                    },
                },
            }
        },
    },
}


def build_prompt(
    *,
    domain_id: str,
    skill_id: str | None,
    difficulty: str,
    count: int,
    id_prefix: str,
) -> str:
    """Build a blueprint-grounded drafting prompt for the selected domain/skill."""
    domains = get_domain_map()
    domain = domains[domain_id]
    if skill_id is not None:
        skills = [s for s in domain.skills if s.id == skill_id]
    else:
        skills = list(domain.skills)
    skills_text = "\n".join(f"- {s.id}: {s.name}" for s in skills)

    return (
        f"Draft {count} realistic scenario-based exam questions for the Claude Certified "
        f"Developer - Foundations (CCDV-F) Version 1.1 exam (post-December 7, 2026 blueprint).\n\n"
        f"Target domain: {domain.id} ({domain.name}, weight {int(round(domain.weight * 100))}%)\n"
        f"Allowed skills:\n{skills_text}\n"
        f"Target difficulty: {difficulty}\n"
        f"ID prefix: {id_prefix} (e.g., {id_prefix}_001, {id_prefix}_002, ...)\n\n"
        "Requirements:\n"
        "1. Emphasize diagnosing failing code, JSON configs (settings.json, MCP schemas), "
        "cost/caching tables, or multi-turn agent traces in `artifact_md` using fenced Markdown.\n"
        "2. Include mostly single-select (4 options, select_count=1) and at least one "
        "exact-count multi-select (5 options, select_count=2, explicitly stating 'Select 2.' "
        "in stem_md) when count >= 3.\n"
        "3. Provide a detailed per-option rationale for EVERY option explaining why the correct "
        "option(s) work and why each distractor is wrong.\n"
        "4. Make every distractor plausible and about the same length as the correct "
        "option; the correct option must not be the longest option more often than chance, "
        "and the correct index must vary across questions.\n"
        "5. Use only current API behavior (for example: no assistant prefill, no "
        "`temperature` or `budget_tokens` on current models, no forced `tool_choice` on "
        "Claude Opus 5.5 or Sonnet 5.5). Never make a stale behavior the correct answer.\n"
        "6. Return your output by calling the `emit_question_bank` tool exactly once."
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ccdvf-seed",
        description="Draft post-Dec 7 CCDV-F scenario questions into validated JSON for review.",
    )
    parser.add_argument(
        "--domain",
        required=True,
        help="Target domain ID from data/taxonomy.yaml (e.g., agents_and_workflows).",
    )
    parser.add_argument(
        "--skill",
        default=None,
        help="Optional target skill ID within the selected domain.",
    )
    parser.add_argument(
        "--difficulty",
        choices=("easy", "medium", "hard"),
        default="medium",
        help="Target difficulty level (default: medium).",
    )
    parser.add_argument(
        "--count",
        type=int,
        default=5,
        help="Number of draft questions to generate (default: 5).",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=f"Anthropic model ID to use (default: {DEFAULT_MODEL}).",
    )
    parser.add_argument(
        "--output",
        default="data/banks/draft_questions.json",
        help="Output JSON path for manual review before import.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate arguments and print the prompt without calling the Anthropic API.",
    )
    return parser


def _validate_target(domain_id: str, skill_id: str | None) -> None:
    domain_skills = get_domain_skills_map()
    if domain_id not in domain_skills:
        valid = ", ".join(sorted(domain_skills))
        raise ValueError(f"Unknown domain {domain_id!r}. Valid domains: {valid}")
    if skill_id is not None and skill_id not in domain_skills[domain_id]:
        valid = ", ".join(sorted(domain_skills[domain_id]))
        raise ValueError(
            f"Skill {skill_id!r} does not belong to domain {domain_id!r}. Valid skills: {valid}"
        )


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.count < 1:
        print("Error: --count must be >= 1.", file=sys.stderr)
        return 2

    try:
        _validate_target(args.domain, args.skill)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2

    id_prefix = f"llm_{args.domain[:12]}"
    prompt = build_prompt(
        domain_id=args.domain,
        skill_id=args.skill,
        difficulty=args.difficulty,
        count=args.count,
        id_prefix=id_prefix,
    )

    if args.dry_run:
        print(prompt)
        return 0

    try:
        import anthropic
    except ImportError:
        print(
            "Error: the optional `anthropic` dependency is not installed. "
            "Install it with: uv sync --extra seed",
            file=sys.stderr,
        )
        return 1

    if not os.environ.get("ANTHROPIC_API_KEY"):
        print(
            "Error: ANTHROPIC_API_KEY environment variable is not set.",
            file=sys.stderr,
        )
        return 1

    client = anthropic.Anthropic()
    # Forced tool_choice ("tool"/"any") returns HTTP 400 on current models, so use "auto"
    # and require the tool call in the prompt. Stream because the output can be long.
    with client.messages.stream(
        model=args.model,
        max_tokens=16000,
        tools=[DRAFT_TOOL_SCHEMA],
        tool_choice={"type": "auto"},
        messages=[{"role": "user", "content": prompt}],
    ) as stream:
        response = stream.get_final_message()

    if response.stop_reason in ("max_tokens", "refusal"):
        print(
            f"Error: generation stopped early (stop_reason={response.stop_reason}). "
            "Try a smaller --count.",
            file=sys.stderr,
        )
        return 1

    raw_questions: list[dict[str, Any]] | None = None
    for block in response.content:
        if getattr(block, "type", None) == "tool_use" and block.name == "emit_question_bank":
            raw_questions = block.input.get("questions")
            break

    if not raw_questions:
        print("Error: model did not return structured questions.", file=sys.stderr)
        return 1

    validated: list[Question] = []
    for item in raw_questions:
        item = dict(item)
        item["source"] = "llm-generated"
        item.setdefault("created_at", utc_now_iso())
        validated.append(Question.model_validate(item))

    bank = QuestionBank(
        name=f"LLM Draft - {args.domain}",
        version="draft",
        description="LLM-generated draft questions pending human review before import.",
        questions=validated,
    )
    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(bank.model_dump(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Wrote {len(validated)} validated draft questions to {output_path} for human review.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
