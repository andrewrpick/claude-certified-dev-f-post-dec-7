---
title: "Domain 8: Tools and MCP (10%)"
domain: tools_and_mcp
summary: "Tool descriptions and structured error recovery, client vs. server tool orchestration, and MCP transports (stdio/HTTP) and authentication."
---

# Domain 8: Tools and MCP (10%)

> **Exam Weight:** 10% (~6 scored items on the post-December 7, 2026 Version 1.1 blueprint).  
> **Core Theme:** Reliable tool-using agents depend on unambiguous tool contracts, actionable error recovery, clear boundaries between client-executed and Anthropic server-executed tools, and secure, properly architected Model Context Protocol (MCP) integrations.

<!-- skill: tool_design_and_response_shaping -->

## Tool Descriptions, Input Schemas, and Structured Error Recovery

### Core Mental Model: Tool Definitions Are Part of the Prompt

Claude chooses which tool to call and how to populate its arguments purely from tool names, descriptions, and JSON `input_schema`. Poor tool boundaries, bloated 1:1 REST wrappers, or opaque error strings are the #1 driver of misrouted calls and retry loops.

### Writing High-Signal Tool Contracts

1. **Explicit positive and negative boundaries:** When two tools look similar (e.g., `search_docs` vs. `query_kb`), state both **when to use** each tool and **when NOT to use** it (pointing explicitly to the sibling tool), along with input format expectations and side effects.
2. **Consolidate to workflow-level tools (avoid 1:1 REST endpoint sprawl):** Exposing 90 fine-grained REST endpoints (`get_user_v1`, `get_user_meta`, `get_user_org`, `list_user_flags`) burns thousands of input tokens every turn, degrades tool-selection accuracy, and forces extra round-trips. Merge related reads into intent-aligned composite tools (e.g., `get_user_profile`), or use dynamic tool discovery / deferred loading when catalogs must remain large.
3. **Lock down `input_schema`:** Use explicit JSON types (`integer` instead of `string`), `enum` for constrained values, `required` arrays, `additionalProperties: false` to block hallucinated keys, and `strict: true` (when supported) for constrained decoding of valid tool payloads.

```json
{
  "name": "get_account",
  "description": "Retrieve billing account details by account ID (format: 'acct_<digits>'). Use ONLY when you already have an 'acct_' ID. Do NOT pass raw emails or numeric IDs—call 'lookup_account_by_email' first if you only have a customer email.",
  "strict": true,
  "input_schema": {
    "type": "object",
    "additionalProperties": false,
    "required": ["account_id", "include_invoices"],
    "properties": {
      "account_id": {
        "type": "string",
        "description": "Account identifier prefixed with 'acct_', e.g. 'acct_12345'."
      },
      "include_invoices": {
        "type": "boolean",
        "description": "Whether to embed the last 5 invoices."
      },
      "status_filter": {
        "type": "string",
        "enum": ["active", "past_due", "closed"]
      }
    }
  }
}
```

### Structured Error Recovery (`is_error: true`) Without Retry Loops

When a tool fails, return a `tool_result` block with `"is_error": true` and **actionable, machine- and model-readable guidance** instead of a raw stack trace or generic `"Error 500"`:

- **Recoverable / correctable errors** (bad format, missing prerequisite): Tell Claude *what* was invalid and *how* to fix it (e.g., `"Invalid account_id '12345'. Expected prefix 'acct_' or call lookup_account_by_email first."`).
- **Non-retryable / policy errors** (authorization denied, refund above tier limit, permanent 403): Explicitly mark the failure as **non-retryable** and state the fallback action (e.g., `"AUTH_LIMIT_EXCEEDED (do not retry): Refund exceeds tier limit. Inform the user and escalate via create_approval_ticket."`). Returning a vague `"Request failed, please try again"` causes Claude to retry `issue_refund` repeatedly until hitting the loop limit.

### Controlling Invocation (`tool_choice`) & Parallel `tool_use` Rules

| `tool_choice` Setting | Behavior | Key Caution |
| :--- | :--- | :--- |
| `{"type": "auto"}` | Default; Claude chooses text or 0+ tool calls. | Use on follow-up turns after receiving tool results. |
| `{"type": "any"}` | Forces Claude to invoke *at least one* provided tool. | Returns HTTP 400 on Claude Opus 5.5, Sonnet 5.5, and Fable 5.1/5.2, and whenever thinking is on. Do not leave set on Turn 2 on models that accept it. |
| `{"type": "tool", "name": "record_invoice_fields"}` | Forces a specific tool by name (same HTTP 400 limits as `any`). | **Reset** to `auto` or `none` on the next turn after `tool_result` or Claude will loop forever on that tool. |
| `{"type": "none"}` | Disables all tool calls for this turn. | Ideal for forcing final synthesis after tools finish. |

**Parallel Tool Calls Protocol:** When Claude emits multiple `tool_use` blocks in a single assistant turn (e.g., querying Q3 revenue for 3 regions in parallel):
- Your very next `user` message **must contain a `tool_result` block for every `tool_use_id`** emitted in that assistant message (exact ID match).
- All `tool_result` blocks must appear **before** any trailing user `text` blocks in that `user` message.
- Missing even one `tool_use_id` or splitting results across separate user turns returns a `400 invalid_request_error`.

**On current models,** forced `tool_choice` is not available: use `auto` with `strict: true` and a clear description and prompt, or use structured outputs (`output_config.format`) when you only need a JSON shape.

### Exam Traps
- **Exam Trap — Forced `tool_choice` on a current model:** `any` or `tool` returns HTTP 400 on Claude Opus 5.5 and Sonnet 5.5; forcing a call also never fixes a wrong argument (see the official sample on `get_order_status`).
- **Exam Trap — Forgetting to reset forced `tool_choice`:** Setting `tool_choice: {"type": "tool", "name": "..."}` on Turn 1 is correct to force extraction, but leaving it unchanged on Turn 2 prevents Claude from producing a final text response (use `{"type": "none"}` or `{"type": "auto"}` on Turn 2).
- **Exam Trap — Vague errors on policy denials causing infinite retries:** Always distinguish retryable input errors from non-retryable authorization/policy errors in `is_error: true` tool results.
- **Exam Trap — Partial or out-of-order `tool_result` blocks:** Every parallel `tool_use_id` must have a corresponding `tool_result` in the immediately following `user` message, placed ahead of any text content.
- **Exam Trap — Auto-generating 1:1 tools from raw REST endpoints:** Causes context bloat and selection confusion; consolidate into task-oriented tools with crisp descriptions and `additionalProperties: false`.

## Client-Executed vs. Server-Executed Tool Orchestration

### Core Mental Model: Execution Ownership and Credential Boundaries

The Messages API supports two fundamentally different tool execution models that can be combined in the same conversation:

| Dimension | Client-Executed Tools | Server-Executed Tools |
| :--- | :--- | :--- |
| **Examples** | Custom app tools (`get_internal_deal_notes`), `computer_use`, local bash/editor | Anthropic-hosted `web_search`, `web_fetch`, `code_execution` |
| **Who executes it?** | **Your application / runtime** | **Anthropic's infrastructure** during the API request |
| **Assistant content blocks** | `tool_use` | `server_tool_use` + `*_tool_result` (e.g., `web_search_tool_result`, `code_execution_tool_result`) |
| **`stop_reason`** | `"tool_use"` (paused waiting for your client) | `"end_turn"` (completed) or `"pause_turn"` (server loop hit internal turn cap) |
| **Client sends `tool_result`?** | **Yes** — required in the next `user` message | **No** — results are already embedded in the assistant message |
| **Network & credential boundary** | Private VPC databases, internal APIs, local filesystem, secrets that **must never leave your network** | Public web (`web_search`), sandboxed container compute (`code_execution`) without exposing private creds |

### Choosing the Right Tool Type

- **Private data & secrets → Client-executed tool:** If an agent must query an air-gapped VPC PostgreSQL database or call an internal service with sensitive credentials, implement a **client-executed tool** so secrets stay inside your boundary.
- **Public search with domain restrictions → Server-executed `web_search`:** Restrict sources using `allowed_domains` (allowlist) **or** `blocked_domains` (denylist), plus `max_uses` to cap searches per turn. Note that `allowed_domains` and `blocked_domains` are **mutually exclusive**—passing both in the same tool definition fails validation.
- **`code_execution` (server) vs. `computer_use` (client):**
  - Use **`code_execution`** (server-executed) for isolated Python/file analysis, calculations, and chart generation in an Anthropic-managed sandbox without operating your own compute container.
  - Use **`computer_use`** (client-executed) when the agent must interact with a graphical desktop GUI (screenshots, mouse clicks, keyboard input); *your* application must run it inside an isolated VM/container you control.

### Handling `stop_reason: "pause_turn"` and Hybrid Tool Loops

When using server-executed tools (or combining them with client-executed tools), your orchestration loop must handle **both** `pause_turn` and `tool_use`, and **preserve assistant content blocks intact** across turns:

```python
messages = [{"role": "user", "content": user_prompt}]

while True:
    response = client.messages.create(
        model="claude-sonnet-5-5",
        max_tokens=4096,
        tools=[
            {
                "type": "web_search_20250305",
                "name": "web_search",
                "max_uses": 3,
                "allowed_domains": ["docs.anthropic.com", "modelcontextprotocol.io"],
            },
            INTERNAL_DEAL_NOTES_TOOL,  # client-executed custom tool
        ],
        messages=messages,
    )

    # CRITICAL: Always preserve the assistant's full content blocks (including
    # server_tool_use, web_search_tool_result, encrypted fields, and citations).
    messages.append({"role": "assistant", "content": response.content})

    if response.stop_reason == "pause_turn":
        # Server tool hit internal turn cap; continue by calling the API again as-is
        continue

    if response.stop_reason == "tool_use":
        # Execute ONLY client `tool_use` blocks (never `server_tool_use`)
        tool_results = [
            {
                "type": "tool_result",
                "tool_use_id": block.id,
                "content": run_client_tool(block.name, block.input),
            }
            for block in response.content
            if block.type == "tool_use"
        ]
        messages.append({"role": "user", "content": tool_results})
        continue

    break  # end_turn / max_tokens / refusal
```

### Exam Traps
- **Exam Trap — Stripping server-tool blocks from conversation history to "save tokens":** Deleting `server_tool_use`, `web_search_tool_result` (which carry encrypted/opaque payloads and citations), or container references from prior assistant turns breaks citation attribution, server-side continuity, and API validation.
- **Exam Trap — Treating `stop_reason: "pause_turn"` as an error or sending a fake `tool_result`:** On `pause_turn`, simply append the assistant's returned content blocks unchanged and re-invoke `messages.create()` to let the server-side loop continue.
- **Exam Trap — Attempting to execute `server_tool_use` on the client:** In hybrid turns containing both `server_tool_use` and client `tool_use`, your app must dispatch **only** `block.type == "tool_use"`.
- **Exam Trap — Combining `allowed_domains` and `blocked_domains` on `web_search`:** These two filters are mutually exclusive; specify only one.

<!-- skill: mcp_server_development_and_integration -->

## MCP Servers, `stdio` vs. HTTP Transports, and Authentication

### Core Mental Model: Standardized Host–Client–Server Architecture

The **Model Context Protocol (MCP)** decouples AI applications from integrations using JSON-RPC 2.0:
- **MCP Host:** The user-facing AI app (e.g., Claude Code, Claude Desktop, custom agent app).
- **MCP Client:** Protocol connector inside the host (1 client instance per server connection).
- **MCP Server:** Process or remote service exposing capabilities through **3 primitives**:

| MCP Primitive | Who Controls It? | Purpose & Typical Examples |
| :--- | :--- | :--- |
| **Tools** | **Model-controlled** | Executable actions or parameterized queries the model decides to invoke (e.g., `run_sql_query`, `create_linear_issue`). |
| **Resources** | **Application-controlled** | Read-only contextual data addressed by URI that the host fetches and attaches to context (e.g., `warehouse://schemas/orders`, `file:///repo/README.md`). |
| **Prompts** | **User-controlled** | Reusable prompt templates or workflow commands explicitly triggered by the user (e.g., `/weekly-kpi-review`). |

### MCP Lifecycle & Capability Negotiation

Every MCP connection follows a strict handshake before normal operations:

1. **Client → Server (`initialize`):** Sends client protocol version and client capabilities.
2. **Server → Client (`InitializeResult`):** Returns negotiated protocol version and server `capabilities` (e.g., `{"tools": {"listChanged": true}}`).
3. **Client → Server (`notifications/initialized`):** Client **must** send this notification before calling operational methods (`tools/list`, `tools/call`, `resources/read`, etc.).
4. **Respect negotiated capabilities:** A compliant client only invokes feature areas the server actually advertised (e.g., do not call `resources/list` if `resources` is absent from `InitializeResult.capabilities`, and only expect list-change notifications if `listChanged: true`).

### Transports: `stdio` vs. Streamable HTTP

| Dimension | `stdio` Transport | Streamable HTTP Transport |
| :--- | :--- | :--- |
| **Best Use Case** | Local single-user developer tools spawned as child subprocesses (e.g., local Git repo inspector in Claude Code). | Centrally managed, multi-user remote enterprise MCP servers over HTTPS. |
| **Wire Format** | Newline-delimited JSON-RPC over child process `stdin` / `stdout`. | HTTP `POST` for client→server JSON-RPC; optional SSE stream for server→client responses/notifications (replaces legacy dual-endpoint HTTP+SSE). |
| **Classic Failure Mode** | **Logging to `stdout` (`print()`, `console.log()`):** Corrupts JSON-RPC framing (`Unexpected token` parse error). **Always log to `stderr` or a file!** | **Multi-replica stateful session loss:** Stateful servers issue an `Mcp-Session-Id` header on `initialize`; round-robin load balancers break sessions unless you use sticky sessions (keyed on `Mcp-Session-Id`), shared external session storage (e.g., Redis), or stateless mode. |
| **Authentication** | Local OS process identity & local environment variables. | **OAuth 2.1 + PKCE** (per-user delegated auth) or scoped bearer tokens over TLS. |

### Safe `.mcp.json` Configuration & Remote OAuth 2.1

Never commit static personal API tokens into a shared repository's `.mcp.json`. Use environment variable expansion (`${VAR}`) for local/token setups or OAuth for remote enterprise servers:

```json
{
  "mcpServers": {
    "local-git": {
      "command": "uv",
      "args": ["run", "python", "mcp_git_server.py"],
      "env": {
        "LOG_DEST": "stderr"
      }
    },
    "company-linear": {
      "type": "http",
      "url": "https://mcp.internal.example.com/linear",
      "headers": {
        "Authorization": "Bearer ${LINEAR_API_KEY}"
      }
    }
  }
}
```

**Remote Streamable HTTP OAuth 2.1 Flow (MCP Authorization Spec):**
1. Client sends an unauthenticated request to the MCP server.
2. Server responds `401 Unauthorized` with a `WWW-Authenticate` header pointing to **OAuth 2.0 Protected Resource Metadata (RFC 9728)** (`/.well-known/oauth-protected-resource`) so the client discovers the Authorization Server and required scopes.
3. Client performs **OAuth 2.1 Authorization Code + PKCE** (required for native/public clients) and includes **Resource Indicators (RFC 8707 `resource` parameter)** to audience-bind the issued access token strictly to that MCP server—preventing confused-deputy / token-passthrough attacks across services.

### Exam Traps
- **Exam Trap — Writing logs to `stdout` in a `stdio` MCP server:** Even a single startup `print("Server started...")` breaks JSON-RPC framing on `stdout`; configure all logging to `stderr`.
- **Exam Trap — Confusing MCP Primitives:** Remember the controller rule—**Tools = Model**, **Resources = Application (read-only URI data)**, **Prompts = User (explicit templates/commands)**.
- **Exam Trap — Committing hardcoded tokens in `.mcp.json`:** Shared project `.mcp.json` files are version-controlled; reference `${ENV_VAR}` placeholders or use OAuth so each developer uses least-privilege personal credentials.
- **Exam Trap — Scaling stateful Streamable HTTP servers behind naive round-robin load balancers:** Once `initialize` returns an `Mcp-Session-Id`, subsequent requests hitting another replica fail unless session state is shared (Redis/DB), routed via `Mcp-Session-Id` sticky affinity, or redesigned as stateless.
- **Exam Trap — Skipping `notifications/initialized` or calling unadvertised capabilities:** Clients must finish the handshake with `notifications/initialized` and honor the server's `InitializeResult.capabilities`.

<!-- skill: capability_mechanism_selection -->

## Capability Mechanism Selection: Built-in Tools, Custom Tools, Skills, or MCP

Choose by **where the capability must live, who maintains it, and how Claude discovers it.**

| Mechanism | Use when | Avoid when |
| :--- | :--- | :--- |
| Built-in / server tools (web search, web fetch, code execution) | Anthropic hosts the capability and public data is enough | The target is on a private network (server tools cannot reach it) |
| Custom client tool | One app needs an action that your code runs (DB write, internal API) | The same integration must serve several clients (duplicate code drifts) |
| Skill | Packaged know-how: procedures, templates, scripts; loaded on demand from its description | It needs a live connection to an external system that Claude cannot already reach |
| MCP server | One integration maintained by its owner and used from many MCP clients (Claude Code, Desktop, Agent SDK) | A one-off action inside a single app |
| `CLAUDE.md` / Rules file | Conventions that apply to most sessions in a repo | Rarely used procedures (they cost context in every session) |

### MCP Primitives
- **Tools:** actions that the model calls (`create_ticket`).
- **Resources:** data that the application attaches as context (a schema document).
- **Prompts:** reusable templates that a user picks (a "triage incident" template).

### Response Shaping
Return the minimum the model needs to decide: the key fields, a page of results, and readable identifiers, with a separate call for detail. Full 60-field records waste tokens and cause wrong choices.

- **Exam Trap:** Web fetch or web search cannot reach an internal host; a private API needs a client tool or an MCP server.

---

<!-- section: exam_traps -->

## Quick-Review Reference & Exam Traps

### MCP Primitives: Tools vs. Resources vs. Prompts

| Primitive | Controlled By | Read/Write & Invocation | Concrete Example |
| :--- | :--- | :--- | :--- |
| **Tools** | **Model** | Executable actions/queries invoked via `tools/call` | `query_warehouse(sql)`, `create_ticket(...)` |
| **Resources** | **Application** | Read-only URI-addressed context fetched via `resources/read` | `warehouse://schemas/orders`, `git://HEAD/diff` |
| **Prompts** | **User** | Explicit reusable prompt templates / slash workflows via `prompts/get` | `/incident-postmortem`, `/weekly-kpi-review` |

### MCP Transports: `stdio` vs. Streamable HTTP

| Dimension | `stdio` | Streamable HTTP |
| :--- | :--- | :--- |
| **Topology** | Local subprocess on user's machine (1:1) | Remote multi-user service behind HTTPS/LB |
| **Protocol** | JSON-RPC over `stdin`/`stdout` | HTTP `POST` + optional SSE stream |
| **Auth** | Local OS user + local env vars | OAuth 2.1 + PKCE, RFC 9728 metadata, RFC 8707 `resource` binding |
| **Top Pitfall** | Writing logs/`print()` to `stdout` corrupts JSON-RPC | Multi-replica round-robin breaks stateful `Mcp-Session-Id` |

### Client-Executed vs. Server-Executed Tools

| Dimension | Client-Executed (`tool_use`) | Server-Executed (`server_tool_use`) |
| :--- | :--- | :--- |
| **Runtime** | Your app / VPC / sandbox VM | Anthropic's infrastructure |
| **`stop_reason`** | `"tool_use"` | `"end_turn"` or `"pause_turn"` |
| **Next Request** | Send `user` message with matching `tool_result` blocks | On `pause_turn`, append assistant blocks intact & continue |
| **Best For** | Private VPC DBs, internal APIs, secrets, GUI `computer_use` | `web_search`, `web_fetch`, sandboxed `code_execution` |

### High-Yield Domain 6 Exam Traps Checklist
- **Tool definitions drive routing:** Disambiguate overlapping tools with explicit "use when / do NOT use when" descriptions, enforce `enum` + `additionalProperties: false` (+ `strict: true`), and consolidate bloated 1:1 REST endpoints.
- **Avoid forced `tool_choice` on current models (HTTP 400); on older models, reset it after Turn 1** (`auto` or `none` on Turn 2), and return **every parallel `tool_use_id`** in the next `user` message before any text block.
- **Label non-retryable tool errors clearly** inside `is_error: true` tool results so Claude escalates instead of looping.
- **Never strip server-tool blocks** (`server_tool_use`, `*_tool_result`, citations) from assistant message history, and handle `stop_reason: "pause_turn"` by re-calling the API with history intact.
- **On MCP `stdio`, log only to `stderr`**; on remote **Streamable HTTP**, use OAuth 2.1 + PKCE + RFC 9728/8707 and protect `Mcp-Session-Id` across replicas.
