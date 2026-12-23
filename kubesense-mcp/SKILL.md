---
name: kubesense-mcp
description: Use before the first KubeSense MCP tool call, when connecting or authenticating the KubeSense MCP server, when choosing which KubeSense tool answers a question, when the user asks what a service calls or depends on, what calls it, its blast radius, or for its service map or dependency graph, when one query must combine datasources with a formula, or when a KubeSense tool returns a field-name or query (KQL) error, an unexpectedly empty result, or TSV/columnar output to decode.
metadata:
  version: "3.0.0"
  author: kubesense
  repository: https://github.com/kubesense-ai/kubesense-mcp-skills
  tags: kubesense,mcp,observability,tools,kql,discovery,field-catalog,auth,log-pipelines,service-map,dependencies
---

# KubeSense MCP

The tool layer every KubeSense query skill sits on. This skill owns the **shared
contract** — field names, KQL filter syntax, output formats — so the per-signal skills don't
each have to redefine it.

## Routing

| The user is asking… | Read |
|---|---|
| logs, error messages, grep | [kubesense-logs](../kubesense-logs/SKILL.md) |
| latency, p99, requests, spans, which hop broke | [kubesense-traces](../kubesense-traces/SKILL.md) |
| CPU, memory, disk, PromQL | [kubesense-metrics](../kubesense-metrics/SKILL.md) |
| what's running, pod restarts, what changed | [kubesense-infra](../kubesense-infra/SKILL.md) |
| alerts — list, investigate, create | [kubesense-alerts](../kubesense-alerts/SKILL.md) |
| dashboards — read, create, edit | [kubesense-dashboards](../kubesense-dashboards/SKILL.md) |
| log pipelines — list, read, create, edit (parse, mask, drop logs at ingestion) | [kubesense-log-pipelines](../kubesense-log-pipelines/SKILL.md) |
| real user monitoring — sessions, page views, web vitals, frontend errors, slow requests | [kubesense-rum](../kubesense-rum/SKILL.md) |
| LLM observability — LLM traces and spans, tokens, cost, model latency | [kubesense-llm](../kubesense-llm/SKILL.md) |

## Connection

Served by kubeapi at **`/mcp`** over Streamable HTTP, mounted outside the `/api` group.
Same credentials as the REST API.

```bash
# API key — recommended for agents, does not expire
claude mcp add --scope user --transport http kubesense \
  https://<your-kubesense-host>/mcp \
  --header "x-api-key: <your-api-key>"

# JWT access token — expires
claude mcp add --scope user --transport http kubesense \
  https://<your-kubesense-host>/mcp \
  --header "Authorization: Bearer <access-token>"
```

An API key only works in `x-api-key`. Sent as `Authorization: Bearer <api-key>` it is
read as a JWT and refused with 401.

Liveness: `GET /mcp_health`. To confirm *who* you are authenticated as, call
`get-current-user` — no arguments, cheap, resolved from the request credentials.

**RBAC** is resolved per tool call against one module per tool family:

| Module | Tools |
|---|---|
| `logs` | `search-logs`, `analyze-logs`, `execute-spl`, `validate-spl`, logs in `execute-sql` |
| `traces` | `search-traces`, `analyze-traces`, `get-distributed-trace`, `get-service-map`, `list-issues`, `list-workloads`, `get-workload-detail`, traces in `execute-sql` |
| `rum` | `search-rum`, `analyze-*` and `execute-sql` over `rum_*` signals |
| `llm` | `search-llm-traces`, `analyze-llm-traces`, `get-fields` with `signal: "llm"` |
| `infrastructure` | `list-clusters`, `list-nodes`, `get-node-detail`, `list-pods`, `get-pod-detail`, `get-infra-issues`, `get-recent-changes`, `list-cloud-integrations`, `get-available-metrics`, `get-metric-labels`, `analyze-metrics`, `events` queries |
| `alerts` | `list-alerts`, `list-active-alerts`, `list-alert-rules`, `get-alert-details`, `get-alert-history`, `list-notification-channels`, `validate-alert-json` previews, `create-alert` and `update-alert` (write) |
| `dashboard` | `list-dashboards`, `get-dashboard-details`, `validate-dashboard-json` previews, `create-dashboard` and `update-dashboard` (write); `run-dashboard-panel` checks the modules of the panel's own signal |
| `synthetics` | the `synthetics-*` tools; `run-monitor` and `run-suite` need write |
| `ai_chat` | `synthetics-explain-failure`, on top of `synthetics` |
| `ai_investigations` | `find-investigation-for-alert`, `get-investigation`; `start-investigation` needs write |
| `log_rule_group` | the log-pipeline tools, `test-log-pipeline` included; `create-log-pipeline` and `update-log-pipeline` need write |

`analyze-telemetry` resolves every module its sub-queries touch.

A denial names the module, the access level (read or write) and where to fix it, for example
`role "viewer" has no read grant on the "traces" module. An admin can grant it under
Settings → Role Access`. For an API key it says the key does not have access to the module
and that an admin can change its scopes under Settings → API Keys (Service Accounts for a
service account); `get-current-user` with `include_permissions=true` lists the key's current
scopes. Relay that text to the user: which tool failed, the module and level it needs, and who
can grant it. Do not retry or route around it with another tool.

When a tool returns a header like `total_count=<real> returned=<n> truncated=<bool>`, report
`total_count` as the size of the set and `returned` as what you actually saw. `truncated=true`
means more exist than were returned: raise `limit` (list pages are capped at 200), page, or
narrow the filter before drawing a conclusion from the list. `get-recent-changes`, `get-infra-issues` and `list-issues` have no
total, only `returned=<n> truncated=<bool>`.

Set `MCP_LOG_LEVEL=debug` server-side to log per-call argument payloads without raising
the global log level.

## Tools

**Discovery — call before querying**

| Tool | Returns |
|---|---|
| `get-fields` | Field catalog for one `signal` (`logs`, `traces`, `events`, or a RUM signal: `rum_session`, `rum_view`, `rum_action`, `rum_error`, `rum_resource`, `rum_long_task`, or `llm`). The window is optional (default last hour). `values_for=<field>` returns that field's top values with counts instead (`limit` default 20, max 100; optional `query`; not for `llm`). `limit` caps attribute keys only, never columns |
| `get-available-metrics` | Metric names, at most `limit` (default 200, max 5000) |
| `get-metric-labels` | Label names on one metric; with `label`, that label's values |

RUM data (browser and mobile sessions, views, actions, errors, resources, long tasks) is
aggregated through `analyze-telemetry` and read as raw rows through `search-rum`; there is
no `analyze-rum`. See [kubesense-rum](../kubesense-rum/SKILL.md).

`get-trace-or-log-fields` is a deprecated alias of `get-fields` with the same arguments and
output. Use `get-fields`.

**Query**

| Tool | Returns |
|---|---|
| `search-logs` | Raw log rows (default 10, max 200; paged with `cursor`, ordered by `sort`), each with `timestamp`, `body`, `type`, `service`, `namespace`, `domain`, `instance`, `container` unless `required_fields` says otherwise (`uid` only when listed) |
| `search-traces` | Raw span rows (default 10, max 200; `cursor`, `sort` incl. `slowest_first`) |
| `search-rum` | Raw RUM rows for one `rum_<type>` signal and one `application_type` (default 10, max 200), paged with `next_cursor` |
| `search-llm-traces` | Raw LLM traces (`level: "trace"`, default) or spans (`level: "span"`), KQL `query`, paged with `next_cursor`. See [kubesense-llm](../kubesense-llm/SKILL.md) |
| `analyze-logs` | Aggregated log series |
| `analyze-traces` | Aggregated span series |
| `analyze-llm-traces` | Tokens, cost and latency of LLM spans (counts, sums, averages, percentiles, error rate), grouped by model, user, session and more. See [kubesense-llm](../kubesense-llm/SKILL.md) |
| `analyze-metrics` | PromQL result; `limit` caps series (default 100, max 1000), `step_seconds` sets the step |
| `analyze-telemetry` | Multiple queries + formulas in one call; sub-queries may be logs, traces, metrics, events or RUM (`selectedMode: rum_<type>` plus `application_type`). `limit` caps series per query (range default 20, max 100; instant default 100, max 1000) |
| `get-distributed-trace` | Full span tree for one `trace_id`; spans in clusters a bound service account cannot see are dropped (`hidden_spans`) |
| `get-service-map` | Service-to-service dependency graph (callers, callees, blast radius), as a `## call tree` plus nodes and edges TSV; optionally with Kafka producer/consumer topology. Optional KQL `query` over `namespace`, `workload`, `protocol_type`, `source` and `status` (the connection status, `ok`/`error`), e.g. `namespace:payments status:error` |
| `execute-sql` | Rows from a raw ClickHouse SELECT over logs or traces |
| `validate-sql` | Dry-run verdict for a SQL query, plus the SQL that would run |
| `validate-spl` | Dry-run verdict for an SPL query, plus the SQL it compiles to |
| `execute-spl` | Rows from an SPL pipeline over logs |

`execute-sql` / `validate-sql` are the escape hatch for what `analyze-*` cannot express —
joins, CTE chains, window functions, arithmetic across aggregates. They take the same
catalog labels as everything else, plus a few fields discovery does not list. Refused for
scope-restricted roles. See [kubesense-sql](../kubesense-sql/SKILL.md).

A filter is never the reason to reach for SQL. If the condition fits the KQL
`query` argument, use `search-*` / `analyze-*`: the server compiles it
to use the indexes, while SQL runs it as typed — a bare `body LIKE '%…%'` in SQL scans
every log line in the window.

`execute-spl` / `validate-spl` are the Logs explorer's piped SPL language, logs only. Validate
first: SPL's parser accepts unknown fields AND unknown functions, so a wrong name compiles and only
fails once `execute-spl` has paid for the scan. Note SPL takes STORAGE column names
(`level`, `pod_name`, `cluster`) — the inverse of the catalog labels every other tool here requires —
and its parser accepts unknown fields and functions, so validating is the only way to find out a
query is broken before it is run. See [kubesense-spl](../kubesense-spl/SKILL.md).

**Inventory** — see [kubesense-infra](../kubesense-infra/SKILL.md)

`list-clusters` · `list-nodes` · `get-node-detail` · `list-pods` · `get-pod-detail` (events included; `uid` alone finds a pod) ·
`list-workloads` · `get-workload-detail` · `list-issues` · `get-infra-issues` (`pod` or `node` scopes it) ·
`get-recent-changes` · `get-service-map` (dependency graph; see [Choosing a Tool](#choosing-a-tool))

**Cloud inventory** — see [kubesense-metrics](../kubesense-metrics/SKILL.md)

`list-cloud-integrations` — every connected cloud account (AWS, GCP, Azure, MongoDB Atlas,
Confluent Cloud, Kong) with its `provider`, `account_id`, `status` and last sync, plus
`reporting`: each `resource_type` with series in the last hour and how many resources
report it. Call it before any cloud metric query: it gives the real `provider`,
`account_id` and `resource_type` label values, and it explains an empty result (an account
`paused` or in `error`, or one with nothing reporting). Optional `provider` filter.

**Alerts** — see [kubesense-alerts](../kubesense-alerts/SKILL.md)

`list-alerts` (external Alertmanager) · `list-active-alerts` (native store, firing) ·
`list-alert-rules` (rule definitions) · `get-alert-details` (returns the `updated_at` that `update-alert` needs) · `get-alert-history` ·
`list-notification-channels` · `find-investigation-for-alert` · `get-investigation` ·
`start-investigation` (write: a background AI root-cause run; takes `alert_rule_id` and `fingerprint`; returns a run already going with `already_running=true`)

**SLOs** (KQL on only) — see [kubesense-slo](../kubesense-slo/SKILL.md)

`list-slos` · `get-slo-detail` · `validate-slo-json` (read-only) · `create-slo` (write) ·
`update-slo` (write; partial, optional `expected_version`). There is no delete tool.

**Synthetics** — `synthetics-list-monitors` · `synthetics-get-monitor-status` ·
`synthetics-list-incidents` · `synthetics-explain-failure` · `synthetics-list-suites` ·
`synthetics-suite-status` (`suite_id`, plus `batch_id` to read one CI batch) ·
`synthetics-run-monitor` (write) · `synthetics-run-suite` (write; a batch already queued or
running is returned with `already_running=true` instead of starting another)

**Dashboards** — see [kubesense-dashboards](../kubesense-dashboards/SKILL.md)

`list-dashboards` (id, name, description, `type` and `integration_id`; optional
`type: "system" | "user"` filter; the header's `total_count` is every match and `returned`
is the rows shown, so a `limit` no longer hides the real count) · `get-dashboard-details` (each panel's queries, plus its
`panel_id`, `panel_version` and `variables_used`, the `tab_id`, `sub_grid_id` and `position`
address, and the `preset_version` that `update-dashboard` needs, and
`tab_title` and the tab list on a tabbed dashboard; `panel_id` / `tab_id` narrow the panels and `summary=true` gives one line per panel; `raw=true` adds the whole stored preset, and then the panels table is that summary: read one panel's full queries by its `panel_id`)
· `run-dashboard-panel` (runs one saved panel and returns its data)

To show what a panel says, call `run-dashboard-panel` with the panel's `panel_id` from
`get-dashboard-details`. `dashboard_id` is optional with it. Without a `panel_id`, give the
`dashboard_id` and the panel's name (`panel`, case-insensitive, exact match first and then
substring) or its `tab_id` / `sub_grid_id` / `position`. It runs the panel's saved queries the way the
dashboard draws them. It resolves dashboard variables from their saved values, takes
optional `variables` overrides as `[{"name": "cluster", "values": ["prod"]}]` (an empty
`values` means All), uses the panel's own `time_frame` over `from_time` / `to_time` (default
the last hour), and applies the stat reducer. The result names the window, the resolved
variables and the exact query each label ran, so you can re-run one with `analyze-*`
over another range. A name that matches no panel, or several, returns the candidate
panels. Pick one and retry by its exact name or address. It runs metrics, logs, traces,
events, synthetics and formula queries on timeSeries, bar, stat, pie, topList, table and
treemap panels. A list panel returns its rows (log lines, events or spans) as TSV, in the
panel's saved sort order and columns, from its first visible query. It returns at most 50
rows, and `truncated=true` means the panel has more. SPL and SQL panels run their saved
text, with dashboard variables substituted and the `$__timeFilter` / `$__clusters` macros
expanded, and return one TSV block per query in the `execute-spl` / `execute-sql` format.
The header shows the exact text that ran. SLO panels return what the widget shows: status
counts (summary), the SLO table (list, at most 50 rows) or one SLO's compliance and error
budget per window (single). They use the SLO's own windows, not `from_time` / `to_time`, and
need SLO access. Alert panels return the rule's chart with its thresholds (graph, the
engine's view of the rule's queries over the panel's window), the rule's state and active
alerts (value), or the alert counts and active alerts matching the panel's filters (summary).
Host map and synthetics monitor panels return an error that names the tool to use instead.

A builder-mode metrics query stores no PromQL, so `get-dashboard-details` adds
`rendered_promql`: the exact PromQL the panel runs, with dashboard variables left as
`$name`. To run a panel as it is, prefer `run-dashboard-panel`, which resolves them. To run
the query by hand, resolve them against the variables table and use `analyze-metrics`.
A `$$name` elsewhere in a dashboard query (a `kql` text, a filter key, a code-mode selector) is a
field reference: `<that variable's field> = $name`, dropped when nothing is selected, and
dropped too when the dashboard has no such variable. Off a dashboard it is plain text.

**Log pipelines** — see [kubesense-log-pipelines](../kubesense-log-pipelines/SKILL.md)

`list-log-pipelines` (chain order; `id`, `enabled`, `source`, `inputs`, `rule_count`, `rule_types`, `updated_at`,
`can_edit`) · `get-log-pipeline` (one pipeline with its rules, and the `updated_at` that
`update-log-pipeline` needs) · `test-log-pipeline` (read-only: runs rules over up to 20 sample logs, nothing saved)

Log pipelines transform logs as they are ingested, so a write changes every matching log
that arrives afterwards and cannot be undone for those logs. There is no delete tool, and no
write tool can delete a pipeline or a rule.

**Identity**

`get-current-user` — returns `username`, `name`, `email`, `auth_type`. Note
`username` and `email` are frequently **different**; ownership fields such as
`list-alert-rules`' `created_by` match on **username**. `include_permissions=true` adds
`role`, `modules` (what each module lets the caller read or write) and `accessible_clusters`
(the clusters every cluster argument accepts).

**Validation and previews — read-only, no approval, stores nothing**

`validate-alert-json` · `validate-dashboard-json` · `validate-slo-json` (takes `definition`; see
[kubesense-slo](../kubesense-slo/SKILL.md#mcp-tools-first))

With a `document` (a JSON object, or a string containing one) each reports every schema
problem at once as `path` / `rule` / `message`, where `path` is a JSON Pointer to the value to
fix. They also preview the write tools: **validate, then write once**. The validate call needs
no approval, the write call needs one. What to send for each write tool is in
[kubesense-alerts](../kubesense-alerts/SKILL.md#preview-a-write-with-validate-alert-json) and
[kubesense-dashboards](../kubesense-dashboards/SKILL.md#always-validate-before-you-finish).

**Write — mutates state**

`create-alert` · `update-alert` · `create-dashboard` · `update-dashboard` · `create-log-pipeline` · `update-log-pipeline` ·
`create-slo` · `update-slo`

All are annotated `readOnlyHint: false` and `destructiveHint: true`, so Codex and VS Code
ask the user before each call, and carry `_meta["anthropic/requiresUserInteraction"]`, so
Claude Code asks too, even in auto mode (it denies them in `dontAsk` mode). State exactly what you are about to create or change before calling.

- Each takes a version token from the matching read and refuses a stale one: `update-alert`
  needs `expected_updated_at` (from `get-alert-details`), `update-dashboard` needs
  `preset_version` for a whole `preset` or position-addressed `panel_operations` (from
  `get-dashboard-details`), and `update-log-pipeline` needs `updated_at` for every change
  (from `get-log-pipeline`). On a stale-version error, read again; never retry blind.
- A name that is already taken is refused: `create-alert` for an enabled rule's name,
  `create-dashboard` for one of your own dashboards (`allow_duplicate_name` bypasses it).
- `update-dashboard` edits a dashboard by id: read it with `get-dashboard-details` first, and
  prefer `panel_operations` over a whole `preset`. Address a panel by its `panel_id` (with an
  optional `panel_version`) when you have one. A whole `preset` must keep its `tabs` key, and
  preset JSON never carries panel ids.
- A read-only role or a missing user is refused as a tool error. Report it to the user and do
  not retry.
- `create-log-pipeline` and `update-log-pipeline` change live ingestion: run
  `test-log-pipeline` on sample logs and show the user the exact pipeline before calling
  either. Read [kubesense-log-pipelines](../kubesense-log-pipelines/SKILL.md).

Say "domain" to users for what the API calls a `cluster`; tool names, field names and `type` values stay as they are.

## Discovery-First Rule

**Never guess a name.** Not a field, metric, cluster, or label.

```
logs / traces:  get-fields (signal)       →  search-* / analyze-*
rum:            get-fields (rum_<type>)   →  analyze-telemetry / search-rum
llm:            get-fields (llm)          →  analyze-llm-traces / search-llm-traces
metrics:        get-available-metrics     →  get-metric-labels  →  analyze-metrics
clusters:       list-clusters             →  anything with a "clusters" filter
```

Two reasons this matters more than usual here:

1. Field names are **rejected** with an error naming the correct label — good, but only
   if you read it rather than retrying.
2. A wrong **cluster** name or **metric** name is *not* an error — it returns an empty
   result indistinguishable from "the value is zero".

Pass the **same `signal` and time window** to `get-fields` that you will use for the
query: attribute keys are window-scoped and differ across windows.

## The Field-Name Contract

Logs/traces inputs — `query`, `required_fields`, `group_by_fields`, `fields`, `sort_by` —
accept **catalog labels only**. Storage column names are rejected:

```
field "pod_name" is a storage column; use the catalog label "instance" instead
  (call get-fields with signal=logs to see all labels)

unknown field "svc" for signal=logs; call get-fields with signal=logs to
  discover valid fields (attributes carry an @ prefix)
```

| Concept | Logs | Traces |
|---|---|---|
| severity / outcome | `type` (`ERROR` — **UPPER**) | `status` (`error` — **lower**) |
| pod | `instance` | `instance` |
| container | `container` | `container` |
| **node** | **`node`** | **`node_name`** |
| **service identity** | `service` | `service` |
| workload | `workload` | `workload` |
| HTTP method | — | `method` |
| HTTP status | — | `status_code` |
| endpoint | — | `resource` |
| span role | — | `role` |
| protocol | — | `protocol` |
| message text | `body` | not available |
| latency | — | `duration_ms` |

The full per-signal tables, including hidden-but-accepted fields and every storage
mapping, are in **[references/field-catalog.md](./references/field-catalog.md)**. The
six RUM event types have their own field sets, listed in
[kubesense-rum/references/field-catalog.md](../kubesense-rum/references/field-catalog.md).

> [!WARNING]
> The two signals disagree on `node`/`node_name` and on severity name *and* casing.
> Carrying a field name from one signal to the other is the most common failure.

Read enum casing from the **`enum_values`** column of discovery output, never the
`example` column — the example generator silently returns blanks for several enum fields
(logs `type`; traces `method`, `protocol`, `status_code`).

## Filter Syntax (KQL `query`)

Every tool that filters logs, traces, events or RUM takes the filter as **`query`**, written
in KQL. Both signals use the same grammar.

```
type:ERROR namespace:production
status:error role:server
namespace:(production OR staging)
-env_type:dev
body:timeout
duration_ms>500
@user.id:abc-123
@http.route:/healthz
```

| To match | Write | Notes |
|---|---|---|
| a value | `field:value` | exact and case-sensitive on a column |
| any of several | `field:(a OR b)` | a space inside the brackets is AND: `body:(a b)` needs both, and `service:(a b)` matches nothing |
| wildcards | `field:checkout-*`, `field:5??` | `*` any run, `?` one character |
| ignore case | `field:~error` | not needed on log `body`, which always ignores case |
| exclude | `-field:value`, `NOT (...)` | `-field:(a OR b)` excludes both |
| number | `field>n`, `>=`, `<`, `<=` | `duration_ms>250` is over 250 ms |
| attribute | `@key:value` | on **both** logs and traces; takes every operator |
| attribute is set | `@key:*` | a column always has a value, so `col:*` is pointless |
| any element of a log array | `@tags[*]:prod` | **logs only**; see **Arrays in a log** below |
| log text | `body:timeout`, `body:"connection refused"`, `body:*timeout*` | on logs a word alone, `timeout`, means `body:timeout`; on traces, events and RUM free text needs a field |
| combine | space or `AND`; `OR`; parentheses | space means AND |

**Quoting.** Quote a value that has a space or a colon: `@msg:"a b"`, `resource:"/api/v1/x"`.

**`$` is ordinary text outside a dashboard.** In a search, alert, SLO or pipeline `query`, a
`$name`, `${name}` or `$$name` is searched as typed, not filled in and not an error:
`service:$nope` is `service:"$nope"`, and a bare `$$nope` on logs is a word search on the
body. On traces, events and RUM a bare `$$nope` is an error like any bare word, and
`$$nope:x` is an unknown field. Only a dashboard fills variables in, and there a name the
dashboard does not have is dropped with its term.

**Field names are catalog labels.** An unknown field or a storage name comes back as an
error naming the right label, with its position in the query (`at 4-12`). Read it; do not
retry the same text.

**Attributes** carry `@` in `query`, on logs and on traces alike (`@db.system:postgresql`).
In `group_by_fields`, `fields`, `required_fields` and `sort_by` an attribute is
`{"field": "db.system", "is_attribute": true}` with no `@`.

**Arrays in a log (logs only).** `@tags:x` reads the attribute named `tags` as one value;
`@tags[*]:x` looks inside the parsed-log array `tags` and matches when ANY element matches,
and `@tags[0]:x` reads one element by position. `[*]` takes `:value`, `"a b"`, `prod*`, `~Prod`
(ignore case), `(a OR b)`, `(a AND b)`, `-@tags[*]:x` (no element is `x`), `@tags[*]:*` (the
array exists), comparisons such as `@tags[*]>5` (elements read as numbers) and `@"tags[*]":x`.
Not valid: `[*]` anywhere but the end of the key (`@a[*].b`, `@a[*][0]`, `@a[0][*]`), `[*]` on
traces, RUM or events (error: `@tags[*] reads a list in the parsed log, which only logs have`),
and a `/regex/` term on `[*]`.

**Numbers in attributes.** `@latency>200` reads a number or text such as `"250"`; a value
that is not a number matches neither the comparison nor its negation. On logs and events,
`-@k:v`, negated patterns and negated comparisons need the key to exist.

**Trace latency is `duration_ms`**: milliseconds in `query`, operands, results and rows.
Bare `duration` is the legacy nanosecond field; filter on `duration_ms`. **Alerts are the
exception:** `create-alert` rejects `duration_ms` as an operand or group-by, and a threshold
on `duration` is in nanoseconds (500 ms = `500000000`). Its `query` takes `duration_ms`. See
[kubesense-traces](../kubesense-traces/SKILL.md).

**RUM** uses the same grammar, but wildcards and `~` apply only to the fields whose `forms`
column from `get-fields` lists them, `@attr` takes every operator, and raw durations are
nanoseconds with filter-only `_ms` / `_s` twins. See
[kubesense-rum](../kubesense-rum/SKILL.md#rules).

**`get-fields` `forms`.** Its `forms` column lists the KQL forms each field takes, with `<f>`
for the field name; use only those.

### Legacy filter arguments are refused

Every tool takes a filter only as KQL: `query` on `search-logs`, `search-traces`,
`search-rum`, `analyze-logs`, `analyze-traces`, `create-alert` and each `queries[].query`
of `analyze-telemetry`; `kql` on dashboard queries, variables and overlays. The list tools
`list-pods`, `list-nodes`, `list-workloads`, `list-issues`, `list-alert-rules`,
`list-dashboards`, `list-active-alerts`, `list-alerts`, `synthetics-list-monitors`,
`synthetics-list-suites` and `synthetics-list-incidents`, and `get-service-map`, also take an
optional KQL `query` next to their own arguments; their input schemas name the fields each one
filters on. A field named both in `query` and in its own argument is refused. A call that
sends `where`, `filters`, `filter`, `advanced`, `advanced_query`, `unified_filter`,
`raw_filters`, `common_filter`, `adv_filters`, `filter_mode` or `filterMode` is refused
with a hint naming the argument to use, before anything runs. To translate an old filter:
`=` to `:`, `IN (a, b)` to `:(a OR b)`, `!=` to `-field:value`, `LIKE "x%"` to `field:x*`,
`ILIKE` to `field:~...`, `NOT (...)` unchanged.

## Choosing a Tool

| Question | Tool |
|---|---|
| "show me recent errors" | `search-logs` |
| "list the crashes / slowest sessions / failed requests" | `search-rum` |
| "which LLM calls were slow or failed", "show this user's LLM traces" | `search-llm-traces` |
| "how many tokens / how much did LLM calls cost", "which model is slowest" | `analyze-llm-traces` ([kubesense-llm](../kubesense-llm/SKILL.md)) |
| "how many errors in the last hour" | `analyze-logs`, `row_count` |
| "top / most common errors" | `analyze-logs`, `row_count` grouped by `pattern` with a `query` ([kubesense-logs](../kubesense-logs/SKILL.md#top--most-common-errors-group-by-pattern)) |
| "p99 latency for checkout" | `analyze-traces`, `p99` over `duration_ms` |
| "why did this request fail" | `get-distributed-trace` |
| "what calls X / what does X depend on / blast radius / dependency chain" | `get-service-map` |
| "CPU usage" | `get-available-metrics` → `analyze-metrics` |
| "error rate as a percentage" | `analyze-telemetry` with a formula |
| "what's running / what's broken / what changed" | inventory tools — one call for what would otherwise be several queries |
| "mask / drop / parse / enrich logs at ingestion", "what log pipelines exist" | `list-log-pipelines`, `get-log-pipeline`; writes via [kubesense-log-pipelines](../kubesense-log-pipelines/SKILL.md) |

**Dependencies go to `get-service-map`, not `analyze-traces`.** Grouping spans by caller and
callee only approximates the network-view edges, stops at a 100-group cap, and cannot produce
the logical view or the Kafka (DSM) layer. Pass a `workload` focus (`namespace` may be left out when that name exists in exactly one
namespace on the map; otherwise the call lists them) with a
`direction` (`downstream`, `upstream` or `both`) and a `depth` (1-5). `view=network` shows every
observed TCP hop, load balancers and proxies included; `view=logical` shows service-to-service
calls via propagated trace context, so uninstrumented hops vanish. `layers` defaults to `apm` on both
views; `layers=apm,dsm` (or `["apm","dsm"]`) opts in to Kafka produce/consume topology (logical only); `limit` applies
to each layer separately, so Kafka edges never push APM edges out. Always scope the call: with no
`workload` focus and no `namespaces`/`workloads` filter the map is just the first `limit` edges
ordered by issues then name (the tool prints a `# note:` when it cuts one off), so pass
`workload` + `namespace` or `namespaces`. A p95 near a round timeout (600000 ms, 120000 ms) with
~0 rps on gRPC/HTTP2 usually marks a streaming or long-poll call (e.g. flagd `EventStream`, which ends at a
~10-minute client deadline with gRPC status 4, DEADLINE_EXCEEDED), not an outage; confirm with `analyze-traces` before reporting
it as a failure. Needs the Service Map scope (traces module, service-map sub-scope).

A service is a unique (cluster, namespace, workload). `checkout` in Testing and `checkout` in
us-2 are two services: never merged in the tree or tables, never a cycle with each other, never
sharing a RED sample. If the focus name exists in several clusters the call fails and lists them;
pass `cluster` to pick one. Externals, databases and Kafka topics have no such triple: they are
identified by the node the map builds (external by address, database by instance, topic by
cluster + system + topic name).

A focused call reads hop by hop, not the whole estate: hop 1 only the focus's edges, hop N only
the edges of the services the tree expanded at depth N-1, so the focus is found and its tree
complete however big the estate. With a focus, `limit` is per frontier node in each hop (default
200). `truncated=true` then means some hop hit its row limit, and `cut_hops=2,3` names the hops:
the nodes expanded there may be missing callees or callers, so raise `limit` or narrow with
filters.

Basic filters mirror the Service Map page sidebar and narrow the whole graph before the tree
is built (ANDed with `clusters` and your access scope):

| Include (IN) | Exclude (NOT IN) | Matches |
| --- | --- | --- |
| `namespaces` | `exclude_namespaces` | exact namespace names |
| `workloads` | `exclude_workloads` | exact workload names |
| `protocols` | `exclude_protocols` | exact case as the map shows it: `HTTP`, `gRPC`, `PostgreSQL`, `Kafka` |
| `sources` | `exclude_sources` | exact values of the page's Source filter |

`connection_status` is `ok` or `error` (`error` keeps edges with issues). A value in both an
include and its exclude list is an error. Pass exact values only; there are no wildcards.

Caveats. A `workloads` or `namespaces` include keeps an edge when either end matches, so
`workloads=["checkout"]` returns checkout plus its direct neighbours, not the whole graph.
Combine it with a `workload` focus only when that is intended: the focus is searched inside the
filtered graph and is "not found" if the filter removed it. `exclude_namespaces` and
`exclude_workloads` drop an edge when either end matches, so an excluded workload loses all its
edges. The Data Streams layer reads only the namespace and workload filters, includes and
excludes alike, and ignores the other filters. For span fields or attributes use `analyze-traces`.

**Aggregate with `analyze-*`, don't paginate `search-*`.** Reading raw rows to compute a
count is slower and costs far more tokens.

`query_type` on `analyze-logs`, `analyze-traces`, `analyze-metrics` and `analyze-telemetry`
defaults to `range` = time series (trends); `instant` = one value per series (totals,
current state, top-N). `analyze-llm-traces` still requires it.

Time ranges are RFC3339 (`2026-07-30T10:00:00Z`). Start narrow (15–30 min) and widen.
Discovery tools default to the last hour; inventory tools too.

## Multi-Datasource Queries and Formulas

`analyze-telemetry` runs several queries in one call and composes them. This is the only
way to get a ratio, error rate, or percentage.

```json
{
  "from_time": "2026-07-30T10:00:00Z",
  "to_time": "2026-07-30T11:00:00Z",
  "query_type": "instant",
  "queries": [
    { "label": "A", "selectedMode": "traces", "value_operation": "row_count" },
    {
      "label": "B",
      "selectedMode": "traces",
      "query": "status:error",
      "value_operation": "row_count"
    },
    { "label": "C", "selectedMode": "formula", "expression": "(B/A)*100" }
  ]
}
```

`queries` is an array; each entry has its own `label`. Formula entries use
`"selectedMode": "formula"` with an `expression` referencing other labels. Formulas have no
functions; for a rate use the built-in variables (seconds): `A * 60 / $__bucketDuration` is
per minute, `A * 60 / $__timeFrame` the window's average per minute. Alerts refuse them. See
**[references/multi-query.md](./references/multi-query.md)** for cross-signal examples.

## Reading the Output

Three shapes, all designed to save tokens:

**TSV** (`search-*` including `search-rum`, all inventory and alert list tools) — a `# key=value` metadata line,
then a header row, then one row per record. Empty cell = field absent. A `## name` line
starts a labelled sub-table (e.g. `## services`, `## silences`).

**Service map** (`get-service-map`) — a header line
`# view=… layers=… window=… limit=… truncated=… [hops=N map_calls=M cut_hops=…] red_nodes=x/y filters=…` (hops, map_calls and cut_hops only with a focus, cut_hops only when a hop was cut; filters only when active), then with a focus a
`## call tree`, then `## nodes` (workload, namespace, cluster, kind, external, database,
issue_count, layers) and `## edges` (caller, callee, protocol, layer, kind, is_error, calls,
span_rate, rps, error_pct, p95_ms) TSV. With a focus, nodes and edges cover only the tree's
subgraph. Tree markers: `↺ cycle` (back-edge to an ancestor), `↑ see above` (that node's
expansion was printed earlier), `↓ expanded below` (it is printed further down), `… N more … not shown` (15 per node), `… more callees may be cut (hop H read limit=L rows)` (this node's edges came from a hop that hit its row limit, so callees may be missing; callers for upstream: raise `limit` or filter), `… not expanded (frontier cap, hop H)` (the hop's frontier was capped at 50 services and this one was never queried), `… +N deeper` (depth limit). RED (`rps`,
`err`, `p95`) is fetched for at most 10 nodes; later lines have none, and external, database
and topic nodes never do.

**In your answer, paste the `## call tree` section verbatim inside a fenced code block** — that
is how the human sees the nesting. Do not rebuild a tree from the edges table. In the KubeSense
chat UI the call also renders the real map inline.

**Columnar JSON** (all `analyze-*`) — `results` keyed by query label:

- `range`: one shared `timestamps` array (Unix seconds, emitted **once**), and each series
  carries a bare `values` array aligned positionally — `values[i]` is the value at
  `timestamps[i]`, `null` = no data in that bucket.
- `instant`: no `timestamps`; each series carries a single scalar `value`.
- Every series has `labels`; an unlabelled one (an ungrouped `sum`) has `labels: {}`.
- `total_series` / `truncated` report how many non-zero series existed **before** the
  `limit` cap, on every analyze tool; `analyze-telemetry` reports them per query label in
  `series_meta`. When `truncated=true`, aggregate or narrow instead of reading a partial top-N
  as the whole.
- A failed query's `error_message` keeps the reason (`connection refused`, `i/o timeout`)
  but not the metrics store's internal address, which reads `<metrics store>`.

**Record with sub-tables** (`get-*-detail`) — `field<TAB>value` lines for scalars, `## name`
TSV blocks for nested arrays, compact JSON for maps. Empty fields omitted.

Timestamps are always RFC3339 UTC at millisecond precision — exactly the format
`from_time`/`to_time` accept, so a cell can be copied straight back as a cursor.

## Caps and Refusals

A refusal is a tool error that names the accepted values or the clusters you may use. Read it
and correct the call rather than retrying it.

| Situation | Behaviour |
|---|---|
| an unknown or misspelled argument name (any tool) | refused, listing the valid argument names |
| unknown `sort_by` / `sort_direction` (list tools), unknown `kind` (`get-recent-changes`), unknown `provider` (`list-cloud-integrations`) | refused, with the accepted values |
| `pod` and `node` together on `get-infra-issues` | refused: call once per object |
| a node or workload name present in several clusters | error listing the clusters: pass `cluster` |
| a cluster the caller may not use (service account bound to clusters) | error listing the clusters it can; `get-distributed-trace` instead drops those spans (`hidden_spans`); with no `clusters` named, query tools use the bound ones |

Result caps, all reported with `truncated=true` (or `total_series`) when they cut:

| Tool | Cap |
|---|---|
| list tools | page of at most 200 rows; `returned` and `truncated` in the header. Exceptions: `list-alerts` max 500, `list-active-alerts` max 1000 |
| `get-available-metrics` | 200 names by default (max 5000) |
| `analyze-metrics`, instant `analyze-telemetry` | 100 series by default (max 1000); range `analyze-telemetry` 20 (max 100) |
| `execute-sql`, `execute-spl` | 1000 rows; cells cut at 2 KB (`max_cell_bytes`, max 1 MB; the output cap is `max(256 KB, 2×max_cell_bytes)`) |

## Pagination

`search-logs` / `search-traces` have **no `page` or `offset`**. The header carries
`next_cursor`: while it is non-empty, call again with `cursor=<next_cursor>` and the **same**
`from_time`, `to_time`, `query`, `clusters`, `required_fields`, `sort` and `page_size`. The
cursor is exact for every sort order and is refused under another query. `sort` is
`newest_first` (default) or `oldest_first`; traces also take `slowest_first` and
`fastest_first`.

Without a cursor, narrow `to_time` to the page's **minimum** `timestamp`, copied verbatim.
That can skip rows, so use the cursor for any exhaustive read.

`search-logs` counts can time out (about 15 s each). The rows still come back, and the header
reads `total_count=unknown … counts_timed_out=true`. The header also has
`unknown_level_count`, the rows whose level could not be parsed: when it is large,
`error_count` understates errors, so check body tokens. With no total, a full page proves nothing:
keep paging until `next_cursor` is empty, and tell the user the totals are unknown.

`search-rum` and `search-llm-traces` also return a `next_cursor`, a page token bound to the query, that you pass back with the same query arguments. See
[kubesense-rum](../kubesense-rum/SKILL.md#search-rum) and
[kubesense-llm](../kubesense-llm/SKILL.md#search-llm-traces).

Inventory and alert tools *do* paginate conventionally, with `page`/`page_size` (default
50, capped at 200) or `limit`/`offset`.

Prefer aggregation whenever the answer is a number. Do not drain a large window row by row.

## Linking to the UI

Results from `search-logs`, `search-traces`, `analyze-logs`, `analyze-traces`,
`get-distributed-trace`, `list-dashboards`, `get-dashboard-details`, `list-active-alerts`,
`list-alert-rules` and `get-alert-details` carry a `ui_url`: a link to the same data in the
KubeSense UI, in the header or on each row. It lets the user check your answer.

- **Give `ui_url` to the user verbatim.** Never build or edit a KubeSense URL yourself, and do
  not write one for a result that has none.
- **`ui_base=unset`** (header token, or a `ui_base` key in JSON results) means the server
  does not know the UI address, so links are root-relative paths such as `/logs?...`. Say so
  and prefix the user's own KubeSense address; do not guess one.
- **The link carries your filter.** An explorer link holds the `query` as `q=` (with
  `searchMode=KQL`), so the page opens on the same rows. Read the `ui_note` / header notes: a link may be absent for a
  trace whose root span has no id or whose cluster is ambiguous, and a UI without the KQL bar
  enabled ignores `q`, so tell the user to check the filter bar if the rows differ.
- **Links pin the clusters the result came from.** An explorer link pins the clusters of the
  rows (or, for an analysis, the series grouped by domain) it returned, so the page opens on
  the data you saw. Pass `clusters` only to narrow the query, not to make the link correct.
- **Long links become short links.** A URL over about 500 characters is replaced by a
  `/sl/<code>` short link that expires after 30 days. Give it as returned, and for a link the
  user must keep longer, say it expires.
- **`search-logs` rows carry no per-row link.** Its `ui_url` is in the header and opens the
  query, not one line.

## Rules

1. Discover before querying — fields, metrics, clusters. Never guess.
2. Pass the same signal and window to `get-fields` that you'll query.
3. Catalog labels only. On a field error, read the suggested label; don't retry the same
   name.
4. Never carry a field name across signals (`node` vs `node_name`; `type` vs `status`).
5. Enum casing from `enum_values`, not `example`.
6. Filters are KQL in `query`: `field:value`, `field:(a OR b)`, `-field:value`, `field>n`,
   `@attr:value`; `field:*` means "has a value", `-field:*` "has none". Quote values with
   spaces or a colon. A legacy argument (`where`, `filters`, ...) is refused.
7. `value_operation` is `row_count` — never `count`.
8. `analyze-*` for numbers, `search-*` only to read records.
9. `analyze-telemetry` + formula for ratios and percentages.
10. An empty result is not zero — verify names and widen the window before reporting a
    value.
11. `create-alert` and `update-alert` mutate state: preview with `validate-alert-json`, say
    what you're changing, and call `list-notification-channels` first or a new rule will
    notify nobody.
12. `create-log-pipeline` and `update-log-pipeline` change every matching log from the next one
    onward and cannot be undone: run `test-log-pipeline`, confirm the exact pipeline with the user first, and read
    [kubesense-log-pipelines](../kubesense-log-pipelines/SKILL.md). Nothing in the MCP layer
    deletes a log pipeline.
