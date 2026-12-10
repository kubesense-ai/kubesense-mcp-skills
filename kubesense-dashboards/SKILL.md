---
name: kubesense-dashboards
description: Use when the user wants a KubeSense dashboard built, edited or extended (panels over metrics, logs, traces, RUM or host maps), asks for dashboard preset JSON to import, asks what a panel on an existing dashboard shows, or has dashboard JSON that fails import or renders empty panels.
metadata:
  version: "3.0.0"
  author: kubesense
  repository: https://github.com/kubesense-ai/kubesense-mcp-skills
  tags: kubesense,dashboards,panels,json,import,preset,visualization,host-map,rum
---

# KubeSense Dashboards

Build a dashboard preset — the same shape the **Export** button produces, so an exported
dashboard can be edited and re-imported.

Two ways to deliver it:

| | `create-dashboard` MCP tool | Preset JSON |
|---|---|---|
| Applied by | the agent (write tool, needs approval) | the user, via Dashboards → Import |
| Use when | the user asked you to *create* one | they asked for the JSON, or want to review first |
| Shape to emit | the preset object itself | the import envelope, with `preset` **stringified** |

Both go through the same server-side schema check, so a preset that passes
`validate-dashboard-json` is one that both paths accept.

## When to Use

- "Create a dashboard for…" / "Build a dashboard with panels for…" → `create-dashboard`
- "Give me the dashboard JSON for…" → preset JSON
- "Generate a dashboard preset" → preset JSON
- "What does the X panel show" / "show me the X panel on the Y dashboard" →
  `list-dashboards` for the id, then `get-dashboard-details` for the panel's `panel_id`,
  then `run-dashboard-panel` with that `panel_id`. A panel name still works. It runs the
  saved queries with the dashboard's variables and the panel's time frame applied.
  `list-dashboards` and `get-dashboard-details` return a `ui_url`; hand it to the user
  verbatim rather than building one ([Linking to the UI](../kubesense-mcp/SKILL.md#linking-to-the-ui)).
- "Change / fix / add a panel to the X dashboard" → `get-dashboard-details`, then
  `update-dashboard` — see [Editing an existing dashboard](#editing-an-existing-dashboard)

## Always Validate Before You Finish

Call **`validate-dashboard-json`** on the preset before creating it or handing it over.
It stores nothing and needs no approval, so call it as often as you need. It is also the
**preview** for every dashboard write: validate first, then write once.

| To preview | Send to `validate-dashboard-json` |
|---|---|
| a new dashboard | `document` (the preset) + `name`; also checks the name is free |
| a copy | `clone_from` + `name`, no `document`; the source must be readable |
| an edit | `dashboard_id` + `update-dashboard`'s arguments (`panel_operations` or `preset`, `preset_version`, `name`, `description`, `clear_description`) |
| one panel | `panel` instead of `document`; findings point at `/panel/...` |

An edit preview runs `update-dashboard`'s own checks (access, `preset_version`, KQL, panel
operations) and reports `notes` and, for `panel_id` edits, the panels' **current**
`panel_versions`; the new ones exist only after the write. It gives the same verdict the
write tools give: a Basic or Advanced filter is a finding (rule `legacy_filter`), unless you
pass `allow_legacy_filters` to check a preset a person will import by hand.

```
# valid=false findings=2
path                              rule   message
/panels/0/queries/0/selectedMode  shape  value must be one of 'logs', 'metrics', 'traces', 'events', 'rum', 'formula'
/gridLayout/0                     shape  must have required property 'h'
```

Each `path` is a JSON Pointer to the exact value to fix. Repeat until `valid=true`.

Pass the **preset object** as `document` — not the import envelope with the stringified
`preset` field. Same for `create-dashboard`'s `preset` argument.

Validation checks *shape*, not whether the data exists. A query against a metric nobody
collects is well-formed and will render empty, so discover names first.

## Discover Fields First

If the KubeSense MCP server is connected, discover real names before writing queries —
never guess a metric, group-by, or filter field.

| To find | Tool |
|---|---|
| Metric names | `get-available-metrics` |
| Metric labels (for `by`) | `get-metric-labels` |
| Log, trace, event or RUM fields | `get-fields` with `signal` (`rum_view`, … for RUM) |

Dashboard queries use **storage-level field names**, not the MCP catalog labels — the
webapp posts these directly. Take field names from the discovery output's storage column
where they differ, and tell the user to confirm on the panel preview. See
[kubesense-mcp](../kubesense-mcp/SKILL.md) for the label/storage distinction.

Without MCP, fall back to user-provided names and say they need verifying.

## Output Format

```json
{
  "name": "<dashboard name>",
  "description": "",
  "preset": "<stringified JSON of the preset object>"
}
```

> [!IMPORTANT]
> **In this envelope, `preset` is a JSON *string*, not a nested object.** The validator
> declares `preset: z.string()` and only runs the preset schema after `JSON.parse(preset)`.
> Emitting an object fails with *"Preset must be a valid JSON string that matches the
> dashboard preset schema"*.
>
> This applies to the **import envelope only**. `create-dashboard` and
> `validate-dashboard-json` take the preset object itself — passing a stringified blob to
> them works too, but do not wrap it in this envelope.

`name` is required and non-empty. `description` is optional.

The object you stringify:

```json
{
  "gridLayout": [],
  "panels": [],
  "variables": [],
  "subGrids": [],
  "subGridLayout": []
}
```

Only `gridLayout` and `panels` are required; the rest default to `[]`. Three more optional
keys validate: `publicDashboardPath` (string), `eventOverlays` (see
[Event Overlays](#event-overlays)) and `tabs` (see [Tabs](#tabs)).

## Minimal Valid Dashboard

Verified against the live validator:

```json
{
  "name": "Minimal",
  "description": "",
  "preset": "{\"gridLayout\":[{\"i\":\"0\",\"x\":0,\"y\":0,\"w\":12,\"h\":4}],\"panels\":[{\"name\":\"Up\",\"panelType\":\"timeSeries\",\"queries\":[{\"selectedMode\":\"metrics\",\"label\":\"A\",\"selectedMetric\":\"up\",\"functions\":[]}],\"config\":{}}],\"variables\":[],\"subGrids\":[],\"subGridLayout\":[]}"
}
```

## What Hard-Fails Import

Get these wrong and import is rejected with an error:

1. `preset` not a string.
2. Missing or empty top-level `name`.
3. Missing `gridLayout` or `panels`.
4. A `gridLayout` item missing any of `i`, `x`, `y`, `w`, `h`, or with a wrong type
   (`"6"` instead of `6`).
5. A panel with no queries (`queries` missing or `[]`) is refused by `validate-dashboard-json`, `create-dashboard` and `update-dashboard` (rule `panel_has_queries`) — it would open on an empty query builder and "No data". A dashboard with no panels at all is fine.
6. A panel missing `name`. (An empty `name: ""` is accepted — the editor allows it and stored dashboards carry it — but a nameless panel is unusable, so always set one.)
7. A panel missing the `queries` key entirely (an empty array parses, but is refused by the rule in item 5).
8. A query whose `selectedMode` is not `metrics` | `logs` | `traces` | `events` | `rum` |
   `formula` | `infrastructure`. A RUM signal name from the MCP tools (`rum_view`) is
   not a `selectedMode` here; see [RUM query](#rum-query).
9. **A logs/traces/events/rum query missing `columnFields`** — the single hard-required
   field on those queries. A `rum` query also needs `rumEventType` and `rumApplicationType`.
10. A `columnFields[]` entry with `field: ""`.
11. A formula missing `expression`, or one containing lowercase letters or a decimal point
    (other than the variables `$__bucketDuration` and `$__timeFrame`), or a function call
    such as `per_minute(A)`.
12. A formula referencing an undefined label, referencing itself, placed *before* the
    queries it references, or with a multi-character label.
13. A host map whose levels break host > pod > container, use a signal their entity lacks,
    size an outer level, group by something the first level does not carry, or filter on a
    field host maps cannot narrow by (rules `infrastructure_*` and `host_map_query`) — see
    [references/host-map.md](./references/host-map.md).
14. A `tabs[].id` that does not match `^[a-z0-9][a-z0-9-]{0,39}$`, or that repeats another
    tab's id.
15. A `tabs[].title` that is empty after trimming, longer than 50 characters, or equal to
    another tab's title compared case-insensitively after trimming.
16. A non-empty `tabs` array alongside a non-empty top-level `panels`, `gridLayout`,
    `subGrids` or `subGridLayout`. A tabbed dashboard keeps those four empty.
17. Two sub-grids with the same `id` anywhere in the dashboard, across all tabs.
18. A tab whose `gridLayout` has a different number of entries than its `panels` (rule
    `tab_grid_layout`). Unlike the top level, a tab's layout must match exactly.

## What Silently Destroys Your Data

More dangerous than hard failures — these validate cleanly and then discard what you sent.
Almost every field carries a `.catch()`, so **a single bad value resets its whole array or
object to the default**.

| Field | On a bad value |
|---|---|
| `functions` (metrics query) | **The entire array is wiped to `[]`** — one malformed entry loses every function |
| `variables` | **All variables deleted** — one invalid variable empties the array |
| `subGrids` | All sub-grids dropped |
| `subGrids[].panels` | That row's panels emptied |
| `aggregation` | Resets to `{"function": "row_count"}` |
| `panelType` | Resets to `"timeSeries"` |
| `chart_type` | Resets to `"table"` |
| `yAxisLabelFormatter` | Resets to `"auto"` |
| `colorScheme` | Resets to `{"type":"palette","palette":"default"}` |
| `step` | Non-integer (e.g. `60.5`) resets to `"auto"` |
| `pagination` | `page_size > 500` resets the whole object to `{page:1,page_size:50}` |

Because of this, **prefer omitting an optional field over guessing its value** — an
omitted field takes the default; a wrong one can take out its siblings.

> [!WARNING]
> **`gridLayout` must have at least as many entries as `panels`.** Panels and layout are
> matched **positionally by array index**, not by the `i` value. A short top-level
> `gridLayout` throws a TypeError when the dashboard renders. `create-dashboard` and
> `update-dashboard` add the missing cells below the existing layout (the result's `notes`
> say so) and `validate-dashboard-json` warns; JSON you hand over to import is not completed,
> so write every cell. Sub-grid layouts may be shorter. The `i` string
> is only used to identify sub-grid rows (via a `sg-` prefix); real exports set it to the
> index (`"0"`, `"1"`, …).

## Panel

```json
{
  "name": "CPU by namespace",
  "description": "",
  "panelType": "timeSeries",
  "queries": [],
  "config": {}
}
```

`panelType` — 13 values: `timeSeries`, `stat`, `table`, `list`, `bar`, `pie`, `topList`,
`treemap`, `alert`, `spl`, `sql`, `slo`, `hostMap`. Note camelCase `timeSeries`.

`config` can never fail import (the whole object catches), so `{}` is always safe and
inherits every default. For the full field list, defaults, and the `colorScheme` /
`thresholds` / `alignColumns` / `columnFormatting` / `visualFormattingRules` shapes, read
**[references/panel-config.md](./references/panel-config.md)**.

For a **table** panel, per-column display names, visibility, cell type (`number` / `bar`),
and threshold/range colouring go in `config.columnFormatting[]` — see the reference.

For a **top-list** panel, `config.topListDisplayMode` is `flat` (default) or `stacked`, and
`stacked` needs **two or more `groupBy` entries** — the first is the row, the rest are the
blocks stacked inside it. With one dimension the renderer draws flat whatever the field
says. Value-driven colouring goes in `config.visualFormattingRules[]`, which **supersedes
`thresholds` for this panel type**. Both are in the reference.

For a **treemap** panel, give the query a `groupBy` and leave `config` alone — it has no
config of its own beyond `colorScheme` and the unit, and it draws one cell per returned
series, sized by value and coloured categorically from the panel palette. It is an instant
panel like `pie`/`topList`, so `config.step` does not apply. Its `chart_type` is `topList`
(see below), since the query-level enum has no `treemap` arm. Every series comes back, so
cap the result with the query's own `limit` rather than expecting the panel to trim it.

For an **alert** panel, the query names a rule and the widget to draw it as:
`widgetType` is `graph`, `value` or `summary`. `graph` and `value` need a `ruleId`
(and cache the rule's name in `ruleName`); `graph` also takes `vizType`, `timeseries`
(default) or `topList`, which draws the rule's own query ranked by each series' last
value. `value` prints that rule's current figure alone — for a rule firing on several
series it is the one furthest past the threshold, highest for a `greater_than` rule and
lowest for a `less_than` one. `summary` reads `filters` instead, plus
`displayFormat` (`count`/`list`/`both`), `colorPreference` (`text`/`background`) and
`summaryType` (`monitor`/`group`/`combined`). `summaryType` decides what one row is:
`monitor` one per rule, `group` one per firing instance (a rule grouped by `pod` gets a
row per breaching pod), `combined` one per rule with its firing instances counted beside
it. Unlike Datadog's equivalent, `group` cannot list healthy groups — the engine
materialises an instance only while it is firing, so a series that never breached has no
row to show.
Like slo it is served by the alert endpoints, not `/explore/query`, so `config.step`
does not apply and its `chart_type` is `topList`. Datadog's fourth widget, Check
Status, has no arm: the engine persists only `normal` and `firing`, so a four-state
widget would have nothing to put in two of its cells.

For a **host map** panel (`hostMap`), hosts are tiles with their pods and containers nested
inside, each coloured by a signal such as CPU utilization or readiness. It takes exactly
one `infrastructure` query and no PromQL; the server compiles it for Kubernetes and legacy
hosts alike. Colours go in `config.hostMapColors`, keyed by entity. Levels, signals,
grouping, filters and colours are in
**[references/host-map.md](./references/host-map.md)**.

A panel follows the dashboard's time picker unless **`config.timeFrame`** gives it its own
relative window: `last_5m` … `last_30d`, `week_to_date`, `month_to_date`, `previous_week`,
`previous_month` (weeks Monday to Sunday, in the viewer's timezone). Use it only where the
period is the point, such as a month-to-date cost stat beside hourly charts, and omit it
everywhere else. Keys and exact boundaries are in
[references/panel-config.md](./references/panel-config.md#timeframe).

Three config fields the old format got wrong:

- **`thresholdDisplayMode`**, not `enableThresholds`. Values: `off` (default), `lines`,
  `lines_dashed`, `filled_regions`, `filled_regions_and_lines`,
  `filled_regions_and_lines_dashed`.
- **`colorScheme`**, not `colorPalette`. A 5-variant union; the palette variant is
  `{"type":"palette","palette":"default"}` and the only palette keys are `default`,
  `success`, `warning`, `error`. To pin one query's colour regardless of the panel scheme,
  use the query's own `fieldConfig.color` (see [Per-query color](#per-query-color)).
- **`mergeTables`** is `z.literal(true)` and lives in the defaults — it is **always
  `true`** and cannot be disabled. Sending `false` silently becomes `true`. Just omit it.

### Y-axis units

`yAxisLabelFormatter` accepts **221 values** — the same enum as `fieldConfig.unit`. Common
ones: `auto`, `number`, `percentage`, `bytes`, `bytes/sec`, `nanoseconds`, `milliseconds`,
`seconds`, `mCPU`, `CPU`. Use `nanoseconds` for any panel aggregating trace `duration` —
the formatter auto-scales ns → µs/ms/s. Full list in
[references/panel-config.md](./references/panel-config.md).

For rates: `per_sec`, `per_min`, `per_hour`, and the `throughput` group — `reqps`/`reqpm`/
`reqph`, `ops`/`opm`/`oph`, `eps`/`epm`/`eph`, `mps`/`mpm`/`mph` (Grafana's ids where
Grafana has one). When nothing fits, `suffix:<text>` draws the text after the number,
e.g. `"suffix:spans/min"` → `2.72K spans/min`. See
[Custom units](./references/panel-config.md#custom-units).

> [!WARNING]
> `percent`, `percent_unit`, `short`, `bps`, `celsius`, `fahrenheit`, and `none`
> **do not exist** and silently become `auto`. Use `percentage`, `CPU` / `mCPU`,
> `bytes/sec`, `number` instead. (`ops` does exist: operations per second.)

## Queries

Discriminated on `selectedMode`: `metrics` | `logs` | `traces` | `events` | `rum` | `formula` |
`infrastructure` (host maps only, see [references/host-map.md](./references/host-map.md)). Note `spl` is
**not** a valid `selectedMode` — use `panelType: "spl"` with a logs/traces query and
`filterMode: "SPL"`.

### Metrics query

```json
{
  "selectedMode": "metrics",
  "label": "A",
  "selectedMetric": "container_cpu_usage_seconds_total",
  "functions": [],
  "filters": {},
  "queryMode": "builder",
  "promql": "",
  "visible": true,
  "labelOptions": { "type": "auto" },
  "pagination": { "page": 1, "page_size": 50 },
  "fieldConfig": {}
}
```

Every field is optional. `queryMode` is `builder` or `code` — use `code` with `promql`
set, `builder` with `selectedMetric` + `functions`.

A builder query can also shift its series selector with `selectorModifiers`:
`{"offset": "1h"}`, `{"at": "end()"}` (`start()`, `end()` or a unix timestamp), or both.
The Explorer renders them where the selector is used, e.g. `rate(m{…}[5m] offset 1h)`.

`variables` is **auto-derived** from filters and promql (`$name` references) — anything you
supply is overwritten. Don't bother setting it.

### Logs / traces query

```json
{
  "selectedMode": "logs",
  "label": "A",
  "columnFields": [],
  "kql": "",
  "queryMode": "builder",
  "aggregation": { "function": "row_count" },
  "groupBy": [],
  "chart_type": "table",
  "visible": true,
  "sorting": {
    "sortBy": { "field": "", "type": "string", "is_attribute": false },
    "sortOrder": "ASC"
  },
  "query": "",
  "pagination": { "page": 1, "page_size": 50 },
  "fieldConfig": {}
}
```

> [!IMPORTANT]
> **`columnFields` is required** — include it on every logs/traces query, even as `[]`.
> Omitting it is a hard import failure. Entry shape:
> `{"field": "namespace", "type": "string", "is_attribute": false}` with optional `alias`
> and `label`. `field` must be non-empty.

- `chart_type` — 7 values: `table`, `stat`, `bar`, `pie`, `topList`, `timeseries`, `list`.
  **Lowercase `timeseries`** — `timeSeries` silently becomes `table`. This is a query-level
  field, separate from the panel-level `panelType`. There is deliberately **no `treemap`
  arm**: the panel is not offered for SPL/SQL, so a `treemap` panel sets `chart_type` to
  `topList` the way a `stat` panel sets `table`.
- `kql` — the filter, as KQL (see **Filtering a logs / traces / events / rum query**
  below), **never** in `query`. The server saves it as `filterMode: "KQL"`; leave
  `filterMode` and `filters` out. `filterMode` is written by hand only for `SPL` / `SQL`
  panels.
- `groupBy` entries use the same shape as `columnFields`.
- `list` (array) and `value` (string) are the SPL/SQL column fields. There is no
  `topListLabel`/`topListValue`.

**`aggregation` is strict about `type`:**

```json
{ "function": "p99", "fields": [ { "field": "duration", "type": "float", "is_attribute": false } ] }
```

- `row_count` — no `fields`.
- `unique_count` — `fields` required, `type` is `"float"` or `"string"`.
- `avg`, `sum`, `max`, `min`, `p99`, `p95`, `p90`, `p75`, `p50` — `fields` required and
  `type` must be **literally `"float"`**.

Get any of that wrong — missing `fields`, `type: "string"` on a numeric aggregation, or
`function: "count"` (not a valid name) — and the whole aggregation silently resets to
`row_count`, giving you a row count where you asked for a percentile.

### Filtering a logs / traces / events / rum query

**Write the filter as KQL in the query's `kql` field**, the same syntax as the `query`
argument of `search-logs` and `analyze-logs`
(see [kubesense-mcp](../kubesense-mcp/SKILL.md#filter-syntax-kql-query)):

```json
{
  "selectedMode": "traces",
  "label": "A",
  "columnFields": [],
  "kql": "service:checkout duration_ms>500",
  "aggregation": { "function": "row_count" }
}
```

The server compiles `kql` against the signal's field catalog, with the dashboard's
variables bound, and saves `filterMode: "KQL"`, `filters.kql` (an array holding the one
text). A text that does not compile is refused and nothing is saved. A term that names
a variable the dashboard does not have is not refused: the panel runs without it.
`field:*` means "has a value" and
`-field:*` "has no value", on a column as well as an attribute.

Basic chips (`filterMode: "MFD"`, `filters: {"<field>": [...]}`) and Advanced text
(`filterMode: "ADVANCED_QUERY"`, `filters.advanced_query`) are refused on a logs, traces,
events or RUM query, variable or overlay; send `kql` and leave out `filters` and
`filterMode`. The key is `kql` here, not `query`, because on a dashboard query `query`
holds SPL or SQL text; search, analyze and `create-alert` call the same text `query`.
**A filter put in `query` is never run:** the panel silently shows every row.

`get-dashboard-details` returns each filter as `kql`, or as `legacy`
`{reason, detail}` when a dashboard saved before KQL holds a filter with no KQL form. Send
a query back as read to keep it unchanged. To change the filter, send `kql` with no
`filters`. Send a `legacy` query back unchanged to keep its stored filter.

`validate-dashboard-json` accepts KQL-mode documents. A legacy-format preset still
validates only with `allow_legacy_filters`, as a `legacy_filter` warning; by default it is a
finding, because the write tools refuse it.

Host map panels (`selectedMode: "infrastructure"`) are the exception: KQL has no
infrastructure signal, so they keep their Basic / Advanced filter. See
[references/host-map.md](./references/host-map.md).

### Events query

`selectedMode: "events"` reads **custom events**: GitHub pushes, pull requests, comments and
reviews, CI runs and jobs, deployments, security alerts, and events customers push. Same
shape as a logs query (so `columnFields` is required), with these differences:

- The filter is `kql`. Events have **no SPL or SQL**.
- Fields come from `get-fields` with `signal: "events"`: `timestamp`,
  `severity` (`info` `success` `warning` `error` `critical`), `type`, `title`, `message`,
  `repository`, `actor`, `status`, `category`, `source`, `service`, `environment`,
  `namespace`, `cluster`, `workload`, `pod`, `container`, `event_id`. Anything else is an
  attribute: `@vcs.ref.head.name`, `@cicd.pipeline.name`, `@vcs.actor.is_bot`.
- Array paths (`@key[*]`) are refused. `url` and `timestamp` cannot be filtered on; use the
  time range for time.

```json
{
  "selectedMode": "events",
  "label": "A",
  "columnFields": [],
  "kql": "category:deployment severity:(error OR critical) environment:production",
  "aggregation": { "function": "row_count" },
  "groupBy": [{ "field": "repository", "type": "string", "is_attribute": false }]
}
```

### RUM query

`selectedMode: "rum"` reads **real user monitoring** events from browser and mobile apps.
The event type picks the table, so it is a second field, `rumEventType`:
`session` | `view` | `action` | `error` | `resource` | `long_task`. Same shape as a logs
query (so `columnFields` is required), with these differences:

- `rumApplicationType` is required (`browser` or `mobile`); see the rule in
  [kubesense-rum](../kubesense-rum/SKILL.md).
- `rumEventType` is required. A `rum` query without it fails validation and is refused on
  save. The webapp repairs a missing one to `view`, silently changing the table.
- **The stored form differs from the MCP form.** `analyze-telemetry` takes the event type
  inside the mode (`selectedMode: "rum_view"`). A panel stores `selectedMode: "rum"` plus
  `rumEventType: "view"`. To turn a tested `analyze-telemetry` query into a panel, split
  the mode and keep everything else.
- The filter is `kql`. RUM has **no SPL or SQL**.
- Fields and rules come from [kubesense-rum](../kubesense-rum/SKILL.md): `get-fields` with
  the matching signal, LIKE only on low-cardinality fields, array fields filter-only, no
  group-by on a raw duration, `feature_flag.<key>` group-by on view and error only.
- **Measure durations on the base field** (`lcp`, `duration`), which is stored in
  nanoseconds. The `_ms` / `_s` twins (`lcp_ms`) are filter-only: use them in `kql`, never as an aggregation field or group-by. Leave `fieldConfig.unit`
  unset: the chart detects a base duration and shows it as a readable duration. A
  fixed `nanoseconds` unit prints the raw count (`12500000000.00ns`).
- Numeric aggregations (`avg`, `sum`, `min`, `max`, `p50`, `p75`, `p90`, `p95`, `p99`)
  need `fields` with `type: "float"`, as on logs.
- An alert rule can read the same RUM query; see
  [kubesense-alerts → RUM Rules](../kubesense-alerts/SKILL.md#rum-rules).
- Recipes (exact unique users and p75 with a `total` stat, crash-free users, Web Vital
  good/poor shares, Apdex, top errors and URLs, ANR rate):
  [kubesense-rum/references/dashboard-recipes.md](../kubesense-rum/references/dashboard-recipes.md).

```json
{
  "selectedMode": "rum",
  "rumEventType": "view",
  "rumApplicationType": "browser",
  "label": "A",
  "columnFields": [],
  "kql": "browser_name:Chrome env:production",
  "aggregation": {
    "function": "p90",
    "fields": [ { "field": "lcp", "type": "float", "is_attribute": false } ]
  },
  "groupBy": [ { "field": "view_name", "type": "string", "is_attribute": false } ]
}
```

### Formula query

```json
{ "selectedMode": "formula", "label": "C", "expression": "A/B", "visible": true, "fieldConfig": {} }
```

`expression` may hold uppercase query labels, digits, `+ - * /`, parentheses, whitespace and
the two time variables. Consequences:

- **Uppercase only** — `a+b` fails.
- **No decimal point** — `A*1.5` fails. Use `A*3/2`.
- **No functions** — `per_minute(A)`, `rate(A)`, `abs(A)` all fail with a `formula_function`
  error. Use the variables below.
- **Two time variables**, both in seconds:

  | Variable | Value |
  |---|---|
  | `$__bucketDuration` | width of one bucket (the panel's step) |
  | `$__timeFrame` | length of the panel's query window |

  `A / $__bucketDuration` is a per-second rate, `A * 60 / $__bucketDuration` per minute,
  `A * 3600 / $__bucketDuration` per hour, `A * 60 / $__timeFrame` the window's average
  per minute. The rate holds steady as the step changes. Any other `$` name, a variable
  called like a function, or unprefixed `bucketDuration` fails. Pair a rate with a rate
  unit: `per_min`, `reqpm`, or `suffix:spans/min`.
- **In a stat's value** `$__bucketDuration` is the span the reduced value covers. It is the
  whole window when `valueOptions.calculation` is `sum`, or unset on a logs, traces, RUM or
  events query (whole range): 43332 spans over 900s gives `A * 60 / $__bucketDuration` =
  2888.8/min. It is one bucket under `mean`, `last`, `max` and the other calculations, and
  on a metrics query left unset (which reads as `last`). A formula whose inputs mix the two
  gets no stat value.
- **Not in alerts** — alert formulas refuse both variables (see kubesense-alerts).
- Labels are **single letters A–Z**; a two-character label breaks the dependency check.
- The formula must appear **after** the queries it references in the `queries` array.
- It cannot reference itself, or a label that doesn't exist.

### Per-query color

Any query arm (metrics, logs, traces, formula) may carry `fieldConfig.color`. It colours
every series that query yields and **outranks the panel `colorScheme`**, including the
stat panel's default base threshold. Only an explicit `colorScheme` of type `thresholds`
outranks it. Use it whenever the meaning of a query is fixed — errors red, success
green — so the colour does not depend on the query's position in the panel.

```json
{ "selectedMode": "traces", "label": "A", "...": "...",
  "fieldConfig": { "color": { "type": "single", "color": "#4AAD5A" } } }
{ "selectedMode": "traces", "label": "B", "...": "...",
  "fieldConfig": { "color": { "type": "palette", "palette": "error" } } }
```

- `single` — one hex colour (`#rgb`, `#rrggbb`, or with alpha). A grouped query that returns
  several series is drawn in shades of it, not all identical.
- `palette` — `default` | `success` | `warning` | `error`, cycled from the query's first
  series. Optional `offset` (integer ≥ 0) starts at a later slot.
- Omit `color` (or the whole `fieldConfig`) to inherit the panel scheme.

A non-hex colour or an unknown palette name **fails validation** on import; the UI, if it
ever reads one, drops back to the panel scheme. Full shape in
[references/panel-config.md](./references/panel-config.md#fieldconfigcolor--per-query).

### Filters

`filters` is `Record<string, string[]>`:

```json
{ "namespace": ["production"], "level": ["ERROR", "FATAL"] }
```

- Attribute keys are prefixed `@_@`, e.g. `"@_@user.id": ["abc"]`.
- Exclusion is a `-` prefix on the **value**: `{"namespace": ["-kube-system"]}`.
- A `$name` value is a dashboard-variable reference.
- A `"$$name": ["$$name"]` entry is a field reference: the variable's field, filtered to
  its selection. See [references/variables-and-rows.md](./references/variables-and-rows.md).
- On a **metrics** query, a `~` prefix makes the value a regex, and `-~` a negated one:
  `{"namespace": ["~kube-.*"], "pod": ["-~test-.*"]}` renders
  `namespace=~"kube-.*", pod!~"test-.*"`. `-` alone gives `!=`, so `{"container": ["-"]}`
  is `container!=""`.

## Metrics Query Functions

`functions` is an ordered pipeline: each entry applies to the result of the one before.
Builder mode covers any single-query MetricsQL function (rollup, transform, label and
aggregate functions, and scalar operators); a query that combines several series goes in
`code` mode instead.

```json
"functions": [
  { "type": "range", "name": "rate", "arguments": [ { "arg_name": "over", "arg_value": "5m" } ] },
  { "type": "aggregations", "name": "sum", "arguments": [ { "arg_name": "by", "arg_value": ["namespace"] } ] }
]
```

- `name` picks the function and fixes its `type` and its argument names.
- `arguments` holds `{arg_name, arg_value}` entries in any order. Leave one out to take its
  default, or, for an optional one, to leave it unrendered. The exception is a label list
  marked **required** in the reference (`label_keep`, `labels_equal`, the `sort_by_label`
  family, …): it must be present with at least that many labels, or the import fails.
- A rollup's `over` window takes any duration (`"15m"`, `"1h30m"`) or a macro
  (`"$__rate_interval"`); omit it and the query engine picks one.
- Modifiers are arguments too:
  - `by` / `without` (label lists) and `limit` on aggregates
  - `keep_metric_names: true` on rollups, transforms and operators
  - `bool: true` on comparisons
  - `step` for a `[window:step]` subquery
- Validation rejects an unknown `name` or `arg_name`, a value of the wrong kind, and a
  malformed window, naming the function it objects to.

**Before writing any function, read
[references/metrics-functions.md](./references/metrics-functions.md)**. It lists every
function with its `type`, each argument's name, kind and default, and a verified example of
the PromQL it renders. Argument names differ between look-alike functions: `quantile` takes
`phi`, while `quantile_over_time` and `histogram_quantile` take `quantile`.

## Grid Layout

```json
{ "i": "0", "x": 0, "y": 0, "w": 6, "h": 4 }
```

All five keys required. 12-column grid, `rowHeight` 100px, panel `minH` 2. No bounds are
validated — `w: 99` is accepted and renders broken.

- `x`: 0–11. Side by side: `0, 6` for two columns; `0, 4, 8` for three.
- `y`: increment by the previous row's height.
- `i`: the array index as a string. **Matching is positional**, so keep `gridLayout` in the
  same order as `panels`, and at least as long.

The pairing is per **page**. A page is `{panels, gridLayout, subGrids, subGridLayout}`. An
untabbed dashboard's top level is one page, and each tab carries its own page. Inside each
page, `gridLayout[n]` positions `panels[n]`, and `y` starts at 0 again.

## Variables and Rows

Both are optional and most dashboards need neither — omit `variables`, `subGrids`, and
`subGridLayout` and they default to `[]`.

If the dashboard needs a **template variable** (a dropdown feeding `$name` into query
filters) or **rows** (collapsible panel groups), read
**[references/variables-and-rows.md](./references/variables-and-rows.md)** for the schemas.
Two things to carry into that file: a variable's `description` is required (use `""`), and
one invalid variable silently deletes every variable.

## Tabs

Tabs split a dashboard into pages the viewer switches between. They are optional, and a
dashboard is either one page or a list of tabs, never both:

```json
{
  "gridLayout": [], "panels": [], "subGrids": [], "subGridLayout": [],
  "variables": [], "eventOverlays": [],
  "tabs": [
    { "id": "overview", "title": "Overview", "panels": [], "gridLayout": [], "subGrids": [], "subGridLayout": [] }
  ]
}
```

- Each tab is `{id, title}` plus its own page. Its panels, layout and rows live inside it.
- On a tabbed dashboard the top-level `panels`, `gridLayout`, `subGrids` and
  `subGridLayout` stay present and **empty**.
- `variables`, `eventOverlays` and `publicDashboardPath` stay at the top level and apply to
  every tab. There is no per-tab variable or overlay.
- An untabbed dashboard omits `tabs` or sends `[]`.

For a complete tabbed example, the id and title rules, and when to use tabs instead of rows,
read **[references/tabs.md](./references/tabs.md)**.

## Event Overlays

If the dashboard should mark **events** on its charts (deployments, releases, CI runs),
read **[references/event-overlays.md](./references/event-overlays.md)** for the schema and
a worked example. It covers the top-level `eventOverlays` array and each panel's
`config.eventOverlay` (`inherit` | `custom` | `off`). Two things to carry into that file:
`color` is a palette name (hex is refused), and only `timeSeries` and `bar` panels draw
markers. On any other panel type an overlay validates and does nothing.

## Delivering It

### Creating it directly

```
validate-dashboard-json  →  valid=true  →  create-dashboard
```

`create-dashboard` takes `name`, `preset` (the object, or a JSON string containing it) and
an optional `description`. To copy a dashboard, pass `clone_from` (its id from
`list-dashboards`) with `name` for the copy and no `preset`. It returns the dashboard id;
refer to the dashboard as `[<name>](dashboard:<dashboard_id>)`, never as a URL.

A dashboard of **yours** with the same `name` is refused, with its id, so you can edit it
instead; other people's dashboards do not count. Pass `allow_duplicate_name: true` only when
the user wants a second one.

It is a **write tool**: only call it when the user has clearly asked for a dashboard to be
created, and say what you are about to create before calling. If it refuses, the response
names the JSON Pointer for every problem; fix them and retry rather than falling back to
handing over JSON.

### Editing an existing dashboard

```
list-dashboards  →  get-dashboard-details  →  update-dashboard (panel_operations + preset_version)
```

`update-dashboard` takes `dashboard_id` plus any of `name`, `description`,
`panel_operations` or `preset`. Like `create-dashboard` it is a **write tool**: say what
you are about to change, and call it only when the user asked for the change. It needs
edit access on the dashboard.

`list-dashboards` takes `search`, `type`, `limit` (default 50, max 200), `offset` (previous
offset plus `returned`) and an optional KQL `query` over `name`, `type` (`system` or `user`),
`integrated`, `created_by`, `owner`, `access` and `public` (e.g. `type:user name:*latency*`),
ANDed with `search`, `type` and what the caller may see.

Rows carry `updated_at` and `created_by`, most recently updated first. `total_count` in the
header is the real number of matching dashboards; if `truncated=true`, say how many exist
and page with `offset` or narrow by `type`.

**System dashboards are read-only.** `list-dashboards` reports `type`: `system` for a
dashboard KubeSense ships (one per integration service, such as "AWS RDS Overview" or
"Kubernetes Pods Overview"), `user` for one a person made. `update-dashboard` refuses a
system dashboard for everyone. To change one, the user clones it in the UI (Clone on the
dashboard or on the integration's Dashboards tab) and you edit the copy, which is a `user`
dashboard with the same name; filter with `type: "user"` to find it. A system dashboard
with an `integration_id` is listed only while that integration has a connected account.

**Edit panels with `panel_operations`, not a whole `preset`.** `get-dashboard-details`
returns a projection — queries only, no layout, colours, axes or thresholds — so a preset
rebuilt from it silently deletes all of those. `panel_operations` edits the stored
document in place and keeps everything you never saw.

`get-dashboard-details` gives what the operations need:

- `panel_id` — the panel's stable id. Address a panel by it when you can; it does not
  change when other panels move or are removed. The server assigns ids when a dashboard
  is saved; a dashboard last saved before panel ids existed gets them on its next read.
  If a row shows no `panel_id` (the server could not read the panel rows), use the
  address below.
- `panel_version` — the panel's version. Send it back as `panel_version` to refuse the
  edit if someone changed that panel since you read it.
- `variables_used` — the dashboard variables (`$name`, without the `$`) that the panel's
  queries and title mention. Use it to pick which `variables` to override in
  `run-dashboard-panel`.
- `position` — the panel's index within its section, from 0. It is an address, not an
  id, and it shifts when a panel before it is removed.
- `sub_grid_id` — the row (sub-grid) the panel is in; empty for a top-level panel.
- `tab_id` and `tab_title` — the tab the panel is on; empty on an untabbed dashboard. The
  response also lists the dashboard's tabs.
- `preset_version` — pass it back unchanged as `preset_version`. **Required** with
  `panel_operations` that address panels by position and with a whole `preset`; optional
  when every operation uses `panel_id`.
- `rendered_promql` — on a builder-mode metrics query, the PromQL the panel runs (the
  stored `promql` is empty in builder mode), with `$$name` filters expanded to
  `<field>="$name"`. Read-only: it is not part of the stored query,
  so never send it back in a panel patch.

Each operation is one of:

```json
{"op": "update_panel", "position": 2, "panel": {"name": "p99 latency"}}
{"op": "add_panel", "panel": { /* the whole new panel */ }, "grid_layout": {"w": 6, "h": 4}}
{"op": "remove_panel", "position": 0}
```

**Address by `panel_id` when you have one.** `update_panel` and `remove_panel` accept
`panel_id` in place of `tab_id`, `sub_grid_id` and `position`:

```json
{"op": "update_panel", "panel_id": "<id>", "panel_version": 3, "panel": {"name": "p99 latency"}}
{"op": "remove_panel", "panel_id": "<id>"}
```

- No `preset_version` is needed. `panel_version` is optional. With it, the edit is refused
  if that panel changed since you read it. Without it, the edit applies to the panel as it
  is now.
- All operations in one call use `panel_id`, or none does. A call that mixes them is
  refused. `panel_version` without `panel_id` is also refused, as is an operation that
  gives `panel_id` together with an address.
- `add_panel` always uses the tab address: the server assigns the panel's id when it adds the panel.
- A call with `panel_id` operations cannot also set `name`, `description` or `preset`. Send
  those in a separate call.

Name-and-position addressing and `preset_version` still work and behave as before. The
result lists `panel_versions`, the new version of each panel you changed, to send back on the
next edit of it. `update_panel` by `panel_id` also takes `grid_layout`, and may omit `panel`
to only move or resize.

A panel's address is `tab_id`, `sub_grid_id` and `position`. Add `"sub_grid_id": "<id>"`
to act inside a row; omit it for the page's top-level panels. On a tabbed dashboard every
operation, `add_panel` included, needs `"tab_id": "<id>"`. A missing or unknown `tab_id`
refuses the call, and the error lists the valid tab ids. On an untabbed dashboard, omit
`tab_id`.

```json
{"op": "update_panel", "tab_id": "node-health", "sub_grid_id": "row-disk", "position": 1, "panel": {"name": "Disk IO"}}
```

- `update_panel` is a JSON merge patch (RFC 7386): objects merge key by key, `null`
  deletes a key, and **arrays are replaced whole** — to change one query, send the full
  `queries` array. An optional `grid_layout` `{x, y, w, h}` moves or resizes the panel;
  only the keys you give change. It needs a `panel` patch, a `grid_layout`, or both.
- `add_panel` appends a whole panel, which must pass the same checks as
  `create-dashboard`. It takes no `position`. Without `grid_layout` it goes in a new row
  below everything else, sized like the section's first cell.
- `remove_panel` takes only `position` (and `tab_id`, `sub_grid_id`), or only `panel_id`;
  it removes the panel and its layout cell.

**Positions refer to the dashboard as you read it**, even after an earlier operation in
the same call removed a panel — do not re-count. A `panel_id` does not move at all. Target
each panel at most once per call; combine two edits to one panel into one `update_panel`. All operations are applied
in one write, and one bad operation refuses the whole call, naming
`panel_operations[i]`.

**Refusals to expect:**

| Message says | Do |
|---|---|
| `the dashboard changed since it was read` / `was saved by someone else` | Call `get-dashboard-details` again and rebuild the edit from the new positions and `preset_version`. Never reuse the old ones. |
| `panel <id> changed since it was read` | Someone edited that panel after your `panel_version`. Read it again with `get-dashboard-details` and rebuild the edit from the new `panel_version`. |
| `every operation uses panel_id when one does` / `give panel_id or tab_id, sub_grid_id and position, not both` | Use `panel_id` on every operation of the call, or on none. |
| `position N does not exist` | Re-read; the position is out of range for that section. |
| `sub-grids share id` / `panel(s) but … gridLayout entr(ies)` | That section cannot be edited by position — fall back to a whole `preset`. |
| `preset and panel_operations cannot be combined` | Send one or the other. |
| a missing or unknown `tab_id`, with the valid ids | Retry with one of the listed ids. |
| `this dashboard has tabs and the preset has no tabs key` (409) | Your whole `preset` had no `tabs` key. Re-read with `raw=true` and send the preset back with its `tabs` array. |

On success it returns the id, name and a **new** `preset_version`; a further edit in the
same conversation can use that without reading again.

**Whole-preset rewrite** — only when the edit cannot be expressed as panel operations
(reordering, restructuring rows, variables, and adding, removing, renaming or reordering
tabs). Read with `get-dashboard-details raw=true`, which adds the full stored `preset`;
change what you need; run it through `validate-dashboard-json`; send the whole object back
as `preset`. Anything you leave out is deleted. `preset_version` is **required** here: a
replace without it is refused, because it would silently overwrite an edit made since you
read the dashboard.

On a tabbed dashboard the preset you send **must keep the `tabs` key**. A preset with no
`tabs` key over a tabbed dashboard looks like an old client that would drop the tabs, so
the server refuses it with 409. Moving a panel to another tab is also a rewrite: take it
out of one tab's `panels` and `gridLayout` and append it to the other's.

A `name`- or `description`-only update needs neither. `clear_description: true` removes the
description; an empty `description` keeps it, and a title cannot be cleared.

**Reading a large dashboard.** `get-dashboard-details` takes `panel_id` or `tab_id` to return
only those panels (`panel_count` still counts all) and `summary: true` for one line per
panel instead of the full queries. `raw: true` returns the whole preset and, with it, the
panels table is that summary; pass `summary: false` to get both. Read the full JSON of one
panel with its `panel_id`.

### Running a panel

`run-dashboard-panel` runs one saved panel and returns the data it shows. Prefer `panel_id`:

```json
{"panel_id": "<id>", "variables": [{"name": "cluster", "values": ["prod"]}], "from_time": "2026-11-05T08:00:00Z", "to_time": "2026-11-05T09:00:00Z"}
```

- `panel_id` replaces `panel` and the address. `dashboard_id` is optional with it. If you
  give both, the panel must belong to that dashboard.
- `variables` overrides dashboard variables for this run. Each entry is `{"name", "values"}`,
  with the name written without the `$`. A variable you do not list keeps its saved value,
  and an empty `values` list means All. A name the dashboard does not define is an error that
  lists the valid ones. `variables_used` on the panel row shows which variables matter.
- `from_time` and `to_time` are RFC3339. They apply only when the panel has no `time_frame`
  of its own. The default is the last hour. `timezone` (IANA name, default UTC) sets where
  `week_to_date`, `month_to_date`, `previous_week` and `previous_month` boundaries fall.
- A name that matches several panels returns the candidates with their `panel_id`: retry
  with one.

Without a `panel_id`, give `dashboard_id` plus the panel's name (`panel`) or its `tab_id`,
`sub_grid_id` and `position`, not both. Those inputs still work.

### Preset JSON has no panel ids

A panel id exists only on a dashboard that is stored on the server. Preset JSON that you
hand over to import, or pass to `create-dashboard`, describes panels without ids. The
server assigns the ids when it stores the dashboard, and `get-dashboard-details` always returns them. **Never add a `panel_id` or any
other id to import JSON.** Import, export and Terraform work with the preset exactly as
documented here. After import, call `get-dashboard-details` to read the ids.

### Handing over JSON to import

1. Copy the JSON to a `.json` file (the import UI requires `application/json`).
2. KubeSense → **Dashboards → Import**.
3. Upload and review, then save.

On this path never claim the dashboard was created — the user imports and confirms it.

## Rules

Rule 0: run `validate-dashboard-json` before creating or handing over, and fix what it
reports. Everything in [What Hard-Fails Import](#what-hard-fails-import) is machine-checked
— the validator names the JSON Pointer, so it needs no checklist here.

**This checklist is for what the validator is blind to.** Every rule below **passes
validation** and then silently discards your data or crashes at render. A green validation
is not a working dashboard — check these by hand before you hand it over.

1. `gridLayout` must be at least as long as `panels`, in the same order — matching is
   positional, and a short layout throws a TypeError when the dashboard renders.
2. Numeric aggregations need `fields[].type: "float"` exactly, or the whole aggregation
   resets to `row_count` — a row count where you asked for a percentile.
3. `chart_type` is lowercase `timeseries`; `panelType` is camelCase `timeSeries`. Each
   resets to its own default (`table` / `timeSeries`) on a mismatch.
4. Variables need `description` (use `""`) and a regex-valid `name` ≤ 20 chars — one bad
   variable deletes them all.
5. Use real y-axis units (`percentage`, `mCPU`, `bytes/sec`) — `percent`, `short`, `none`
   become `auto`.
6. Don't emit `enableThresholds`, `colorPalette`, `mergeTables: false`, `topListLabel`, or
   `topListValue` — none exist, and unknown keys are stripped without comment. On a **top
   list**, value colouring goes in `visualFormattingRules`, not `thresholds`.
7. Prefer omitting an optional field to guessing it: an omitted field takes its default, a
   wrong one can reset its siblings.
8. Validation checks shape, not existence. Discover metric and field names with MCP before
   writing queries, and tell the user to confirm on the panel preview.
9. On a tabbed dashboard, put each panel's layout cell in the same tab as the panel, at the
   same index. Every whole-preset rewrite keeps the `tabs` key, and every
   `panel_operations` entry carries `tab_id`.
10. Keep `variables` and `eventOverlays` at the top level of the preset, never inside a
    tab. They apply to every tab.

The one rule that spans both: `preset` is a stringified JSON string in the import envelope,
but the plain object when passed to `create-dashboard` or `validate-dashboard-json`.
