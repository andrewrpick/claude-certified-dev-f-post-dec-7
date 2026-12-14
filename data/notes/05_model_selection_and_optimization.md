---
title: "Domain 5: Model Selection and Optimization (12%)"
domain: model_selection_and_optimization
summary: "Adaptive thinking and effort levels, model tier selection/routing, and prompt caching breakpoints and cost levers."
---

# Domain 5: Model Selection and Optimization (12%)

**Blueprint Weight:** 12% (~7 scored items on the 70-question post-Dec 7 exam)

Cost and latency optimization on Claude is never about blindly picking the cheapest per-token model or turning reasoning up to maximum. The guiding rule is **minimizing total cost per successful task within latency SLAs**—combining the right model tier, calibrated thinking effort, exact-prefix prompt caching, and Batch API stacking.

| Skill ID | Focus Area |
| :--- | :--- |
| `generation_mechanics_and_model_options` | Adaptive thinking, per-workload `effort`, output-token billing, thinking-block & `tool_choice` protocol rules |
| `model_tier_selection_and_release_planning` | Haiku/Sonnet/Opus trade-offs, cost per successful task, quadratic multi-turn agent cost, cascading & planner-worker routing |
| `cost_diagnosis_and_optimization` | `tools -> system -> messages` prefix order, TTL break-even math (`5m` vs `1h`), 4-breakpoint & min-token limits, Batch stacking |

---

<!-- skill: generation_mechanics_and_model_options -->
## 1. Adaptive Thinking & Effort Level Tuning

### Core Mental Model: Dynamic Reasoning & Per-Workload Effort
**Adaptive thinking** (`thinking={"type": "adaptive"}`) lets Claude dynamically decide whether and how deeply to think based on prompt complexity—skipping or minimizing reasoning on simple lookups while spending deeper reasoning on multi-file debugging.

Pair adaptive thinking with workload-specific **`output_config.effort`** rather than using one global setting across your whole app:

| Workload Profile | Recommended Setting | Why |
| :--- | :--- | :--- |
| High-volume classification, simple form extraction, docstrings, strict p95 SLA (< 800 ms) | Thinking **off** or `effort: "low"` | Simple tasks gain ~0% accuracy from deep thinking while paying steep latency and token costs |
| Standard 4-step tool agent, routine bug fixes, mixed coding tasks | `thinking: {"type": "adaptive"}` + `effort: "medium"` | Balances multi-step reliability with fast turnaround |
| Complex root-cause debugging, security/legal audits, ambiguous architecture | `thinking: {"type": "adaptive"}` + `effort: "high"` | Deeper internal reasoning catches subtle cross-file and multi-policy edge cases |

Always benchmark **accuracy, p95 latency, and output-token cost** across effort tiers on a representative golden eval suite before changing production defaults.

### Billing Reality: Hidden Thinking Tokens Are Output Tokens
Internal `thinking` tokens are billed as **`output_tokens`** at the model's full output-token rate. If an extraction endpoint emits 160 visible JSON tokens but generates ~780 hidden thinking tokens, total output spend increases nearly **6×** even though visible responses look short.

### Strict Thinking Protocol Rules (Common HTTP 400 Causes)

```python
# Valid adaptive thinking + tool-use turn
resp = client.messages.create(
    model="claude-sonnet-5-5",
    max_tokens=4096,
    thinking={"type": "adaptive"},
    output_config={"effort": "medium"},
    tools=tools,
    tool_choice={"type": "auto"},  # forced "any"/"tool" returns 400 on this model
    # No temperature/top_p/top_k: sampling parameters return 400 on 5.x models
    messages=messages,
)

# When appending tool results on the next turn:
# Preserve ALL assistant blocks UNMODIFIED — including `thinking` (with `signature`)
# and any opaque `redacted_thinking` blocks!
messages.append({"role": "assistant", "content": resp.content})
messages.append({"role": "user", "content": tool_result_blocks})
```

1. **Preserve `thinking` and `redacted_thinking` blocks during tool use:** On every tool-use continuation turn, pass the assistant's exact, unmodified `thinking` blocks (including `signature`) and any `redacted_thinking` blocks back in the assistant message. Treat `redacted_thinking.data` as an opaque encrypted protocol field—never parse, modify, or render it to end users.
2. **`tool_choice` restriction:** With thinking enabled, `tool_choice` supports only **`"auto"`** or **`"none"`**. On Claude Opus 5.5 and Sonnet 5.5, forced `tool_choice` (`any` or `tool`) returns HTTP 400 **whatever the thinking setting**: use `auto` + `strict: true` and steer from the prompt, or use structured outputs.
3. **Sampling and fixed budgets are removed on current models:**
   - `temperature`, `top_p`, and `top_k` return HTTP 400 on the 5.x models (and on every model with API version `2026-10-21`). Outputs are not deterministic: design for variance with structured outputs, validation, and evals that run each case several times.
   - `budget_tokens` (`{"type": "enabled", "budget_tokens": N}`) returns HTTP 400 on the 5.x models; control depth with `output_config.effort` (`low`, `medium`, `high`, `xhigh`, `max`). On older models that still accept it, `budget_tokens` must be less than `max_tokens`.
   - Effort defaults differ by model: `medium` on Claude Opus 5.5 and Haiku 5.5, `high` on Sonnet 5.5. Set it explicitly.
   - Thinking cannot be turned off on Claude Opus 5.5 (lower effort instead); on Sonnet 5.5 use `thinking: {"type": "between_tools"}` instead of `disabled`.

- **Exam Trap — Stripping Thinking Blocks in Agent Loops:** Filtering `resp.content` down to only `tool_use` blocks strips `thinking` / `redacted_thinking` and triggers HTTP 400 (`Invalid signature in thinking block` or missing thinking block).
- **Exam Trap — Forced `tool_choice` + Thinking:** Combining `thinking` with `tool_choice: {"type": "tool", ...}` or `"any"` fails immediately with HTTP 400; switch to `"auto"` (or use `output_config.format` for structured JSON).
- **Exam Trap — Surprising Output-Token Bill:** High effort on short-output endpoints multiplies monthly output spend because hidden thinking tokens bill at the full output rate.
- **Exam Trap — Legacy parameters on a new model:** Moving a call that sets `budget_tokens` or `temperature` to a 5.x model returns HTTP 400. Replace the budget with `effort` and remove sampling parameters.
- **Exam Trap — `seed` or `temperature=0` for repeatability:** There is no `seed` parameter, and sampling parameters are rejected. Repeatability comes from structured outputs, validation, and pinned model IDs, not from sampling settings.

---

<!-- skill: model_tier_selection_and_release_planning -->
## 2. Model Tier Selection Across Latency, Capability & Cost

### Core Mental Model: Optimize Cost per Successful Task
Raw \$/1M token price is a misleading metric in production. Select tiers based on **cost per successful task**, latency SLAs, and measured eval deltas:

| Tier | Model Example | Sweet Spot | Avoid When |
| :--- | :--- | :--- | :--- |
| **Haiku** | `claude-haiku-5-5` | High-volume classification, fast UI suggestions (p95 < 450 ms), simple triage/extraction, bounded verified worker edits | Multi-turn autonomous agents where retries explode turns, or high-cost human escalations |
| **Sonnet** | `claude-sonnet-5-5` | Default production workhorse: autonomous coding/support agents, multi-step tool use, strong first-pass resolution | Sub-500 ms ultra-high-volume simple routing (Haiku wins) or rare frontier-only ambiguity |
| **Opus** | `claude-opus-5-5` | Low-volume high-stakes ambiguity (e.g., M&A clause audits), 1-shot architectural planning, offline calibrated LLM-as-judge (with 50% Batch discount) | High-volume low-latency endpoints or fixing a poorly written Sonnet prompt |

### Current Models and Prices (per 1M tokens, first-party API, as of late 2026)

| Model | ID | Input | Output | Cache read |
| :--- | :--- | ---: | ---: | ---: |
| Claude Opus 5.5 | `claude-opus-5-5` | $4.00 | $20.00 | $0.20 |
| Claude Sonnet 5.5 | `claude-sonnet-5-5` | $2.00 | $10.00 | $0.10 |
| Claude Haiku 5.5 | `claude-haiku-5-5` | $0.10 | $0.50 | — |
| Claude Fable 5.2 | `claude-fable-5-2` | $8.00 | $40.00 | $0.20 |

Prices change; check the official pricing page before you quote them. Exam items test the reasoning (cost per successful task, cache math), not memorized prices.

### Release Planning
- **Pin an explicit model ID** in versioned configuration shared by all environments.
- **Before you switch to a new release:** run the regression eval suite on the new model at more than one effort level, compare with the baseline, then canary. Keep the old pinned ID as the rollback path.
- **Change one thing at a time:** a model switch and a prompt rewrite in the same release make a regression impossible to attribute.
- **Watch deprecation dates** so that the migration happens before retirement, not on the retirement day.

### Two Crucial Exam Cost Formulas

**1. Total Cost per Successful Task (Including Rework / Escalations):**
```text
Total Cost / Ticket = API Cost + (1 - Resolution Rate) × Escalation Cost

Example ($4.00 human escalation):
  Haiku  ($0.008 API, 65% resolved): $0.008 + 0.35 × $4.00 = $1.408 / ticket
  Sonnet ($0.032 API, 91% resolved): $0.032 + 0.09 × $4.00 = $0.392 / ticket  -> 72% CHEAPER!
```

**2. Quadratic Multi-Turn Agent Spend (∝ T²):**
In an autonomous agent loop, every turn resends the growing conversation history + tool outputs. Even if Haiku is ~3× cheaper per token than Sonnet, needing **11.4 trial-and-error turns** (54% pass rate) vs. Sonnet's **3.2 turns** (91% pass rate) causes Haiku to burn ~5× more cumulative input tokens—making Sonnet **both cheaper and faster** per solved bug.

### High-Leverage Multi-Model Architectures
1. **Tiered Cascading Router (Fast Triage -> Strong Escalation):**
   Route the ~80% straightforward tickets to Haiku and escalate the ~20% complex cases to Sonnet.
   - **Never rely on uncalibrated self-assessment** (`"include ESCALATE if you are not sure"`): small models are overconfident and under-escalate complex edge cases.
   - Combine a **structured complexity/rubric schema** (multi-policy conflict, missing evidence) with **deterministic business-rule triggers** (e.g., refund > \$100, multi-currency dispute):
   ```python
   triage = call_haiku_structured(ticket, schema=TriageDecision)
   must_escalate = (
       triage.complexity != "simple"
       or triage.missing_policy_evidence
       or ticket.refund_amount_usd > 100
       or ticket.is_multi_currency
   )
   model = "claude-sonnet-5-5" if must_escalate else "claude-haiku-5-5"
   ```
2. **Hierarchical Planner-Worker Split:**
   Spend frontier reasoning (**Opus**) **once** in Stage 1 to produce an explicit, verified migration blueprint, then fan out well-scoped mechanical edits across 24 files in parallel to **Sonnet** (or Haiku with test verification).
3. **Fix Prompt Fundamentals Before Upgrading Tier:**
   If Sonnet scores 79% on an eval with vague instructions, zero few-shot examples, and no JSON Schema, **fix the prompt and schema on Sonnet first** and re-evaluate before paying Opus cost and latency.

- **Exam Trap — Cheapest Per-Token Bias:** Picking Haiku over Sonnet based solely on \$/1M tokens fails whenever Haiku's lower resolution rate triggers expensive human escalations or quadratic extra agent turns.
- **Exam Trap — "Say ESCALATE if Unsure":** Uncalibrated LLM confidence leads to severe under-escalation; always pair structured complexity rubrics with deterministic business-rule guards.
- **Exam Trap — Premature Opus Upgrade:** Upgrading to Opus before fixing vague prompts, adding few-shot examples, and enforcing schemas wastes budget on a prompt-engineering problem.

---

<!-- skill: cost_diagnosis_and_optimization -->
## 3. Prompt Caching Breakpoints, TTLs & Token Cost Optimization

### Core Mental Model: Byte-Exact Prefix Order (`tools` -> `system` -> `messages`)
Prompt caching hashes the request prefix byte-for-byte in strict evaluation order:
**`tools` -> `system` -> `messages`**

A single changed byte anywhere in the prefix forces a cache miss for **everything after it**.

### Pricing Multipliers & Break-Even Math

| Component | Multiplier (vs. Base Input = 1.0×) | Break-Even / Economics |
| :--- | :---: | :--- |
| Uncached input | `1.0×` | Baseline |
| Cache write (`5m` default TTL) | `1.25×` (+25%) | Breaks even on **1 cache read** (`1.25 + 0.10 = 1.35` vs `2.00`) |
| Cache write (`1h` extended TTL) | `2.0×` (+100%) | Breaks even at **2 cache reads** (`2.0 + 0.2 = 2.2` vs `3.0`); beats `5m` whenever inter-request gaps > 5 min |
| Cache read (hit) | `0.1×` (90% off) on most models; about `0.05×` on Claude Opus 5.5 and Sonnet 5.5 ($0.20 and $0.10 per 1M tokens) | Massive savings on repeated prefixes; read the multiplier for your model from the pricing page |
| Message Batches API (async) | `0.5×` (50% off) | **Stacks multiplicatively** with cache reads: `0.5 × 0.1 = 0.05×` (95% off!) |

**TTL Math Example (7 queries, 8 minutes apart over 56 min):**
- Uncached: `7 × 1.0 = 7.0×`
- `5m` TTL (expires every 8-min gap!): `7 × 1.25 = 8.75×` (**worse than uncached!**)
- `1h` TTL (1 write + 6 reads): `2.0 + 6 × 0.1 = 2.6×` (**70% cheaper than `5m`, 63% cheaper than uncached**)

### Hard Rules & Production Patterns

1. **Maximum 4 explicit `cache_control` breakpoints** per request (`> 4` -> HTTP 400).
2. **Minimum cacheable prefix threshold:** Cumulative tokens up to a breakpoint must meet the model's minimum (**512 to 4,096 tokens** depending on model family). Shorter prefixes return HTTP 200 but are **silently processed uncached** (`cache_creation_input_tokens: 0`, `cache_read_input_tokens: 0`).
3. **Strict TTL Ordering Rule (`1h` before `5m`):** In prefix order (`tools` -> `system` -> `messages`), a longer-TTL (`1h`) breakpoint **must precede** any shorter-TTL (`5m`) breakpoint. Putting `5m` on `tools` and `1h` on `system` returns **HTTP 400**.
4. **Deterministic `tools` Serialization:** Because `tools` hashes *before* `system`, iterating over an unordered Python `set` across workers (different `PYTHONHASHSEED`) changes tool order and cascades a cache miss onto a 100% static `system` prompt! Always sort `tools` deterministically.
5. **Place Dynamic Values After the Breakpoint:** Never put timestamps (`Current UTC time`) or `request_id` at the top of a cached `system` block—put dynamic metadata in an uncached trailing block or user message.
6. **Multi-Turn Rolling Breakpoint:** Keep 1 static breakpoint on `system` (covering `tools` + `system`), and place **1 moving `cache_control` breakpoint** on the latest stable turn in `messages` each turn to cache growing history incrementally within the 4-breakpoint cap.
7. **Batch API + Prompt Caching Stacking:** For non-urgent bulk workloads (e.g., 10,000 overnight audits against a shared 28K-token playbook), keep the shared playbook as a cached `system` prefix, **group shared-prefix requests into the same batch**, and use **`ttl: "1h"`** to maximize async cache hit rates at `0.05×` effective input cost.

```python
# Valid multi-turn caching: sorted tools -> static 1h system -> uncached dynamic metadata -> rolling 5m message
response = client.messages.create(
    model="claude-sonnet-5-5",
    max_tokens=1024,
    tools=sorted(tools, key=lambda t: t["name"]),  # Deterministic order!
    system=[
        {
            "type": "text",
            "text": static_20k_playbook,
            "cache_control": {"type": "ephemeral", "ttl": "1h"},  # Breakpoint 1 (1h BEFORE 5m)
        },
        {
            "type": "text",
            "text": f"Current UTC time: {now_iso} | Request ID: {req_id}",  # Dynamic AFTER breakpoint
        },
    ],
    messages=[
        *earlier_turns,
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": latest_turn_text,
                    "cache_control": {"type": "ephemeral"},  # Breakpoint 2 (rolling 5m)
                }
            ],
        },
    ],
)
```

- **Exam Trap — Dynamic Prefix Mutation:** Interpolating timestamps or `request_id` at the top of a cached `system` block causes `cache_read_input_tokens: 0` and a permanent +25% write surcharge on every call.
- **Exam Trap — Unordered `tools` Breaking `system` Cache:** Because prefix order is `tools` -> `system` -> `messages`, non-deterministic tool ordering across worker processes silently invalidates the `system` cache.
- **Exam Trap — Silent Sub-Threshold No-Op:** A 420-token system prompt with `cache_control` succeeds with HTTP 200 but logs `0` cache creation and `0` cache read tokens because it is below the 1,024–4,096 token minimum.
- **Exam Trap — `5m` TTL on Sparse Traffic:** When user queries arrive every 6–10 minutes, `5m` caching costs `1.25×` on every call (worse than uncached); switch to `ttl: "1h"`.
- **Exam Trap — HTTP 400 on Breakpoint Count or TTL Order:** Exceeding **4 breakpoints** or placing a `5m` breakpoint before a `1h` breakpoint in `tools -> system -> messages` order fails validation with HTTP 400.

---

<!-- section: exam_traps -->
## Cost, Caching & Effort Quick-Reference Table & Exam Traps

| Lever | Exact Rule / Formula | Watch-Out / Hard Limit |
| :--- | :--- | :--- |
| **Adaptive Thinking** | `thinking={"type": "adaptive"}` + `output_config={"effort": "low"\|"medium"\|"high"}` | Thinking tokens bill as **`output_tokens`**; echo `thinking` & `redacted_thinking` unmodified in tool loops |
| **Thinking Constraints** | `tool_choice` must be `"auto"` or `"none"`; no sampling parameters on 5.x models | `budget_tokens` (removed on 5.x models) |
| **Model Tier Economics** | Optimize `API Cost + (1 - Resolution) × Escalation` and multi-turn T² token spend | Don't judge by raw \$/1M tokens; fix prompts on Sonnet before jumping to Opus |
| **Cascading Router** | Haiku triage -> Sonnet escalation; Opus once for planning -> Sonnet/Haiku workers | Never rely on `"say ESCALATE if unsure"` alone—add structured rubric + business rules |
| **Cache Prefix Order** | Strictly `tools` -> `system` -> `messages` (byte-exact match) | Sort `tools` deterministically; keep timestamps/request IDs *after* `cache_control` |
| **Cache Multipliers** | Write `5m`: `1.25×` · Write `1h`: `2.0×` · Read: `0.1×` · Batch + Read: `0.05×` | Min prefix **512–4,096 tokens** (silent no-op if shorter) |
| **Cache Hard Limits** | Max **4** `cache_control` breakpoints per request | **`1h` TTL must precede `5m` TTL** in prefix order (else HTTP 400) |
| **Multi-Turn & Batch** | 1 static `system` breakpoint + 1 rolling `messages` breakpoint | Group shared-prefix Batch items together with `ttl: "1h"` for `0.05×` input cost |

### Top Exam Traps to Watch For
1. **Never drop `thinking` or `redacted_thinking` blocks** when sending `tool_result` back in a multi-turn tool loop -> HTTP 400.
2. **Never send forced `tool_choice`** (`"any"` or `{"type": "tool"}`), `temperature`, or `budget_tokens` to Claude Opus 5.5 or Sonnet 5.5 -> HTTP 400.
3. **Never optimize raw \$/token in isolation**—Sonnet often beats Haiku on total cost in human-escalation support workflows and multi-turn agents.
4. **Never trust uncalibrated `"if unsure, escalate"` prompts**—combine structured classification rubrics with deterministic business thresholds.
5. **Watch for `cache_creation_input_tokens > 0` with `cache_read_input_tokens == 0`**—almost always caused by dynamic timestamps/IDs before the breakpoint, unstable `tools` order, or `5m` TTL expiring between sparse queries.
6. **Watch for `0` creation AND `0` reads with HTTP 200**—cumulative prefix is below the model's minimum cacheable token threshold (512–4,096 tokens).
