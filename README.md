# KubeSense Skills for AI Agents

KubeSense observability skills for Claude Code, Cursor, OpenCode, Codex CLI, Gemini CLI,
Windsurf, and other AI agents.

Skills are grouped by **telemetry surface** — one skill per thing you query, plus a hub
skill for the tool layer they share.

## Skills

| Skill | Description |
|---|---|
| **kubesense-skills** | Routing index — which skill answers which question |
| **kubesense-setup** | Connect the Claude Code plugin to your KubeSense host, and fix a connection that stopped working |
| **kubesense-mcp** | Tool layer — connection, auth, full tool inventory, the KQL filter / field-name contract |
| **kubesense-logs** | Search and aggregate logs |
| **kubesense-traces** | Spans, latency percentiles, error rates, distributed traces |
| **kubesense-metrics** | PromQL/MetricsQL over Kubernetes and infrastructure metrics |
| **kubesense-rum** | Real user monitoring: sessions, views, actions, errors, resources, long tasks |
| **kubesense-llm** | LLM observability: LLM traces and spans, tokens, cost, model latency |
| **kubesense-sql** | Raw ClickHouse SQL over logs and traces — joins, CTEs, window functions |
| **kubesense-spl** | SPL — the piped log query language, and its inverted field contract |
| **kubesense-infra** | Clusters, nodes, pods, workloads, infra failures, recent deploys |
| **kubesense-alerts** | List/investigate/create/edit alerts, generate import JSON, migrate Datadog monitors |
| **kubesense-dashboards** | Create or edit dashboards, or generate preset JSON to import |
| **kubesense-slo** | SLOs: error budgets, burn-rate alerting, Datadog SLO migration |
| **kubesense-log-pipelines** | List/read/test/create/edit log pipelines — ingestion-time parse, mask, drop, enrich |

## Install as a Claude Code plugin

In Claude Code the repo installs as one plugin: every skill below, the routing index, and
the KubeSense MCP server already wired up.

```
/plugin marketplace add kubesense-ai/kubesense-mcp-skills
/plugin install kubesense@kubesense
```

On Claude Code 2.1.275 or later the two steps can be one:

```
/plugin install kubesense --marketplace kubesense-ai/kubesense-mcp-skills
```

Every KubeSense customer has their own host, so the install asks for two values:

| Option | Value |
|---|---|
| **KubeSense MCP URL** | Your KubeSense host followed by `/mcp`, e.g. `https://kubesense.example.com/mcp` |
| **KubeSense API key** | An API key created in KubeSense. Masked on entry and kept in Claude Code's credential store |

Run `/reload-plugins`, then `/mcp` — `plugin:kubesense:kubesense` should show as connected.
Change either value later with `/plugin configure kubesense@kubesense`. Both survive plugin
updates.

**Updates.** Claude Code does not auto-update third-party marketplaces by default. Turn it
on once under `/plugin` → Marketplaces → `kubesense` → Enable auto-update, or update by
hand with `/plugin marketplace update kubesense` and `/plugin update kubesense@kubesense`.
The plugin has no `version`, so every commit to the default branch is an update.

**claude.ai and Cowork.** The URL and key prompt exists only in Claude Code. Elsewhere, add
KubeSense as a custom connector (your `/mcp` URL plus an `x-api-key` request header) and
install the skills separately; the host must be reachable from the public internet.

Do not also run `claude mcp add` (below) when you use the plugin — that registers the
server a second time.

## Install

### All skills

```bash
npx skills add kubesense-ai/kubesense-mcp-skills
```

You will be asked which agents to install to and whether to install **project** (current
directory) or **global** (home directory, available everywhere). Pick global if you want
the skills in every repo you work in.

### Individual skills

```bash
npx skills add kubesense-ai/kubesense-mcp-skills \
  --skill kubesense-mcp \
  --skill kubesense-logs \
  --skill kubesense-traces \
  --skill kubesense-metrics \
  --skill kubesense-rum \
  --skill kubesense-llm \
  --skill kubesense-sql \
  --skill kubesense-spl \
  --skill kubesense-infra \
  --skill kubesense-alerts \
  --skill kubesense-dashboards \
  --skill kubesense-slo \
  --skill kubesense-log-pipelines
```

Just the dashboard generator:

```bash
npx skills add kubesense-ai/kubesense-mcp-skills --skill kubesense-dashboards
```

### Verify

```bash
npx skills add kubesense-ai/kubesense-mcp-skills --list
```

Should report **15 skills**.

### Unattended installs

`-y` skips every prompt, and the scope it falls back to is **project**, not a smart
default — so `-y` alone always installs into the current directory. Pair it with `-g`
for a global install:

```bash
npx skills add kubesense-ai/kubesense-mcp-skills -g -y
```

Coding agents (Claude Code, Cursor, …) are detected and run non-interactively whether or
not you pass `-y`, so an agent installing on your behalf also lands project-scoped unless
it passes `-g`.

Other useful flags: `--copy` copies files instead of symlinking; `-a claude-code` targets
a specific agent.

## Connect the MCP Server

> Installed the [Claude Code plugin](#install-as-a-claude-code-plugin)? The server is already
> connected — skip this section.

Every skill except `kubesense-dashboards`, `kubesense-alerts` and `kubesense-slo` needs
the KubeSense MCP server — those three work offline for generating JSON, but need it to
validate, create, or discover real field names. `kubesense-slo` has no MCP tools of its
own and drives the REST API directly. It is served by kubeapi at **`/mcp`** over Streamable HTTP, outside the `/api`
group, and authenticates with the same credentials as the REST API.

**API key** (recommended for agents — does not expire):

```bash
claude mcp add --scope user --transport http kubesense \
  https://<your-kubesense-host>/mcp \
  --header "x-api-key: <your-api-key>"
```

**JWT access token** (expires; fine for short sessions):

```bash
claude mcp add --scope user --transport http kubesense \
  https://<your-kubesense-host>/mcp \
  --header "Authorization: Bearer <access-token>"
```

Verify with `GET /mcp_health`, then ask your agent to call `get-current-user` — it
returns the identity the session resolved to and needs no arguments.

Access is scoped by the same RBAC as the UI: `logs`, `traces`, `infrastructure`, `rum`, `llm`,
`alerts` and log pipelines (`log_rule_group`) modules are resolved per tool call. A permission error names the module.

## Which Skill Do I Want?

| Question | Skill |
|---|---|
| "show me errors in checkout" | kubesense-logs |
| "p99 latency by service", "which hop is slow" | kubesense-traces |
| "memory usage", "am I near the limit" | kubesense-metrics |
| "how slow is the checkout page", "which browsers crash", "sessions with errors" | kubesense-rum |
| "which LLM calls failed", "token usage by model", "what do LLM calls cost" | kubesense-llm |
| "what's running", "why is this pod restarting", "did we deploy" | kubesense-infra |
| "alert me when 5xx > 1%", "what's firing", "port this Datadog monitor" | kubesense-alerts |
| "build a dashboard for the payments service" | kubesense-dashboards |
| "are we meeting 99.9%", "error budget", "port our Datadog SLOs" | kubesense-slo |
| "mask card numbers in logs", "drop health-check logs", "parse nginx lines at ingestion", "edit the checkout log pipeline" | kubesense-log-pipelines |
| "this alert fired, what's wrong?" | kubesense-alerts, then kubesense-infra |

## Field Names: The One Thing To Know

Logs and traces queries take **catalog labels**, not storage column names. The server
rejects storage names at every input slot rather than silently returning nothing:

| Concept | Use | Not |
|---|---|---|
| log severity | `type` | `level` |
| pod | `instance` | `pod_name` |
| service identity | `service` | `app_service` |
| HTTP method | `method` | `subtype` |
| HTTP status | `status_code` | `return_code` |
| span role | `role` | `kind` |
| node | `node` | `host` |

Run `get-fields` with `signal: "logs"` or `"traces"` to get the authoritative list for your window — attribute
keys are window-scoped and differ between deployments.

RUM has six event types (`rum_session` … `rum_long_task`), each with its own field set, and every
RUM query names an application type (`browser` or `mobile`); see
[kubesense-rum](./kubesense-rum/SKILL.md).

The **alert engine accepts a different set** from the query engine. See
[kubesense-alerts](./kubesense-alerts/SKILL.md).

## Repository Layout

```
.claude-plugin/plugin.json        Claude Code plugin: URL + API key prompts, MCP server, skill list
.claude-plugin/marketplace.json   makes this repo a plugin marketplace
kubesense-skills/SKILL.md         umbrella index: which skill answers which question
kubesense-setup/SKILL.md          plugin connection setup and troubleshooting
kubesense-mcp/SKILL.md            hub: connection, tools, query contract
  references/field-catalog.md
  references/multi-query.md
kubesense-logs/SKILL.md
kubesense-traces/SKILL.md
kubesense-metrics/SKILL.md
  references/metric-catalog.md
kubesense-rum/SKILL.md
  references/field-catalog.md       hand-maintained; mirrors kubeapi rum_catalog.go
kubesense-llm/SKILL.md
kubesense-infra/SKILL.md
kubesense-alerts/SKILL.md
  references/import-json.md
  references/datadog-migration.md
kubesense-dashboards/SKILL.md
  references/panel-config.md
kubesense-slo/SKILL.md
  references/api-payloads.md
  references/datadog-migration.md
kubesense-log-pipelines/SKILL.md
  references/processors.md
drafts/                           not installable — see drafts/README.md
```

Each top-level directory containing a `SKILL.md` is an independently installable skill
with its own frontmatter `name`. Skills cross-reference each other by relative path but
**degrade gracefully** — every skill states its own hard facts rather than depending on a
sibling being installed.

**Adding a skill means listing it in `.claude-plugin/plugin.json`.** The plugin loads only
the paths in its `skills` array, so a new skill directory that
is not listed there is silently missing from the plugin. `python3 scripts/check-plugin.py`
fails when the two disagree.

`drafts/` holds work-in-progress skills. Nothing in it has a `SKILL.md`, so the installer
does not discover it and `--list` will not show it.

## License

MIT
