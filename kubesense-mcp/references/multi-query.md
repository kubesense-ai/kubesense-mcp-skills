# Multi-Query and Formulas (`analyze-telemetry`)

Runs several queries across logs, traces, and metrics in **one** request, and composes them
with formulas. This is the only way to get a ratio, error rate, or percentage — no single
`analyze-*` call can divide one series by another.

## When to Use

- Any derived value: error rate, success rate, a share of total, a ratio
- Correlating two datasources in one call (e.g. log errors against request volume)
- Replacing several `analyze-*` round-trips

For one aggregation over one datasource, use `analyze-logs` / `analyze-traces` /
`analyze-metrics` — they are simpler and return the same shape.

## Structure

```json
{
  "from_time": "2026-07-30T10:00:00Z",
  "to_time": "2026-07-30T11:00:00Z",
  "query_type": "range",
  "queries": [
    {
      "label": "A",
      "selectedMode": "traces",
      "query": "status:error",
      "value_operation": "row_count"
    },
    { "label": "B", "selectedMode": "traces", "value_operation": "row_count" },
    { "label": "C", "selectedMode": "formula", "expression": "(A/B)*100" }
  ]
}
```

`from_time`, `to_time` and `queries` are required. `query_type` is `range` (the default) or
`instant` and applies to every sub-query.

`queries` is an **array**. Each entry carries its own `label` (`A`, `B`, `C`, …); results and
formulas are keyed by it, so labels must be unique. A missing label defaults by position.

## Discriminators — get these exactly right

| Sub-query kind | Discriminator |
|---|---|
| logs | `"selectedMode": "logs"` |
| traces | `"selectedMode": "traces"` |
| events | `"selectedMode": "events"` (custom events: GitHub, CI, deploys; fields from `get-fields` with `signal: "events"`) |
| rum | `"selectedMode": "rum_session"`, `"rum_view"`, `"rum_action"`, `"rum_error"`, `"rum_resource"` or `"rum_long_task"`, plus a required `"application_type"` (`"browser"` or `"mobile"`); fields from `get-fields` with the same signal; see [kubesense-rum](../../kubesense-rum/SKILL.md) |
| metrics | `"selectedMode": "metrics"` |
| formula | `"selectedMode": "formula"` |

> [!WARNING]
> **A formula is `"selectedMode": "formula"` plus an `expression`.** There is no
> `datasource` field; `{"datasource": "formula", ...}` is never read.
>
> **The RUM event type is in `selectedMode`**, as `rum_view`. A dashboard panel stores the
> same query as `selectedMode: "rum"` plus `rumEventType: "view"` (the application type is
> `application_type` here and `rumApplicationType` in a panel). Do not send the stored
> form to `analyze-telemetry`, and do not send `rum_view` in a panel.
>
> **An omitted `selectedMode` silently defaults to `metrics`.** A logs sub-query missing it
> is parsed as a metrics query and returns nothing useful. Always set it explicitly.

## Sub-Query Shapes

### Logs / traces

Same fields as `analyze-logs` / `analyze-traces`. `selectedMode` and `value_operation` are
required.

```json
{
  "selectedMode": "logs",
  "query": "type:ERROR",
  "group_by_fields": [ { "field": "workload", "is_attribute": false } ],
  "value_operation": "row_count",
  "clusters": [],
  "sort_direction": "DESC"
}
```

Field names follow the normal catalog-label contract — `type` for log severity, `service`
for trace identity. See [field-catalog.md](./field-catalog.md).

### Metrics

`selectedMode` and `promql` both required.

```json
{ "selectedMode": "metrics", "promql": "sum(rate(container_cpu_usage_seconds_total{container!=''}[5m])) by (namespace)" }
```

### Formula

`selectedMode: "formula"` and `expression` required.

```json
{ "label": "C", "selectedMode": "formula", "expression": "(A/B)*100" }
```

An expression names other queries by label, combined with numbers, `+ - * /` and
parentheses. It may also use two built-in variables, both in seconds:

| Variable | Value |
|---|---|
| `$__bucketDuration` | width of one bucket, the same figure as `bucket_duration_seconds` |
| `$__timeFrame` | length of the `from_time`–`to_time` window |

They turn a count per bucket into a rate that holds steady whatever the step:

```json
{ "label": "B", "selectedMode": "formula", "expression": "A * 60 / $__bucketDuration" }
```

`A / $__bucketDuration` is per second, `A * 60 / $__bucketDuration` per minute, and
`A * 60 / $__timeFrame` the window's average per minute. For an `instant` query the input
holds one value over the whole window, so `$__bucketDuration` is the window length.

**Formulas have no functions.** `per_minute(A)`, `rate(A)` or `abs(A)` fail with "unknown
function …; formulas have no functions, the built-in variables are $__bucketDuration and
$__timeFrame". So do any other `$` name and bare `bucketDuration`. `create-alert` refuses
both variables: the alert engine does not evaluate them.

Expressions reference other labels in the **same** request. Arithmetic: `+ - * /` and
parentheses.

## Matching Group-By Across Queries

> [!IMPORTANT]
> Queries combined in a formula must use the **same `group_by_fields`**. The formula engine
> matches series by their labels — mismatched grouping produces empty or nonsensical
> results, not an error.

If `A` groups by `workload` and `B` doesn't group at all, `A/B` cannot pair the series.
Either group both, or group neither.

## Examples

### Trace error rate per workload

```json
{
  "from_time": "2026-07-30T10:00:00Z",
  "to_time": "2026-07-30T11:00:00Z",
  "query_type": "range",
  "queries": [
    {
      "label": "A",
      "selectedMode": "traces",
      "query": "status:error",
      "group_by_fields": [ { "field": "workload", "is_attribute": false } ],
      "value_operation": "row_count"
    },
    {
      "label": "B",
      "selectedMode": "traces",
      "group_by_fields": [ { "field": "workload", "is_attribute": false } ],
      "value_operation": "row_count"
    },
    { "label": "C", "selectedMode": "formula", "expression": "(A/B)*100" }
  ]
}
```

### Log error rate as a share of all logs

```json
{
  "from_time": "2026-07-30T10:00:00Z",
  "to_time": "2026-07-30T11:00:00Z",
  "query_type": "instant",
  "queries": [
    { "label": "A", "selectedMode": "logs", "query": "type:ERROR", "value_operation": "row_count" },
    { "label": "B", "selectedMode": "logs", "value_operation": "row_count" },
    { "label": "C", "selectedMode": "formula", "expression": "(A/B)*100" }
  ]
}
```

### 5xx share of HTTP requests

```json
{
  "from_time": "2026-07-30T10:00:00Z",
  "to_time": "2026-07-30T11:00:00Z",
  "query_type": "range",
  "queries": [
    {
      "label": "A",
      "selectedMode": "traces",
      "query": "protocol:HTTP status_code:5??",
      "group_by_fields": [ { "field": "service", "is_attribute": false } ],
      "value_operation": "row_count"
    },
    {
      "label": "B",
      "selectedMode": "traces",
      "query": "protocol:HTTP",
      "group_by_fields": [ { "field": "service", "is_attribute": false } ],
      "value_operation": "row_count"
    },
    { "label": "C", "selectedMode": "formula", "expression": "(A/B)*100" }
  ]
}
```

### Log errors against request volume (cross-signal)

```json
{
  "from_time": "2026-07-30T10:00:00Z",
  "to_time": "2026-07-30T11:00:00Z",
  "query_type": "range",
  "queries": [
    {
      "label": "A",
      "selectedMode": "logs",
      "query": "type:ERROR",
      "group_by_fields": [ { "field": "workload", "is_attribute": false } ],
      "value_operation": "row_count"
    },
    {
      "label": "B",
      "selectedMode": "traces",
      "group_by_fields": [ { "field": "workload", "is_attribute": false } ],
      "value_operation": "row_count"
    },
    { "label": "C", "selectedMode": "formula", "expression": "A/B" }
  ]
}
```

Both sides group by `workload` — the one identity field that means the same thing on both
signals. Grouping logs by `workload` and traces by `service` would not pair.

### Latency alongside throughput (no formula)

Formulas are optional; use `analyze-telemetry` purely to save round-trips:

```json
{
  "from_time": "2026-07-30T10:00:00Z",
  "to_time": "2026-07-30T11:00:00Z",
  "query_type": "range",
  "queries": [
    {
      "label": "A",
      "selectedMode": "traces",
      "group_by_fields": [ { "field": "service", "is_attribute": false } ],
      "fields": [ { "field": "duration_ms", "is_attribute": false } ],
      "value_operation": "p95"
    },
    {
      "label": "B",
      "selectedMode": "traces",
      "group_by_fields": [ { "field": "service", "is_attribute": false } ],
      "value_operation": "row_count"
    }
  ]
}
```

`A`'s values are in **milliseconds** (aggregated trace `duration_ms`; its result carries `"unit":"ms"`).

## Output

Columnar JSON with one `results` entry per label you supplied — including the formula's.
For `range` queries there is additionally a `series_meta` keyed by the same labels.

Each entry holds `series` (an array of `{labels, ...}`) plus `bucket_duration_seconds` (for
metrics too: the PromQL step), and optionally `promql`, `resource`, or `error_message`.

- `range`: a shared `timestamps` array (Unix seconds, emitted once) with each series
  carrying a positionally aligned `values` array; `null` = no data in that bucket.
- `instant`: each series carries one scalar `value`.

A sub-query that fails reports an `error_message` on its own entry rather than failing the
whole call — check for it before trusting a formula that depends on it.

## RBAC

`analyze-telemetry` resolves permissions for **every module its sub-queries touch** —
`logs`, `traces`, and `infrastructure` for metrics. A mixed request needs access to all of
them; the error names the module that failed.

## Rules

1. `selectedMode` on every logs/traces/metrics sub-query — omitting it silently defaults to
   `metrics`.
2. Formulas use `selectedMode: "formula"` with an `expression`. There is no `datasource`
   field.
3. Formula operands need **matching `group_by_fields`**, or the series cannot pair.
4. `value_operation` is required on logs/traces sub-queries, and it is `row_count`, not
   `count`.
5. `queries` is an array of entries, each with a unique `label`; one top-level `query_type`
   (`range` by default, or `instant`) governs every sub-query.
6. Check each entry for `error_message` before reporting a formula result.
7. Use `analyze-*` for a single aggregation; reach for this tool when you need a ratio or
   want to save round-trips.
