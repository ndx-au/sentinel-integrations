---
title: "NDX Sentinel Integrations Manual"
description: "Overview, Yin-Yang methodology, runtime architecture, safety boundaries, development qualification gates, bundled skill, and ADRs for sentinel-integrations."
type: Overview
tags: [ndx-sentinel, sentinel-integrations, hermes, mcp, control-v2]
status: stable
---

<!-- ndx-ste-mode: description -->

# NDX Sentinel Integrations Manual

`sentinel-integrations` connects AI harnesses — starting with Hermes Agent (`>=1.0.3`) and expanding to Antigravity Desktop and ChatGPT Desktop — to native NDX Sentinel Companion (`snlite`) and Server (`snprod`) runtimes, deterministic M7 Lua flows, persistent SQLite stores, Control v2 durable operations (`/v2/*`), and NDX-IP post-quantum mesh brokers (`ndx-netd`).

AI harnesses handle exploratory reasoning (Yin); NDX Sentinel executes the resulting deterministic Lua and YAML kits and persists structured data independently of any AI harness (Yang).

## Core documentation

| Document | Type | Scope |
|---|---|---|
| [Repository README](../README.md) | Guide | Integration status matrix, Hermes plugin installation, target registry YAML (`mode: local`, `direct`, `mesh`), and workflow overview |
| [Product Contract (PRD)](../PRD.md) | Reference | Authoritative multi-harness product outcomes, Hermes baseline surface, consequence rules, and cross-harness qualification bar |
| [The Yin-Yang Method](../YIN-YANG_method.md) | Reference | Companion (`snlite`) vs. Server (`snprod`) topology, hybrid AI + Lua crystallization triggers, Control v2 / C0–C3 contracts, and the Corporate Ops-Base lifecycle |
| [Native Runtime Architecture](architecture.md) | Reference | `ProfileRuntime` isolation, action pipeline, module layout, NDX Sentinel Control v2 interfaces, and subprocess/transport rules |
| [Authority, Safety, and Honest Outcomes](safety.md) | Reference | Consequence matrix (`C0`–`C3`), isolation assertions, intent-bound HMAC-SHA256 human approvals, redaction, and mesh broker boundary |
| [Development and Qualification Guide](development.md) | Guide | Portable unit/packaging suite, real NDX Sentinel Companion/Server gates, live NDX-IP mesh gate, Hermes loader gate, and NotebookLM bundling |
| [Bundled Skill (`ndx-sentinel:crystallize`)](../skills/crystallize/SKILL.md) | Playbook | Concise read-only runtime workflow turning repeated deterministic procedures and Companion CRM lookups into native NDX Sentinel kits |
| [Antigravity Desktop Integration](../integrations/antigravity/README.md) | Guide | Zero-Python `stdio` MCP (`snlite mcp`) configuration (`mcp_config.json`), Antigravity `crystallize` skill, and setup instructions |

## Architecture decision records

- [ADR 0001: Harness integrations and Sentinel authority boundaries](decisions/0001-harness-integrations-and-authority-boundaries.md)
- [ADR 0002: NDX-IP mesh broker transport](decisions/0002-ndx-ip-mesh-broker-transport.md)
