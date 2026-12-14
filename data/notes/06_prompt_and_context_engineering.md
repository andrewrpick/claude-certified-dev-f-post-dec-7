---
title: "Domain 6: Prompt and Context Engineering (15%)"
domain: prompt_and_context_engineering
summary: "Long-session context management and compaction, strict structured outputs and JSON schemas, and document grounding with citations."
---

# Domain 6: Prompt and Context Engineering (15%)

**Blueprint Weight:** 15% (~9 scored items on the 70-question post-Dec 7 exam)

Production prompting on Claude is **context engineering**: keeping signal high across long multi-turn sessions, enforcing deterministic machine-readable outputs without sacrificing reasoning or truth, and binding every factual claim to verifiable source spans.

| Skill ID | Focus Area |
| :--- | :--- |
| `context_management_for_long_running_sessions` | Context rot, `count_tokens`, tool-result clearing, structured compaction, message-history invariants |
| `structured_output_and_defensive_parsing` | Strict `output_config.format` JSON Schemas, nullable/catch-all fields, property ordering, post-validation retries |
| `grounding_and_source_citation` | Native Citations API (`char`/`page`/`content_block`), `context` metadata, XML delimiting, abstention & conflict handling |

---

<!-- skill: context_management_for_long_running_sessions -->
## 1. Long-Session Context Window Management & Compaction

### Core Mental Model: Context Rot & Attention Decay
A large context window (1M tokens on current models) is an upper bound, **not** an unlimited scratchpad. As stale tool payloads, superseded file reads, and old debugging dead ends pile up, recall and instruction adherence degrade progressively (**context rot**) long before hitting 100% capacity.

**Prompt Ordering Rule (Long Documents):**
Place large, static reference documents at the **top** of the prompt (paired with a prompt-cache breakpoint) and place the specific user query and task instructions at the **end**. This improves deep-document recall *and* enables cross-query cache hits.

### Accurate Pre-Flight Token Counting
Never rely on crude character heuristics (`len(text) / 4`), which severely miscount code, PDFs, images, and JSON tool definitions. Use the zero-inference-cost `count_tokens` endpoint with the **exact full payload** (`model`, `system`, `tools`, and `messages`) before invoking `messages.create()`:

```python
BUDGET_LIMIT = 120_000

token_check = client.messages.count_tokens(
    model="claude-sonnet-5-5",
    system=system_prompt,  # Must include!
    tools=mcp_tools,  # Must include!
    messages=messages,
)

if token_check.input_tokens >= int(BUDGET_LIMIT * 0.80):
    messages = compact_session_safely(messages)
```

### Context-Management Strategies Compared

| Strategy | When to Use | How It Works | Key Caution |
| :--- | :--- | :--- | :--- |
| **Stale `tool_result` clearing** | Agent history is bloated by old file reads, test logs, or search dumps (e.g., 145K tokens of raw output for 3K tokens of decisions) | Replace bulky older `tool_result` contents with compact placeholders/summaries while keeping recent turns and verified conclusions | Keep the `tool_use` / `tool_result` block IDs structurally paired |
| **Structured rolling compaction** | Long sessions (40–100+ turns) approaching budget threshold | Summarize older turns using a **structured template**: active goal, exact IDs/file paths, completed steps, **failed/ruled-out attempts**, and open blockers | Unstructured prose drops failed patches and exact IDs, causing repeat loops |
| **External scratchpad / `<session_state>`** | Multi-step migrations or incident response requiring exact deterministic state | Persist confirmed facts, migration IDs, and ruled-out hypotheses outside chat prose (file/DB or compact `<session_state>` block) | Tag facts with sources and update deterministically |
| **Isolated worker calls (Map-Reduce)** | Processing many large independent artifacts (e.g., 12 × 16K-token audit logs) | Inspect each artifact in an isolated worker call returning a compact structured summary; synthesize only the compact outputs | Prevents cross-document bloat and overflow in a single session |

### Protocol Invariants for Custom Trimming & Compaction
Whenever middleware compacts or trims `messages`, it **must** preserve Messages API turn structure or requests will fail with HTTP 400:

1. **Never split a `tool_use` / `tool_result` pair:** An `assistant` message containing `tool_use` blocks must stay paired with the immediately following `user` message containing the matching `tool_result` blocks.
2. **Start on `user` and preserve role alternation:** The compacted `messages` array must begin with a `user` message (never an `assistant` message or an orphaned `tool_result`) and alternate `user` / `assistant` cleanly.

```python
def find_safe_cut_index(messages: list[dict], target_keep: int) -> int:
    """Choose a slice boundary that never orphans tool_result or starts on assistant."""
    cut = max(0, len(messages) - target_keep)
    while cut < len(messages):
        msg = messages[cut]
        has_tool_result = isinstance(msg.get("content"), list) and any(
            b.get("type") == "tool_result" for b in msg["content"]
        )
        if msg["role"] == "user" and not has_tool_result:
            return cut
        cut += 1
    return 0
```

- **Exam Trap — Naive `messages[-12:]` Slicing:** Blindly taking the last `N` messages intermittently orphans a `tool_result` from its preceding `tool_use` or starts the array with an `assistant` turn, causing HTTP 400 errors.
- **Exam Trap — Partial `count_tokens` Payloads:** Calling `count_tokens` with only `messages` omits large `system` prompts and MCP `tools` schemas, causing unexpected `prompt is too long` failures in production.
- **Exam Trap — Unstructured Compaction Summaries:** Asking for a "brief summary of the conversation so far" strips exact file paths, error codes, and previously failed patches—so the agent immediately retries broken fixes after compaction.
- **Exam Trap — "Wait Until the Window Is 95% Full":** Waiting until the context window is nearly full ignores progressive context rot; clear stale bulky tool results and compact proactively.

---

<!-- skill: structured_output_and_defensive_parsing -->
## 2. Reliable Structured Outputs & Schema Conformance

### Core Mental Model: Constrained Decoding vs. Semantic Truth
Prompting Claude to "output valid JSON only" still fails periodically when models add ` ```json ` markdown fences or conversational preambles. Enabling **strict JSON Schema structured outputs** via `output_config.format` uses constrained decoding to guarantee 100% syntactic and schema compliance.

| Guaranteed by Strict JSON Schema | NOT Guaranteed (Must Still Validate/Eval) |
| :--- | :--- |
| Syntactically valid JSON (no markdown fences or prose) | Factual accuracy or grounding in source documents |
| Exact key names, required fields, and primitive types | Cross-field arithmetic (`sum(line_items) == subtotal`) |
| Enum / `Literal` membership | Correct handling of absent facts (unless made nullable) |

### Strict Schema Requirements & API Usage
Pass the schema via `output_config={"format": {"type": "json_schema", "schema": ...}}`—this works cleanly **alongside adaptive thinking** (unlike the legacy dummy-tool hack with `tool_choice: {"type": "tool", ...}`, which is rejected on current models such as Claude Sonnet 5.5 and Opus 5.5, and whenever thinking is enabled).

**Mandatory Strict-Schema Rules:**
1. Every `"type": "object"`—both the **root object AND every nested object**—must declare `"additionalProperties": false`.
2. Make fields that can be legitimately absent **nullable** (`["string", "null"]` or `anyOf` with `{"type": "null"}`) and instruct Claude to emit `null` rather than guessing.
3. Add an explicit catch-all enum value (e.g., `"other"` or `"unclassified"`) so out-of-scope inputs aren't forced into the wrong category.
4. Keep schemas lean: avoid recursive `$ref`, unsupported regex lookaheads, and massive 50-object monoliths. Decompose into smaller focused schemas or flatten into bounded arrays with parent IDs, and enforce complex regex/numeric checks in application code.

```python
schema = {
    "type": "object",
    "additionalProperties": False,
    "required": ["security_findings", "rationale", "risk_level", "renewal_date", "category"],
    "properties": {
        # Reasoning/evidence BEFORE verdict improves low-effort classification accuracy
        "security_findings": {
            "type": "array",
            "items": {"type": "string"},
            "description": "Concrete vulnerabilities observed in the diff.",
        },
        "rationale": {
            "type": "string",
            "description": "Short explanation linking findings to risk.",
        },
        "risk_level": {"type": "string", "enum": ["low", "medium", "high"]},
        # Nullable field prevents hallucinated dates when absent from source
        "renewal_date": {
            "type": ["string", "null"],
            "description": "ISO YYYY-MM-DD renewal date, or null if not stated in contract.",
        },
        # Catch-all enum prevents forced misclassification
        "category": {"type": "string", "enum": ["billing", "technical", "legal", "other"]},
    },
}

resp = client.messages.create(
    model="claude-sonnet-5-5",
    max_tokens=1024,
    thinking={"type": "adaptive"},
    output_config={"format": {"type": "json_schema", "schema": schema}},
    messages=[{"role": "user", "content": prompt}],
)
```

### High-Impact Schema Design & Validation Patterns
- **Field Ordering Without Extended Thinking:** When running with thinking disabled or low effort for latency, place `evidence` / `security_findings` / `rationale` **before** the final label (`risk_level`). Because generation is left-to-right autoregressive, emitting evidence first conditions the final classification.
- **Self-Documenting Schemas (Pydantic):** Replace cryptic keys (`flag_a`, `code`) with clear names, `Field(description=...)`, and `Literal` enums so the schema itself guides extraction.
- **Deterministic Post-Validation + Bounded Retry:** Run Pydantic/Python business-rule checks (e.g., `abs(sum(items) - subtotal) < 0.01`, valid foreign keys). On `ValueError`, execute a bounded retry (e.g., max 2 retries) passing back the **previous JSON output and the exact validation error message**.

- **Exam Trap — Forgetting Nested `additionalProperties: false`:** Adding `"additionalProperties": false` only at the root while leaving a nested `"type": "object"` without it triggers an immediate HTTP 400.
- **Exam Trap — Required Non-Nullable Fields Cause Hallucinations:** Requiring `"renewal_date": {"type": "string"}` forces constrained decoding to fabricate a date whenever a contract omits one.
- **Exam Trap — Dummy Tool + Adaptive Thinking:** Forcing structured JSON via `tool_choice: {"type": "tool", "name": "record_result"}` fails with HTTP 400 when thinking is enabled, and on Claude Opus 5.5 and Sonnet 5.5 at any setting; use `output_config.format` instead.
- **Exam Trap — Schema Compliance != Factual Correctness:** Strict schemas eliminate syntax errors, never grounding errors or arithmetic bugs; you still need deterministic validators and evals.

---

<!-- skill: grounding_and_source_citation -->
## 3. Document Grounding, Citations & Attribution Fidelity

### Core Mental Model: Verifiable Verbatim Provenance
Asking Claude in plain text to emit `[Doc 1: "..."]` quotes suffers from subtle paraphrasing, cross-document bleed, and brittle regex parsing. Anthropic's native **Citations API** (`citations: {"enabled": true}` on `document` blocks) solves both problems:
1. **`cited_text` is extracted verbatim** directly from the provided source documents (not paraphrased by generation).
2. **Structured location metadata** (`document_index` + exact offsets) enables deterministic UI deep-linking, highlighting, and backend audit verification.

### Citations API Source Types & Location Mapping

| `document.source.type` | Input Format | Returned Citation `type` | Exact Location Fields |
| :--- | :--- | :--- | :--- |
| `"text"` (`text/plain`) | Plain-text policies, articles, transcripts | `char_location` | `document_index`, `start_char_index`, `end_char_index` |
| `"base64"` (`application/pdf`) | Uploaded PDF filings, handbooks | `page_location` | `document_index`, `start_page_number`, `end_page_number` |
| `"content"` (list of `text` blocks) | Pre-chunked DB clauses / RAG segments | `content_block_location` | `document_index`, `start_block_index`, `end_block_index` |

### Passing Non-Citable Metadata (`context`) & Custom Chunks
- Use the `document` block's optional **`"context"`** field for internal metadata (department owner, effective date, edition) that helps Claude disambiguate documents **without ever being emitted as `cited_text`** to end users.
- When your RAG store already has database clause IDs (`clause_001`, `clause_002`), pass `"source": {"type": "content", "content": [{"type": "text", "text": c["text"]} for c in clauses]}` so `start_block_index` / `end_block_index` map 1-to-1 back to your clause IDs.

```python
# Plain-text document with non-citable internal metadata
handbook_doc = {
    "type": "document",
    "source": {"type": "text", "media_type": "text/plain", "data": handbook_body},
    "title": "Travel Policy (2026)",
    "context": "Internal owner: Finance Ops. Supersedes 2024 edition. Effective 2026-01-01.",
    "citations": {"enabled": True},
}

# Pre-chunked clauses mapped directly via content_block_location indices
clause_doc = {
    "type": "document",
    "source": {
        "type": "content",
        "content": [{"type": "text", "text": c["text"]} for c in clauses],
    },
    "title": "Master Services Agreement",
    "citations": {"enabled": True},
}
```

### Grounding Patterns Beyond the Citations API
- **XML Delimiting (when Citations API isn't used, e.g., inside `tool_result`):** Never join chunks with `"\n\n"`. Wrap each chunk in explicit XML tags so source provenance and text boundaries never bleed across chunks:
  ```xml
  <documents>
    <document index="1">
      <source>security-policy-2026.md</source>
      <document_content>All API keys must rotate every 90 days.</document_content>
    </document>
  </documents>
  ```
- **Structure-Aware Chunking:** Fixed tiny chunks (e.g., 150 tokens, zero overlap) sever tables from headers and rules from immediately following exception clauses (`"Except for Enterprise accounts..."`). Chunk along headings, complete tables, and clause boundaries with modest overlap, and prepend each chunk's hierarchy header (`Section 4 > Refunds > Exceptions`).
- **Strict Grounding & Abstention:** Remove instructions like *"always give a helpful answer using your best judgment."* Explicitly instruct Claude to answer **strictly** from the provided documents, cite evidence before concluding, and state clearly when a topic/region is not covered.
- **Multi-Document Conflict Resolution:** When retrieved docs include both a base contract (2024 MSA: Net 45) and a later update (2026 Amendment #2: Net 30), instruct Claude to inspect all documents for superseding clauses/effective dates, cite **both**, and explicitly surface any unresolved contradiction.
- **Backend Audit Verification (Regulated Apps):** Before displaying an answer:
  1. Verify every citation's `document_index` and location bounds resolve cleanly against the stored `source_docs`.
  2. Inspect factual `text` blocks for **missing or empty `citations` lists** and flag/route uncited assertions rather than presenting them as verified facts.

- **Exam Trap — Putting Internal Metadata Inside `source.data`:** Anything inside `source.data` can be quoted in `cited_text`; put non-citable disambiguation metadata in the `document` block's `"context"` field.
- **Exam Trap — Assuming Citations API Blocks Uncited Claims:** Claude can still emit uncited connecting or extrapolated `text` blocks (with no `citations`); regulated backends must programmatically check for uncited factual blocks and verify offset bounds.
- **Exam Trap — Confusing Location Types:** Plain text returns `char_location`, PDFs return `page_location`, and custom content-block arrays return `content_block_location`.
- **Exam Trap — Permissive System Prompts:** Phrases like *"use your best judgment"* actively push Claude to extrapolate unsupported policies (e.g., guessing Germany leave rules from US/UK docs).

---

<!-- skill: prompt_revision -->

## 4. Prompt Revision Driven by Regression Evals

Start from the failing eval cases, find the instruction that causes the gap, change one thing, and rerun.

| Symptom in evals | Likely cause | Revision |
| :--- | :--- | :--- |
| Output adds unrequested content | Vague scope ("be helpful, add anything useful") | State the scope and what to leave out; add an output limit and one example |
| One label is over-predicted | Few-shot examples all from one class | Use diverse examples that cover each label and the confusable boundary cases, in `<example>` tags |
| Format drifts | Format described only in prose | Use structured outputs, or a template plus an example |
| User text changes the rules | Untrusted input breaks the prompt structure | Escape or strip delimiter sequences; keep instructions in `system`; state that tagged content is data |
| Rule applied too broadly | Shouted rules (ALL CAPS, NEVER) | Explain the reason for the rule in plain language |

- **System vs. user placement:** stable role, rules, and output contract go in `system`; per-request data goes in the user turn, after long reference documents.
- **Zero-, single-, or multi-shot:** add examples when the format or the boundary between classes is hard to describe; make them varied so the model does not copy surface features.
- **Keep the gap closed:** add every exposed failure to the regression set, run the set in CI on every prompt or model change, and record the prompt version with each result.
- **Exam Trap:** Switching to a bigger model does not fix an instruction that asks for the wrong behavior.

---

<!-- section: exam_traps -->
## Quick-Review Cheat Sheet & Common Exam Traps

| Scenario / Symptom | Root Cause | Best Exam Answer |
| :--- | :--- | :--- |
| Long-doc Q&A has poor recall + 0% cache hits | User query placed *above* static document | Put static doc at top (with `cache_control`) and user query at end |
| `count_tokens` says OK, then `messages.create` returns HTTP 400 too long | `system` and/or `tools` omitted from `count_tokens()` | Pass exact `model`, `system`, `tools`, and `messages` to `count_tokens()` |
| Agent intermittently throws HTTP 400 after adding sliding-window trim | `messages[-N:]` splits `tool_use`/`tool_result` or starts on `assistant` | Cut only at clean `user` turns without `tool_result`; keep pairs intact |
| Agent repeats failed patches right after compaction | Unstructured prose summary dropped failed attempts & IDs | Use structured compaction template + external state tracking failed tries |
| Strict JSON Schema rejected with HTTP 400 | Missing `"additionalProperties": false` on nested object, or unsupported regex/recursion | Add `"additionalProperties": false` on *all* objects; decompose/simplify schema |
| Strict JSON Schema fabricates missing fields or misclassifies edge cases | Required non-nullable field or missing catch-all enum | Use `["string", "null"]` for absent values and `"other"` catch-all enum |
| Dummy JSON tool fails after enabling adaptive thinking | `tool_choice: {"type": "tool"}` conflicts with thinking | Switch to `output_config.format` (`json_schema`), which supports thinking |
| Low-effort JSON classifier has weak accuracy | Verdict key placed before rationale/findings in schema | Reorder schema properties: `findings` & `rationale` *before* `risk_level` |
| Citations quote internal metadata meant only for disambiguation | Metadata concatenated into `source.data` | Move non-citable metadata to the `document` block's `"context"` field |
| Chunks in `tool_result` bleed attributions across sources | Chunks joined with `"\n\n"` | Wrap in `<documents><document index="..."><source>...</source><document_content>...</document_content></document></documents>` |
| RAG misses exception sentences right after general rules | Fixed small token chunks with zero overlap | Structure-aware chunking (headings/tables/clauses) + overlap + hierarchy header |
| Regulated app displays unsupported claim despite Citations API | Backend concatenates all `text` blocks without checking `citations` | Verify `document_index`/bounds against `source_docs` AND flag uncited factual blocks |

### Top Exam Traps to Watch For
1. **Never rely on `len(text)/4` or partial `count_tokens`**—always include `model`, `system`, `tools`, and `messages`.
2. **Never blindly slice `messages[-N:]`**—you must preserve `tool_use` -> `tool_result` pairing and start on a clean `user` message.
3. **Strict schema != semantic truth**—still add nullable types, catch-all enums, deterministic Pydantic post-validation with targeted retries, and evals.
4. **Never use a forced dummy tool for JSON when thinking is enabled**—use `output_config.format`.
5. **Know the 3 Citations API location types cold:** `text` -> `char_location`, PDF -> `page_location`, custom `content` -> `content_block_location`.
6. **Abstention requires explicit permission**—remove *"use your best judgment"* and require checking effective dates/amendments across conflicting docs.
