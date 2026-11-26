# CCDV-F Exam Prep App (Post-Dec 7, 2026 Blueprint)

A single-user, local Streamlit web application for preparing for the **Claude Certified Developer – Foundations (CCDV-F)** Version 1.1 exam effective December 7, 2026.

See [`docs/PRD.md`](docs/PRD.md) for the product specification and [`AGENTS.md`](AGENTS.md) for architecture and agent guidelines.

---

## Exam Blueprint Baseline

- **Total Items:** 70 (`60` scored across 8 weighted domains + `10` unidentified unscored shuffled in)
- **Time Limit:** 120 minutes (`103` sec/question average; goal `< 95s/Q`)
- **Passing Score:** `720 / 1,000` (`100–1,000` simulated scaled score calculated strictly from the 60 scored items; readiness goal `800+`)
- **Skill Coverage:** 24 task-oriented skills across 8 weighted domains ([`data/taxonomy.yaml`](data/taxonomy.yaml))
- **Bundled Seed Bank:** 210 validated scenario/code/trace questions in [`data/banks/seed_v1/`](data/banks/seed_v1/) (enough for **3 non-overlapping full mocks**)

---

## Personal-Use Setup & Daily Launch

All data stays locally on your machine in `ccdvf_prep.db` (gitignored). No accounts, servers, or cloud setup required.

### 1. One-Time Setup

Install [`uv`](https://docs.astral.sh/uv/getting-started/installation/) if you don't already have it:

```bash
# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows (PowerShell)
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

Clone this repository and install dependencies:

```bash
git clone https://github.com/andrewrpick/claude-certified-dev-f-post-dec-7.git
cd claude-certified-dev-f-post-dec-7
uv sync
```

### 2. Run the App Locally

```bash
uv run streamlit run src/ccdvf_prep/app.py
```

Your browser will open automatically (default `http://localhost:8501`).

### 3. Recommended Study Workflow

1. **First Launch:** On **Overview** (or **Question Bank**), click **Import Starter Bank** to load all 210 validated post-Dec 7 questions into your local SQLite database.
2. **Daily Practice (15–30 min):**
   - Open **Weak-Spot Review** first to drill missed/flagged items prioritized by `Blueprint Weight × Domain Error Rate`. Items graduate to *Mastered* after 2 consecutive correct answers spaced across separate sessions.
   - Run 1–2 **Domain & Skill Drills** (5, 10, or 20 questions) filtered to weak domains/skills. Per-option rationales reveal immediately and the per-question timer pauses while you read them.
3. **Weekly Timed Mock (120 min):**
   - Launch **Full Exam Simulator** for a 70-question timed exam (`60` scored + `10` unscored) with a live countdown, flag/navigator grid, and automatic submission at `00:00`.
4. **Track Readiness:**
   - Open **Analytics Dashboard** to review your scaled score trend against the `720` pass threshold / `800` readiness goal, domain heatmap, and pacing breakdown (domains averaging `> 103s` are flagged red).
5. **Backups & Custom Questions:**
   - On **Question Bank**, upload custom `.json`/`.yaml` banks or click **Export Full Backup** anytime to save your questions and study history.

---

## Optional: LLM-Assisted Question Drafting CLI

To draft additional scenario questions using the Anthropic API (written to `data/banks/` as validated JSON for manual review before importing):

```bash
uv sync --extra seed
export ANTHROPIC_API_KEY="sk-ant-..."

# Preview the prompt without calling the API
uv run ccdvf-seed --domain eval_testing_and_debugging --count 5 --dry-run

# Generate validated draft questions for review
uv run ccdvf-seed \
  --domain eval_testing_and_debugging \
  --skill calibrated_llm_as_judge \
  --count 5 \
  --output data/banks/custom_evals.json
```

Review the output JSON, then import it via the **Question Bank** page.

---

## Development & Verification

```bash
# Run full test suite (uses isolated in-memory / temp SQLite DBs)
uv run pytest -v

# Lint and format check
uv run ruff check .
uv run ruff format --check .
```
