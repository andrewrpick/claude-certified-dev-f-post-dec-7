---
title: "Domain 7: Claude Code (8%)"
domain: claude_code
summary: "Claude Code surfaces (CLI/IDE/web), CLAUDE.md and settings.json hierarchy, permission/headless modes, and Skills and lifecycle hooks."
---

# Domain 7: Claude Code (8% — ~5 Scored Items)

Claude Code questions test whether you know **where** configuration belongs, **which layer wins** when settings conflict, how to run Claude Code safely in **non-interactive CI**, and when to use **probabilistic guidance** (`CLAUDE.md`, `.claude/rules/`, Skills) versus **deterministic harness enforcement** (`settings.json` permissions, managed policies, lifecycle hooks).

> **Core Mental Model:** Treat `CLAUDE.md` and Skills as *instructions for the model* (helpful, flexible, probabilistic). Treat `settings.json` permissions, enterprise managed policies, and lifecycle hooks as *controls in the harness* (strict, auditable, deterministic).

---

<!-- skill: claude_code_surfaces_and_config -->

## 1. Claude Code Surfaces, `CLAUDE.md`, and `settings.json`

### Choosing the Right Claude Code Surface

| Surface | Where It Runs | Best-Fit Workflow | Key Characteristics |
| :--- | :--- | :--- | :--- |
| **CLI (Terminal)** | Local workstation or CI runner | Deep terminal workflows, shell pipelines, headless automation (`-p`), custom scripts | Full flag control (`--output-format`, `--allowedTools`, `--max-turns`); requires local checkout and terminal |
| **IDE Extensions (VS Code / JetBrains)** | Local or remote IDE workspace | Interactive coding with visual inline diffs, diagnostics, and open-file context | Shares project `CLAUDE.md` and `.claude/settings.json`; stays tied to an active IDE workspace |
| **Claude Code on the Web** | Managed cloud sandbox connected to GitHub | Async refactoring, bug fixes, diff inspection, and PR creation from a browser with no local checkout | Zero local setup; runs tasks asynchronously in an isolated cloud environment |

### `CLAUDE.md` & `.claude/rules/` Memory Hierarchy

`CLAUDE.md` files supply Markdown project memory and conventions. Keep the root `CLAUDE.md` lean and repository-wide, and modularize domain-specific guidelines so unrelated tasks do not pay unnecessary token overhead.

| File Path | Scope & Git Status | Loading Behavior | Best Use |
| :--- | :--- | :--- | :--- |
| `~/.claude/CLAUDE.md` | User-wide (personal) | Loaded eagerly at startup | Personal style preferences across all repositories |
| `CLAUDE.md` (repo root) | Shared project (committed) | Loaded eagerly at startup | Repo-wide build/test commands, architecture invariants, team norms |
| `CLAUDE.local.md` | Personal project (gitignored) | Loaded eagerly at startup (**supplements**, does not replace root `CLAUDE.md`) | Local sandbox URLs, personal workflow notes, untracked reminders |
| `<subdir>/CLAUDE.md` | Subtree-scoped (committed) | Loaded **lazily on demand** only when Claude reads/edits files in that subtree | Service-specific conventions without polluting sibling directories |
| `.claude/rules/*.md` | Path-scoped modular rules (committed) | Loaded selectively when touched files match YAML `paths` globs (or always if `paths` omitted) | Splitting large monorepo guides (SQL migrations, React UI, Go services) |

```yaml
# .claude/rules/sql-migrations.md
---
paths:
  - "db/migrations/**/*.sql"
  - "services/**/migrations/*.sql"
---
# SQL Migration Rules
- Always add nullable columns before backfilling data.
- Never drop a column in the same release that removes application reads.
```

### `settings.json` Configuration Precedence

Structured configuration (`permissions`, `hooks`, `model`, `env`) lives in `settings.json`—never inside `CLAUDE.md`. When multiple files define the same setting, Claude Code resolves precedence deterministically from **highest to lowest**:

1. **Enterprise managed settings** (IT-deployed) — **highest precedence**; cannot be overridden by any local, project, user, or CLI setting.
2. **CLI flags** (e.g., `--model`, `--allowedTools`) — override file defaults for the current invocation (still bounded by managed `deny` policies).
3. **Local project settings** (`.claude/settings.local.json`) — untracked/gitignored personal overrides for one repository.
4. **Shared project settings** (`.claude/settings.json`) — committed to Git for team-wide defaults.
5. **User settings** (`~/.claude/settings.json`) — **lowest precedence**; personal defaults across repositories.

```text
repo/
├── CLAUDE.md                    # committed: repo-wide prose guidelines
├── CLAUDE.local.md              # gitignored: personal repo notes (supplements CLAUDE.md)
└── .claude/
    ├── settings.json            # committed: team model/permissions/hooks
    ├── settings.local.json      # gitignored: personal overrides (> settings.json)
    └── rules/
        └── sql-migrations.md    # committed: path-scoped Markdown rules
```

```json
// Example: Without managed settings or --model CLI flag, effective model is "haiku"
// ~/.claude/settings.json           -> { "model": "sonnet" }
// repo/.claude/settings.json        -> { "model": "opus" }
// repo/.claude/settings.local.json  -> { "model": "haiku" }   <-- wins
```

- **Exam Trap:** `CLAUDE.local.md` *supplements* root `CLAUDE.md`—it never suppresses or replaces shared project instructions. Similarly, `CLAUDE.md` is advisory context and can **never** override managed `settings.json` `deny` rules.
- **Exam Trap:** Nested subdirectory `CLAUDE.md` files (e.g., `services/billing/CLAUDE.md`) are **not** loaded eagerly at startup; they load on demand only when Claude accesses files under that subtree.
- **Exam Trap:** Never put JSON permission rules in `CLAUDE.md` or prose coding guidelines in `settings.json`—and remember that `.claude/settings.local.json` overrides shared `.claude/settings.json`, while enterprise managed settings override everything.

---

<!-- skill: permissions_and_headless_modes -->

## 2. Permission Modes, Headless CI Execution, and Output Formats

### Permission Rule Evaluation: `deny` > `ask` > `allow`

Permission rules in `settings.json` are evaluated strictly in **`deny` > `ask` > `allow`** priority—**regardless of JSON key order** and across all precedence layers (an enterprise managed `deny` always blocks a local `allow`). Tool patterns support glob/prefix wildcards such as `Read(.env*)` and `Bash(git diff:*)`.

```json
// .claude/settings.json
{
  "permissions": {
    "allow": ["Read", "Bash(git:*)", "Bash(pytest:*)"],
    "ask": ["Bash(git push:*)"],
    "deny": ["Read(.env*)", "Bash(git push --force:*)", "Bash(rm -rf:*)"]
  }
}
```

How the rules above resolve in `default` mode:
- `git diff main -- src/` → **Runs automatically** (matches `allow`, no `ask`/`deny` match).
- `git push origin feature-x` → **Prompts for approval** (`ask` beats `allow`).
- `git push --force origin main` or `Read(.env.production)` → **Blocked outright without prompting** (`deny` beats both `ask` and `allow`, even on read-only tools like `Read`).

### Permission Modes Comparison

| Mode | Unmatched Tool Calls | Explicit `allow` / `deny` | Primary Use Case |
| :--- | :--- | :--- | :--- |
| `default` | Prompts user interactively | Honors `allow` (auto-run) and `deny` (block) | Standard interactive local development |
| `plan` | Read-only exploration only; no file edits or mutating shell commands | Enforces read-only planning boundary | Safe architecture analysis and step-by-step migration planning before touching code |
| `acceptEdits` | Auto-approves file edits (`Edit`/`Write`); still prompts on other unmatched tools | Honors `deny` rules | Fast interactive editing when you trust file edits in a feature branch |
| `dontAsk` | **Automatically denied (fail-closed)** — never hangs waiting for input | Only explicit `allow` rules execute | Deterministic non-interactive automation with strict least-privilege allowlists |
| `bypassPermissions` / `--dangerously-skip-permissions` | **Auto-approved (fail-open)** — bypasses permission checks | Disables interactive safeguards | **Only** inside isolated, ephemeral containers/sandboxes with no prod secrets and no/restricted network egress |

### Headless / CI Execution (`claude -p`) and Output Formats

Running bare `claude "..."` in CI hangs waiting for interactive terminal input and emits human-formatted ANSI output. For deterministic CI/CD pipelines, always use **print/headless mode (`-p`)** with explicit tool scoping, turn caps, and machine-readable output:

```bash
# Deterministic read-only PR security review in CI
claude -p "Review the git diff for security issues and summarize findings." \
  --output-format json \
  --allowedTools "Read,Grep,Glob,Bash(git diff:*)" \
  --max-turns 8
```

| Flag / Option | Purpose |
| :--- | :--- |
| `-p` / `--print` | Headless mode: runs non-interactively and exits upon completion |
| `--output-format text` | Plain text final output (human logs / simple shell pipes) |
| `--output-format json` | Single structured JSON envelope (`result`, `is_error`, `subtype`, `num_turns`, `total_cost_usd`, `session_id`) |
| `--output-format stream-json` | Newline-delimited JSON (NDJSON) streaming events for real-time log ingestion/orchestrators |
| `--allowedTools` / `--disallowedTools` | Scopes which tools (and Bash command prefixes) the headless run may invoke |
| `--max-turns N` | Caps agentic turns to prevent runaway loops and bounded spend |

Always inspect `is_error` and `subtype` in `--output-format json` responses—valid JSON on stdout does **not** guarantee task completion:

```json
{
  "type": "result",
  "subtype": "error_max_turns",
  "is_error": true,
  "num_turns": 4,
  "total_cost_usd": 0.18,
  "session_id": "sess_01J9X4K2"
}
```

When `subtype` is `"error_max_turns"` (`is_error: true`), the CI job **must treat the run as incomplete/failed** and either narrow the prompt scope or raise `--max-turns`.

- **Exam Trap:** Confusing `dontAsk` with `bypassPermissions`. `dontAsk` is **fail-closed** (anything not explicitly matched by `allow` is automatically *denied*), whereas `bypassPermissions` is **fail-open**.
- **Exam Trap:** Running `--dangerously-skip-permissions` on a shared self-hosted CI runner that has outbound internet access or ambient cloud credentials (`AWS_ACCESS_KEY_ID`). Untrusted PR contents can trigger arbitrary shell execution and exfiltrate secrets—adding `--max-turns` does **not** mitigate this because a single shell command suffices.
- **Exam Trap:** Assuming valid JSON output from `--output-format json` means the CI step passed, or assuming `--output-format text` disables `--max-turns`. Always fail CI when `is_error` is `true` (e.g., `error_max_turns`).

---

<!-- skill: skills_and_hooks_automation -->

## 3. Claude Code Skills, Subagents, and Lifecycle Hooks

### Choosing the Right Extensibility Primitive

| Primitive | Location | Enforcement / Isolation | When to Use |
| :--- | :--- | :--- | :--- |
| **`CLAUDE.md` / `.claude/rules/`** | Root, subdirs, `.claude/rules/*.md` | Advisory prose; shared main context | Always-on repo conventions or path-scoped coding standards |
| **Skills** | `.claude/skills/<name>/SKILL.md` (+ `scripts/`, `references/`) | Advisory workflow loaded via **progressive disclosure** | Reusable on-demand playbooks (e.g., DB migration checklist, OpenAPI release + validation script) |
| **Custom Subagents** | `.claude/agents/<name>.md` | **Isolated context window** + scoped tool list | Verbose read-only audits or multi-file research (e.g., scanning 40 files) returning a concise report to the parent session |
| **Lifecycle Hooks** | `.claude/settings.json` (`"hooks"`) | **Deterministic harness execution** (runs locally outside the LLM) | Guaranteed policy gates, auto-formatting, test verification, or external notifications |

### Skills & Progressive Disclosure

Skills avoid context bloat on unrelated tasks via **progressive disclosure**: Claude Code exposes only the lightweight YAML frontmatter (`name` and `description`) at startup for discovery. The full `SKILL.md` body and any bundled helper scripts or reference docs load **only when the skill is invoked**.

```yaml
# .claude/skills/db-migration/SKILL.md
---
name: db-migration
description: Safe zero-downtime Postgres schema migration workflow and rollback checks. Use when authoring or reviewing SQL migrations.
---
# Migration Playbook
1. Run `scripts/validate_migration.py` before proposing SQL changes.
2. Verify expand-and-contract phases are backwards compatible...
```

### Lifecycle Hook Events

Hooks execute any local executable command (Bash, Python, Node, etc.), receive event JSON on `stdin` (such as `tool_name` and `tool_input`), and run deterministically without spending extra model turns or relying on model compliance.

| Hook Event | Matcher Required? | When It Fires | Common Use Cases |
| :--- | :--- | :--- | :--- |
| `PreToolUse` | Optional tool regex (e.g., `Bash`, `Edit\|Write`) | **Before** a matching tool executes | Deterministically block dangerous shell commands (`DROP TABLE`), protected files (`infra/prod.tfvars`, `.env`), or policy violations |
| `PostToolUse` | Optional tool regex (e.g., `Edit\|Write`) | **After** a matching tool completes | Deterministic auto-formatting (`ruff format`, `prettier`), linting, or audit logging |
| `Notification` | No | When Claude emits a user-attention alert (idle, awaiting permission/input) | Desktop notifications, Slack/webhook pings |
| `Stop` | No | When the main Claude agent finishes its response | Final verification gates (e.g., verify tests pass; prompt Claude to continue if failing) |

### Hook Exit Code Semantics (High-Yield)

| Exit Code | Harness Behavior in `PreToolUse` | Notes |
| :--- | :--- | :--- |
| **`0`** | **Allow** (unless `stdout` returns structured JSON policy decision) | Can cleanly block by printing JSON with `hookSpecificOutput.permissionDecision: "deny"` |
| **`2`** | **Deterministic Block** — prevents tool execution | `stderr` text is fed **directly back to Claude** as actionable feedback; session stays alive so Claude can adjust |
| **Other non-zero (e.g., `1`)** | **Non-blocking error** — tool still executes! | Treated as a hook script failure, **not** a policy block |

```json
// .claude/settings.json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [{ "type": "command", "command": "./scripts/guard_bash.sh" }]
      }
    ],
    "PostToolUse": [
      {
        "matcher": "Edit|Write",
        "hooks": [{ "type": "command", "command": "./scripts/format_if_py.sh" }]
      }
    ],
    "Stop": [
      {
        "hooks": [{ "type": "command", "command": "./scripts/verify_tests_pass.sh" }]
      }
    ]
  }
}
```

```bash
#!/usr/bin/env bash
# scripts/guard_bash.sh — reads hook JSON from stdin
CMD=$(jq -r '.tool_input.command // ""')
if [[ "$CMD" == *"DROP TABLE"* ]]; then
  echo "Blocked: DROP TABLE is prohibited. Author a reversible migration instead." >&2
  exit 2   # <-- MUST be exit 2 (not exit 1) to block and feed stderr back to Claude
fi
exit 0
```

- **Exam Trap:** Using `exit 1` / `sys.exit(1)` in a `PreToolUse` hook expecting it to stop the tool. Exit code `1` is a **non-blocking error**; deterministic blocking requires **`exit 2`** (reason on `stderr`) or **`exit 0`** with structured JSON setting `hookSpecificOutput.permissionDecision` to `"deny"`.
- **Exam Trap:** Trying to prevent a file overwrite in `PostToolUse`. `PostToolUse` fires *after* the disk write has already occurred; blocking belongs in `PreToolUse`, while formatting/post-processing belongs in `PostToolUse`.
- **Exam Trap:** Putting a 40-file read-only security audit into `CLAUDE.md` or a `Notification` hook instead of a **custom subagent** (`.claude/agents/`), which isolates verbose inspection in its own context window.
- **Exam Trap:** Thinking `Stop` only fires on `Ctrl+C` (it fires on normal agent turn completion) or thinking `Notification`/`Stop` require a tool `matcher` (only tool lifecycle hooks match tool names).

---

<!-- section: exam_traps -->

## Quick-Reference Config Precedence & Common Exam Traps

### Configuration & Rule Precedence Cheat Sheet

| Layer / Priority | File or Source | Scope & Version Control | Override Rule |
| :--- | :--- | :--- | :--- |
| **1 (Highest)** | Enterprise Managed Settings | IT-deployed organization policy | Cannot be overridden by CLI, local, project, or user settings |
| **2** | CLI Flags (`--model`, `--allowedTools`, etc.) | Single invocation | Overrides file layers below (subject to managed `deny`) |
| **3** | `.claude/settings.local.json` | Personal repo overrides (gitignored) | Overrides `.claude/settings.json` and user settings |
| **4** | `.claude/settings.json` | Shared team config (committed) | Overrides `~/.claude/settings.json` |
| **5 (Lowest)** | `~/.claude/settings.json` | Personal global defaults | Fallback when no project/CLI/managed value is set |
| **Rule Priority** | `deny` > `ask` > `allow` | Within and across all layers | `deny` always wins regardless of JSON key order |
| **Memory Loading** | User + Root `CLAUDE.md` + `CLAUDE.local.md` (eager) vs. `<subdir>/CLAUDE.md` & `.claude/rules/` (on-demand/glob) | Advisory Markdown context | Additive guidance; never overrides `settings.json` security policies |

### High-Yield Domain 7 Exam Traps

- **Probabilistic vs. Deterministic:** If a question says Claude "occasionally skips formatting" or "must never run `DROP TABLE`," the answer is a **hook** (`PostToolUse` / `PreToolUse`) or **`permissions.deny`**, never stronger wording in `CLAUDE.md`.
- **Exit Code `2` vs. `1`:** In `PreToolUse` hooks, `exit 1` lets the tool run; `exit 2` blocks the tool and feeds `stderr` back to Claude without crashing the session.
- **`dontAsk` ≠ `bypassPermissions`:** `dontAsk` auto-**denies** anything not explicitly in `allow`; `bypassPermissions` auto-approves everything and is only safe in credential-free, network-isolated ephemeral sandboxes.
- **Headless CI Hygiene:** Always combine `-p`, `--output-format json`, scoped `--allowedTools`, and `--max-turns`—and always check `is_error` / `subtype` (`error_max_turns`) in the JSON envelope.
- **Right Primitive for Context Hygiene:** Use `.claude/rules/*.md` (`paths:` frontmatter) for path-scoped guidelines, **Skills** (`.claude/skills/`) for progressive-disclosure workflows + scripts, and **Subagents** (`.claude/agents/`) to isolate noisy multi-file reads from the main context window.
