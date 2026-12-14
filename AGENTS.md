# AGENTS.md

Instructions for AI coding agents working on the **CCDV-F Exam Prep App** (Version 1.1 blueprint, effective December 7, 2026).

Product specification: [`docs/PRD.md`](docs/PRD.md).

---

## 1. Mission & Strict Scope

Build a minimal, single-user, local web application to train for the **Claude Certified Developer – Foundations (CCDV-F)** Version 1.1 exam.

**Out of Scope (Do Not Build):**
- Multi-user authentication, accounts, cloud deployment, or leaderboards.
- Pre-December 7, 2026 exam formats (53-question mocks or legacy domain weights).
- Embedded video courses or interactive live code execution sandboxes.
- Mobile-native apps (clean desktop browser layout is sufficient).

---

## 2. Post-December 7 Blueprint Invariants

All sampling, scoring, timing, and analytics logic MUST enforce these parameters (defined in `data/taxonomy.yaml` and `src/ccdvf_prep/blueprint.py`):

- **Mock Length:** 70 items = **60 scored** + **10 unidentified unscored** shuffled together with no visual distinction during the exam.
- **Time Limit:** 120 minutes (`7200` seconds) hard countdown with automatic submission at `00:00`.
- **Pacing Threshold:** `103` seconds/question average (`7200 / 70 ≈ 102.86s`). Flag pacing red in analytics when `> 103s`.
- **Scoring:** Simulated scaled score in `[100, 1000]`, pass threshold `>= 720`, computed **strictly from the 60 scored items** (the 10 unscored items must never affect the scaled score).
- **8 Domains & Exact Scored Counts (sum = 100% / 60 scored items):**
  1. `applications_and_integration` — 20% (12)
  2. `agents_and_workflows` — 17% (10)
  3. `prompt_and_context_engineering` — 15% (9)
  4. `model_selection_and_optimization` — 12% (7)
  5. `eval_testing_and_debugging` — 10% (6)
  6. `tools_and_mcp` — 10% (6)
  7. `claude_code` — 8% (5)
  8. `security_and_safety` — 8% (5)
- **Taxonomy Source of Truth:** Load valid domain IDs, official domain numbers, weights, scored item counts, and the 24 official skill IDs (CCDV-F Exam Guide v1.1) from `data/taxonomy.yaml` rather than duplicating lists across modules. The list above is ordered by weight; official numbering (D1 Agents ... D8 Tools) is the `number` field.
- **Scaled score is an estimate:** the linear mapping (720 ≈ 42/60) is not Anthropic's conversion; label it as an estimate in the UI.

---

## 3. Technical Stack & Architecture

- **Runtime & Packaging:** Python `>=3.11` managed with `uv` (`pyproject.toml` + `uv.lock`).
- **UI:** Streamlit (`src/ccdvf_prep/app.py`, `src/ccdvf_prep/ui/`).
- **Charts:** Plotly for score trends, domain heatmaps, and pacing breakdowns.
- **Persistence:** Standard library `sqlite3` backed by `ccdvf_prep.db` (gitignored) and `src/ccdvf_prep/db/schema.sql`. Do not introduce an ORM (e.g., SQLAlchemy) unless explicitly requested.
- **Validation:** Pydantic v2 (`src/ccdvf_prep/models/`) for all question bank imports and exports.
- **Optional Seeding CLI:** `src/ccdvf_prep/cli/seed_questions.py` uses the optional `seed` extra (`anthropic`). Generated questions must be written as validated JSON to `data/banks/` for human review before import—never auto-inserted silently.

### Repository Layout & Layering Rules

```text
data/
  taxonomy.yaml                # 8 domains + 24 configurable skills (single source of truth)
  banks/                       # Local JSON/YAML question banks for import
docs/
  PRD.md                       # Product Requirements Document
src/ccdvf_prep/
  app.py                       # Streamlit entrypoint
  blueprint.py                 # Exam constants & taxonomy loader
  models/                      # Pydantic v2 schemas & validators (no Streamlit)
  db/                          # schema.sql, sqlite3 connection & repository helpers (no Streamlit)
  engine/                      # Sampler, scorer, drill filter, weak-spot queue (no Streamlit)
  io/                          # JSON/YAML bank importer & backup exporter (no Streamlit)
  ui/                          # Streamlit pages and components/ (thin presentation layer)
  cli/                         # Optional CLI tools (seed_questions.py)
tests/                         # pytest unit and integration tests
```

**Critical Boundary:** Keep `blueprint.py`, `models/`, `db/`, `engine/`, and `io/` completely free of `streamlit` imports. All business logic must be directly testable with `pytest` against in-memory SQLite (`sqlite3.connect(":memory:")`).

---

## 4. Data Model & Domain Rules

### SQLite Conventions (`src/ccdvf_prep/db/schema.sql`)
- Always enable `PRAGMA foreign_keys = ON;` on every connection.
- Use parameterized SQL queries exclusively (no string interpolation).
- Store JSON list fields (`options_json`, `correct_indices_json`, `rationales_json`, `selected_indices_json`) as compact JSON arrays.
- Timestamps are UTC ISO-8601 strings (`YYYY-MM-DDTHH:MM:SSZ`).
- Note: `questions` includes `difficulty`, `is_unscored_eligible`, and `source` in addition to the core PRD Section 5 columns to satisfy Sections 3.1 (Drill filters) and 3.4 (Bank tagging).

### Question Validation Rules (Pydantic)
Reject imported items if any of the following fail:
- `domain` or `skill` is not registered in `data/taxonomy.yaml` (or `skill` does not belong to `domain`).
- `len(options) < 2` or `len(rationales) != len(options)` (every option needs a rationale).
- `len(correct_indices) != select_count`, duplicate indices exist, or any index is out of `[0, len(options) - 1]`.
- Required text fields (`id`, `stem_md`) are empty/whitespace.

### Study Mode Rules
- **Full Exam Simulator (`mode = 'mock'`):**
  - Sample 60 scored items matching each domain's exact `scored_item_count`, plus 10 distinct `is_unscored_eligible = 1` items. Shuffle order randomly.
  - Enforce exact-count selection for multi-select questions (`select_count > 1`).
  - Support flagging and an answered / unanswered / flagged navigator grid.
  - Reveal **zero** correctness feedback until final submission (manual or auto-submit at `00:00`).
  - Track elapsed time continuously per question.
- **Domain & Skill Drill (`mode = 'drill'`):**
  - Filter by domain(s), skill(s), and difficulty; session lengths `5`, `10`, or `20`.
  - Immediate answer reveal showing per-option rationales.
  - Pause per-question timer during rationale review.
- **Weak-Spot Review Queue (`mode = 'review'`):**
  - Queue missed and flagged questions in `review_state` with `status = 'active'`.
  - Prioritize domains by `Blueprint Weight * Domain Error Rate` (highest impact first).
  - Transition to `status = 'mastered'` only after **2 consecutive correct answers spaced across separate sessions** (do not count two attempts in the same session toward mastery).

---

## 5. Development Commands

```bash
# Install / sync environment (runtime + dev tools)
uv sync

# Install with optional LLM seeding CLI dependency
uv sync --extra seed

# Run the Streamlit app locally
uv run streamlit run src/ccdvf_prep/app.py

# Run test suite
uv run pytest

# Lint and format check
uv run ruff check .
uv run ruff format --check .
```

---

## 6. Implementation Milestones

Follow the phased rollout in `docs/PRD.md` Section 7:
1. **Phase 1 — Core Engine:** SQLite repository layer, Pydantic v2 models, JSON/YAML importer/exporter, Drill mode UI with Markdown/code/trace rendering, exact-count selection, rationale reveal, and per-question timing.
2. **Phase 2 — Simulator & Analytics:** 70-question weighted sampler (60 scored + 10 unscored), 120-min countdown timer with auto-submit, flag/navigator grid, scaled scoring (`100–1000`, pass `>= 720`), Plotly analytics dashboard (readiness trend, domain heatmap, pacing breakdown).
3. **Phase 3 — Review & Content:** Weak-spot spaced-repetition review queue, optional LLM seeding CLI implementation, and validated seed bank of 140–210 post-Dec 7 questions (2–3 full mocks).

---

## 7. Agent Working Conventions

- **Verification:** Run `uv run pytest` and `uv run ruff check .` before completing any code change.
- **Tests:** Every new feature in `models/`, `db/`, `engine/`, or `io/` must ship with unit tests (use `:memory:` SQLite and `tmp_path` fixtures—never mutate the local `ccdvf_prep.db`).
- **Secrets & Local State:** Never commit `*.db`, `.env`, API keys, or personal study exports.
- **Question Writing:** The correct option must not be identifiable by length or position (`tests/test_seed_bank.py` enforces a pick-longest cap). Use only current API behavior in correct options (no prefill, no `temperature`/`budget_tokens`, no forced `tool_choice` on current models).
- **Keep It Minimal:** Prefer simple, explicit Python over premature abstractions. Preserve existing comments and docstrings unrelated to your changes.
