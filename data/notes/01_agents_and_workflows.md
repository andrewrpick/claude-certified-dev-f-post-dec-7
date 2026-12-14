---
title: "Domain 1: Agents and Workflows (17%)"
domain: agents_and_workflows
summary: "Deterministic workflows vs. autonomous agents, Claude Managed Agents, Agent SDK lifecycle hooks, and multi-turn trace diagnosis."
---

# Domain 1: Agents and Workflows (17%)

> **Exam Weight:** 17% (~10 of 60 scored items) — the second-largest domain on the CCDV-F Version 1.1 blueprint. Expect architecture selection scenarios, Agent SDK hook/subagent code reviews, and multi-turn JSON execution traces to diagnose.

---

<!-- skill: architecture_and_runtime_selection -->

## 1. Deterministic Workflow vs. Autonomous Agent Selection

### Core Mental Model: Start Simple, Add Autonomy Only When Earned
Anthropic's core architectural principle is to **start with the simplest viable building block**—often a single augmented LLM (Messages API with clean retrieval, tools, or structured outputs)—before introducing multi-step workflows, and only graduate to an autonomous agent when the required steps genuinely cannot be predicted in advance.

- **Workflow:** Application code defines the control flow; LLMs and tools are called at predefined orchestration steps. Delivers high predictability, strict compliance gates, lower token variance, and tight P95 latency.
- **Autonomous Agent:** The LLM dynamically directs its own control flow and tool calls in a feedback loop until it decides the task is complete. Excels at open-ended investigation, debugging, and tasks whose step count/path depends on intermediate environment observations.

### The Six Composable Patterns

| Pattern | Control Flow | Best Used When | Key Trade-Off / Guardrail |
| :--- | :--- | :--- | :--- |
| **1. Prompt Chaining** | Fixed sequential LLM calls (`A -> gate -> B -> C`) | Fixed stages with clear intermediate checks (e.g., translate -> regex glossary check -> refine, or SQL gen -> AST gate -> explain). | Insert **deterministic programmatic gates** (regex, SQL AST parser, schema check) between steps to catch errors early without another LLM call. |
| **2. Routing** | Classifier directs input to specialized handler/model | Distinct input classes need different prompts, tools, or cost tiers (e.g., password reset -> Haiku, billing -> policy prompt, API bug -> Sonnet/tools). | Avoids cramming conflicting instructions into one giant prompt; keeps simple traffic cheap and fast. |
| **3. Parallelization — Sectioning** | **Predefined** independent subtasks run concurrently, then merged | Fixed orthogonal checks on the same input (e.g., PR audit for secrets + SQLi + authz simultaneously). | Subtasks are hardcoded in app code; cuts wall-clock latency and improves focus per check. |
| **4. Parallelization — Voting** | Same task run multiple times (varied prompts/perspectives) + consensus | High-stakes classification/moderation where single-pass recall/precision is insufficient (e.g., borderline financial-advice detection). | Multiplies token cost by N; tune quorum threshold (e.g., flag if >= 2 of 3 or any 1 of 3 for high recall). |
| **5. Orchestrator-Workers** | Central LLM **dynamically** plans subtasks at runtime, delegates to workers, synthesizes | Subtask count and scope cannot be hardcoded (e.g., monorepo SDK migration touching 2 files in one repo or 18 files in another). | Adds an extra planning LLM call and dynamic worker count/cost variance vs. Sectioning. |
| **6. Evaluator-Optimizer** | Generator LLM + Rubric Evaluator LLM iterate in a loop | Clear quality rubric exists and iterative feedback demonstrably improves output (e.g., technical blog voice + accuracy). | **Always enforce a strict `max_iterations` cap** (e.g., 2–3 revisions) to bound latency and cost. |
| **Autonomous Agent** | Open-ended LLM tool loop driven by environment feedback | Unpredictable multi-step exploration (e.g., diagnosing a flaky integration test across an unfamiliar repo by searching code and running `pytest`). | Highest latency/token variance; requires sandboxing, turn/budget caps, and deterministic hooks. |

```python
# Prompt Chaining with a deterministic programmatic gate (never rely on prompts alone for SQL safety)
sql_query = generate_sql(user_question)
if not is_readonly_select_ast(sql_query):  # Deterministic AST gate rejects DROP/DELETE/UPDATE
    raise PolicyViolation("Blocked non-SELECT SQL before execution or downstream steps.")
explanation = explain_sql(sql_query)
slack_card = format_slack_card(sql_query, explanation)
```

### When to Downgrade an Agent to a Deterministic Workflow
If production telemetry shows an autonomous agent following the **exact same 3 steps** on every input (e.g., invoice extraction -> DB lookup -> JSON summary) while burning extra turns and erratic latency, **replace the agent with a deterministic workflow** (single structured-output extraction + deterministic code). Likewise, regulated workflows (e.g., insurance quotes) needing reproducible control flow, strict auditability, hard compliance gates, and predictable P95 cost/latency belong in workflows—not open-ended agents.

### Key Exam Traps
- **Exam Trap — Sectioning vs. Orchestrator-Workers:** Both run workers in parallel, but in **Sectioning** the subtasks are **fixed and predefined in application code**, whereas in **Orchestrator-Workers** a central LLM **dynamically determines** the subtasks at runtime (at the cost of an extra planning call and variable worker count).
- **Exam Trap — Reaching for a multi-agent framework on Day 1:** For straightforward Q&A over internal runbooks, start with a single augmented LLM + clean retrieval, not a 4-agent planner/researcher/critic/writer swarm.
- **Exam Trap — Prompt-only safety inside a chain:** If Step 1 occasionally emits `DROP TABLE`, do not add an LLM "checker" prompt as the primary safeguard—insert a deterministic programmatic gate (SQL AST parser) right after Step 1.
- **Exam Trap — Unbounded Evaluator-Optimizer loops:** Always pair an Evaluator-Optimizer pattern with a concrete grading rubric **and** a hard max-iteration cap.

---

<!-- skill: agent_sdk_construction_and_hooks -->

## 2. Claude Managed Agents and Agent SDK Lifecycle Hooks

### Deployment Model: Managed Agents vs. Self-Hosted Agent SDK

| Criterion | Claude Managed Agents | Self-Hosted Claude Agent SDK |
| :--- | :--- | :--- |
| **Infrastructure** | Anthropic-hosted agent runtime, isolated cloud sandboxes, durable session state, managed agent loop. | Runs inside your own VPC, CI runner, or air-gapped on-prem servers. |
| **Best Fit** | Teams shipping long-running multi-user coding/data-analysis sessions without building or securing sandbox infra. | Strict data residency/air-gapped VPCs (e.g., local healthcare DICOM archives) or direct in-process Python/TS libraries and local MCP tools. |
| **Operational Burden** | Minimal (turnkey runtime + sandboxing). | You own sandboxing, session storage, scaling, and network isolation. |

### Deterministic Lifecycle Hooks vs. System Prompts
System prompts are **probabilistic guidance**—under long contexts or prompt injection, a model can still violate them. Agent SDK hooks execute **deterministic host code outside model discretion**, making them the right mechanism for hard security boundaries, mandatory audit logging, argument sanitization, and automated verification.

| Hook Event | Timing | Common Matcher | Primary Exam Use Case |
| :--- | :--- | :--- | :--- |
| `PreToolUse` | **Before** tool executes | `Bash`, SQL tool, `Write` | Hard-block dangerous commands (`rm -rf`, prod DB tables), enforce least privilege, sanitize parameters, emit audit logs. |
| `PostToolUse` | **Immediately after** tool executes | `Edit\|Write` | Auto-run `eslint --fix`, formatters, or schema checks and feed remaining errors straight back into the agent loop. |
| `Stop` | When agent attempts to finish | *(lifecycle)* | Run final verification (e.g., `pytest`) and block stopping if tests fail so the agent keeps fixing—**must guard against infinite loops!** |

Critical hook implementation rules:
1. **Actionable denial messages (`PreToolUse`):** Never return an opaque `"Access denied"` when blocking a tool call (the agent will thrash through 4–5 variations trying to bypass it). Return a clear, actionable `permissionDecisionReason` explaining **why** the call was blocked and **which approved alternative** (e.g., an anonymized view or read-only tool) to use instead.
2. **Preventing infinite `Stop` hooks:** A `Stop` hook that blocks whenever `pytest` fails will trap the agent in an infinite loop on unfixable failures unless it checks **`input_data.get("stop_hook_active")`** (and/or a bounded retry counter) to allow graceful exit.

### Subagents, Least Privilege, Sessions, and Cost Caps
- **Context isolation via subagents:** When a main orchestrator must search 60+ files in a 400-file repo, running `Grep`/`Read` directly bloats the main context window. Delegate exploration to a **read-only subagent**: all raw tool outputs stay isolated in the subagent's context, and only a concise summary returns to the parent.
- **Explicit `tools` allowlist (least privilege):** In the Claude Agent SDK, **omitting `tools` on a subagent definition causes it to inherit ALL parent tools** (including `Edit`, `Bash`, and nested `Agent` spawning!). Always explicitly restrict read-only auditors to e.g. `tools=["Read", "Grep", "Glob"]`.
- **Clean subagent handoffs:** Subagents do **not** magically share the parent's full mental state. Pass complete, self-contained task context (file paths, error symptoms, scope) in the delegation prompt **and** specify a concise, structured return format (root cause, `file:line`, recommended fix) so responses aren't rambling 3,000-word essays.
- **Session branching (`fork_session=True`):** To explore two competing designs from an existing checkpoint (`session_id="sess_94a"`) without corrupting the original history, pass `resume="sess_94a"` with `fork_session=True`.
- **Unattended / CI runaway guardrails:** Always configure **both** `max_turns` (caps agentic turns) and `max_budget_usd` (hard-caps cumulative USD spend) on headless or nightly CI agents.

```python
from claude_agent_sdk import AgentDefinition, ClaudeAgentOptions, HookMatcher


async def block_destructive_bash(input_data, tool_use_id, context):
    cmd = input_data["tool_input"].get("command", "")
    if "rm -rf" in cmd or "prod-db" in cmd:
        return {
            "hookSpecificOutput": {
                "hookEventName": "PreToolUse",
                "permissionDecision": "deny",
                # Actionable guidance prevents repeated retry thrashing
                "permissionDecisionReason": (
                    "Blocked destructive/prod command. Use the staging fixture DB "
                    "or `pytest tests/unit` instead."
                ),
            }
        }
    return {}


async def verify_tests_on_stop(input_data, tool_use_id, context):
    # CRITICAL: Guard against infinite stop-hook loops!
    if input_data.get("stop_hook_active"):
        return {}
    if not run_pytest_passes():
        return {"decision": "block", "reason": "pytest failed; fix failing tests before stopping."}
    return {}


options = ClaudeAgentOptions(
    max_turns=20,  # Hard cap on agentic turns
    max_budget_usd=2.50,  # Hard cap on cumulative USD spend
    resume="sess_94a",
    fork_session=True,  # Branch safely without mutating sess_94a
    hooks={
        "PreToolUse": [HookMatcher(matcher="Bash", hooks=[block_destructive_bash])],
        "Stop": [HookMatcher(hooks=[verify_tests_on_stop])],
    },
    agents={
        "security-auditor": AgentDefinition(
            description="Read-only diff auditor returning structured findings.",
            prompt="Audit only the listed paths. Return <=10 bullets with file:line and severity.",
            tools=[
                "Read",
                "Grep",
                "Glob",
            ],  # Explicit allowlist; omitting inherits Edit/Bash/Agent!
        )
    },
)
```

### Key Exam Traps
- **Exam Trap — Omitting `tools` on a read-only subagent:** Writing *"Never modify files"* in the prompt while omitting `tools` violates least privilege—the subagent inherits `Edit`, `Bash`, and `Agent` from the parent.
- **Exam Trap — Infinite `Stop` hook loop:** Forgetting to check `input_data.get("stop_hook_active")` (or a retry counter) causes an agent with a broken test suite to loop forever.
- **Exam Trap — Opaque `PreToolUse` denials:** Returning `"Access denied"` makes the agent burn turns probing variations; always return a specific, actionable `permissionDecisionReason`.
- **Exam Trap — Choosing Managed Agents for air-gapped on-prem data:** When data cannot leave an air-gapped VPC and must call local in-process Python libraries, use the **self-hosted Agent SDK**, not Managed Agents.

---

<!-- skill: agent_pattern_diagnosis -->

## 3. Multi-Turn Agent Execution Trace Diagnosis and Loop Recovery

### Systematic 5-Point Trace Checklist
When an exam item presents a multi-turn JSON trace, inspect it in this exact order:
1. **Protocol & ordering invariants** (`tool_use` / `tool_result` pairing and block order)
2. **`stop_reason`** (`max_tokens` truncation vs. premature `end_turn` vs. `tool_use`)
3. **Tool error fidelity** (`is_error` flag, silent swallowed exceptions, opaque `{}` responses)
4. **Per-turn token growth** (unbounded tool outputs causing context bloat)
5. **Loop dynamics** (speculative dependent calls, fabricated args, oscillating edits)

### Common Trace Failure Modes & Fixes

| Trace Symptom | Root Cause | Concrete Fix |
| :--- | :--- | :--- |
| HTTP `400`: `tool_use ids were found without tool_result blocks immediately after: toolu_01B` | Assistant emitted **parallel** `tool_use` blocks (`toolu_01A`, `toolu_01B`), but the next `user` message only returned one `tool_result`. | Execute and include a `tool_result` block for **every** `tool_use.id` from the preceding assistant message in the single immediately following `user` turn. |
| HTTP `400` when harness injects a reminder text block into a tool-response `user` turn | Text block placed **before** `tool_result` blocks in `user.content`. | All `tool_result` blocks must come **first** in the `user` message's `content` array; place any extra `text` block *after* all `tool_result` blocks. |
| Parallel async tools (`toolu_01P`, `toolu_01Q`) swap Q1 and Q2 revenue values | Harness paired `asyncio.as_completed` outputs by **completion order** instead of `tool_use.id`. | Bind each coroutine directly to its originating `tool_use.id` (e.g., return `(tool_use.id, result)`). |
| Tool dispatcher crashes with `KeyError: 'content'` on a large `write_file(path, content)` | `stop_reason` was **`"max_tokens"`**, truncating the `tool_use` JSON input mid-generation. | Check `stop_reason == "max_tokens"` *before* dispatching tools; increase `max_tokens` or chunk large file writes. |
| Agent hallucinates `customer_id: "cust_00001"` and passes `"true"` (string) for a boolean | Loose JSON schema (`type: "string"` instead of `"boolean"`) + vague errors instead of guiding lookup. | Tighten JSON Schema (`type: "boolean"`, `strict: true` where supported) and return an actionable error naming the required lookup tool (e.g., `lookup_customer`). |
| Turn 1 calls `create_ticket` and `add_comment(issue_key="ENG-TBD")` in parallel -> second fails | Speculative placeholder for a **dependent** parameter before the first tool returns its real ID. | Document sequential dependency in tool descriptions / enforce chaining so dependent calls wait for the created `issue_key`. |
| Agent repeats identical failing call 6 times until `max_turns` | Tool returned ambiguous empty `{}` with **`is_error: false`**, giving no diagnostic signal. | Return `is_error: true` with a clear, structured error message and recovery guidance. |
| Agent falsely tells customer *"Your shipping address is updated!"* when DB never changed | Tool wrapper caught `DatabaseTimeoutError`, **swallowed it**, and returned `"Done"` with `is_error: false`. | Never swallow exceptions into success strings; return `is_error: true` with the failure reason so the model reports failure honestly or retries safely. |
| Latency spikes and system instructions are ignored by Turn 4 (`input_tokens` jumps 8K -> 126K) | **Context bloat** from unbounded tool output (e.g., `fetch_pod_logs` dumped 118K tokens of raw logs). | Bound/filter/paginate tool outputs at the tool boundary (return tail/errors + counts and pagination params). |
| Agent checks `us-east`, says *"Next I'll check `eu-west`..."*, and session ends immediately | **Premature termination (`end_turn` narration without `tool_use`)**: loop exited on `stop_reason == "end_turn"`. | Detect unfinished checklist state in the harness (or enforce completion criteria) rather than treating narrated intent as task completion. |
| Agent alternates Edit A -> Test X fails -> Edit B -> Test Y fails -> Edit A across turns 4–9 | **Oscillating edit loop** with no cycle detection or bounded retry budget. | Detect repeated state/action hashes (`(tool, normalized_args)` or file content hashes) in the harness **and** enforce bounded `max_turns` / repeated-error caps that escalate cleanly to a human. |

### Annotated Trace Diagnostic Example

```json
// Turn 2 Assistant (emits TWO parallel tool_use blocks)
{
  "role": "assistant",
  "stop_reason": "tool_use",
  "content": [
    {"type": "tool_use", "id": "toolu_01A", "name": "get_metrics", "input": {"region": "us-east"}},
    {"type": "tool_use", "id": "toolu_01B", "name": "get_metrics", "input": {"region": "eu-west"}}
  ]
}

// BROKEN Turn 3 User — TWO protocol bugs!
{
  "role": "user",
  "content": [
    {"type": "text", "text": "Remember to be concise."},                 // BUG 1: text BEFORE tool_result -> HTTP 400
    {"type": "tool_result", "tool_use_id": "toolu_01A", "content": "..."} // BUG 2: missing toolu_01B -> HTTP 400
  ]
}

// FIXED Turn 3 User — all tool_result blocks FIRST, matching every tool_use.id
{
  "role": "user",
  "content": [
    {"type": "tool_result", "tool_use_id": "toolu_01A", "content": "..."},
    {"type": "tool_result", "tool_use_id": "toolu_01B", "content": "..."},
    {"type": "text", "text": "Remember to be concise."}
  ]
}
```

### Key Exam Traps
- **Exam Trap — Blaming the model for `KeyError` on truncated `tool_use`:** Always check `stop_reason` in the trace first—if `stop_reason == "max_tokens"`, the model didn't "forget" a required field; its JSON output was cut off mid-stream.
- **Exam Trap — Treating `{}` + `is_error: false` as harmless:** Returning empty success hides failure from the model and causes blind retry loops. Set `is_error: true` with an actionable error message.
- **Exam Trap — Assuming `asyncio.as_completed` preserves `tool_use` order:** Fast async tools finish out of order; always correlate results explicitly by `tool_use.id`.
- **Exam Trap — Ignoring `tool_result` ordering inside `user.content`:** Any injected reminder/context `text` block must come **after** all `tool_result` blocks, never before.

---

<!-- section: exam_traps -->

## Quick-Review Cheat Sheet & Architecture Decision Matrix

### Architecture Selection Decision Matrix

| Problem Characteristics | Recommended Architecture | Why Not an Autonomous Agent? |
| :--- | :--- | :--- |
| Simple Q&A over 500 internal runbooks | Single augmented LLM (Messages API + retrieval) | Multi-agent frameworks add cost/latency with no gain. |
| Fixed 3-stage pipeline with compliance checks | **Prompt Chaining** + deterministic programmatic gates | Guarantees reproducible flow, hard gates, bounded cost. |
| High-volume mixed support tickets (reset / billing / bug) | **Routing** (fast classifier -> specialized model/prompt) | Saves tokens on simple tickets; isolates complex prompts. |
| Fixed orthogonal PR checks (secrets, SQLi, authz) | **Parallelization (Sectioning)** | Subtasks known in advance; lower latency, cleaner focus. |
| Borderline moderation needing >95% recall | **Parallelization (Voting)** | Multi-perspective consensus raises recall on edge cases. |
| Monorepo migration touching unpredictable 2–18 files | **Orchestrator-Workers** | Subtask count/targets only discovered dynamically at runtime. |
| Strict brand-voice / accuracy drafting with rubric | **Evaluator-Optimizer** (with `max_iterations` cap) | Iterative critique against explicit criteria improves quality. |
| Open-ended flaky test debugging in unfamiliar repo | **Autonomous Agent** (with `max_turns`, `max_budget_usd`, hooks) | Path depends iteratively on search & `pytest` feedback. |

### Common Exam Traps Summary

| Exam Trap | Correct Rule |
| :--- | :--- |
| Omitting `tools` on a subagent definition | Inherits **all** parent tools (`Edit`, `Bash`, `Agent`); always pass an explicit read-only allowlist. |
| `Stop` hook without `stop_hook_active` check | Causes infinite loops when tests keep failing; always check `input_data.get("stop_hook_active")` or retry limit. |
| Opaque `"Access denied"` in `PreToolUse` | Triggers retry thrashing; explain *why* blocked and *which approved alternative* to use in `permissionDecisionReason`. |
| Branching a saved Agent SDK session | Use `resume="sess_id"` + `fork_session=True` to branch without mutating the original session. |
| Missing `tool_result` or leading `text` block | Every parallel `tool_use.id` needs a `tool_result`, and all `tool_result` blocks must come **first** in `user.content`. |
| Swallowing tool errors as `"Done"` (`is_error: false`) | Causes hallucinated success confirmations to users; always propagate failure with `is_error: true`. |
| Oscillating edit loop (A -> B -> A -> B) | Break via harness state/action hashing + bounded `max_turns` / repeated-error cap with human escalation. |
