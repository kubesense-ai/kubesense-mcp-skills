---
name: kubesense-setup
description: Use when the KubeSense MCP tools are missing from your tool list, a KubeSense tool call fails with 401, 403 or a connection error, or the user wants to connect, reconnect or change the KubeSense URL or API key of the KubeSense plugin.
metadata:
  version: "1.0.0"
  author: kubesense
  repository: https://github.com/kubesense-ai/kubesense-mcp-skills
  tags: kubesense,mcp,setup,plugin,auth,troubleshooting
---

# KubeSense Setup

Connects the KubeSense plugin to the user's own KubeSense deployment and fixes a
connection that stopped working. The plugin's MCP server is `plugin:kubesense:kubesense`.

Missing tools mean the server is not configured or not connected. They are not evidence
that KubeSense is unavailable — fix the connection before answering any other way.

## What the plugin needs

Every KubeSense customer has their own host, so the plugin asks for two values and stores
them outside the plugin folder (they survive plugin updates):

| Option | Value |
|---|---|
| **KubeSense MCP URL** | The KubeSense host followed by `/mcp`, e.g. `https://kubesense.example.com/mcp` |
| **KubeSense API key** | An API key created in KubeSense; sent as the `x-api-key` header |

Never ask the user to paste the API key into the conversation. They enter it in the
plugin's own prompt, which masks it and keeps it in the credential store.

## Find the cause

Make one cheap call first: `get-current-user` (no arguments).

| What happens | Cause | Fix |
|---|---|---|
| It returns a user | Connected | Nothing to set up — continue with the request |
| No KubeSense tools exist | URL or key never entered, or the server failed to connect | [Enter the values](#enter-or-change-the-values) |
| 401 | Wrong, revoked or mistyped API key | [Enter the values](#enter-or-change-the-values) with a valid key |
| `/mcp` shows `Failed to connect — Dynamic Client Registration rejected` | Same as 401 — the key was rejected, and Claude Code then looked for an OAuth sign-in that KubeSense does not have | [Enter the values](#enter-or-change-the-values) with a valid key; there is nothing to sign in to |
| 403, or an error naming a module | Connected; the key's role lacks that module | Not a setup problem — the user needs access to that module (`logs`, `traces`, `infrastructure`, `rum`, `llm`, `alerts`) |
| Connection refused, timeout, DNS or TLS error | Wrong URL, or the host is not reachable from this machine | [Check the URL](#check-the-url) |
| 404 on the first call | URL is missing the `/mcp` path | [Enter the values](#enter-or-change-the-values) with the full URL |

## Enter or change the values

Tell the user to run these, in order:

1. `/plugin configure kubesense@kubesense` — enter the MCP URL and the API key.
2. `/reload-plugins` — reconnects the server with the new values.
3. `/mcp` — `plugin:kubesense:kubesense` should show as connected.

Then call `get-current-user` to confirm who the key belongs to.

## Check the URL

The URL must be `https://`, end in `/mcp`, and point at the host the user opens KubeSense
on. `GET https://<host>/mcp_health` answers without credentials when the server is up:

```bash
curl -sS -o /dev/null -w '%{http_code}\n' https://<host>/mcp_health
```

A host that only resolves on a VPN or private network works from Claude Code on a machine
inside that network, and nowhere else.

## Outside Claude Code

The URL and key prompt exists only in Claude Code. On claude.ai and Cowork the plugin's
skills load but its MCP server does not; there, an admin adds KubeSense as a custom
connector with the same URL and an `x-api-key` request header. The host must be reachable
from the public internet.

Connection details beyond setup — the JWT alternative, RBAC, the tool inventory — are in
[kubesense-mcp](../kubesense-mcp/SKILL.md).
