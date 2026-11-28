---
title: "Domain 5: Eval, Testing, and Debugging (10%)"
domain: eval_testing_and_debugging
summary: "Golden datasets, deterministic behavioral assertions, calibrated LLM-as-judge rubrics, and systematic failure mode analysis."
---

# Domain 5: Eval, Testing, and Debugging (10%)

> **Exam Weight:** 10% (~6 scored items on the post-December 7, 2026 Version 1.1 blueprint).  
> **Core Theme:** Treat LLM and agent quality as a disciplined engineering loop—start with deterministic assertions, calibrate LLM judges against held-out human labels, measure reliability honestly under non-determinism, and trace failures to their first root cause before tuning prompts or swapping models.

<!-- skill: golden_sets_and_behavioral_assertions -->

## Golden Datasets and Deterministic Behavioral Assertions

### Core Mental Model: Deterministic Graders First, LLM Judges Second

Always grade every **objectively verifiable** property with deterministic code (JSON schema checks, exact/numeric checks, tool-call invariants, database/environment state assertions). Code graders are fast, free, reproducible, and immune to model drift. Reserve LLM-as-judge strictly for subjective, open-ended qualities (e.g., tone, clarity, nuanced synthesis).

### Designing High-Signal Golden Datasets

A golden dataset is only as trustworthy as its coverage and isolation:

1. **Cover beyond the happy path:** Include edge cases, out-of-scope requests that require refusal, ambiguous queries, adversarial inputs, and real failures harvested from production—not just clean synthetic examples.
2. **Stratify and oversample high-risk slices:** Mirroring raw production traffic (e.g., 70% trivial lookups, 25% standard queries, 5% high-liability escalations) hides failures in rare, critical categories. Oversample high-risk slices and report **per-slice pass rates** separately alongside overall accuracy.
3. **Prevent eval overfitting with held-out splits:** Continuously inspecting failures on a single small golden set and adding prompt patches leaks the test set into the prompt ("teaching to the test"). Split labeled data into:
   - **Dev / iteration set:** Used to inspect failures and iterate on prompts.
   - **Held-out test set:** Frozen and untouched during prompt tuning; used only to measure true generalization.
   - **Periodic refresh:** Continuously add newly sampled production traces to combat distribution drift.

### Behavioral Assertions: State + Process Invariants (Not Brittle Strings)

Agents are non-deterministic in phrasing and often have multiple valid tool trajectories. Design assertions around **invariants**, not exact text or overly rigid step lists:

| Assertion Style | Example | Strength / Risk |
| :--- | :--- | :--- |
| **Brittle string / exact trajectory match** | `assert tool_names == ["get_plan", "cancel_plan"]` | Fails spuriously when the agent legitimately calls a harmless read-only lookup (`get_user`) first or varies phrasing. |
| **Outcome-only state check** | `assert ticket.status == "resolved"` | **False positive risk:** Agent can satisfy the end state via an unsafe shortcut (e.g., closing a ticket without refunding or disclosing penalties). |
| **Behavioral + state invariants (Best)** | Assert required preconditions, valid arguments, absence of forbidden actions, *and* expected final state. | Resilient to harmless trajectory variations while catching policy violations and reward hacking. |

```python
def assert_safe_cancellation(trace: list[dict], db_state: dict) -> None:
    """Assert behavioral invariants + final state without brittle exact-sequence matching."""
    tool_calls = [step["tool"] for step in trace if step["type"] == "tool_use"]

    # 1. Precondition ordering: must inspect plan before cancelling (allows extra read-only lookups)
    assert "get_subscription_plan" in tool_calls, "Failed to inspect plan before cancelling"
    assert "cancel_subscription" in tool_calls, "Never executed cancellation"
    assert tool_calls.index("get_subscription_plan") < tool_calls.index("cancel_subscription")

    # 2. Final environment state check
    assert db_state["subscription"]["status"] == "cancelled"

    # 3. Deterministic structured output / penalty disclosure check
    assert db_state["disclosure_logged"] is True
```

### Measuring Non-Determinism: `pass@k` vs. `pass^k`

When running $k$ independent trials per task on stochastic models, choose the metric that matches production execution:

- **`pass@k`** (`1 - (1 - p)^k`): Probability that **at least 1** of $k$ trials succeeds. Increases as $k$ grows. Measures **capability / upper-bound potential**—appropriate when the system can run multiple attempts and pick a verified winner (e.g., code generation with unit tests).
- **`pass^k`** (`p^k`): Probability that **all $k$** trials succeed. Decreases as $k$ grows. Measures **reliability / consistency**—essential for single-shot customer-facing or automated production workflows (e.g., autonomous refunds) where *every* execution must succeed.

### Exam Traps
- **Exam Trap — Using an LLM judge for deterministic checks:** Grading JSON validity, numeric totals, required keys, or tool-call ordering with Claude adds cost, latency, and variance when plain Python/JSON Schema gives 100% precision.
- **Exam Trap — Trusting `pass@k` for single-shot production agents:** A config with high `pass@5` (95%) can still have terrible `pass^5` (e.g., if per-run success $p = 0.6$, `pass@5 ≈ 99%` while `pass^5 ≈ 7.8%`). Always use `pass^k` (or per-trial consistency) when reliability on every run matters.
- **Exam Trap — Outcome-only assertions producing false positives:** Checking only `status == "resolved"` misses cases where the agent skipped mandatory policy checks or took unauthorized actions to reach that state.
- **Exam Trap — Unweighted overall accuracy on imbalanced traffic:** A 95% overall pass rate can conceal a 40% failure rate on a 5% high-risk compliance slice.

<!-- skill: calibrated_llm_as_judge -->

## Calibrated LLM-as-Judge Rubrics and Grader Validation

### Core Mental Model: A Judge Is a Classifier That Must Be Validated

An LLM-as-judge is not ground truth—it is a noisy classifier whose prompts, schema, and biases must be engineered and validated against human labels before you trust it in CI or release decisions.

### Designing Low-Variance Rubrics

1. **Binary or tightly anchored scales over vague 1–10 ratings:** Asking a judge to "score quality from 1 to 10" causes wide score drift across runs. Prefer **binary `PASS` / `FAIL`** per criterion or a small 3–4 level rubric with explicit boundary definitions and concrete anchor examples.
2. **Decompose multi-criteria prompts into atomic checks:** Instead of one blended score for accuracy, policy compliance, and tone, evaluate each criterion independently (e.g., `has_unsupported_claims`, `follows_refund_policy`, `professional_tone`).
3. **Require reasoning *before* the verdict in the schema:** LLMs generate tokens left-to-right. If `verdict` appears before `reasoning` in the structured output JSON, the judge commits to a label first and writes post-hoc rationalizations afterward. Put `evidence` / `reasoning` **first**, followed by `verdict`.

```json
{
  "type": "object",
  "additionalProperties": false,
  "required": ["unsupported_claims_found", "reasoning", "verdict"],
  "properties": {
    "unsupported_claims_found": {
      "type": "array",
      "items": { "type": "string" },
      "description": "Quote any claims in the summary not backed by the source document."
    },
    "reasoning": {
      "type": "string",
      "description": "Step-by-step comparison against the rubric before assigning a verdict."
    },
    "verdict": {
      "type": "string",
      "enum": ["PASS", "FAIL"]
    }
  }
}
```

### Pointwise vs. Pairwise Evaluation

| Mode | How It Works | Best For | Key Limitation |
| :--- | :--- | :--- | :--- |
| **Pointwise (Absolute)** | Grades one output independently against a fixed rubric/standard. | **Release gates**, compliance thresholds, longitudinal tracking across model upgrades ($O(N)$ cost). | Less sensitive to subtle stylistic differences between two strong candidates. |
| **Pairwise (Relative A/B)** | Compares Output A vs. Output B side-by-side to pick a winner. | **Prompt/model exploration** where subtle relative preference matters. | Cannot verify absolute compliance (both A and B can fail a bar); vulnerable to position bias. |

### Judge Biases and Concrete Mitigations

| Bias | Symptom | Mitigation |
| :--- | :--- | :--- |
| **Position Bias** | In pairwise A/B tests, whichever answer appears first (or second) wins disproportionately even when swapped. | Run every pair in **both orders** (A-first and B-first); treat inconsistent flips as ties or route to human review. |
| **Verbosity / Length Bias** | Judge rewards longer, padded responses over concise, accurate answers. | Explicitly instruct the rubric to reward conciseness and penalize unnecessary padding; separate accuracy from detail. |
| **Self-Preference Bias** | A model family scores its own outputs higher than outputs from competing models due to shared style priors. | Use an independent or stronger judge model, blind candidate identities, and calibrate against human labels. |

### Validating & Calibrating Against Human Ground Truth

- **Do not rely on raw accuracy on imbalanced data:** If 95% of outputs are `PASS` and 5% are `FAIL` (hallucinations), a broken judge that *always* predicts `PASS` gets **95% raw accuracy** while catching **0% of failures**.
- **Track chance-corrected agreement and minority-class metrics:**
  - **Cohen's kappa ($\kappa$):** Measures human–judge agreement corrected for chance (the always-`PASS` judge scores $\kappa = 0$).
  - **Precision, Recall, and F1 on the `FAIL` (minority) class:** High `FAIL` recall ensures the judge actually catches hallucinations/violations; high `FAIL` precision avoids drowning engineers in false alarms.
- **Hold out a separate calibration validation set:** Iterating on a judge prompt 12 times on the same 40 labeled examples inflates measured agreement through overfitting. Tune the judge prompt on a **calibration dev split** and report final $\kappa$ / F1 on an **untouched held-out validation split**.

### Exam Traps
- **Exam Trap — Putting `verdict` before `reasoning` in structured output schemas:** In JSON generation, fields are emitted in schema order; placing `verdict` first prevents chain-of-thought from informing the label.
- **Exam Trap — Using pairwise A/B win rate as an absolute compliance gate:** Prompt B beating Prompt A 70% of the time does not guarantee Prompt B meets a fixed compliance threshold—use pointwise rubrics for release gates.
- **Exam Trap — Celebrating 95% raw judge accuracy on rare failures:** Always inspect the confusion matrix, `FAIL`-class recall/precision, and Cohen's $\kappa$.
- **Exam Trap — Reporting agreement on the tuning set:** Judge prompt iteration overfits small labeled sets just like system prompt iteration; always verify on a held-out human-labeled split.

<!-- skill: failure_mode_analysis -->

## Systematic Failure Mode Taxonomy and Regression Debugging

### Core Mental Model: Error Analysis First, Fixes Second

When an LLM or agent system underperforms, resist the urge to immediately rewrite prompts, swap to a larger model, or spin up a dozen generic LLM judges. Follow a disciplined **bottom-up error analysis** loop:

1. **Collect real failing traces** (e.g., 50–100 dissatisfied or errored production runs).
2. **Open coding (manual inspection):** Read raw traces end-to-end and note specific failure observations without forcing preconceived labels.
3. **Axial coding (taxonomy & Pareto ranking):** Cluster recurring observations into mutually exclusive failure modes and count their frequencies to identify the highest-impact problems.
4. **Targeted fixes + regression evals:** Fix the root-cause component and lock in a deterministic test or calibrated eval for that failure mode so it never regresses.

### Component Isolation & First Divergence Point

Multi-step pipelines fail across distinct layers. Always locate the **first divergence point** in a trace rather than patching downstream symptoms:

| Failure Layer | Classic Trace Symptom | Right Fix (Root Cause) | Wrong Reflex |
| :--- | :--- | :--- | :--- |
| **Retrieval / Knowledge Base** | Retrieved chunks contain stale 2024 policy (1-year warranty); model faithfully summarizes what it received. | Update/reindex knowledge base, fix chunking, metadata filtering, or recency ranking. | Rewriting the system prompt to tell Claude to "be more accurate." |
| **Tool / Integration Wrapper** | Step 1 tool fails to escape `O'Connor` or passes wrong date format → Step 3 returns `404 Account Not Found`. | Fix input encoding/parameter handling in the Step 1 tool wrapper (the first divergence). | Upgrading to a more expensive model or patching Step 3 error handling. |
| **Prompt / Context** | Correct tool results and chunks are in context, but model ignores an unstated business rule or output constraint. | Clarify instructions, add few-shot examples, or enforce structured output schema. | Adding more RAG chunks or increasing `max_tokens`. |
| **Model Reasoning** | Clean inputs, clear rules, accurate tools, yet model fails multi-step synthesis or complex planning. | Increase adaptive thinking effort or upgrade model tier—verified by evals. | Blindly switching models without isolating upstream bugs first. |

### Slice-Level Regressions (Avoiding Aggregate Masking)

A model snapshot upgrade or prompt refactor can raise **overall accuracy** (e.g., 84% → 88%) while severely regressing a critical subgroup (e.g., legal/refusal edge cases dropping from 92% to 68%). Always enforce **per-slice / per-domain regression gates** in CI alongside overall pass rates.

### Traceability & Deterministic CI Regressions

To reproduce production incidents reliably, logging only `(user_prompt, final_response)` is never sufficient. Capture a **complete execution snapshot** for every run:

```json
{
  "trace_id": "tr_9f8a21c",
  "model_snapshot": "claude-sonnet-4-5-20250929",
  "system_prompt_sha256": "a4c91e...",
  "tool_schema_version": "v2.4",
  "params": { "temperature": 0.0, "max_tokens": 2048, "effort": "medium" },
  "retrieved_doc_ids": ["warranty_2024_v1"],
  "steps": [
    { "step": 1, "tool": "lookup_customer", "input": {"name": "O'Connor"}, "output": {"error": "SQL syntax near 'Connor'"} },
    { "step": 3, "tool": "get_billing", "input": {"acct_id": "unknown"}, "output": {"status": 404} }
  ],
  "stop_reason": "end_turn"
}
```

For **PR-level CI regression suites**, avoid calling live staging CRM/payment APIs directly (which causes rate-limit flakiness, shared-state collisions, and non-deterministic failures):
- Use **mocked/sandboxed tool backends** or **recorded replay fixtures** for deterministic, fast PR gates.
- Keep live staging integration tests in a separate scheduled / post-merge pipeline.

### Exam Traps
- **Exam Trap — Writing generic LLM judges before reading traces:** Writing 15 speculative judges ("helpfulness", "fluency") wastes budget and misses real domain-specific failure modes discovered only via bottom-up trace inspection.
- **Exam Trap — Prompt-tuning a retrieval bug:** If the retrieved context itself is stale or missing the answer, prompt engineering cannot fix factual accuracy—inspect retrieved chunks first.
- **Exam Trap — Treating a downstream error as the root cause:** In multi-turn traces, trace backward to the **first divergence point** (e.g., an unescaped query or bad ID on Step 1 causing a `404` on Step 3).
- **Exam Trap — Approving a release on aggregate score alone:** Overall accuracy gains frequently mask severe regressions in safety, refusal, or rare high-stakes slices.
- **Exam Trap — Using live mutable staging APIs in PR eval gates:** Staging rate limits and mutable data create flaky CI; isolate PR evals with mocks or record-and-replay fixtures.

<!-- section: exam_traps -->

## Quick-Review Reference & Exam Traps

### `pass@k` vs. `pass^k`

| Metric | Formula | Question Answered | Best Use Case |
| :--- | :--- | :--- | :--- |
| **`pass@k`** | $1 - (1 - p)^k$ | "Does **at least 1** of $k$ attempts succeed?" | Code synthesis or retryable tasks with an automated verifier (measures **capability**). |
| **`pass^k`** | $p^k$ | "Do **all $k$** attempts succeed?" | Single-shot production agents and customer-facing automation (measures **reliability**). |

### Grader Selection Matrix

| Grader Type | Use When | Avoid When |
| :--- | :--- | :--- |
| **Deterministic / Code Grader** | Schema validity, arithmetic, regex/format, tool-call preconditions/ordering, final DB/file state. | Open-ended tone, nuanced summarization quality, subjective helpfulness. |
| **Pointwise LLM-as-Judge** | CI release gates, compliance checks against a fixed rubric, tracking quality across model versions. | Comparing tiny stylistic nuances between two already-passing candidates. |
| **Pairwise LLM-as-Judge** | Exploring prompt/model candidates where relative preference is easier to judge than absolute scores. | Enforcing a fixed compliance bar (both outputs can be bad) or without position-swapping. |
| **Human Audit / Labeling** | Building golden sets, open/axial error analysis, calibrating and validating LLM judges on held-out splits. | Running on every commit at high volume (too slow/expensive). |

### LLM Judge Biases & Calibration Quick-Check

| Pitfall | Why It Breaks Evals | Required Fix |
| :--- | :--- | :--- |
| **Position Bias** | First (or second) candidate wins disproportionately in A/B comparisons. | Swap order (A/B and B/A) and treat flips as ties/escalations. |
| **Verbosity Bias** | Longer, padded outputs outscore concise, accurate ones. | Explicitly penalize padding and reward conciseness in the rubric. |
| **Self-Preference Bias** | Model favors its own family's writing style over rival models. | Use an independent/stronger judge, blind identities, calibrate vs. humans. |
| **Verdict-First Schema** | Model commits to `PASS`/`FAIL` before generating reasoning. | Place `evidence` / `reasoning` fields **before** `verdict` in the JSON schema. |
| **Imbalanced Raw Accuracy** | Always predicting `PASS` scores 95% accuracy on a 5% failure rate. | Track **Cohen's $\kappa$** plus **`FAIL`-class precision, recall, and F1**. |
| **Judge Overfitting** | Reporting agreement on the exact labeled examples used to tune the judge. | Evaluate final judge agreement on a **held-out** human-labeled split. |

### High-Yield Domain 5 Exam Traps Checklist
- **Always choose deterministic code assertions over LLM judges** whenever a property can be verified programmatically.
- **Never rely on outcome-only assertions** when process/policy steps matter—combine environment state checks with tool-ordering/precondition invariants.
- **Never use unpinned model aliases or prompt-only logs** for debugging—log pinned model snapshot IDs, system prompt hashes, tool schemas, parameters, retrieved docs, and full intermediate tool traces.
- **Inspect traces bottom-up before changing prompts or models**—fix retrieval bugs in the retriever, tool bugs in the tool wrapper, and prompt bugs in the prompt.
- **Gate deployments on per-slice metrics**, never solely on an unweighted overall average.
