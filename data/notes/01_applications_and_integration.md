---
title: "Domain 1: Applications and Integration (20%)"
domain: applications_and_integration
summary: "Messages API, SSE streaming events, stop reasons, Files API, Message Batches API, and resilient error/rate-limit handling."
---

# Domain 1: Applications and Integration (20%)

> **Exam Weight:** 20% (~12 of 60 scored items) — the single highest-weighted domain on the CCDV-F Version 1.1 blueprint. Expect code-debugging items, raw SSE traces, batch pipeline designs, and HTTP error/rate-limit triage scenarios.

---

<!-- skill: messages_api_and_streaming -->

## 1. Messages API, Streaming Events, and Stop Reasons

### Core Mental Model
The Messages API (`/v1/messages`) is **completely stateless**. Every request must send the full relevant conversation history in `messages` (strictly alternating `user` and `assistant` roles), and system instructions must always be placed in the top-level `system` parameter—never as `{"role": "system"}` inside `messages`.

Key payload invariants:
- **Multimodal & structured content:** Whenever a turn mixes modalities (e.g., an image or document plus text) or tool/thinking blocks, `content` must be a **list of typed content blocks** (`{"type": "image", "source": ...}`, `{"type": "text", "text": ...}`), not a bare string or flat dict.
- **Extended thinking across tool-use turns:** When extended thinking is enabled during a tool-use loop, you must pass the assistant's `thinking` (and `redacted_thinking`) blocks back **completely unmodified**, including their cryptographic `signature`, alongside the `tool_use` blocks in the next request. Dropping or editing them breaks reasoning continuity or fails validation.
- **Assistant prefill caveat:** Prefilling an assistant message fails with HTTP `400 invalid_request_error` if it ends with trailing whitespace (e.g., `"<answer> "`). On modern Claude models, prefer structured outputs or tool schemas over assistant prefill.

### Why Stream (`stream=True`)?
1. **Lower perceived latency (TTFT):** Users see tokens immediately instead of waiting for the entire completion.
2. **Avoid HTTP/gateway timeouts on long generations:** High-token outputs or extended thinking can run several minutes; the Anthropic SDK enforces streaming for long-running requests (e.g., generations that could exceed 10 minutes) so intermediate gateways and clients do not drop idle connections.

### SSE Event Lifecycle & Token Accounting
A streamed `/v1/messages` response emits Server-Sent Events (SSE) in a strict lifecycle:

```text
message_start           -> initial Message metadata + input_tokens (and cache_creation/cache_read)
  content_block_start   -> opens block at index N (text | tool_use | thinking | redacted_thinking)
  content_block_delta*  -> incremental deltas for index N (check delta.type!)
  content_block_stop    -> closes block at index N
  (ping frames may appear anywhere as keep-alives — ignore gracefully)
message_delta           -> final stop_reason, stop_sequence, and CUMULATIVE output_tokens
message_stop            -> stream complete
(event: error may arrive mid-stream EVEN AFTER an initial HTTP 200 OK)
```

| Delta Type (`event.delta.type`) | Payload Field | Handling Rule |
| :--- | :--- | :--- |
| `text_delta` | `delta.text` | Append/render directly to user output. |
| `input_json_delta` | `delta.partial_json` | **Buffer raw string fragments** per block index; `JSON.parse` / `json.loads` **only after `content_block_stop`**. |
| `thinking_delta` | `delta.thinking` | Accumulate thinking text; never assume `delta.text` exists on every delta. |
| `signature_delta` | `delta.signature` | Preserve verbatim on the thinking block for multi-turn tool loops. |
| `citations_delta` | `delta.citation` | Attach citation metadata to the active text block. |

```python
# Correct SSE event dispatch, tool JSON buffering, and billing token accounting
input_tokens = 0
output_tokens = 0
tool_json_buffers: dict[int, list[str]] = {}

with client.messages.stream(
    model="claude-sonnet-4-6",
    max_tokens=2048,
    system="You are a concise incident analyst.",
    messages=history,
    tools=tools,
) as stream:
    for event in stream:
        if event.type == "ping":
            continue  # Keep-alive frame; never treat as an error
        elif event.type == "message_start":
            usage = event.message.usage
            input_tokens = usage.input_tokens  # Plus cache_*_input_tokens if caching
        elif event.type == "content_block_start":
            if event.content_block.type == "tool_use":
                tool_json_buffers[event.index] = []
        elif event.type == "content_block_delta":
            if event.delta.type == "text_delta":
                render_chunk(event.delta.text)
            elif event.delta.type == "input_json_delta":
                tool_json_buffers[event.index].append(event.delta.partial_json)
        elif event.type == "content_block_stop":
            if event.index in tool_json_buffers:
                args = json.loads("".join(tool_json_buffers.pop(event.index)))
                queue_tool_call(event.index, args)
        elif event.type == "message_delta":
            # Cumulative count — overwrite, do NOT add across deltas
            output_tokens = event.usage.output_tokens
            stop_reason = event.delta.stop_reason
```

### `stop_reason` Reference

| `stop_reason` | Meaning | Required Application Action |
| :--- | :--- | :--- |
| `end_turn` | Model finished its response naturally. | Return assistant message to user. |
| `max_tokens` | Output hit the requested `max_tokens` cap (mid-sentence or mid-JSON). | Never blindly parse truncated JSON/tool args; increase `max_tokens` and retry, or continue cleanly. |
| `stop_sequence` | Model emitted one of your custom `stop_sequences`. | Inspect `resp.stop_sequence` to see **which** delimiter triggered the halt and branch accordingly. |
| `tool_use` | Model wants client-side tool execution. | Execute all requested tools and send a `user` turn with matching `tool_result` blocks. |
| `pause_turn` | Server paused a long-running turn (e.g., server-side tool loop). | Pass the response content back in a follow-up request to let the server resume the turn. |
| `refusal` | Model declined the request for safety/policy reasons. | Handle gracefully (display policy-safe fallback; do not treat as a transient retryable crash). |

### Key Exam Traps
- **Exam Trap — Summing `message_delta.usage.output_tokens`:** `output_tokens` in `message_delta` is **cumulative**, not incremental. Overwrite with the final `message_delta.usage.output_tokens` and read `input_tokens` (plus cache tokens) from `message_start.message.usage`.
- **Exam Trap — Assuming HTTP `200 OK` means a stream succeeded:** Streaming errors (such as `overloaded_error`) arrive mid-stream as `event: error` frames *after* HTTP 200 headers are already sent. Always handle mid-stream error frames and discard or flag any partial output already rendered.
- **Exam Trap — Parsing `input_json_delta` chunks immediately:** Each `partial_json` chunk is an arbitrary string slice (e.g., `'{"cit'`, `'y":"NYC"}'`). Concatenate chunks per block index and parse only on `content_block_stop`.
- **Exam Trap — Failing on `ping` or unknown `delta.type`:** Reverse proxies with tight idle read timeouts rely on SSE `ping` events to keep streams open; clients must silently ignore `ping` frames and branch explicitly on `event.delta.type` rather than assuming `.text` always exists.

---

<!-- skill: files_and_batch_workflows -->

## 2. Files API and Batch vs. Realtime Execution Trade-Offs

### Files API: Upload Once, Reference Many Times
When an application runs repeated queries against the same large document (e.g., 25 extraction calls against an 18 MB PDF contract), base64-encoding the file into every Messages API request wastes upload bandwidth, increases latency, and risks hitting the per-request HTTP payload ceiling.

- **Pattern:** Upload once via the Files API to get a `file_id`, then reference `{"type": "file", "file_id": file_id}` across all Messages API calls.
- **Beta header requirement:** Files API calls and `file_id` references require passing the `files-api` beta header (e.g., `client.beta.messages.create(..., betas=["files-api-2025-04-14"])` and `client.beta.files.*`). Omitting it triggers HTTP `400`.
- **Lifecycle & compliance hygiene:** Uploaded files persist in your workspace until explicitly deleted. For sensitive customer documents (tax forms, PII, contracts), delete files in a `finally` block (`client.beta.files.delete(file_id)`) **and** run a periodic cleanup sweep for orphaned files from crashed workers.

### Message Batches API vs. Real-Time Messages API

| Dimension | Real-Time `/v1/messages` | Message Batches `/v1/messages/batches` |
| :--- | :--- | :--- |
| **Pricing** | Standard token pricing | **50% discount** on input and output tokens |
| **Latency / SLA** | Interactive (seconds, streamable) | Asynchronous; processes within **24 hours** (no real-time SLA) |
| **Best Fit** | Chat, interactive UIs, synchronous webhooks | Nightly classifications, bulk extraction, eval suites, backfills |
| **Rate Limits** | Standard workspace RPM / ITPM / OTPM | **Separate batch rate-limit pool** (isolates bulk jobs from live traffic) |
| **Prompt Caching** | Supported (`cache_control`) | **Also combinable** with Prompt Caching for stacked savings on shared prefixes |

> **Multi-Stage Pipeline Pattern:** Combine batch stages with deterministic code—for example, Stage 1 extracts entities from 20,000 invoices via a **Message Batch** (50% off) -> Stage 2 enriches entities deterministically via **SQL** -> Stage 3 generates final summaries via a second **Message Batch** (or real-time only for items needing immediate user response).

### Message Batches Limits, Correlation, and Lifecycle Rules
1. **Batch size caps:** Max **100,000 requests** *or* **256 MB** total payload per batch—whichever is hit first. Chunk larger jobs (e.g., 150,000 tickets -> two batches of 75,000).
2. **`custom_id` rules:** Must be unique within the batch and match `^[a-zA-Z0-9_-]{1,64}$`. Raw emails (`alice+billing@example.com`), dots, or spaces fail immediately with HTTP `400`.
3. **Unordered JSONL results:** Output lines are **NOT guaranteed** to match submission order. Never zip by array index (`inputs[i]`); always correlate by `entry.custom_id`.
4. **Polling correctly:** Poll until `batch.processing_status == "ended"` (at a respectful cadence such as 30–60 seconds with backoff, not 200ms). Do not exit early just because `request_counts.succeeded > 0`.
5. **Four terminal per-item `result.type` values:** Every JSONL item resolves to one of:
   - `succeeded` — contains the full `message` object.
   - `errored` — per-item failure (e.g., `invalid_request_error`); **does NOT abort other items in the batch**. Filter failed `custom_id`s, fix inputs, and resubmit only those items.
   - `canceled` — item was canceled before completion.
   - `expired` — item was not completed within the 24-hour window.
6. **Asynchronous cancellation:** Calling `client.messages.batches.cancel(batch_id)` transitions the batch to `"canceling"`. Items already processed or in-flight may still finish as `succeeded` (and are billed at batch rates). Wait for `processing_status == "ended"` before reconciling.
7. **29-day result retention:** Batch results expire **29 days after batch creation**. Always download and persist JSONL outputs to durable storage (S3/database) immediately upon completion.

```python
import time

# Wait for terminal batch status, then correlate by custom_id across all 4 result types
while True:
    batch = client.messages.batches.retrieve(batch_id)
    if batch.processing_status == "ended":
        break
    time.sleep(30)

failed_ids: list[str] = []
for entry in client.messages.batches.results(batch_id):
    cid = entry.custom_id  # Always correlate by custom_id, never by line index
    rtype = entry.result.type
    if rtype == "succeeded":
        persist_output(cid, entry.result.message)
    elif rtype == "errored":
        log_error(cid, entry.result.error)
        failed_ids.append(cid)
    elif rtype in ("canceled", "expired"):
        requeue_item(cid, reason=rtype)
```

### Key Exam Traps
- **Exam Trap — Pairing batch results by index:** Batch JSONL output order is arbitrary. Pairing `results[i]` with `inputs[i]` silently corrupts customer records—always key on `custom_id`.
- **Exam Trap — Invalid characters in `custom_id`:** Using emails, UUIDs with colons, or paths fails validation. Hash or map to `^[a-zA-Z0-9_-]{1,64}$` (e.g., `ticket_004821`).
- **Exam Trap — Forgetting `canceled` and `expired` branches:** Handling only `succeeded` and `errored` crashes consumers when a batch is canceled or hits the 24-hour expiration window.
- **Exam Trap — Treating `results_url` as permanent storage:** Batch results disappear 29 days after creation; audits or replays after day 29 return `404` unless archived externally.
- **Exam Trap — Assuming `batches.cancel()` stops billing instantly:** Cancellation is async; in-flight items can still finish `succeeded` and incur batch charges.

---

<!-- skill: api_error_handling_and_resilience -->

## 3. API Error Handling, Rate Limits, Retries, and Idempotency

### HTTP Status Classification & Retry Policy

| HTTP Status | `error.type` | Meaning | Retry? | Required Action |
| :--- | :--- | :--- | :---: | :--- |
| `400` | `invalid_request_error` | Bad JSON, invalid model name, bad block order, or **token context-window overflow**. | **No** | Fix payload / trim context; never retry unchanged. |
| `401` | `authentication_error` | Missing, invalid, or mis-rotated API key. | **No** | Fail fast; alert on-call / secret-rotation pipeline. |
| `403` | `permission_error` | Key lacks workspace/feature permission. | **No** | Fail fast; fix IAM/key scope. |
| `404` | `not_found_error` | Unknown resource/file/batch ID (or >29d expired batch). | **No** | Fail fast; check ID / retention window. |
| `413` | `request_too_large` | Raw HTTP request body exceeded byte limit (e.g., **32 MB** for `/v1/messages`). | **No** | Shrink payload, compress/chunk, or upload via Files API. |
| `429` | `rate_limit_error` | Exceeded RPM, ITPM, or OTPM quota. | **Yes** | Honor `retry-after` header + randomized jitter; inspect ratelimit headers. |
| `500` | `api_error` | Transient server-side error inside Anthropic. | **Yes** | Exponential backoff + jitter; log `request-id` for support escalation. |
| `529` | `overloaded_error` | Anthropic transient capacity overload (non-standard HTTP code). | **Yes** | Treat as retryable with exponential backoff + jitter (do **not** skip retries!). |

> **413 vs. 400 Distinction:** `413 request_too_large` is a **raw HTTP byte-size ceiling** (e.g., 32 MB request body), whereas a **token context-window overflow** returns `400 invalid_request_error`.

### Rate Limits (RPM, ITPM, OTPM) & Hidden Quota Traps
Anthropic enforces three independent rate-limit buckets—exposed via `anthropic-ratelimit-{requests,input-tokens,output-tokens}-{limit,remaining,reset}` headers:
1. **RPM** (requests per minute)
2. **ITPM** (input tokens per minute) — **Crucial nuance:** On current Claude models, **`cache_read_input_tokens` do NOT count toward ITPM** (only uncached `input_tokens` + `cache_creation_input_tokens` count). Prompt caching therefore expands effective throughput dramatically, not just cost.
3. **OTPM** (output tokens per minute) — **Crucial nuance:** The API reserves capacity up front based on your requested `max_tokens`. Setting `max_tokens=16384` for a 200-token classification response exhausts OTPM and triggers `429` even when RPM and actual output volume are tiny! Always set tight, realistic `max_tokens`.

**Workload Isolation:** When a shared workspace runs both interactive chat and background bulk ingestion, bulk jobs can starve live users' rate limits. Move bulk workloads to the **Message Batches API** (separate rate-limit pool + 50% cheaper) or enforce separate workspaces / client-side token-bucket throttling.

### SDK Defaults, Jitter, and Support Diagnostics
- **Official SDK built-in retries:** `Anthropic(...)` automatically retries connection errors, `408`, `409`, `429`, and `>= 500` (including `529`) with default `max_retries=2`. Always set an explicit `timeout` and bounded `max_retries` aligned with your upstream gateway SLA (e.g., 25s), and **never** wrap SDK calls in a broad `except anthropic.APIError:` retry loop that retries `400`/`401`/`403`/`413` or multiplies total retry attempts.
- **Avoid thundering herds:** Deterministic backoff (`sleep(2 ** attempt)`) causes all pods hitting a `429` at the same second to retry in lockstep. Always add **randomized jitter** (e.g., full jitter `random.uniform(0, wait)` or jitter added on top of `retry-after`).
- **Support escalation identifier:** Always capture and log the **`request-id`** response header (`exc.request_id` on SDK exceptions, `resp._request_id` on responses) alongside status code and timestamp when escalating `500`/`529` issues to Anthropic Support.

```python
import random, time
import anthropic

# Tight SDK config aligned to an upstream SLA
client = anthropic.Anthropic(timeout=15.0, max_retries=0)  # Custom retry control

RETRYABLE_STATUSES = {408, 409, 429, 500, 529}


def call_with_resilience(**kwargs):
    for attempt in range(4):
        try:
            return client.messages.create(**kwargs)
        except anthropic.APIStatusError as exc:
            status = exc.status_code
            req_id = exc.request_id  # Log for Anthropic Support escalation
            if status not in RETRYABLE_STATUSES or attempt == 3:
                logger.error(
                    "Non-retryable/exhausted", extra={"status": status, "request_id": req_id}
                )
                raise
            retry_after = float(exc.response.headers.get("retry-after", 0))
            base_delay = max(retry_after, 2**attempt)
            sleep_sec = base_delay + random.uniform(0, 1.0)  # Jitter prevents thundering herd
            time.sleep(sleep_sec)
```

### Side-Effect Idempotency, Queues, and Graceful Degradation
- **Separate LLM retries from side-effecting tools:** If Claude invokes `issue_refund(order_id, amount)` and the *subsequent* `/v1/messages` call fails with `529`, retrying the whole turn from scratch would double-refund the customer! **Checkpoint conversation/tool state** after tool execution and attach a deterministic **idempotency key** (e.g., `refund:{order_id}`) to downstream mutations.
- **Async queue workers (e.g., SQS):** If LLM generation + retries exceed the SQS visibility timeout, another worker picks up the same message and sends duplicate emails/charges. Set visibility timeout above worst-case execution time (or heartbeat-extend it) **and** deduplicate side effects with an idempotency store.
- **Circuit breaker & graceful degradation:** When Claude suffers sustained `529`/`500` outages on a non-critical enrichment feature (e.g., AI summaries on top of Elasticsearch search), open the circuit breaker to immediately return deterministic results without hanging users, then probe recovery cautiously in a **half-open** state after a cooldown.

### Key Exam Traps
- **Exam Trap — Treating `529 overloaded_error` as non-retryable:** `529` is Anthropic's standard transient overload signal—always retry it with backoff + jitter.
- **Exam Trap — Catching broad `anthropic.APIError` in a retry loop:** Retrying `400`/`401`/`403`/`413` explodes latency and log volume during bad deploys or broken key rotations.
- **Exam Trap — Ignoring OTPM reservation from `max_tokens`:** Low RPM + modest prompts can still hit `429` if `max_tokens` is needlessly huge and exhausts `anthropic-ratelimit-output-tokens-remaining`.
- **Exam Trap — Assuming Prompt Caching hurts ITPM:** `cache_read_input_tokens` do **not** count against ITPM on current Claude models—caching boosts effective input throughput.

---

<!-- section: exam_traps -->

## Quick-Review Cheat Sheet & Common Exam Traps

| Scenario / Clue on Exam | Right Answer / Invariant | Common Distractor (Wrong) |
| :--- | :--- | :--- |
| `"role": "system"` inside `messages` | Move to top-level `system` parameter (`400` otherwise) | Keep inside `messages` with a newer API version |
| SSE token billing reconciliation | `input_tokens` from `message_start`; final cumulative `output_tokens` from `message_delta` | Sum `output_tokens` across every `message_delta` |
| Stream fails after HTTP `200 OK` | Handle mid-stream `event: error` frames; discard/mark partial text | Assume `200 OK` guarantees complete stream |
| `input_json_delta` crashes `JSON.parse` | Buffer `partial_json` per block index; parse on `content_block_stop` | Parse each `partial_json` chunk incrementally |
| Extended thinking + tool loop | Preserve unmodified `thinking` / `redacted_thinking` + `signature` | Strip `thinking` blocks to save tokens |
| Same 18 MB PDF queried 25 times | Upload once via Files API (`betas=["files-api-..."]`), pass `file_id`, delete in `finally` | Re-send base64 PDF on each call |
| 150,000 batch items / email `custom_id` | Chunk to `<= 100,000` reqs & `<= 256 MB`; use `^[a-zA-Z0-9_-]{1,64}$` | Submit all 150K at once; correlate by array index |
| Batch results 35 days later return `404` | Retention is **29 days** from creation; persist JSONL to S3/DB immediately | Retry with a fresh API key |
| HTTP `413` vs. HTTP `400` size failure | `413` = raw HTTP byte limit (32 MB); `400` = token context-window overflow | Treat both as retryable transient errors |
| `429` despite low RPM & short prompts | Check OTPM (`output-tokens-remaining`) and lower inflated `max_tokens` | Double `max_tokens` or remove `retry-after` delay |
| Refund tool runs, next API call hits `529` | Checkpoint tool result + idempotency key; never re-run side-effect tool on LLM retry | Retry the entire turn from user prompt |
| Escalating intermittent `500` to Support | Include `request-id` header (`exc.request_id`), status code, timestamp | Send only the prompt text or API key prefix |
