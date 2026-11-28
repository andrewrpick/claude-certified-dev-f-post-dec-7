-- CCDV-F Exam Prep App SQLite Schema (Version 1.1 Blueprint)
-- Aligned with docs/PRD.md Section 5, plus question metadata columns
-- referenced in Sections 3.1 and 3.4 (difficulty, is_unscored_eligible, source).

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS questions (
    id TEXT PRIMARY KEY,
    domain TEXT NOT NULL,
    skill TEXT NOT NULL,
    difficulty TEXT NOT NULL DEFAULT 'medium' CHECK (difficulty IN ('easy', 'medium', 'hard')),
    select_count INTEGER NOT NULL CHECK (select_count >= 1),
    stem_md TEXT NOT NULL,
    artifact_md TEXT,
    options_json TEXT NOT NULL,
    correct_indices_json TEXT NOT NULL,
    rationales_json TEXT NOT NULL,
    is_unscored_eligible INTEGER NOT NULL DEFAULT 1 CHECK (is_unscored_eligible IN (0, 1)),
    source TEXT NOT NULL DEFAULT 'custom-authored',
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_questions_domain ON questions (domain);
CREATE INDEX IF NOT EXISTS idx_questions_domain_skill ON questions (domain, skill);

CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    mode TEXT NOT NULL CHECK (mode IN ('mock', 'drill', 'review')),
    started_at TEXT NOT NULL,
    completed_at TEXT,
    time_limit_sec INTEGER,
    scaled_score INTEGER CHECK (scaled_score IS NULL OR (scaled_score BETWEEN 100 AND 1000)),
    passed INTEGER CHECK (passed IS NULL OR passed IN (0, 1))
);

CREATE TABLE IF NOT EXISTS attempts (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions (id) ON DELETE CASCADE,
    question_id TEXT NOT NULL REFERENCES questions (id) ON DELETE CASCADE,
    is_scored INTEGER NOT NULL DEFAULT 1 CHECK (is_scored IN (0, 1)),
    selected_indices_json TEXT NOT NULL,
    is_correct INTEGER NOT NULL CHECK (is_correct IN (0, 1)),
    flagged INTEGER NOT NULL DEFAULT 0 CHECK (flagged IN (0, 1)),
    time_spent_sec REAL NOT NULL DEFAULT 0 CHECK (time_spent_sec >= 0)
);

CREATE INDEX IF NOT EXISTS idx_attempts_session ON attempts (session_id);
CREATE INDEX IF NOT EXISTS idx_attempts_question ON attempts (question_id);

CREATE TABLE IF NOT EXISTS review_state (
    question_id TEXT PRIMARY KEY REFERENCES questions (id) ON DELETE CASCADE,
    consecutive_correct INTEGER NOT NULL DEFAULT 0 CHECK (consecutive_correct >= 0),
    last_correct_session_id TEXT REFERENCES sessions (id) ON DELETE SET NULL,
    last_seen_at TEXT,
    next_due_at TEXT,
    status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'mastered'))
);

CREATE INDEX IF NOT EXISTS idx_review_state_status_due ON review_state (status, next_due_at);

CREATE TABLE IF NOT EXISTS notes (
    id TEXT PRIMARY KEY,
    scope_type TEXT NOT NULL CHECK (scope_type IN ('general', 'domain', 'skill', 'question')),
    domain TEXT,
    skill TEXT,
    question_id TEXT REFERENCES questions (id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    body_md TEXT NOT NULL,
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE INDEX IF NOT EXISTS idx_notes_scope ON notes (scope_type, domain, skill);
CREATE INDEX IF NOT EXISTS idx_notes_question ON notes (question_id);
