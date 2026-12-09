---
name: kubesense-traces
description: Use when the user asks KubeSense about request latency (p50/p95/p99), error rates, slow or failing endpoints, which service or downstream hop is failing or burning time, or wants one distributed trace's waterfall — any span query through analyze-traces, search-traces or get-distributed-trace.
metadata:
  version: "3.0.0"
  author: kubesense
  repository: https://github.com/kubesense-ai/kubesense-mcp-skills
  tags: kubesense,traces,apm,spans,latency,p99,distributed-tracing,error-rate,waterfall
---

# KubeSense Traces (APM)

Use for anything about **requests**: latency, p99/p95, error rate, HTTP method, status
code, endpoint, service-to-service calls, downstream dependencies (graph questions → `get-service-map`). (Log lines and panics
→ [kubesense-logs](../kubesense-logs/SKILL.md).)

Requires the KubeSense MCP server; see **[kubesense-mcp](../kubesense-mcp/SKILL.md)**.
Tools resolve RBAC against the **`traces`** module.

## Tools

| Tool | Use when |
|---|---|
| `get-fields` (`signal: "traces"`) | Always, first |
| `analyze-traces` | Latency percentiles, error rates, counts, trends |
| `search-traces` | Read individual spans |
| `get-distributed-trace` | You have a `trace_id` and need the full call chain |
| `get-service-map` | "What calls X", "what does X depend on", blast radius, dependency chain across services |

**For dependencies use `get-service-map`, not `analyze-traces`.** Grouping spans by caller and
callee only approximates the network edges (100-group cap) and cannot give the logical view or
the Kafka layer (opt in with `layers=apm,dsm`; the default is `apm`). Paste its `## call tree` verbatim in a fenced code block; do not rebuild it
from the edges table. See [kubesense-mcp](../kubesense-mcp/SKILL.md#choosing-a-tool).

**`get-distributed-trace` is the highest-leverage tool here.** A single span tells you
something failed; the trace tells you *which hop* failed and *where the time went*.

## Field Names — Catalog Labels Only

Storage column names are **rejected** at every input slot.

| Concept | Use this label | Storage column (rejected) |
|---|---|---|
| **service identity** | **`service`** | `app_service` |
| k8s workload | `workload` | — |
| pod | **`instance`** | `pod_name` |
| container | **`container`** | `container_name` |
| **node** | **`node_name`** | — |
| HTTP method | **`method`** | `subtype` |
| HTTP status code | **`status_code`** | `return_code` |
| resource / endpoint | **`resource`** | `clustered_resource` |
| span role | **`role`** | `kind` |
| protocol | **`protocol`** | `protocol_type` |
| span outcome | `status` | — |
| latency | **`duration_ms`** (milliseconds) | — |
| external call? | `request_type` | `is_external` |
| issue reason | `reason` | `issue_reason` |
| customer / tenant | `domain` | `customer_identifier` |
| trace / span id | `trace_id`, `span_id` | — |
| issue id | `issue_id` | — |
| namespace, cluster, region, app_version, env_type, source, server, client, server_namespace, client_namespace, operation_name, partner_cluster | same | — |

Also parse but hidden from discovery: `timestamp` (→ `start_timestamp`),
`primary_workload`/`primary_namespace` (→ `perspective_*`),
`associate_workload`/`associate_namespace` (→ `partner_*`).

### `service` vs `workload`

Prefer **`service`** for application identity — it is the cross-platform identifier
(Kubernetes, Docker, legacy). Use `workload` only when you specifically need Kubernetes
topology.

> [!NOTE]
> This is the opposite of the guidance for **alert rules**, where `workload` groups more
> reliably. See [kubesense-alerts](../kubesense-alerts/SKILL.md) — the alert engine
> resolves `service` against a rollup column that is only populated for
> SDK-instrumented services.

> [!WARNING]
> **`node` is not valid on traces** — it is `node_name`. (Logs are the reverse: `node`,
> not `node_name`.) Never carry a field name across signals.
>
> **There is no `body` field on traces.** Text search over a message is logs-only.

### Enum values are lowercase on traces

| Field | Values |
|---|---|
| `status` | `Error`, `OK` |
| `role` | `Server`, `Client` |
| `protocol` | `HTTP`, `gRPC`, `TCP`, `MongoDB`, `Redis`, `MySQL`, `PostgreSQL` |
| `method` | `GET`, `POST`, `PUT`, `DELETE`, `PATCH` |
| `source` | `eBPF`, `OTel` |
| `status_code` | `200`, `400`, `401`, `403`, `404`, `500`, `502`, `503`, `504` |

KQL value words are lowercase, as the catalog lists them (`status:error`, `status:ok`, `role:server`, `request_type:external`), and match in any case. `status` and `role` are the stored values; `request_type` is `internal` or `external`, and the stored `true`/`false` is refused. Logs' `type:ERROR` is a plain value.

`status_code` is a **string** field, so a range does not work (`status_code>=500` is an
error that says so): enumerate the codes, `status_code:(500 OR 502 OR 503)`, or write a class
as a pattern, `status_code:5??` (or `status_code:5*`).

Read casing from the `enum_values` column, not `example` — the example generator returns
a blank cell for `method`, `protocol`, and `status_code`.

## Duration: always `duration_ms`

> [!IMPORTANT]
> **In the query tools use `duration_ms` everywhere: `query`, `fields` operands, and the cells
> in `search-traces` rows. It is always milliseconds.** `get-fields` lists it. Never convert
> units yourself. **Alerts are the exception:** `create-alert` rejects `duration_ms` as an
> operand or group-by and thresholds `duration` in nanoseconds (500 ms = `500000000`); see
> [kubesense-alerts](../kubesense-alerts/SKILL.md#trace-latency-thresholds-are-in-nanoseconds).

```
query: "duration_ms>500"     →  spans slower than 500 milliseconds
```

| You want | Write |
|---|---|
| slower than 250ms | `duration_ms>250` |
| slower than 1s | `duration_ms>1000` |
| slower than 1.5s | `duration_ms>1500` |
| between 100 ms and 1 s | `duration_ms>=100 duration_ms<1000` |

Write a plain number of milliseconds, decimals allowed (`duration_ms>0.5`); no unit suffix
and no exponent.

Aggregates over `fields: [{"field": "duration_ms"}]` (`p95`, `avg`, `max`, ...) come back in
milliseconds, and the query's result carries `"unit":"ms"`. A formula in `analyze-telemetry`
reads each `duration_ms` query it names in milliseconds, so `(A-B)` of two p95 queries is in
ms, and a formula result carries no unit of its own.

The bare field `duration` is the legacy nanosecond field. Do not use it in new queries, and
if an old query or a row cell shows `duration`, 250000000 is 250 ms.

## Trace attributes

Trace attributes are filtered with an `@` prefix in `query`, like log attributes, and take
every operator:

```
@db.system:postgresql
@http.route:/api/*
@http.status_code:(500 OR 503)
@retries>2
@cache.hit:*            (the attribute is set)
-@db.system:redis
```

Everywhere the field is passed structurally (`group_by_fields`, `fields`, `required_fields`,
`sort_by`) set the flag instead of a prefix:

```json
"group_by_fields": [ { "field": "db.system", "is_attribute": true } ]
```

A trace attribute holds text, so `@retries>2` compares as a number where the value reads as
one, and a value that does not read as a number matches neither the comparison nor its
negation. An attribute filter sets `is_free_search` and reads the raw span table.

## analyze-traces

```json
{
  "from_time": "2026-07-30T10:00:00Z",
  "to_time": "2026-07-30T11:00:00Z",
  "query_type": "range",
  "group_by_fields": [ { "field": "service", "is_attribute": false } ],
  "fields": [ { "field": "duration_ms", "is_attribute": false } ],
  "value_operation": "p95"
}
```

`value_operation`: `row_count`, `unique_count`, `avg`, `sum`, `min`, `max`, `p50`, `p90`,
`p95`, `p99`. **`count` is not valid — it is `row_count`**, despite what the schema's
summary line suggests.

| Question | Shape |
|---|---|
| p95 latency by service, over time | `range`, group `service`, `fields: [duration_ms]`, `p95` |
| top 5 services by errors, now | `instant`, `query: "status:error"`, group `service`, `row_count`, `sort_direction: DESC`, `limit: 5` |
| errors by status code | `instant`, `query: "status:error"`, group `status_code`, `row_count` |
| slowest endpoints | `instant`, group `resource`, `fields: [duration_ms]`, `p99`, `sort_direction: DESC` |
| server-side only | add `query: "role:server"` — otherwise client spans double-count |

**Error rate as a percentage** needs two queries plus a formula → `analyze-telemetry`.
See [kubesense-mcp](../kubesense-mcp/SKILL.md).

Output is columnar JSON: for `range`, one shared `timestamps` array plus a positionally
aligned `values` array per series; for `instant`, one scalar `value` per series.

## search-traces

Same input shape as `search-logs`. Output is TSV with a
`# total_count=<N> is_free_search=<bool>` header.

### Pagination: follow `next_cursor`

Call again with `cursor=<next_cursor>` and the **same** `from_time`, `to_time`, `query`,
`clusters`, `required_fields`, `sort` and `page_size` while `next_cursor` is non-empty. The
cursor resumes exactly after the last row, in any sort order; one replayed under another
query is refused. Stop when it is empty or the answer is settled.

`sort` is `newest_first` (default), `oldest_first`, `slowest_first` or `fastest_first`; the
last two order by duration, which finds the exact slowest spans. An unknown value is refused.

Without a cursor, and only under `newest_first`, narrow `to_time` to the **minimum
`timestamp`** of the page (the span's start time, copied verbatim); spans sharing that
millisecond are dropped. Prefer `analyze-traces` over paging whenever the answer is a number.
A cell over 2048 bytes is cut and ends `…[+N bytes]`.

Touching `duration_ms`, `trace_id`, `span_id`, or any attribute sets `is_free_search` and
routes to the raw table — slower, no rollups.

## get-distributed-trace

The span tree for one request. Start here when investigating a failing or slow request.

```json
{
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "from_time": "2026-07-30T10:20:00Z",
  "to_time": "2026-07-30T10:40:00Z",
  "max_spans": 200
}
```

`trace_id`, `from_time`, `to_time` are all **required**. The window must *contain* the
trace's `start_timestamp` — traces are time-partitioned, so a window that misses it finds
nothing. Use ~10 minutes either side; a miss is retried once with the window widened by
24 hours each side, and the header says `window_widened=true`. `max_spans` defaults to 200,
max 500; when it cuts a trace, error spans and their ancestors are kept first.

A cluster-bound service account does not see spans from clusters outside its binding: they
are dropped, their visible children are promoted, and the header reads `hidden_spans=N`.
Human callers see every cluster.

> [!NOTE]
> Key on `trace_id`, not a span's `kuid`. One trace has many spans; they all share the
> `trace_id`.

### Reading the output

**Block 1** — one row per span in preorder (a span is immediately followed by its
children), with a `tree` column drawing the call chain. Key columns:

| Column | Read it for |
|---|---|
| `tree` | who called whom |
| `status` / `return_code` | which span failed |
| `duration_ms` | total span time in **milliseconds**, including everything it called |
| `self_time_ms` | time in **this** service, excluding children — the bottleneck ranking |
| `start_time` / `end_time` | RFC3339 ms — paste straight into `search-logs` |
| `workload` / `namespace` / `cluster` | scope for follow-up log/metric queries |
| `resource_name` / `protocol_type` / `subtype` | what was called |

**Block 2** — `## services`, one row per (cluster, workload), **ordered worst-first** by
errors then self time. Read this *before* the span rows to pick your suspect. It always
covers every span, even when block 1 was truncated. Its time columns are `self_time_ms` and
`max_duration_ms`; the `_us` twins of every `_ms` column are legacy microseconds.

### Two diagnostic rules

- **A trace with no error may still be the problem.** The top row of `## services` is the
  hop that burned the time.
- **Large `duration_ms` + small `self_time_ms` = the service was waiting, not working.**
  Investigate what it called (its children), not the service itself. Conversely, if a span
  errored but every child succeeded, the fault is *in* that service.

`namespace` may be blank when spans are attributed to a collector agent rather than the
workload's pod; take it from a span row that has one, or from `get-workload-detail`.
Rarely it lists several joined by `|`, meaning that cluster runs the same workload name in
more than one namespace.

## Investigation Flow

```
1. get-distributed-trace(trace_id, ±10min)   → the call chain, errors marked
2. read "## services"                        → who owns the errors / the time
3. search-logs                               → scoped to that workload + the failing
                                               span's start_time/end_time (widen a few s)
4. get-recent-changes / get-infra-issues     → why: deploy, OOM, probe failure
5. analyze-metrics                           → confirm resource pressure
```

Steps 4–5 use [kubesense-infra](../kubesense-infra/SKILL.md) and
[kubesense-metrics](../kubesense-metrics/SKILL.md).

## Rules

1. `get-fields` with `signal: "traces"` first, same window as the query.
2. Catalog labels only: `service`, `instance`, `method`, `status_code`, `resource`,
   `role`, `protocol`. Never `app_service`, `pod_name`, `subtype`, `return_code`,
   `clustered_resource`, `kind`, `protocol_type`.
3. `node_name` on traces, `node` on logs. Never carry a field across signals.
4. Prefer `service` over `workload` for app identity — but the *alert engine* prefers
   `workload`.
5. **Use `duration_ms` (milliseconds) in `query`, operands and when reading rows.** Bare
   `duration` is the legacy nanosecond field.
6. `@attr:value` filters work on traces. In `group_by_fields`/`fields` use
   `is_attribute: true` instead of the prefix.
7. `status`, `role` and `request_type` take the lowercase words the catalog lists (`status:error`, `role:server`, `request_type:internal`), in any case; `request_type:true` is refused; `status_code` is a
   string, so enumerate codes or use `status_code:5??` rather than a range.
8. `value_operation` is `row_count`, not `count`.
9. Add `role:server` when counting requests, or client spans double-count.
10. `get-distributed-trace` needs a window containing the trace's start; widen it first if
    nothing is found.
11. Don't try to page traces exhaustively — `observation_point` can't be pinned. Shorten
    the window or aggregate.
12. Hand the user the `ui_url` that `search-traces`, `analyze-traces` and
    `get-distributed-trace` return, verbatim, and pass `clusters` to pin the domain; never
    build a KubeSense URL. See [Linking to the UI](../kubesense-mcp/SKILL.md#linking-to-the-ui).
