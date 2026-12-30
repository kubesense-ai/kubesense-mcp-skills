---
name: kubesense-alerts
description: Use when the user asks which KubeSense alerts are firing, why an alert fired or paged nobody, wants an alert rule created, edited or resolved ("alert me when…"), needs alert import JSON built or validated, wants a Datadog monitor converted, wants to alert on RUM (frontend errors, Web Vitals), synthetic checks or KubeSense query usage (who queries how much or how slowly), or is setting up a maintenance window.
metadata:
  version: "3.0.0"
  author: kubesense
  repository: https://github.com/kubesense-ai/kubesense-mcp-skills
  tags: kubesense,alerts,alerting,monitors,thresholds,datadog-migration,promql,notification-channels,composite-conditions,rum,synthetics,query-usage,tco
---

# KubeSense Alerts

Two distinct jobs, don't confuse them:

- **Reading** alerts — what's firing, what breached, is it chronic. Pure MCP tool calls.
- **Creating** alerts — either the `create-alert` MCP tool (validated, one rule) or
  **import JSON** (reviewable in the UI, supports bulk).
- **Editing** an existing rule — `update-alert`, partial, with a version token.

Every write is **validate, then write**: `validate-alert-json` previews `create-alert` and
`update-alert` with no approval prompt.

## Routing

| The user is asking… | Do this |
|---|---|
| "what's firing right now?" | `list-active-alerts` |
| "what alerts exist / did I create any?" | `list-alert-rules` (+ `get-current-user` for `created_by`) |
| "this alert fired — what broke?" | `get-alert-details` for the scope, then [kubesense-infra](../kubesense-infra/SKILL.md) for changes and infra failures |
| "is this flapping or new?" | `get-alert-history` |
| "has this been root-caused before?" | `find-investigation-for-alert` |
| "root-cause this alert for me" (not investigated, or the user asks for a full run) | `start-investigation` with `alert_rule_id` (+ `fingerprint`), then `get-investigation` |
| "create an alert when…" (one rule, agent applies it) | `validate-alert-json`, then `create-alert` |
| "change / rename / mute / re-enable this rule", "raise the threshold" | `get-alert-details`, `validate-alert-json`, then `update-alert` — [update-alert](#update-alert) |
| "fire when A **and** B", "outside a band", "above X or below Y" | [Several Conditions — AND / OR](#several-conditions--and--or) |
| "warn at X, page at Y" on one query | a second level, not AND/OR — [Choosing the Rule Shape](#choosing-the-rule-shape) |
| "give me the alert JSON for…" / several rules / migrating | import JSON → [references/import-json.md](./references/import-json.md) |
| "port these Datadog monitors" | [references/datadog-migration.md](./references/datadog-migration.md) |
| "why did this fire but page nobody?" | channel cadence first, then whether a **maintenance window** covers it |
| "put these rules in a list / folder" | UI-only grouping — no MCP surface, say so rather than guessing |
| you hand-built rule JSON and want it checked | `validate-alert-json` with `document`, before handing it over |
| "will this rule work / does the name clash / what would the edit do" | `validate-alert-json` with the write tool's arguments — [Preview a write with `validate-alert-json`](#preview-a-write-with-validate-alert-json) |
| "alert on page load time / frontend errors / crashes" (RUM) | a RUM rule — `create-alert` with a `rum_*` signal, or import JSON. See [RUM Rules](#rum-rules) |
| "alert when a synthetic check fails / is slow" | one monitor: its own managed rule already does it. Across monitors, locations or a team: a metrics rule over `kubesense_synthetics_*`. See [Synthetics Rules](#synthetics-rules) |
| "alert when someone runs too many / too slow / too expensive queries" | a metrics rule over `kubesense_query_*`. See [Query Usage Rules](#query-usage-rules) |
| "error budget", "burn rate", "are we meeting 99.9%" | [kubesense-slo](../kubesense-slo/SKILL.md) — burn-rate rules are generated from an SLO's `alert_types`, not hand-written |

## Reading Alerts

| Tool | Scope |
|---|---|
| `list-active-alerts` | Currently-firing series from the **native** store, joined with rule metadata. Filters: `from_time`/`to_time`, `fingerprint`, `alert_rule_id` (every series of one rule), `severity`, `acknowledged`, `assignee`, `include_resolved`, or a KQL `query` over `source`, `status` (`Firing`/`Resolved`), `severity`, `ack`, `assignee`, `alert` (rule name), `notification_channel`, `rule_state` (`firing`/`normal`), `rule_status` (`enabled`/`disabled`), `query_type`, `created_by` and labels as `@key` (e.g. `severity:critical ack:Unacknowledged @namespace:prod`). `limit` defaults to 50 (max 1000) with `offset`; `total_count` counts after every filter. Each row has `rule_name` (the raw rule template, so it can still show `{{label}}`) and `summary` (the name rendered for that series): quote `summary` to the user. |
| `list-alerts` | The **external Alertmanager** — label-only, no rule config. Optional KQL `query` over `alertname`, `severity`, `state`, `namespace` and `fingerprint`. Different source; use `list-active-alerts` unless you specifically want Alertmanager state or silences. Returns **50 rows** by default, silences included: when `truncated=true`, call again with `offset` set to the header's `next_offset`, raise `limit` (max 500) or narrow with `query` / `state`. |
| `list-alert-rules` | Rule *definitions*, including disabled and non-firing ones. Newest first. Filters: `enabled`, `state`, `severity`, `query_type`, `search`, `created_by`, or a KQL `query` over `name`, `enabled`, `state`, `severity`, `query_type`, `created_by`, `evaluation`, `notification_channel` and rule labels as `@key` (e.g. `severity:critical state:firing -@team:infra`). Each row has `enabled`, the channel names and `evaluation_issue_kind` / `evaluation_issue`: a rule whose kind is `error` has a stale `current_state`, so open it first when an alert "should have fired". |
| `get-alert-details` | One rule's full config (`query_config`, condition, threshold) **plus** its firing instances. Start here when investigating. Each logs or traces query that filters carries `kql`, its stored filter written as KQL: paste it into the `query` argument of `search-logs` / `analyze-logs` to look at the same rows, and never translate the stored tree by hand. A query with `legacy` {reason, detail} has no faithful KQL form; read its `unified_filter`. It also returns the rule's `updated_at` (the version token `update-alert` needs), the latest evaluation's outcome, and at most **50** firing series (`active_total` is how many fire; page the rest with `list-active-alerts` and `alert_rule_id`). |
| `get-alert-history` | Triggered/resolved transitions, newest first — tells you chronic vs new. `from_time`/`to_time` bound it; `limit` (default 20, max 200) and `offset` page it. |
| `find-investigation-for-alert` | The most recent *concluded* AI investigation and its root cause. `found=false` is normal, not an error. A run still going is reported as `running_investigation_id`: read it with `get-investigation`. A rule that does not exist is an error. |
| `start-investigation` | Starts a background AI root-cause run (needs approval; several minutes). Pass `title`, `summary`, `scope` (one entry per service, with `cluster`) and, for an alert, `alert_rule_id` and optionally `fingerprint` (one firing series): that links the run to the alert and defaults the window to its firing window. A run already going for the same alert series or services comes back with `already_running=true` instead of a second one. Read it with `get-investigation` after a few minutes: a concluded one has `root_cause`, `confidence`, a `## hypotheses` table with evidence, and `resolution`. |
| `list-notification-channels` | Enabled channels: `id`, `name`, `type`, `destination` (a redacted hint of where it delivers). `disabled_count` in the header counts the rest; `include_disabled` lists them, to explain why an alert never arrived. |

`list-active-alerts`, `list-alert-rules` and `get-alert-details` return a `ui_url` for each alert
or rule. Give it to the user verbatim, never build one. See [Linking to the UI](../kubesense-mcp/SKILL.md#linking-to-the-ui).

## Checking Hand-Built Rule JSON

Whenever you assemble a rule document yourself — import JSON, a ported Datadog monitor, an
edited export — run it through **`validate-alert-json`** with `document` before handing it to
the user. It stores nothing and reports every problem at once:

```
# valid=false findings=2
path                        rule                 message
/query_config/0/queryMode   shape                value must be one of 'builder', 'code'
/metric_query_label         metric_query_label   names query "A", but the rule's queries are labelled "B"
```

Each `path` is a JSON Pointer to the value to fix. Repeat until `valid=true`.

Beyond shape, it runs the same field allow-list the import uses (rule `engine_field`), so a
group-by or filter key the engine would refuse — traces `service`, logs `type` — is reported
here instead of at import. It also requires `compared_to` on `change`, `change_percent`
and `new_value` rules, and `type: "float"` on the operand of a numeric `value_operation`.
`severity` and `unit` are deliberately left open by the contract, so a bad value there still
passes — use `critical`/`error`/`warning`/`info` and a real formatter unit.

A `query_config` entry may carry its filter as `kql`; a legacy filter
(`raw_filters`, `unified_filter`) still validates but with a `legacy_filter` warning.
A RUM query is the exception: it carries no `kql` (the engine refuses one), and its
`unified_filter` is the correct form.

`document` mode validates the **wire document** — the export/import shape with
`query_config`, `threshold_operator` and `frequency_type`. `valid=true` says it is well
formed, not that its name is free or that its query returns data. For `create-alert`'s
arguments use the previews below.

For a **composite** rule it checks only the shape of `conditions` and
`condition_expression` — none of the cross-field rules (`join_by` present across queries,
ids resolving and all used, no formula operand, no `always`, no warning level).
`valid=true` there is necessary, not sufficient; the import's dry-run review is where the
rest surface.

> [!IMPORTANT]
> **"Which alerts did I create?"** — call `get-current-user` and pass its **`username`** as
> `created_by`. The stored creator is a username; an **email will never match**, and those
> two values are frequently different.

A **fingerprint** identifies one firing *series* of a rule (one namespace/pod/workload).
Pass it to narrow `get-alert-details` / `get-alert-history` to that instance; omit it for
the whole rule.

> [!WARNING]
> **A composite rule reads as its first condition.** For an AND/OR rule,
> `threshold_operator`/`threshold_value` in `get-alert-details` are **condition 1 alone**; the
> whole rule is in `conditions`, `condition_expression` and `join_by`. Never report
> "fires above 500ms" for a rule that says "above 500ms AND above 10 req/s". Series left out
> of a join show as `evaluation_issue_kind: warning` with the engine's `evaluation_issue`.

### An alert can leave Firing Now without recovering

Two human verbs act on a firing series, and they mean different things:

| | says | stays in Firing Now | notifications |
|---|---|---|---|
| **Acknowledge** | "I am on it" | yes | suppressed **twice over** — see below |
| **Resolve** | "this is handled" | **no** | suppressed for *this* breach only |

A resolve dismisses the current breach; the engine drops the flag as soon as the series
stops breaching, so a genuine re-breach later notifies normally. It is not a mute.

An acknowledgement suppresses through **two** independent mechanisms: an Alertmanager
silence capped at 7 days, *and* an engine-side check that skips the send entirely while the
database flag is set. **The flag has no expiry.** Never tell someone notifications will
come back on their own after a week — they will not until the alert resolves, flaps, or
someone unacknowledges.

> [!IMPORTANT]
> Nothing in the MCP output tells the two apart from a real recovery. A manually resolved
> series just gains an `ends_at` and falls out of `list-active-alerts`, exactly like one
> that recovered. So never conclude "it recovered at 14:02" from `include_resolved` alone —
> say the alert *closed*, and if the user is asking why a known-broken thing went green,
> point them at the alert's own page, which does distinguish them.

## Creating Alerts — Which Path?

| | `create-alert` MCP tool | Import JSON |
|---|---|---|
| Rules per call | one | one or many (bulk) |
| Field names | `fields`/`group_by_fields` **auto-bridge** — catalog label first, then the storage name. `query` is strict: catalog labels only | you must get them exactly right, in the engine's own vocabulary |
| Validation | up-front, with a precise error to retry against; preview it first with `validate-alert-json` | server-side at import |
| Applied by | the agent (write tool, needs approval) | the user, in the UI |
| Best for | a single rule the user wants created now | reviewable output, several rules, migrations |

**Prefer `create-alert`** for a single rule — it resolves field names against the engine's
own validator, so it can't emit a name the engine rejects. Prefer import JSON when the user
asks for "the JSON", wants to review before anything is created, or is migrating several
monitors.

### create-alert

```json
{
  "signal": "traces",
  "name": "Checkout average latency high",
  "description": "average server latency above 500ms for 5 minutes",
  "query": "service:checkout role:server",
  "value_operation": "avg",
  "fields": [ { "field": "duration" } ],
  "group_by_fields": [ { "field": "workload" } ],
  "threshold_operator": "greater_than",
  "threshold_value": 500000000,
  "severity": "warning",
  "notification_channels": [1],
  "time_window": "5m",
  "evaluation_interval": "1m"
}
```

- `signal`: `metrics` | `logs` | `traces`, or a RUM event type: `rum_session` | `rum_view` |
  `rum_action` | `rum_error` | `rum_resource` | `rum_long_task` — see
  [RUM Rules](#rum-rules).
- `application_type`: `browser` | `mobile`, **required for `rum_*` signals** and refused if
  missing (see [kubesense-rum](../kubesense-rum/SKILL.md)).
- **metrics** → supply `promql`. **logs/traces/RUM** → `query` (KQL, as in search-logs, or search-rum for RUM) +
  `value_operation`, plus `fields` for anything other than `row_count`.
- `value_operation` here is narrower than the query tools: `row_count`, `unique_count`,
  `avg`, `sum`, `min`, `max` — **no percentiles for logs or traces**. For a p95 latency rule
  use import JSON. RUM signals also take `p50`, `p75`, `p90`, `p95`, `p99`.
- `query`, `group_by_fields` and `fields` take the **query tools' catalog labels** (`service`,
  `type`, `status_code`). Storage names such as `return_code` or `level` are refused with a
  "use the catalog label" message. The tool maps labels to the engine's names for you (`service` → `app_service` on traces, `type` → `level` on logs).
- Required: `name`, `threshold_operator`, `threshold_value`, `notification_channels`.
- Defaults: `severity=warning`, `threshold_frequency=at_least_once`,
  `evaluation_interval=1m`, `time_window=5m`.
- The rule is saved in KQL mode: `kql` beside the tree the engine
  runs, no Advanced text. `field:*` means "has a value", `-field:*` "has no value". A legacy
  filter argument (`where`, `raw_filters`, ...) is refused.
- `threshold_operator` also accepts `above`/`below` here (it does **not** in import
  JSON). They are **normalised** before the rule is built — `above` is stored as
  `greater_than`, `below` as `less_than` — so the rule reads back with the canonical
  value, not the one you sent. Prefer the canonical names when you know them.
- A name that another **enabled** rule already has is refused, with that rule's
  `alert_rule_id` when you can read it: use `update-alert` to change that rule instead. A
  disabled rule's name can be reused.
- It returns the rule's id, the stored operator and threshold, and a `ui_url`.

### Several Queries and a Formula

A ratio — error rate, share of total, one query over another — no longer forces the import
path. Pass `queries` **instead of** the flat single-query fields, and give the last entry
an `expression`:

```json
{
  "signal": "traces",
  "name": "Checkout 5xx rate above 5%",
  "queries": [
    {"label": "A", "query": "status_code:5??", "value_operation": "row_count",
     "group_by_fields": [{"field": "workload"}]},
    {"label": "B", "query": "", "value_operation": "row_count",
     "group_by_fields": [{"field": "workload"}]},
    {"label": "C", "expression": "A / B * 100"}
  ],
  "threshold_operator": "greater_than",
  "threshold_value": 5,
  "notification_channels": [1]
}
```

- `queries` and the flat fields (`promql`, `query`, `value_operation`, `fields`,
  `group_by_fields`) are **mutually exclusive** — pass `queries` and everything goes in it.
- `label` defaults to `A`, `B`, `C` **by position**, letters only; 26 queries maximum.
- A formula entry carries `expression` and nothing else, and may reference only queries
  listed **before** it.
- **No time variables.** `$__bucketDuration` and `$__timeFrame` work in dashboard and
  `analyze-telemetry` formulas, but the alert engine does not evaluate them: `create-alert`,
  import and `validate-alert-json` refuse them with "$__bucketDuration and $__timeFrame are
  not supported in alert formulas". Any other `$` name is refused too. Threshold the count
  per evaluation window instead, scaling the threshold, not the query.
- Every non-formula query runs against the rule's one `signal` — a rule cannot mix logs
  with metrics.
- **Grouped inputs must group by the same fields.** The engine matches their series by
  those keys, so two inputs grouped differently produce keys that never meet.
  `create-alert` refuses this up front and names both groupings — it is not a rule you can
  create and then wonder about.
- **An ungrouped input is exempt, and that is a feature.** A single ungrouped series is
  broadcast across the grouped one, which is exactly "this workload's share of the total":
  group `A` by `workload`, leave `B` ungrouped, threshold `A / B * 100`.
- The same mismatch through **import JSON** is *not* checked — nothing rejects it, the
  join produces nothing, and an empty result reads as **healthy**. The rule simply goes
  quiet. That is the argument for building multi-query rules through `create-alert`.
- The threshold applies to the formula. With several queries and **no** formula, name the
  one to threshold in `threshold_query`.
- `"query": ""` is accepted inside `queries` — a denominator of "everything" is the point —
  where an unfiltered single-query rule is refused.

> [!IMPORTANT]
> **`query` takes catalog labels, and only catalog labels.** `status_code`, not
> `return_code`; `instance`, not `pod_name`. A storage column is rejected by name:
>
> ```
> query: <code>: return_code is the storage name; write status_code (at 0-15)
> ```
>
> This is the opposite of the vocabulary further down, which governs **stored and imported**
> rules — there `return_code` is right and `service` is not. Same rule, two vocabularies,
> decided by how it reaches the engine. `fields` and `group_by_fields` are the forgiving
> ones: `create-alert` tries the catalog label and then the storage name, so either works
> there. `query` does not bridge.

Percentiles are still out of reach here: `value_operation` has no `p95`, so a p95 latency
rule remains an import-JSON job.

`labels` attaches extra labels to the rule and to every alert it fires. They route, and
they resolve in `{{placeholders}}` — see below.

### Preview a write with `validate-alert-json`

`validate-alert-json` is the preview for both write tools: read-only, no approval prompt,
nothing stored. Send the write tool's own arguments instead of `document`:

| To preview | Send | It checks and returns |
|---|---|---|
| `create-alert` | `create-alert`'s arguments | every check `create-alert` runs, the duplicate name, the normalised rule (`above` shows as `greater_than`) and a `preview` of the query over a recent window: series returned and how many breach now |
| `update-alert` | `alert_rule_id` + `update-alert`'s arguments, optionally `expected_updated_at` | the stored rule with the edit applied, the `changed` fields and the same `preview`; with `expected_updated_at` it also refuses a stale version |

The query preview reads through the explorer path, not the alert engine's evaluator, so
treat "N breaching" as a guide. A refusal comes back as a tool error naming the problems.
Fix them and re-run until it passes, then call the write tool once with the same arguments.
Do that for any rule the user has not seen.

### update-alert

Edits one stored rule. It is **partial**: every argument you leave out keeps its stored
value, and it takes `create-alert`'s argument names and checks.

```json
{ "alert_rule_id": "<uuid>", "expected_updated_at": "<updated_at from get-alert-details>",
  "threshold_value": 750000000, "severity": "critical" }
```

- `alert_rule_id` (from `list-alert-rules`) and **`expected_updated_at`** are required.
  `expected_updated_at` is the `updated_at` that `get-alert-details` returned. If the rule
  changed since, the edit is refused (`expected_updated_at is stale`): call
  `get-alert-details` again, check the change is compatible, and repeat with the new token.
  A success returns the next `updated_at`.
- Editable: `name`, `description` (an empty string clears it), `severity`, `enabled`,
  `threshold_operator`/`threshold_value`, `threshold_frequency` (with `breaches_count` and
  `breach_counting_window` for `more_than_once`), `time_window`, `evaluation_interval`,
  `labels` (replaces them), `notification_channels` (exactly one id; replaces the channel)
  and `conditions` / `conditions_combine` / `join_by`.
- **A query edit replaces the whole query definition.** Send the complete `promql`, or
  `query` + `value_operation` + `fields` + `group_by_fields`, or `queries`, not only the part
  that changes. `signal` and a RUM rule's `application_type` default to the rule's own.
  `threshold_query` alone re-points the threshold at another existing query label.
- A single `threshold_operator`/`threshold_value` is refused on a rule with several
  conditions: change `conditions` instead.
- Renaming onto a name another rule holds is refused, as in `create-alert`. A rule managed by
  another module (Synthetics) cannot be edited, and it needs edit access to the rule.
- `"enabled": false` switches a rule off and closes its open alerts; `true` switches it on.
  There is no delete tool: switching off covers "stop it", deletion is done in the UI.

It is a **write tool**. Say exactly what will change before calling it.

### Choosing the Rule Shape

| The user wants | Shape |
|---|---|
| one number against one threshold | single threshold |
| one number, two severities — "warn above 300ms, page above 500ms" | **two levels**: `warning_threshold_value` (import JSON only) |
| a ratio or arithmetic over queries — error rate, share of total | **formula**, thresholded once |
| one number outside a band — "below 5k OR above 250k" | **composite**, one query, `or` |
| two numbers that must both hold for the same series — "p95 > 500ms AND > 10 req/s" | **composite**, two queries, `and`, `join_by` |
| either of two measurements — "5xx count > 50 OR p99 > 2s" | **composite** `or` across queries, or simply two rules. Across **signals** (a log count OR a metric) it is always two rules |

Two levels and composite are **both optional features, off by default**, and they cannot
be combined in one rule. Check `GET /api/alerts/rules/capabilities` →
`data.composite_conditions` / `data.dual_threshold` when you can reach the REST API; no
MCP tool reports them. Otherwise the refusal names the switch —
`ALERT_COMPOSITE_CONDITIONS_ENABLED` or `ALERT_DUAL_THRESHOLD_ENABLED` — and that is the
cue to fall back, not to retry.

### Several Conditions — AND / OR

`create-alert` takes `conditions` + `conditions_combine` **instead of**
`threshold_operator`/`threshold_value`. Each condition names a query label — the flat
single-query form's query is `A`:

```json
{
  "signal": "metrics",
  "name": "Slow under load",
  "queries": [
    {"label": "A", "promql": "histogram_quantile(0.95, sum by (service, le) (rate(http_server_request_duration_seconds_bucket[5m])))"},
    {"label": "B", "promql": "sum by (service) (rate(http_server_request_duration_seconds_count[5m]))"}
  ],
  "conditions": [
    {"query": "A", "operator": "greater_than", "value": 0.5},
    {"query": "B", "operator": "greater_than", "value": 10}
  ],
  "conditions_combine": "and",
  "join_by": ["service"],
  "severity": "critical",
  "notification_channels": [1]
}
```

(Metric and label names illustrative — discover them.) The tool assigns ids `c1`, `c2`…
and needs no `threshold_query`. A trace **percentile** band still needs import JSON —
`value_operation` has no `p95` here. The import shape, three verified examples and the
full refusal list are in
[references/import-json.md](./references/import-json.md#composite-conditions-and--or).

**`join_by` is the one decision that matters**, and it has three states that are not
interchangeable:

| Conditions read | `join_by` | Alert identity |
|---|---|---|
| one query (a band) | omit / `null` | each series, with its own labels |
| several queries, **each one ungrouped value** | `[]` | one rule-level alert |
| several **grouped** queries | `["service"]` | one alert per key, labelled **only** with the join labels |

For a labelled join, **aggregate every query to exactly the join labels** —
`sum by (service) (...)` in PromQL, the same `groupBy` on every logs/traces query (join
on the `groupBy` field names). The engine never guesses a pairing: a series missing a
join label, two series of one query on the same key (a query that still carries `pod`
returns two per service the moment it scales), or an ungrouped value in a labelled join is **left out** of that
evaluation with a warning on the rule page. A key the other query does not return is
**unknown**, not zero: `and` cannot fire on it (the series gets no data, and
`no_data_state` decides), `or` still fires on the side it measured.

Refused at save time, on every path: conditions on a **formula**, `condition_type` other
than threshold, frequency **`always`**, a **warning level** alongside conditions, a
cross-query rule without `join_by`, `join_by` on a single-query rule, an unknown or
unused condition id, and `above`/`below` in import JSON. One rule is still **one
signal** — a logs condition cannot AND a metrics one.

> [!WARNING]
> **A condition's `value` is native units; its `unit` is display only.** A trace-duration
> condition of 500ms is `"value": 500000000` — optionally with `"unit": "ms"` so the
> editor shows it as 500. `"value": 500, "unit": "ms"` is **500 ns** and fires on every
> evaluation. And put a `unit` **only** on a condition reading a traces `duration`
> aggregate. On any other condition it means nothing, and webapps before #2530 rescale
> the value by it on import and save the wrong number.

**When the feature is off:** an OR band becomes **two rules** (`> HI` and `< LO`) —
equivalent, at the cost of two alerts. An OR across signals is two rules. An AND has no
honest single-threshold equivalent — **never fake it with a formula** — except in
metrics, where PromQL can filter one side by the other:
`(histogram_quantile(...) > 0.5) and on (service) (sum by (service) (rate(...)) > 10)`,
thresholded `> 0.5`. For logs/traces AND, say it is not available on this deployment.

> [!WARNING]
> **Call `list-notification-channels` first.** `notification_channels` is required and must
> contain a real channel id. A nonexistent id fails rule creation outright. If no channels
> exist, tell the user one must be created in Settings — do **not** create the rule
> silently, because it would fire and page nobody.

This is a **write tool**. State exactly what you are about to create before calling it.

### When It Refuses

The rule is checked against the wire contract before it is stored, so a refusal names
the exact field:

```
invalid alert: /query_config/0/queryMode: value must be one of 'builder', 'code'
```

Each finding is a JSON Pointer into the rule the tool built plus what is wrong with it.
Fix and call again — that is a cheaper round trip than it looks, and far cheaper than a
rule that stores cleanly and then evaluates nothing.

Two kinds of failure read differently. `invalid alert: …` is yours to correct. `failed to
create alert rule: …` is a server problem — report it rather than retrying.

## Field Names — A Different Vocabulary

> [!IMPORTANT]
> The alert engine accepts a **different field set** from the query tools. The MCP query
> catalog labels (`type`, `instance`, `service`, `node`) are **not** all valid here. There
> are three vocabularies in play:
>
> 1. **Query tools** (`analyze-logs`, `search-traces`) — catalog labels only.
> 2. **Alert group-by / value fields** — a mix of labels and storage names, strictly
>    validated.
> 3. **Alert filter keys** — the group-by set *plus* extra storage-name overlays.

### Logs — group-by and value fields (19, exact)

```
instance  workload  namespace  cluster  pod  container  node
pod_name  container_name  level  format  host  body_length
region  app_version  customer_identifier  source
service  env_type
```

Note both spellings work: `pod` **and** `pod_name`, `container` **and** `container_name`,
`node` **and** `host`, `instance`. Severity is **`level`** here — not the query tools'
`type`.

`service` and `env_type` were accepted only recently (KUBE-2638). The logs catalog had
offered both in the Group By dropdown since it existed while the engine rejected them, so
picking either failed rule creation. If you meet an install that still refuses them, it
predates that fix — group by `workload` instead.

**Logs filter keys** = the 19 above **plus** `env`, `node_name`, and **`body`**.

> [!NOTE]
> **`body` is a filter key, not a dimension.** a `query` of `body:timeout` is
> accepted; `body` as a **group-by or value field is still rejected**, deliberately —
> grouping by the message text yields one series per distinct line, and there is nothing to
> aggregate. `body_length` is the numeric field, and a different one.
>
> Two things follow from how it is stored. A body filter **forces the raw table** (no
> rollup has the column), so it costs a full scan per evaluation — worth saying out loud
> before putting one on a 24h window in a busy tenant. And a bare `ILIKE` on `body` is
> rewritten to **token search**, because in SQL it is an exact match and matched no real
> log line. Token search is case-insensitive and splits on non-alphanumerics, so
> `hasAnyTokens` "false positives" are inherent to the index, not a defect — expect them,
> and do not report them as alerting bugs.
>
> The query tools' `pattern` group-by is not on these lists either. A rule cannot group by
> message pattern, and `pattern` is rejected in a rule's `query` too. Filter on `body`.

### Traces — group-by and value fields (40, exact)

The 28 catalog labels:

```
status  protocol  source  role  status_code  namespace  method
workload  container  region  app_version  resource  server  client
server_namespace  client_namespace  node  operation_name
partner_cluster  customer_identifier  duration  duration_quantile
duration_avg  pod  instance  cluster  return_code  app_service
```

…**plus 12 storage names**, which is what the webapp actually persists for a trace
group-by:

```
container_name  pod_name  node_name  kind  subtype  protocol_type
clustered_resource  perspective_namespace  perspective_workload
env_type  app_db  issue_reason
```

Group-by used to accept only the first list, so 12 of the 27 groupable trace fields the UI
offered were rejected on save — KUBE-2638 again, and the reason `issue_reason` is now
accepted where older notes say it is not.

**Trace filter keys** = the 40 above **plus** `is_external`, `app_name`,
`partner_namespace`, `partner_workload`.

So for traces, **both** the catalog name and the storage name work, as a filter key *and*
as a group-by (`status_code` and `return_code`, `resource` and `clustered_resource`,
`method` and `subtype`).

> [!WARNING]
> **`service` is NOT accepted for traces — use `app_service`.** The query tools' preferred
> label does not exist in the trace side of the alert engine, and the rejection message
> says so. (Logs are the opposite: `service` *is* accepted there.) For logs, `node_name` is
> filter-only — as a dimension the column is called `host`.

Fields marked `is_attribute: true` skip validation entirely, as do filter keys that are
empty, `advanced_query` (legacy import format), or `@`-prefixed.

### What happens on a bad field name

**At import**, the rule is rejected with a 400 and a per-field message:

```
query A (traces): group-by field "issue_reason" is not accepted by the alert engine
and would freeze the rule — not supported by the alert engine
```

That guard exists because of the **evaluation-time** behaviour it prevents: a name the
engine can't resolve errors on *every* evaluation, and the engine then **holds the rule's
current state**. A new rule silently never fires; a rule already firing **freezes — it
never resolves, and editing its threshold has no effect**, because the query errors before
the threshold is checked.

The import-time allow-lists are a hand-maintained mirror of the engine's, with no automated
drift check — so treat a rule that validates but never fires as possibly hitting this, and
verify on the condition chart.

## Traps That Silently Change Your Rule

| Trap | Consequence |
|---|---|
| A `groupBy` entry missing `field`, `type`, or `is_attribute` | **The entire `groupBy` is emptied** — the rule fires as one global series instead of per-label |
| `value_operation` numeric (e.g. `p95`) with missing/bad `fields` | Silently degrades to **`row_count`** — a latency rule becomes a count rule |
| `fields[].type` not literally `"float"` for numeric ops | Same degradation |
| `unit: "ns"` / `"percent"` / `"short"` | Not valid values — silently becomes `auto`. Use `nanoseconds`, `percentage`, `number` |
| `frequency_type: "always"` alone | Silently downgrades to `at_least_once` — you must also send `threshold_frequency: "always"` |
| `notification_channel_ids: []` on a single-rule import | The editor requires ≥ 1 channel; the user **cannot click Create** |
| A hand-written `unified_filter` block on a logs/traces query (legacy import format) | **Never read on import** — silently discarded. Filter with `kql`. RUM queries are the opposite: `unified_filter` is the only filter they read |
| `advanced_query` alongside other `raw_filters` keys (legacy import format) | `advanced_query` is **exclusive**; every other filter key is dropped. Filter with `kql` |
| A `label` key on a `query_config` entry | Ignored — labels bind **positionally** (index 0 → `A`, 1 → `B`). The one use of `label` is a RUM query, where import matches its `unified_filter` by it |
| `send_resolved: false` on a rule routed to `pagerduty` / `jsm` / `datadog_oncall` | **Refused with a warning.** The resolved payload is what CLOSES the incident there, so suppressing it would leave it open forever |
| Re-creating a deleted rule with the same name to "restore" it | Deletes are soft — the old rule keeps its history and stays deleted. You get a **new** rule with no past events |
| Cross-query composite with `join_by` missing or `null` in import JSON | Refused by a bulk import's dry-run; the editor will not save it. Webapps before #2530 turn it into `[]` ("every query ungrouped") without refusing it, and grouped queries are then all left out, so the rule never fires. Always write it |
| `condition_expression.children` in import JSON | Kept by a bulk (array) import; flattened to one level by the editor, which covers a single-rule import, any later UI edit, and every import before #2530. See import-json.md, "Which import path" |

Always tell the user to confirm the values on the import editor's **condition chart** before
clicking Create.

## Notification Behaviour

How often a firing rule actually pages someone is governed mostly by the
**channel**, not the rule.

| Setting | Lives on | What it does |
|---|---|---|
| `group_interval` | channel | How soon Alertmanager reconsiders a group whose **contents changed**. The default is short, and a grouped rule's contents change constantly as series come and go — this, not `repeat_interval`, is usually the answer to "why does this notify on nearly every evaluation?" |
| `repeat_interval` | channel | How often an **unchanged** firing group re-notifies. Only gets a say once `group_interval` has stopped firing. Hours is normal. |
| `send_resolved` | channel | Whether the channel announces recoveries at all. |
| `send_resolved` | **rule** | Per-rule override of the channel's setting. Omit to inherit — which is what every rule did before this existed. |

`group_wait` and `group_by` are deliberately not exposed. Setting them wrongly
means you stop being alerted, rather than being alerted less.

### `send_resolved: false` on a rule

For an informational rule that should fire and say nothing on recovery — "a new
ledger appeared", "a deploy started" — without giving it its own channel. See
the Traps table for where it is refused.

### `send_count` is not a notification count

It increments once per evaluation that actually **sends**, so it is roughly
firing-duration ÷ `evaluation_interval`. A two-day alert on a 1m rule reads
~3000. Never report it as "this paged someone 3000 times" — the number of times
a human was actually notified is bounded by the channel's cadence above.

Two things stop it being a clean duration measure either:

- **An acknowledged evaluation does not count.** The suppression check returns
  before the send, and the upsert that increments the counter is part of the
  send — so the number stalls for as long as someone holds the ack.
- **It is not per-episode.** The row is keyed by fingerprint, and a re-fire
  resets `starts_at` but adds to `send_count`. A series that has opened and
  closed five times carries the sum of all five.

### Acknowledging

Acknowledge stops notifications for that one firing instance and the alert
**stays in Firing Now** — it says "I am on it", not "this is over".
Unacknowledging expires the silence.

It suppresses through **two** independent mechanisms, and only one of them has a
deadline: an Alertmanager silence capped at 7 days, and an engine-side check that
skips the send outright while the database `acknowledged` flag is set. **That
flag never expires.**

So do not tell anyone paging resumes by itself after a week. It resumes when the
series resolves, flaps, or someone unacknowledges — the upsert on the next real
firing clears `acknowledged` along with the rest of the finished episode.

## Trace latency thresholds are in nanoseconds

The alert engine reads trace `duration` in **nanoseconds**, including the rollup
percentiles.

| User says | `threshold_value` |
|---|---|
| 100ms | `100000000` |
| 250ms | `250000000` |
| 500ms | `500000000` |
| 1s | `1000000000` |

`ns = ms × 1_000_000`. Set `"unit": "nanoseconds"`.

The same holds for a composite condition's `value` and for `warning_threshold_value`. A
condition's own `unit` (`"ms"`) only changes how the editor *displays* the stored
nanoseconds — it never converts.

> [!NOTE]
> This differs from the **query** tools, where trace latency is `duration_ms`, in
> **milliseconds**. Alert and import JSON still name the stored field `duration`, in
> nanoseconds. Alerts: nanoseconds. Queries: milliseconds. See
> [kubesense-traces](../kubesense-traces/SKILL.md).
>
> **`create-alert` rejects `duration_ms` as an operand or a group-by field.** Use `duration`
> there, with `threshold_value` in nanoseconds (500 ms = `500000000`). `duration_ms` is fine
> inside an alert's `query`, where it is read in milliseconds (`duration_ms>500`).
>
> The product's own `type-tracing` starter template uses `threshold: 500` with a description
> saying "ms" — that is 500 *nanoseconds*. Don't copy it.

## RUM Rules

A rule can count or measure one RUM event type: `selectedMode: "rum"` plus `rumEventType`
(`session`, `view`, `action`, `error`, `resource` or `long_task`) and an application type
(`browser` or `mobile`). `create-alert` takes the wire name `application_type`; stored and
import JSON uses `rumApplicationType`. The rules for it are in
[kubesense-rum](../kubesense-rum/SKILL.md). The engine evaluates it
with the RUM explorer's own field and filter code, so a rule reads exactly what a RUM chart
with the same query shows.

**Create one rule with `create-alert`**, passing the event type as the signal — the same
`rum_*` names `get-fields`, `analyze-telemetry` and `search-rum` take. Call `get-fields` with
that signal first: each event type has its own fields.

```json
{
  "signal": "rum_view",
  "application_type": "browser",
  "name": "Checkout LCP p75 high",
  "query": "app_name:shop view_name:\"/checkout\"",
  "value_operation": "p75",
  "fields": [ { "field": "lcp" } ],
  "group_by_fields": [ { "field": "app_name" } ],
  "threshold_operator": "greater_than",
  "threshold_value": 2500000000,
  "notification_channels": [1]
}
```

- **One field per aggregation.** Every `value_operation` except `row_count` takes exactly
  one field; `p75` over `lcp` and `fcp` is refused.
- **One event type per rule.** Every query of the rule — formulas included — reads the
  event type its signal names, so errors ÷ views is not one rule.
- **Refusals are the save's own.** The tool builds the query; which fields the event type
  can measure, group or filter on is decided by the same check the API runs before it
  stores the rule, and its message comes back verbatim (`LIKE is not supported on view_id;
  use = or IN`, `lcp is not a field of error`, `cannot group by session_id`). Fix what it
  names rather than retrying.
- **`query` is KQL, the same text `search-rum` takes**, with one limit: an attribute takes exact
  values only (`@plan:pro`, `@plan:(pro OR team)`, `@plan:*`). Patterns, `~` and comparisons on
  an attribute are refused.
- The rule is stored with the compiled filter and no `raw_filters`; the editor shows that
  filter as text and keeps it as stored when the rule is opened and saved.

**Or build it as import JSON** ([references/import-json.md](./references/import-json.md#rum-query))
or over the REST API — for several rules, a migration, or JSON the user wants to review.
Run `validate-alert-json` on it: it checks the event type, measure, group-by and filter
exactly as the import will.

What differs from logs and traces:

- **Field names are the RUM catalog's** — the names `search-rum` and `analyze-telemetry` take
  (see [kubesense-rum](../kubesense-rum/SKILL.md)), not the alert engine's log/trace lists.
  A field must exist on the rule's event type: `lcp` on an `error` rule is refused at save.
- **The filter is `unified_filter`, not `raw_filters` and not `kql`.** A RUM query that
  carries `kql` is refused: alert KQL is for logs and traces only. The engine reads only the compiled
  filter for RUM; `raw_filters` is just what the editor shows. Give each query its `label`
  (`"A"`), which import uses to attach the filter.
- **Every filter must apply.** A condition with no operator, a value-taking operator with no
  value, `STARTS_WITH`, or a field the event type lacks is refused at save rather than
  silently dropped.
- **Durations are nanoseconds.** Measure the base field (`p75` of `lcp`), and write the
  threshold in nanoseconds: 2.5 s = `2500000000`, `"unit": "nanoseconds"`. The `_ms` / `_s`
  twins (`lcp_ms`, `duration_s`) are filter-only — they can't be measured or grouped.
- **Lists are filter-only.** A session's `service` (and other list columns) can be filtered,
  never grouped or measured.
- **`min` / `max` over an empty window are no data**, not 0.

Not available on RUM rules yet: log samples / `include_samples`, a RUM data link
placeholder, and an evaluation delay for late-arriving browser batches — prefer windows of
5 minutes or more.

> [!NOTE]
> RUM data is sparse for a small app or a quiet hour. For a `less_than` rule (e.g. "fewer
> than 10 sessions", "min CLS below…") set `no_data_state: "previous"`, so an empty window
> holds the current state instead of being judged against the threshold. For a "too many
> errors" rule keep `normal`.

## Synthetics Rules

Every synthetics monitor already owns a managed rule, **[Synthetics] &lt;monitor&gt;**, that
fires while it is down or has no data (plus SSL-expiry rules for SSL monitors). Those are
changed through the monitor, never the alert editor — don't write a duplicate.

For anything **across** monitors — failures per location, p95 run time per service, more than
N monitors of a team down — write an ordinary **metrics** rule over the series synthetics
exports. Labels on all of them: `monitor_id`, `monitor_name`, `check_type`, `location`, and
the monitor tags copied as `label_service`, `label_env`, `label_team`.

| Series | What it is |
|---|---|
| `kubesense_synthetics_monitor_status` | gauge: 0 up, 1 degraded, 2 down, 3 no data |
| `kubesense_synthetics_runs_total` | counter of runs, labels `status` (`success`/`failure`) and `failure_code` |
| `kubesense_synthetics_run_duration_seconds` | histogram of run time (`_bucket`, `_sum`, `_count`) |
| `kubesense_synthetics_phase_duration_seconds` | `_sum`/`_count` per `phase` (`dns`, `connect`, `tls`, `ttfb`) |
| `kubesense_synthetics_step_duration_seconds` | `_sum`/`_count` per `step` of a browser or multistep check |
| `kubesense_synthetics_ssl_cert_expiry_days` | days until the certificate expires |

```promql
# Failed runs per location for the checkout service's monitors (threshold: > 3)
sum by (location) (increase(kubesense_synthetics_runs_total{status="failure", label_service="checkout"}[5m]))

# p95 run time per monitor, in seconds (threshold: > 2)
histogram_quantile(0.95, sum by (monitor_name, le) (rate(kubesense_synthetics_run_duration_seconds_bucket[10m])))

# Monitors of the payments team that are down (threshold: >= 2)
count(max by (monitor_id) (kubesense_synthetics_monitor_status{label_team="payments"}) >= 2)
```

Use `no_data_state: "normal"` on the counter rules — a window with no failures has no
`status="failure"` series at all. Per-run detail (HTTP status code, run attributes, error
text, other monitor labels) is not in these series and cannot be alerted on.

## Query Usage Rules

The queries KubeSense itself runs against ClickHouse — the numbers on the TCO pages — are
published to the metrics store as per-minute series, so an ordinary **metrics** rule can
watch who queries how much, how slowly, and how much data they read.

| Series | What it is |
|---|---|
| `kubesense_query_count` | queries in the minute |
| `kubesense_query_failed_count` | of those, the ones that failed |
| `kubesense_query_duration_ms_sum` / `_max` | total and longest query time in the minute, ms |
| `kubesense_query_duration_ms_bucket` | histogram of query time, `le` in ms (100 … 60000, `+Inf` = the count) |
| `kubesense_query_read_bytes` / `_read_rows` | data the minute's queries read |

Labels: `email`, `role`, `module` (`logs`, `traces`, `alerts`, …), `origin` (`ui`, `api`,
`mcp`, or the rule-engine's `alert` / `slo` / `workflow`) and `feature` (the page or MCP tool;
the rule name for an alert's queries). A label with no value is left out — the rule-engine's
own queries carry no `email`.

**Each sample is that minute's total, not a counter.** Sum windows with `sum_over_time`;
never `rate()` or `increase()` them.

```promql
# More than 500 queries in an hour by one user (threshold: > 500)
sum by (email) (sum_over_time(kubesense_query_count[1h]))

# p95 query time per user over 15 minutes, in ms (threshold: > 5000)
histogram_quantile(0.95, sum by (le, email) (sum_over_time(kubesense_query_duration_ms_bucket[15m])))

# GB read through the API or MCP in an hour (threshold: > 500)
sum by (email) (sum_over_time(kubesense_query_read_bytes{origin=~"api|mcp"}[1h])) / 1e9

# Failed queries per module (threshold: > 20)
sum by (module) (sum_over_time(kubesense_query_failed_count[15m]))
```

Samples land a harvest interval (5 minutes by default) plus a minute behind real time, so
keep windows at 15m or more and the evaluation interval at 5m or more. A minute with no
queries has no sample — use `no_data_state: "normal"`. The series exist only where TCO
is enabled with a metrics store (`TCO_PUBLISH_METRICS=false` turns them off), and only from
the API release that added them; check with `get-available-metrics` (`kubesense_query`).
`kubesense_tco_publish_cursor` is bookkeeping — never alert on it.

## Text and Pattern Filters

Filter body text in the same `query` as everything else (`kql` in import JSON). One phrase
is `body:timeout`; an OR across phrases, or body text mixed with another field, is one text:

```
body:(timeout OR "connection refused") namespace:prod
```

Read the note under the logs field list for what a `body` filter costs. For a status-code
class or any other wildcard, use the form that the field's `forms` column from `get-fields`
lists. A filter that fails to bind is **silent** in the legacy format (the rule matches
*everything*); a KQL text that does not compile is refused instead, so a saved rule always
has the filter you sent. Check the rule with `get-alert-details`, whose `kql` shows what was
stored.

## Placeholders in a Name or Description

`{{...}}` in a rule's name or description is expanded **per firing series**, so one rule
produces one differently-titled alert per group. There are two namespaces.

**The rule's own labels** — its group-by keys and any `labels` it carries. Resolution runs
in this order, per placeholder:

1. **The label key itself.** An exact match always wins.
2. **The UI-label alias**, and only when that column is in *this* alert's labels. 16 fields
   are shown in the Group By dropdown under one name and stored under another:

   ```
   service→app_service   domain→cluster        resource→clustered_resource
   container→container_name  node→host         instance→pod_name
   type→level            status_code→return_code  method→subtype
   protocol→protocol_type  role→kind           reason→issue_reason
   primary_workload→perspective_workload   primary_namespace→perspective_namespace
   associate_workload→partner_workload     associate_namespace→partner_namespace
   ```

   Rule 1 is what keeps this unambiguous: `service` is the UI label for both logs' own
   `service` and traces' `app_service`, and each rule resolves against its own column.
   An alias never *invents* a value — group by neither and `{{domain}}` stays literal, so a
   typo stays visible instead of silently rendering empty.
3. **The same name as an attribute.** Group by the attribute `topic` and `{{topic}}`
   resolves it, even though the stored key is `@topic`.

`{{@topic}}` is also writable, and it is the form to reach for when a plain label of the
same name exists: with both `topic` and `@topic` present, `{{topic}}` gives you the column
(rule 1) and only `{{@topic}}` gives you the attribute. Group-by keys that were
disambiguated carry their suffix into the placeholder too — `{{status:float}}` and
`{{status#0}}` for the same attribute grouped twice by type or by position.

**The alert's own facts**, under a reserved `Alert.` prefix:

```
{{Alert.status}}  {{Alert.value}}  {{Alert.threshold}}  {{Alert.thresholdOperator}}
{{Alert.severity}}  {{Alert.timeWindow}}  {{Alert.frequency}}
{{Alert.startedAt}}  {{Alert.startsAt}}  {{Alert.endsAt}}
{{Alert.evaluatedFrom}}  {{Alert.evaluatedTo}}
```

- The prefix is **not** optional and is not decoration. Bare `{{status}}` resolves the
  rule's *label* `status` first, so on a rule grouped by an attribute called `status` it
  printed "firing" instead of the value. The namespace removes the collision — no group-by
  can produce a key beginning `Alert.`.
- `{{Alert.status}}` renders `firing`, `resolved` or `no_data` — lowercase tokens, not
  display text.
- **`startedAt`/`endsAt` bound the episode; `evaluatedFrom`/`evaluatedTo` bound the query
  window.** A rule firing for three hours on a 5m window has a three-hour episode and a
  five-minute window, so a "show me what fired this" link built from the episode shows
  three hours of data to explain five minutes of it. Build links from `evaluated*`.
- **A missing reading renders `no_value`.** `{{Alert.value}}` on a series that measured
  nothing is the one fact that gets a token rather than staying literal, because authors
  put it in the alert *name* and a literal `{{Alert.value}}` would ship to Slack. It is
  deliberately not `0.00`, which is a legitimate measurement.
- **A missing time stays literal.** `{{Alert.endsAt}}` on a firing alert renders as itself,
  not `0001-01-01` — same for `evaluatedFrom`/`evaluatedTo` when the window is unknown.

**Placeholders that cannot resolve are caught at authoring time.** `create-alert` refuses a
name or description with a `{{placeholder}}` the rule does not group by, label or define, and
`validate-alert-json` warns about it. Rules with a metrics (PromQL) query pass unchecked, as
their labels are only known at fire time. In `list-alerts`, `list-active-alerts` and `get-alert-history`, a `# note: ...`
line right after the `# total_count=<N>` header, saying summaries contain unrendered
`{{...}}`, means the rule referenced a label it does not group by: the text shown is what was
sent, not a data bug. The note is its own line, not a `note=` token in the header.
`list-active-alerts` checks the `summary` column only: `rule_name` is the raw template and
always carries `{{...}}`, so it never triggers the note.

## Maintenance Windows

Scheduled downtime, Datadog-style: a window mutes alert **notifications** for a scope over
a period — and, on any deployment carrying alert_rule_engine#71, the matching **workflow
triggers** with them, both the firing and the resolve side. Telemetry still arrives, rules
still evaluate, alerts still fire and resolve, history still records, SLO budgets still
burn.

That matters when reading: a muted alert looks completely normal in `list-active-alerts`
and `get-alert-history`. If the user asks why a firing alert paged nobody, a window is a
candidate answer, and **no MCP tool exposes one** — say that and point at Alerts →
Maintenance Windows rather than guessing from the alert's own data.

- Scope is rule ids and/or **label matchers**, with Alertmanager's semantics: anchored
  regex, and an absent label reading as empty.
- An empty scope mutes **nothing** unless `scope_all` is set explicitly — a blank form
  cannot black out the estate.
- Schedules are one-off, daily or weekly, stored as a wall-clock time plus an IANA zone, so
  "01:00 nightly" stays 01:00 across a DST change.
- Suppression is an Alertmanager **silence**, not the engine going quiet. Going quiet would
  trip `resolve_timeout` and page a false all-clear.

## Import JSON

For the complete top-level schema, `query_config` shapes, every enum, bulk import, and
verified working examples for metrics/logs/traces/formula/composite rules, read
**[references/import-json.md](./references/import-json.md)**.

The essentials:

- Flat fields (`threshold_operator`, `threshold_value`) and **plain duration strings**
  (`"5m"`, not `*_prometheus_format`) — including `breach_counting_window`, which is the
  name **import reads**; `breach_counting_window_prometheus_format` is what the POST body
  and the export carry. Send **both**, and never omit them: the `_prometheus_format` name
  on its own is ignored and the rule silently gets **5 minutes**. It applies to `always`
  as well as `more_than_once`.
- One rule → a single JSON **object**. Multiple rules → **one JSON array**, which
  bulk-imports with a dry-run review. Never emit separate per-rule snippets.
- `enabled` and `query_type` are **ignored** on import — the server hardcodes enabled and
  derives the type from the first query's `selectedMode`.
- Applied via **Alerts → Alert Rules → Import JSON** → review → Create. Nothing is written
  until the user confirms.

Never claim an alert was created via the import path — the user imports and confirms it.

## Discovery First

Never invent a metric name, field, or channel id.

| You need | Call |
|---|---|
| A metric name | `get-available-metrics` → `get-metric-labels` |
| Log/trace field names and values | `get-fields` |
| Channel ids | `list-notification-channels` |
| Your own username | `get-current-user` |

For an unfamiliar rule shape, ask the user to **Export a similar existing rule** and modify
it — that guarantees the `query_config` shape is valid.

Without MCP you may still generate logs/traces rules from the allow-lists above (they are
canonical, not guesses), but you may **not** invent PromQL metric names — those are
cluster-specific. Ask the user, or have them export a reference rule.

## Rules

1. Discover every metric, field, and channel id before emitting a rule.
2. Use the **alert engine's** field lists, not the query tools' catalog labels. `level` not
   `type`; `app_service` not `service` **for traces**. `body` filters, but never groups.
3. `list-notification-channels` first. Never invent an id; `[]` blocks a single-rule import.
4. Trace latency thresholds in **nanoseconds**, `unit: "nanoseconds"`.
5. Emit all three keys on every `groupBy` entry, or grouping is silently dropped.
6. Numeric `value_operation` needs `fields` with `type: "float"`, or it degrades to
   `row_count`.
7. `unit` must be a real formatter value — `nanoseconds`, `milliseconds`, `percentage`,
   `bytes`, `CPU`, `number`, `raw`.
8. Every logs/traces filter, text and class filters included, is KQL: `query` in
   `create-alert`, `kql` in import JSON. Never `raw_filters`, `advanced_query` or
   `unified_filter`. RUM is the
   exception: it takes no `kql`, and its filter is `unified_filter` only (see
   [RUM Rules](#rum-rules)).
9. Query labels are **positional**; `metric_query_label` names the thresholded query
   (single → `A`; formula → the formula's label).
10. One rule → object; multiple → **one array**. One code block either way.
11. `no_data_state: "firing"` only when a metric *disappearing* is the incident (a
    gauge/heartbeat). Never for a count/rate/change rule — a healthy window returns an empty
    result, not 0, so `firing` misfires at value 0. Use `normal`.
12. `more_than_once` needs `breaches_count` (≥ 2); `always` needs `threshold_frequency` set
    too. **All three** frequencies read `breach_counting_window` — breaches counted over it
    for `more_than_once`, condition held across it for `always`, resolution checked over it
    for `at_least_once`. The engine falls back to `time_window` without one, but an import
    never gets that far: the editor defaults the empty field to **5 minutes**. Send it.
13. `{{field}}` placeholders in `name` resolve per firing series against a group-by key or
    a rule label, e.g. group by `workload` → `"High latency {{workload}}"`. One that
    matches nothing stays **literal**, so `create-alert` now **rejects** a name or
    description holding one, and `validate-alert-json` reports it as an
    `unresolved_placeholder` warning (the rule is still `valid=true`). Fix it, using the
    "did you mean" spelling when it gives one. The alert's own facts
    need the `Alert.` prefix — `{{Alert.value}}`, not `{{value}}`.
14. Preview with `validate-alert-json`, tell the user to review the condition chart before
    creating, and never claim a rule was created unless `create-alert` actually returned an id.
15. AND/OR conditions and warning levels are **off by default** — check the capabilities
    endpoint or expect a refusal naming the switch, and fall back. A cross-query composite
    always states `join_by`, aggregates every query to exactly those labels, and never
    uses a formula as an operand. Condition values are native units.
