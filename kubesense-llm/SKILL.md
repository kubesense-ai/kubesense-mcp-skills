---
name: kubesense-llm
description: Use when the user asks KubeSense about LLM Observability — LLM calls, traces and spans of AI agents, token usage, cost in dollars, model latency and time to first token, failed or slow generations, or which model, user or session costs the most.
metadata:
  version: "1.0.0"
  author: kubesense
  repository: https://github.com/kubesense-ai/kubesense-mcp-skills
  tags: kubesense,llm,ai,observability,tokens,cost,latency,traces,spans,agents
---

# KubeSense LLM Observability

Requires the KubeSense MCP server; see **[kubesense-mcp](../kubesense-mcp/SKILL.md)** for
connection, auth, and the shared KQL filter reference. LLM tools resolve RBAC against the
**`llm`** module. A key without it is refused with a message naming the module; relay it and
ask for the grant rather than retrying or switching tool.

These tools read the data behind the LLM Tracing, Overview, Users and Sessions pages.

## Tools

| Tool | Use when |
|---|---|
| `get-fields` with `signal: "llm"` | before every query: the filter fields and the numeric columns |
| `search-llm-traces` | the individual LLM traces or spans: which calls were slow, expensive or failed, what one user or session did |
| `analyze-llm-traces` | counts, sums, averages and percentiles of tokens, cost and latency, grouped by model, user, session and more |

Raw rows for a question about one trace or user; an aggregate for any question that asks "how
many", "how much", "which costs most" or "how slow". There is no SQL, SPL or alerting over LLM data.

## Discover first

Call `get-fields` with `signal: "llm"` and the window you will query. Its rows are of two kinds:

- **Filter fields** (`service_name`, `span_name`, `request_model`, `response_model`,
  `gen_ai_system`, `user_id`, `session_id`, `env`, `status`, `observation_type`, `source`, ...).
  They take `field:value`, `field:(a OR b)` and `-field:value` only. Fields that cannot be
  grouped by carry the note `filter-only: not groupable`.
- **Numeric columns** (tokens, cost, `duration_ms`, `ttft_ms`). They carry the note
  `aggregate-only` and a unit. Use them as `fields` (the operand), `sort_by` and
  `required_fields`, never in `query`.

LLM spans have no `@` attributes and there is no attribute scan.

## The `query` filter

KQL over the filter fields, with a narrower grammar than logs or traces:

```
request_model:gpt-4o status:error
user_id:u-1234 env:prod -source:eval
gen_ai_system:(openai OR anthropic) -service_name:eval-runner
```

- `field:value` is exact and **case-sensitive**.
- `field:(a OR b)` matches any value; `-field:value` excludes; a space between terms is AND.
- Refused: wildcards, comparisons (`duration_ms>500`), `@` attributes, and `OR` across
  different fields. Filter a number by sorting (`sort_by`) instead.
- Empty `query` matches every row in the window.

## `search-llm-traces`

`from_time` and `to_time` (RFC3339, `to_time` exclusive) are required.

- `level: "trace"` (default): one row per trace with sums over its spans: `input_tokens`,
  `output_tokens`, `total_tokens`, `total_cost`, `span_count`, `duration_ms` (first span start to
  last span end) and `has_error` (1 when any span failed).
- `level: "span"`: one row per span (a generation, tool call or retrieval) with its own tokens,
  cost, `duration_ms`, `ttft_ms`, `status`, `status_message`, `observation_type`, `tool_calls`,
  `finish_reasons` and `parent_span_id`. Take a span's `trace_id` to read its whole trace.
- A `query` field is matched against the **trace** at trace level, so `status:error` finds a
  trace whose root succeeded but a child span failed. At span level it is matched per span.
- `input` and `output` (the prompt and the completion) are large and come back only when listed
  in `required_fields`. Ask for them only when the user wants the text.
- Spans written by KubeSense's own LLM-as-judge evaluation runs are left out; pass
  `include_eval: true` to include them.
- `trace_id` reads **one trace whole**: every span of it, oldest first, up to 200, each with
  its `input` and `output`. `from_time` / `to_time` must contain the trace. It cannot be
  combined with `query`, `level`, `sort_by`, `sort_order` or `cursor` (refused).

To find the worst offenders, sort instead of paging: `sort_by: "total_cost"` (or `duration_ms`,
`ttft_ms`, `total_tokens`) with `sort_order: "desc"` and a small `page_size` (default 10, at most
200).

**Paging.** The first line is `# total_count=<N> level=<level> returned_rows=<N> truncated=<bool>
next_cursor=<c> ...`. While `next_cursor` is not empty, repeat the call with the **same**
`from_time`, `to_time`, `query`, `level`, sort, `page_size`, `clusters` and `required_fields`, and
`cursor` set to it. A cursor replayed under another query is refused. Report `total_count` as
the size of the set.

## `analyze-llm-traces`

`from_time`, `to_time` and `query_type` (`range` for a time series, `instant` for one snapshot)
are required.

- The unit of analysis is the **span**: `row_count` counts spans. For a number of traces use
  `value_operation: "unique_count"` with `fields: [{field: "trace_id"}]`.
- `value_operation`: `row_count` (default), `unique_count`, `avg`, `sum`, `min`, `max`, `p50`,
  `p75`, `p90`, `p95`, `p99`, `error_rate`. Every one except `row_count` and `error_rate` needs
  `fields`, with one operand.
- `group_by_fields`: at most 3, e.g. `request_model`, `gen_ai_system`, `user_id`, `session_id`,
  `env`, `service_name`, `status`. A high-cardinality field such as `session_id` is cut to the
  `limit` largest groups (default 20, at most 100).
- Unlike search, the evaluation (LLM-as-judge) spans are **included**, as on the Overview page.
  Pass `include_eval: false`, or add `-source:eval` to `query`, to leave them out.
- `fields` and `group_by_fields` take plain field names (`"request_model"`) as well as
  `{"field": ...}` objects.
- Durations are per span. For the duration of a whole trace use `search-llm-traces` at trace level.

| Question | Arguments |
|---|---|
| tokens by model | `instant`, group `request_model`, `sum` of `total_tokens` |
| cost per user, top 10 | `instant`, group `user_id`, `sum` of `total_cost`, `limit: 10` |
| p95 latency by model over time | `range`, group `request_model`, `p95` of `duration_ms` |
| error rate of one model | `instant`, `query: "request_model:gpt-4o"`, `error_rate` |
| traces per environment | `instant`, group `env`, `unique_count` of `trace_id` |

## Units

Tokens are counts, cost is US dollars, `duration_ms` and `ttft_ms` (time to first token) are
milliseconds, `error_rate` is a percentage from 0 to 100. The answer carries the unit. Quote
cost in dollars and latency in milliseconds, converting to seconds only when it reads better.

## Rules

- **Discovery first.** `get-fields` with `signal: "llm"` before the first query.
- A zero or empty result for a model, user or environment name usually means a misspelt value
  (the match is case-sensitive), not zero usage. Check the value with a grouped `analyze-llm-traces`.
- Do not drain a large window with raw rows: aggregate, or sort and take the top few.
- Only the two LLM tools read this data. `analyze-logs`, `analyze-traces` and `execute-sql` do not.
