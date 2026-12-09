---
name: kubesense-infra
description: Use when the user asks what is running in their KubeSense-monitored clusters (clusters, nodes, pods, workloads), why a pod is restarting, OOMKilled, CrashLooping, failing probes or stuck Pending, what is broken at the Kubernetes layer, or what changed recently (deploys, scaling) — including right after an alert fires.
metadata:
  version: "2.1.0"
  author: kubesense
  repository: https://github.com/kubesense-ai/kubesense-mcp-skills
  tags: kubesense,kubernetes,inventory,topology,pods,nodes,workloads,issues,oomkill,crashloop,changes,deploys
---

# KubeSense Infrastructure & Inventory

Telemetry tells you a service is unhealthy. These tools tell you **what exists**,
**what is failing at the Kubernetes layer**, and **what changed** — the context that
turns a symptom into a cause.

Requires the KubeSense MCP server. See **[kubesense-mcp](../kubesense-mcp/SKILL.md)**
for connection and auth.

## Routing — Read This First

| The user is asking… | Call | Not |
|---|---|---|
| "which clusters / what cluster names can I use?" | `list-clusters` | guessing a cluster name — the query tools' `clusters` filter is free-text with **no validation**, so a typo silently returns nothing (the inventory tools error and list the valid ones) |
| "what's running / how many pods / pod inventory" | `list-pods` | `search-logs` — logs only show pods that logged |
| "why is this pod restarting / crashlooping / OOMKilled" | `get-infra-issues` | `list-pods` (gives the restart *count*, not the *reason*) |
| "what changed / did someone deploy / why did it break at 14:00" | `get-recent-changes` | anything else — **check this first**, it is the cheapest root cause |
| "what's broken across the estate" | `list-issues` (platform's own detection) | re-deriving issues from raw traces |
| "node pressure / eviction / scheduling failures" | `list-nodes`, then `get-node-detail` | `analyze-metrics` (use it to confirm, not to discover) |
| "what calls X / what does X depend on / blast radius" | `get-service-map` | `analyze-traces` (approximates edges, 100-group cap) or `list-issues` (only edges that already failed) |
| "service health: RPS, p95, error rate per app" | `list-workloads` | `analyze-traces` (right answer for arbitrary slicing, overkill for a health sweep) |
| "container exit code / last state / restart reason" | `get-pod-detail` | `list-pods` |
| "show me a host map / a heat map of my hosts and pods" (something to keep, not an answer now) | a `hostMap` dashboard panel, see **kubesense-dashboards** `references/host-map.md` | a table of `list-nodes` output |

**Discovery order.** `list-clusters` → `list-workloads` / `list-pods` → `get-*-detail`.
Names flow forward: never type a cluster, namespace, workload, or pod name you have
not read out of a previous call.

## Tools

| Tool | Purpose | Required args |
|---|---|---|
| `list-clusters` | Clusters this deployment monitors | — |
| `list-nodes` | Nodes with CPU/mem/disk pressure and readiness | — |
| `get-node-detail` | One node: conditions, taints, addresses, capacity | `name` |
| `list-pods` | Pods with phase, restarts, usage | — |
| `get-pod-detail` | One pod: container statuses, exit codes, last state, QoS, recent events | `name`, `namespace`, `cluster`, or `uid` alone |
| `list-workloads` | Workloads with golden signals (RPS, p95, error rate) | — |
| `get-workload-detail` | One workload: replicas, 4xx/5xx counts, RPS | `workload`, `namespace` |
| `list-issues` | Problems KubeSense already detected | — |
| `get-infra-issues` | K8s-layer failures: OOM, crashes, probes, scheduling, image pull | — |
| `get-recent-changes` | Image updates (deploys) and replica scaling | — |

Every tool defaults to **the last 1 hour** and **all accessible clusters**. Pass
`from_time`/`to_time` (RFC3339) to widen; pass `clusters` (or one `cluster`) to narrow. An unknown
cluster is an error that lists the valid ones. A service account bound to clusters gets an
error listing its own for any other cluster.

Lists return `returned=<n> truncated=<bool>` in the header. Page size is capped at 200;
`truncated=true` means pass `page` + 1. An unknown `sort_by` or `sort_direction` is refused
with the accepted values. A node or workload name that exists in several clusters is an
error listing them: pass `cluster`.

`list-pods`, `list-nodes`, `list-workloads` and `list-issues` also take an optional KQL
`query`, ANDed with the other arguments:

| Tool | Fields in `query` | Example |
|---|---|---|
| `list-pods` | `name`, `namespace`, `cluster`, `status`, `node`, `workload` | `namespace:production status:Running -node:node-1` |
| `list-nodes` | `name`, `cluster`, `status` (`Ready` or `"Not Ready"`) | `cluster:prod status:"Not Ready"` |
| `list-workloads` | `kind`, `namespace`, `source`, `workload` | `namespace:payments kind:(Deployment OR StatefulSet)` |
| `list-issues` | `cluster`, `perspective_namespace`, `perspective_workload`, `protocol_type`, `status_code`, `source` | `perspective_namespace:payments status_code:(500 OR 503)` |

On these lists, `field:value`, `field:(a OR b)` and `-field:value` work. Wildcards,
comparisons, `@attributes` and an OR across two different fields are refused. A field named
both in `query` and in its own argument (`namespace`, `status`, `kind`) is refused, so pick one.
`cluster:a` in `query` narrows within `clusters`; it cannot reach a cluster `clusters` leaves out.

## list-clusters

Call this first when you need a cluster name. It is the *only* discovery for the
`clusters` filter that every other tool accepts.

```json
{ "search": "prod" }
```

Returns TSV: `name`, `source`, `env_type`, `updated_at`.

## Nodes

```json
{ "clusters": ["prod-us"], "sort_by": "memory_usage_percent", "sort_direction": "DESC" }
```

`sort_by` takes `cpu_usage_percent`, `memory_usage_percent`, `disk_usage_percent` (the older
`*_precent` spelling still works), or `name`, `cluster`, `ready`, `kubelet_version`,
`instance_type`, `creation_timestamp`. An unknown value is refused with the full list; so is
`running_pods`, which is an output column only.

Output: `name`, `cluster`, `ready`, `running_pods`, `cpu_usage_percent`,
`memory_usage_percent`, `disk_usage_percent`, `kubelet_version`, `instance_type`,
`uid`, `creation_timestamp`.

`get-node-detail` takes `name` (required) and optional `cluster` for a name present in several
clusters (without it, such a name is an error listing them). It returns conditions, addresses, labels, taints,
and capacity/usage as a record with `## conditions` / `## addresses` sub-tables.

## Pods

```json
{ "namespace": "production", "status": "Pending", "sort_by": "memory_usage", "sort_direction": "DESC" }
```

- `status` filters on pod **phase**: `Running`, `Pending`, `Failed`, `Succeeded`, `Unknown`.
- `sort_by` accepts `memory_usage`, `cpu_usage`, `restarts`, `name`, `namespace`, `status`,
  `node`, `owner`, `workload`, `cluster` and `creation_time`, among others; an unknown value
  is refused with the full list.

Output: `name`, `uid`, `namespace`, `cluster`, `status`, `owner_kind`, `owner`, `node`,
`restarts`, `cpu_usage`, `memory_usage`, `creation_time`, `ready_containers` (`2/3`),
`last_termination_reason` (for example `OOMKilled`; blank when none), `cpu_limit`,
`memory_limit` and the usage as a percent of each limit (blank without a limit).

`get-pod-detail` takes `name` + `namespace` + `cluster` together, or the `uid` that
`list-pods` prints, alone. It is the tool that answers *why* a pod restarted: container
statuses carry the restart reason, exit code and last terminated state, and an `events`
section lists the pod's recent Kubernetes events (last hour unless `from_time`/`to_time`
say otherwise; `events=false` leaves them out).

## Workloads

The application-level view — one row per Deployment/StatefulSet/DaemonSet with its
golden signals already joined from traces.

```json
{ "namespace": "production", "kind": "Deployment", "sort_by": "error_rate", "sort_direction": "DESC" }
```

`sort_by` accepts `rps`, `p95`, `errors`, `error_rate`, `success_rate`, `requests`,
`external_calls`, `issue_count`, `ready`, `name`, `namespace`, `cluster`, `kind`, `age`.
`desired` and `restarts` cannot be sorted on: use `list-pods` with `sort_by=restarts`.

Output: `name`, `namespace`, `cluster`, `kind`, `ready`, `desired`, `restarts`, `rps`,
`p95` (nanoseconds), `p95_ms`, `error_rate`, `issue_count`, `service_protocols`. `desired`
and `restarts` are blank, never 0, when they could not be read.

Use this for a **health sweep** — it is one call for what would otherwise be an
`analyze-traces` per workload. Drop to `analyze-traces` when you need a slice the
summary doesn't have (by endpoint, by status code, by attribute).

## list-issues

KubeSense's own issue detection — errors, latency, and connectivity problems between
workloads. Prefer it over re-deriving problems from raw telemetry.

Output: `issue_id`, `kind`, `cluster`, `primary_workload`, `primary_namespace`,
`associate_workload`, `issue_reason`, `return_code`, `subtype`, `sum_issue_count`,
`max_last_seen`. The header is `returned=<N> truncated=<bool>`; `truncated=true` means
another page exists, so pass `page` + 1 before calling the list complete. Pages are
contiguous: `page` + 1 starts at the row after the last one shown, so no rows are skipped.

`limit` caps the rows returned. An `issue_description` column carries one sample message.
`associate_workload` is the *other* side of a connectivity issue — the dependency that
`primary_workload` failed to reach. For the full caller/callee graph around a workload, use
`get-service-map`; paste its `## call tree` verbatim in a fenced code block.

## get-infra-issues

Kubernetes-layer **failures**, from cluster events. This is the OOM / CrashLoop /
probe-failure tool.

```json
{ "namespace": "production", "workload": "checkout", "reason": "OOMKilling" }
```

For one object, pass `pod` (from `list-pods`) or `node` (from `list-nodes`) instead of
`workload`. Not both: an issue is about one object, so the call is refused.

Known `reason` values: `OOMKilling`, `BackOff`, `Unhealthy`, `FailedScheduling`,
`FailedMount`, `ImagePullBackOff`, `NodeNotReady`. **Omit `reason` to see all failure
modes** — narrow only once you know which one you're chasing.

Output: `reason`, `type`, `workload`, `object`, `namespace`, `exit_code` (crashes only),
`message`, `count`, `first_seen`, `last_seen`. Defaults to limit 50, max 200. The header is
`returned=<N> truncated=<bool>`: when `truncated=true`, more failures exist than the limit
returned, so raise `limit` or narrow `namespace` / `workload` before saying "that is all".

**Layer routing:** infra failures → this tool. Application errors and latency →
`analyze-traces` / `search-traces`. What changed → `get-recent-changes`.

## get-recent-changes

Image updates (deploys) and replica scaling, from cluster events. **Usually the first
thing to check in any investigation** — "what changed right before it broke" is the
cheapest hypothesis you will test.

```json
{ "namespace": "production", "workload": "checkout", "kind": "image_update" }
```

`kind` is `image_update` or `scaling`; omit for both, any other value is refused. Output: `kind`, `workload`,
`namespace`, `object`, `detail`, `when` — where `detail` reads like
`kubesense: dev-v1.2.1279 -> dev-v1.2.1280` or `replicas 1 -> 0`. Defaults to limit 50,
max 200. The header is `returned=<N> truncated=<bool>`; `truncated=true` means older
changes were cut off, so raise `limit` or narrow the window.

Scope with `namespace` + `workload`. Both are optional but strongly recommended — an
unscoped call across a busy cluster returns mostly noise.

## Investigation Pattern

Symptom → context → cause, cheapest signal first:

```
1. get-recent-changes    namespace+workload → did we just deploy or scale?
2. get-infra-issues      same scope        → is the platform killing it (OOM, probes, sched)?
3. list-pods / get-pod-detail               → restart counts, exit codes, last state
4. analyze-traces / search-logs              → application-level errors and latency
5. analyze-metrics                           → confirm resource pressure quantitatively
```

Steps 1–2 are two cheap calls that resolve a large share of incidents outright. Reach
for telemetry once they come back clean.

## Rules

1. **`list-clusters` before any `clusters` filter.** On the query tools the filter is
   unvalidated free text — a wrong name returns an empty result that looks exactly like "no data".
2. Names flow forward from list → detail calls. Never invent a pod, node, workload, or
   namespace name.
3. `get-pod-detail` requires `name` + `namespace` + `cluster` (or `uid` alone); `get-workload-detail`
   requires `workload` + `namespace`. Discover them with the matching `list-*` call.
4. An unknown `sort_by`, `sort_direction` or `kind` is refused: read the accepted values in the error.
5. Prefer `list-issues` / `get-infra-issues` over re-deriving problems from raw
   telemetry — the platform already did the detection.
6. Scope `get-recent-changes` and `get-infra-issues` with `namespace` + `workload`;
   unscoped calls are noisy.
7. Default window is 1 hour. If a result set looks empty, widen the window before
   concluding nothing happened.
