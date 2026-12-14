# PRD: CCDV-F Exam Prep App (Post-Dec 7, 2026 Blueprint)

## 1. Overview & Objective
A single-user, local web application designed to prepare for the **Claude Certified Developer – Foundations (CCDV-F)** exam under the Version 1.1 blueprint effective December 7, 2026.

* **Core Problem:** The December 7 update expands the exam from 53 to 70 questions within the same 120-minute window, tightens pacing to 1 minute 43 seconds per question, introduces 10 unidentified unscored items, and shifts significant weight toward Eval/Testing, Claude Code, and Prompt/Context Engineering. Generic flashcard tools do not train timed scenario diagnosis or blueprint-weighted mastery.
* **Target User:** Solo developer preparing for the exam.
* **Success Metric:** Consistently achieve at least an 800/1,000 simulated scaled score (buffer above the 720 passing mark) across full 70-question mocks at an average pace under 95 seconds per question.

---

## 2. Exam Blueprint Baseline
The application's question weighting, timer, and scoring engine must enforce the post-December 7 exam parameters:

* **Total Items:** 70 (60 scored + 10 unidentified unscored)
* **Time Limit:** 120 minutes (103 seconds/question average)
* **Passing Score:** 720 on a 100–1,000 scale
* **Item Types:** Scenario-based single-select and multi-select (prompt explicitly states how many options to select); heavy emphasis on diagnosing agent traces, failing code, configs, and cost data
* **Skill Coverage:** 24 task-oriented skills across 8 domains

| Domain | Post-Dec 7 Weight | Approx. Scored Items | High-Priority Focus Areas |
| :--- | :---: | :---: | :--- |
| Applications and Integration (D2) | 20% | ~12 | Messages API mechanics, application boundary and surface behavior, configuration and SDLC integration, integration resilience |
| Agents and Workflows (D1) | 17% | ~10 | Architecture and runtime selection, Agent SDK construction and hooks, agent pattern diagnosis |
| Prompt and Context Engineering (D6) | 15% | ~9 | Context management for long sessions, prompt revision, structured output and defensive parsing, grounding and citation |
| Model Selection and Optimization (D5) | 12% | ~7 | Generation mechanics and model options, model tier selection and release planning, cost diagnosis and optimization |
| Eval, Testing, and Debugging (D4) | 10% | ~6 | Evaluation design, failure-mode diagnosis |
| Tools and MCP (D8) | 10% | ~6 | Tool design and response shaping, MCP server development and integration, capability mechanism selection |
| Claude Code (D3) | 8% | ~5 | Claude Code operation, customization and extension |
| Security and Safety (D7) | 8% | ~5 | Prompt injection and jailbreak defense, deterministic guardrails and least privilege, API key and credential handling |

---

## 3. Functional Requirements (MVP)

### 3.1 Study Modes
1. **Full Exam Simulator**
   * Generates a 70-question test: 60 scored items sampled strictly according to the 8 domain weights, plus 10 unscored items shuffled in without visual distinction.
   * Enforces a hard 120-minute countdown timer with auto-submission at 00:00.
   * Supports question flagging, a question-navigator grid (answered / unanswered / flagged), and no answer feedback until submission.
   * Outputs a simulated scaled score (100–1,000 based on the 60 scored items), pass/fail status against 720, domain-level accuracy, and pacing metrics.
2. **Domain & Skill Drill**
   * Filter by one or more domains, specific skills, or difficulty level.
   * Configurable session length (5, 10, 20 questions).
   * Immediate answer reveal with per-option rationale (why the correct answer works and why each distractor is wrong).
3. **Weak-Spot Review Queue**
   * Automatically queues missed and flagged questions.
   * Prioritizes items from domains where `Blueprint Weight * Error Rate` is highest, ensuring study time targets the largest score impact.
   * Removes an item from the active queue after 2 consecutive correct answers spaced across separate sessions.

### 3.2 Question Renderer
* Supports both single-select (radio buttons) and multi-select (checkboxes with enforced exact-count selection matching the prompt, e.g., "Select 2").
* Renders Markdown with syntax highlighting for Python/TypeScript snippets, JSON schemas (`settings.json`, MCP tool definitions), and structured agent execution traces.
* Tracks per-question elapsed time in seconds (pauses during rationale review in Drill mode; continuous in Simulator mode).

### 3.3 Analytics Dashboard
* **Readiness Summary:** Trend line of simulated scaled scores across full mocks against the 720 pass threshold.
* **Domain Heatmap:** Table showing accuracy %, question volume attempted, and weighted score gap per domain.
* **Pacing Breakdown:** Average seconds per question overall and by domain, flagged red when exceeding 103 seconds.

### 3.4 Question Bank Management
* Local JSON/YAML import with strict schema validation (rejects items missing required fields, invalid domain names, or mismatched answer indices).
* Tagging by `domain`, `skill`, `is_unscored_eligible`, and `source` (e.g., official sample, custom-authored, LLM-generated).
* Simple export of attempt history and question bank for backup.

---

## 4. Non-Goals (Out of Scope)
* Multi-user authentication, cloud deployment, or social leaderboards.
* Pre-December 7 exam blueprint support (53-question format or legacy domain weights).
* Embedded video courses or interactive live code execution sandboxes.
* Mobile-native app (responsive desktop browser layout is sufficient).

---

## 5. Data Model (SQLite)

| Table | Key Columns | Purpose |
| :--- | :--- | :--- |
| `questions` | `id`, `domain`, `skill`, `select_count`, `stem_md`, `artifact_md` (code/trace), `options_json`, `correct_indices_json`, `rationales_json`, `created_at` | Stores all practice items and per-option explanations |
| `sessions` | `id`, `mode` (`mock`/`drill`/`review`), `started_at`, `completed_at`, `time_limit_sec`, `scaled_score`, `passed` | Tracks each study or mock session |
| `attempts` | `id`, `session_id`, `question_id`, `is_scored`, `selected_indices_json`, `is_correct`, `flagged`, `time_spent_sec` | Records granular answer and pacing telemetry |
| `review_state` | `question_id`, `consecutive_correct`, `last_seen_at`, `next_due_at`, `status` (`active`/`mastered`) | Drives the weak-spot spaced repetition queue |

---

## 6. Technical Architecture
Keep the stack minimal to prioritize build speed over infrastructure:

* **Application Layer:** Python 3.11 + Streamlit (single local process, native Markdown/code rendering, fast UI iteration for forms and charts).
* **Database:** Local SQLite (`ccdvf_prep.db`) via SQLAlchemy or `sqlite3`.
* **Validation:** Pydantic v2 models to enforce question bank JSON integrity on import.
* **Visualizations:** Plotly for score trends and domain/pacing charts.
* **Content Seeding Pipeline (Optional CLI):** A standalone Python script that takes a target domain/skill and uses an LLM API (or local model) with structured outputs to draft scenario/trace questions into the validated JSON format for manual review before import.

---

## 7. Implementation Milestones

| Phase | Scope | Exit Criteria |
| :--- | :--- | :--- |
| **Phase 1: Core Engine** | SQLite schema, Pydantic JSON importer, Drill mode UI with code/trace rendering and rationales | Can import a JSON bank and complete a filtered 10-question drill with timing logged |
| **Phase 2: Simulator & Analytics** | 70-question weighted sampler (60 scored + 10 unscored), 120-min timer, flag/navigator UI, scaled scoring, Plotly dashboard | Can complete a timed mock exam and view scaled score + domain/pacing breakdown |
| **Phase 3: Review & Content** | Weak-spot review queue, seed bank of at least 140–210 validated post-Dec 7 questions (2–3 full mocks) | Full end-to-end prep workflow ready for daily drills and timed mocks |
