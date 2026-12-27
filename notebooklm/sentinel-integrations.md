---
type: Documentation Bundle
title: NDX Sentinel Integrations Documentation
description: Hierarchical concatenation of the sentinel-integrations README, PRD, Yin-Yang Method specification, manual, crystallize skill, and ADRs for NotebookLM.
tags: [ndx-sentinel, sentinel-integrations, hermes-agent, mcp, documentation, notebooklm, control-v2]
status: stable
generated:
  by: "process:bundle_docs"
  at: "2026-12-27T08:56:13Z"
sources:
  - id: index
    resource: ../docs/index.md
    title: NDX Sentinel Integrations Manual
  - id: readme
    resource: ../README.md
    title: NDX Sentinel Integrations Overview and Setup
  - id: prd
    resource: ../PRD.md
    title: NDX Sentinel Integrations Product Contract (PRD)
  - id: yin-yang-method
    resource: ../YIN-YANG_method.md
    title: "The Yin-Yang Method: AI Harnesses, Sentinel Companion, and the Corporate Ops-Base"
  - id: skill-crystallize
    resource: ../skills/crystallize/SKILL.md
    title: "Bundled Skill: ndx-sentinel:crystallize"
  - id: architecture
    resource: ../docs/architecture.md
    title: Native Runtime Architecture
  - id: safety
    resource: ../docs/safety.md
    title: Authority, Safety, and Honest Outcomes
  - id: development
    resource: ../docs/development.md
    title: Development and Qualification Guide
  - id: 0001-harness-integrations-and-authority-boundaries
    resource: ../docs/decisions/0001-harness-integrations-and-authority-boundaries.md
    title: 0001 — Harness Integrations and Sentinel Authority Boundaries
  - id: 0002-ndx-ip-mesh-broker-transport
    resource: ../docs/decisions/0002-ndx-ip-mesh-broker-transport.md
    title: 0002 — NDX-IP Mesh Broker Transport
toc:
  - title: NDX Sentinel Integrations Manual
    path: ../docs/index.md
    type: Overview
  - title: NDX Sentinel Integrations Overview and Setup
    path: ../README.md
    type: Guide
  - title: NDX Sentinel Integrations Product Contract (PRD)
    path: ../PRD.md
    type: Reference
  - title: "The Yin-Yang Method: AI Harnesses, Sentinel Companion, and the Corporate Ops-Base"
    path: ../YIN-YANG_method.md
    type: Reference
  - title: "Bundled Skill: ndx-sentinel:crystallize"
    path: ../skills/crystallize/SKILL.md
    type: Playbook
  - title: Native Runtime Architecture
    path: ../docs/architecture.md
    type: Reference
  - title: Authority, Safety, and Honest Outcomes
    path: ../docs/safety.md
    type: Reference
  - title: Development and Qualification Guide
    path: ../docs/development.md
    type: Guide
  - title: Decisions
    children:
      - title: 0001 — Harness Integrations and Sentinel Authority Boundaries
        path: ../docs/decisions/0001-harness-integrations-and-authority-boundaries.md
        type: Decision
      - title: 0002 — NDX-IP Mesh Broker Transport
        path: ../docs/decisions/0002-ndx-ip-mesh-broker-transport.md
        type: Decision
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

# NDX Sentinel Integrations Overview and Setup

<!-- ndx-ste-mode: description -->

## sentinel-integrations

`sentinel-integrations` connects AI harnesses to NDX Sentinel Companion (`snlite`) and NDX Sentinel Server (`snprod`) using the [Yin-Yang Method](YIN-YANG_method.md).
NDX Pty Ltd (`ndx-au`) maintains this open-source (MIT) repository.

AI harnesses handle exploratory reasoning (Yin).
NDX Sentinel runs the resulting deterministic Lua, YAML, and SQLite applications (Yang) and stores structured data independently of any AI harness.
Over time, Git-versioned Companion kits accumulate into a Corporate Ops-Base that complements the corporate knowledge-base.

### Integration status

| Harness | Integration model | Status |
|---|---|---|
| **Hermes Agent** (`>=1.0.3`) | Native Python plugin (`plugin.yaml`, `__init__.py`, 12 tools, 7 commands, 3 hooks, `ndx-sentinel:crystallize`) | Migrated baseline (`P00`–`P04`) |
| **Antigravity Desktop** | Local `stdio` MCP (`snlite mcp`) + thin configuration and skill (`integrations/antigravity/`: zero-Python `mcp_config.json`, `skills/crystallize/SKILL.md`, and setup docs) | Qualified (`P05`) |
| **ChatGPT Desktop** | Authenticated remote MCP (HTTPS endpoint or supported tunnel) | Planned (`P04`, `P06`) |
| **Dot / Grok Bot** | Candidate future harnesses | Unnumbered until protocols and identity guarantees are qualified |

### Hermes Agent capabilities

The Hermes plugin provides four native surfaces:

- Twelve closed-schema action tools under `sentinel` for targets, SRE lifecycle, kits, source files, tests, flows, executions (`sentinel_execution`), durable proposals (`sentinel_proposal` with `list`, `get`, `apply`, and `cancel`), triggers, stores, secret references, and confined Git.
- Seven slash commands (`/sentinel`, `/sentinel-doctor`, `/sentinel-target`, `/sentinel-init`, `/sentinel-review`, `/sentinel-approve`, `/sentinel-deny`).
- Three hooks (`pre_tool_call`, `transform_tool_result`, `post_tool_call`) that reinforce handler policy checks.
- One bundled read-only skill named `ndx-sentinel:crystallize`.

NDX Sentinel M7 Server (`snprod`) and Companion (`snlite`) execute the exact same generated assets (`fl/*.lua`, `fl/*.yaml`, `fm/*.yaml`, `ct/*.md`, `test/*.yaml`, `test/*_test.lua`).
Control v2 (`/v2/identity`, `/v2/capabilities`, `/v2/operations`, `/v2/executions`, `/v2/proposals`, `/v2/diagnostics`) enforces mandatory `operation_id` propagation, restart-surviving execution receipts, and `UNSUPPORTED` gating for `triggers.dynamic: false` on Companion.
Hermes negotiates Companion-native `/v2/proposals` (`proposal.durable`, `proposal.apply`, `approval.native_review`, `authoring.*`) with strict no-silent-downgrade on hardened Companions, while preserving legacy `approval.legacy_evidence` HMAC-SHA256 approval compatibility for pre-M9 Companions.
No tool exposes raw shell execution, arbitrary HTTP, arbitrary SQL, secret-value reads, self-approval, Git remote sync, or Server deployment.

### Configure and load (Hermes Agent)

<!-- ndx-ste-mode: procedure -->

Install and validate the plugin directory with native Hermes commands:

```sh
hermes plugins install .
hermes plugins validate .
```

Set `plugins.entries.ndx-sentinel.settings.targets_file` and `state_dir` in the active Hermes profile to private operator-controlled locations.

<!-- ndx-ste-mode: description -->

Example operator-owned target registry YAML:

```yaml
targets:
  personal:
    mode: local
    environment: development
    root: /operator/owned/new-personal-sre
    binary: snlite
    transport:
      type: unix
      socket: /operator/owned/state/snlite.sock
    credential_env: SENTINEL_PERSONAL_TOKEN
    personal: true
    namespaces: [agent]
    isolation_verified: true
  personal_tcp:
    mode: local
    environment: development
    root: /operator/owned/new-personal-sre
    binary: snlite
    transport:
      type: tcp
      origin: http://127.0.0.1:8080
    credential_env: SENTINEL_PERSONAL_TOKEN
    personal: true
    namespaces: [agent]
    isolation_verified: false
  lab:
    mode: direct
    environment: lab
    origin: https://sentinel.example.test
    credential_env: SENTINEL_LAB_TOKEN
    namespaces: [agent]
    grants: []
  mesh:
    mode: mesh
    environment: production
    socket: /run/ndx-netd/broker.sock
    identity: ndi:example0000000000000000
    mesh_name: sentinel.default.ndx.internal
    namespaces: [agent]
```

The operator owns all origins, socket paths, file paths, credentials, and isolation assertions.
Models select configured target aliases only.
Each Hermes profile runs inside an isolated `ProfileRuntime` with zero `os.environ` mutation.

### Development and qualification

<!-- ndx-ste-mode: procedure -->

Read [docs/development.md](docs/development.md) before running tests. Run core checks from the repository root:

```sh
uv sync --dev
.venv/bin/ruff check .
.venv/bin/pytest -v
.venv/bin/python scripts/validate_plugin.py --standalone
```

<!-- ndx-ste-mode: description -->

See [docs/development.md](docs/development.md) for live Companion (`snlitedev`), NDX-IP mesh (`ndx-netd` + `sndev`), and disposable Hermes loader (`scripts/qualify_hermes.sh`) qualification instructions.

### Documentation and workflow

- [Documentation index](docs/index.md)
- [Antigravity Desktop integration](integrations/antigravity/README.md)
- [NotebookLM bundle](notebooklm/sentinel-integrations.md) (generated by `python3 -B tools/bundle_docs.py`)
- [Product Contract (PRD)](PRD.md)
- [The Yin-Yang Method](YIN-YANG_method.md)
- [Roadmap](ROADMAP.md)
- [Native Runtime Architecture](docs/architecture.md)
- [Authority, Safety, and Honest Outcomes](docs/safety.md)
- [Development and Qualification Guide](docs/development.md)
- [ADR 0001 — Harness Integrations and Sentinel Authority Boundaries](docs/decisions/0001-harness-integrations-and-authority-boundaries.md)
- [ADR 0002 — NDX-IP Mesh Broker Transport](docs/decisions/0002-ndx-ip-mesh-broker-transport.md)
- [Agent Workflow (`AGENTS.md`)](AGENTS.md) · [Progress Log (`.progress/README.md`)](.progress/README.md) · [Security](SECURITY.md) · [Contributing](CONTRIBUTING.md)

### Attribution

The bundled dotProgress specification and optional agent integration come from upstream revision `64c6d08`. Its MIT notice covers those materials. [Progress specification](.progress/README.md) · [Upstream](https://github.com/ndx-au/dotProgress) · [License](.progress/LICENSE)

This repository is licensed under the [MIT](LICENSE) license.

# NDX Sentinel Integrations Product Contract (PRD)

## NDX Sentinel Integrations — Product Requirements Document

NDX Pty Ltd (`ndx-au`) · 2026-12-27 · Public MIT Specification

NDX Sentinel Integrations enables people to turn work performed with AI assistants into native,
deterministic, persistent NDX Sentinel applications that remain usable independently of the
originating assistant.

See [The Yin-Yang Method](YIN-YANG_method.md) for the mission, architecture, and agent contract
behind this product: the split between per-staff Sentinel Companion (`snlite`) and shared Sentinel
Server (`snprod`), crystallization triggers for capturing deterministic Lua kits to save tokens and
speed up work, Control v2 / `C0`–`C3` contract alignment, and how Git-versioned Companion kits
accumulate into a Corporate Ops-Base that complements the corporate knowledge-base.

### Core product requirements

1. **Portability:** A native Sentinel application (`fl/*.lua`, `fl/*.yaml`, `fm/*.yaml`, `ct/*.md`,
   `lib/`, `test/*.yaml`, `test/*_test.lua`) authored through one qualified AI harness must remain
   inspectable, testable, and executable through any other qualified harness and natively on
   `snlite` or `snprod` after every AI harness is removed.
2. **Authority:** NDX Sentinel owns authoritative execution, durable receipts, and — as upstream
   Companion capabilities land — trusted human approval for consequential actions. Harness
   integrations enforce client-side defense-in-depth without becoming independent policy engines.
3. **Accessibility:** Non-technical staff running Sentinel Companion (`snlite`) on their machines
   must not require a second language runtime solely for MCP connectivity once Sentinel exposes
   lean native MCP (`snlite mcp`).
4. **Safety and honest outcomes:** Every integration enforces operator-owned target configuration,
   profile/principal isolation, closed tool schemas, recursive secret redaction, fail-closed
   capability discovery, and durable operation reconciliation (`reconcile`, never blind mutation
   retry).

### Supported and planned harnesses

| Harness | Integration model | Status |
|---|---|---|
| **Hermes Agent** (`>=1.0.3`) | Native Python directory plugin (`plugin.yaml`, `__init__.py`, 12 tools, 7 commands, 3 hooks, `ndx-sentinel:crystallize`) | Migrated baseline (`P00`–`P04`) |
| **Antigravity Desktop** | Local `stdio` MCP (`snlite mcp`) + thin configuration and skill (`integrations/antigravity/`: zero-Python `mcp_config.json`, `skills/crystallize/SKILL.md`, and setup docs) | Qualified (`P05`) |
| **ChatGPT Desktop** | Authenticated remote MCP (HTTPS endpoint or supported Secure MCP Tunnel) preserving Companion local-only bind rules | Planned (`P04`, `P06`) |
| **Dot / Grok Bot** | Candidate future harnesses | Deferred until protocols, SDKs, and identity guarantees are qualified |

### Current Hermes baseline contract

The migrated Hermes integration preserves the v2 native contract:

- **Twelve closed-schema tools** under `sentinel`: `sentinel_target`, `sentinel_sre`,
  `sentinel_kit`, `sentinel_source`, `sentinel_test`, `sentinel_flow`, `sentinel_execution`,
  `sentinel_proposal`, `sentinel_trigger`, `sentinel_store`, `sentinel_secret`, `sentinel_git`
  (`sentinel_proposal` provides `list`, `get`, `apply`, and `cancel` alongside `sentinel_execution`).
- **Seven slash commands:** `/sentinel`, `/sentinel-doctor`, `/sentinel-target`, `/sentinel-init`,
  `/sentinel-review`, `/sentinel-approve`, `/sentinel-deny`.
- **Three reinforcing hooks:** `pre_tool_call`, `transform_tool_result`, `post_tool_call`.
- **One bundled read-only runtime skill:** `ndx-sentinel:crystallize`.
- **Deterministic offline registration:** `register(ctx)` performs zero network calls, zero
  credential lookups, and zero database creation. Handlers repeat all schema and policy validation
  independently of hooks.
- **Common result envelope:** `ok`, `target`, `operation`, `consequence`, `operation_id`,
  `execution_id`, `status`, `error_code`, `revision`, `data`, `warnings`, `truncated`. Failure
  statuses are `denied`, `approval_required`, `unsupported`, `conflict`, `failed`,
  `unknown_outcome`, `unavailable`, `stale_authority`.

### Authority, isolation, and Control v2

- **Consequence classes:** `C0` (discovery) and `C1` (bounded reads) allow within owned scope;
  `C2` (additive owned personal authoring and provenance-verified generated flow runs) allows in
  personal isolated development (`isolation_verified: true`) or explicit `lab` grants; `C3`
  (arbitrary Lua `source.create`/`write`, destructive `drop`/`delete`/`stop`, unverified flows,
  automation activation, and `production` writes) always requires exact single-use human approval.
- **Profile isolation:** Each Hermes profile runs in an isolated `ProfileRuntime` with zero
  `os.environ` mutation and a narrow host session adapter (`host_adapter.py`).
- **Control v2 & capability negotiation:** Integrations probe `/v2/identity` and `/v2/capabilities`,
  carry mandatory `operation_id` on every mutation, reconcile `unknown_outcome` via
  `/v2/operations/{id}` and `/v2/executions/{id}`, fail closed on `UNSUPPORTED` capabilities (such
  as `triggers.dynamic: false` on Companion), and negotiate Companion-native `/v2/proposals`
  (`proposal.durable`, `proposal.apply`, `approval.native_review`, `authoring.*`) with strict
  no-silent-downgrade on hardened Companions, while preserving legacy `approval.legacy_evidence`
  compatibility for pre-M9 Companions.
- **Native artifacts:** Generated kits use M7 `return function(ctx)`, `ctx.input`, `sn.*`
  capabilities (`sn.db`, `sn.http`, opaque `sn.secret.ref`), `fl/*.yaml` `kf.*` form sidecars, and
  disposable SQLite `test/*.yaml` / `test/*_test.lua` tests. Integration code never opens a live
  Sentinel database directly.
- **Confined Git boundary:** `sentinel_git` permits `status`, `diff`, `log`, explicit owned-path
  `add`, and signed `commit` only. Remote Git sync (`push`/`pull`/`reset`), secret-value reads,
  self-approval, and Server deployment stay outside the tool surface.

### Cross-harness qualification bar

No phase passes on unit mocks or skipped live tests alone. Qualification requires:

1. **Automated baseline & packaging:** `ruff check .`, unit/contract tests, clean wheel and
   allowlisted sdist (`uv build`), standalone manifest checks, real Hermes loader qualification,
   and a `SAFE TO PUBLISH` public-hygiene audit.
2. **Real Sentinel Companion & Server journeys:** Isolated disposable `snlitedev`/`sndev` runs
   proving persistent trackers, allowlisted CRM API lookups via `sn.secret.ref`, Control v2 restart
   recovery, and authorized NDX-IP mesh transport with revocation and identity-mismatch negatives.
3. **External qualification:** Real remote HTTPS lab (bearer/Ed25519 signing, TLS CA verification,
   scope negatives) and verified human approval across interactive CLI and live messaging/review
   channels.
4. **Decisive cross-harness gate:** A non-technical user asks a second harness (Antigravity Desktop
   via `snlite mcp`) to author a custom CRM kit; Companion presents the frozen proposal for trusted
   human review; the user approves; Sentinel applies and tests the kit; Hermes inspects and runs
   it; and the kit continues operating natively after both harnesses close.

# The Yin-Yang Method: AI Harnesses, Sentinel Companion, and the Corporate Ops-Base

## The Yin-Yang Method: AI Harnesses, Sentinel Companion, and the Corporate Ops-Base

NDX Pty Ltd (`ndx-au`) · Agent & Developer Specification · [Product Contract](PRD.md) · [Architecture](docs/architecture.md) · [Safety](docs/safety.md)

### 1. Mission and Product Topology

NDX Sentinel is split into two distinct products (orthogonal to development and production builds):

- **NDX Sentinel Companion (`snlite`)** — a dedicated, personal deterministic runtime designed to pair 1:1 with an individual staff member's AI assistant(s) (Hermes Agent, Antigravity Desktop, ChatGPT Desktop, and future qualified harnesses).
- **NDX Sentinel Server (`snprod`)** — the shared organisational Sentinel runtime that hosts multi-user, scheduled, event-driven, and institutional workloads.

In a typical organisation, one or more **Sentinel Servers** execute shared business services, while **each staff member runs their AI harness(es) connected to a dedicated Sentinel Companion**.

As a staff member works day to day, their AI assistant should not re-derive repeatable procedures in LLM context over and over. Instead, the assistant proactively captures deterministic steps as ad-hoc native Sentinel kits and Lua flows inside the user's Companion runtime. Combining **non-deterministic AI (Yin)** with **deterministic Lua/SQLite/YAML execution (Yang)** yields hybrid capabilities that cut token consumption, speed up work, and eliminate prompt drift.

Over time, those kits do not vanish when a chat ends or when someone switches AI assistants. Committed to Git, tested, shared across peers, and selectively graduated onto Sentinel Server, they accumulate into a **Corporate Ops-Base** — an executable, versioned repository of corporate operations that complements the passive **Corporate Knowledge-Base**. **The enduring asset is the Sentinel application, its data, and its operational history; the AI harness is replaceable.**

```mermaid
flowchart LR
    subgraph Yin["Yin · Staff AI Harnesses (Non-Deterministic AI)"]
        H["Hermes Agent\n(Native Python plugin)"]
        A["Antigravity Desktop\n(Local MCP via snlite mcp)"]
        C["ChatGPT Desktop\n(Authenticated remote MCP)"]
    end

    subgraph Yang["Yang · Dedicated Staff Sentinel Companion (snlite)"]
        MCP["Control v2 / Lean Native MCP\nDurable proposals & trusted human C3 review"]
        RT["Deterministic Runtime\nLua + SQLite + YAML + outbound.origins"]
        MCP --> RT
    end

    OB[("Git-Backed Corporate Ops-Base\nVersioned, tested Sentinel kits")]
    SS["Shared Sentinel Server(s) (snprod)\nOrg-wide, scheduled, multi-user ops"]

    H --> MCP
    A --> MCP
    C -. "Authenticated remote\nMCP gateway / tunnel" .-> MCP
    RT -- "Signed local commits\n& human Git PRs" --> OB
    OB -- "Peer reuse across\nstaff Companions" --> RT
    OB -- "Code review & CI/CD\ngraduation" --> SS
    H -. "mode: direct (HTTPS) or\nmode: mesh (ndx-netd)" .-> SS
```

#### Companion (`snlite`) vs. Server (`snprod`) Boundary

Both products execute the exact same M7 native kit format (`fl/*.lua`, `fl/*.yaml`, `fm/*.yaml`, `ct/*.md`, `lib/`, `test/*.yaml`, `test/*_test.lua`) and expose Control v2 (`/v2/*`), so kits authored on Companion are natively portable to Server without rewriting.

| Dimension | Sentinel Companion (`snlite`) | Sentinel Server (`snprod`) |
|---|---|---|
| Organisational cardinality | 1:1 dedicated per staff member | One or more shared servers per organisation |
| Primary role | Personal deterministic workspace, ad-hoc kit crystallization, local trackers, allowlisted API/CRM lookups | Shared multi-user services, scheduled/event-driven automation, institutional workflows |
| Local & remote transport | Private Unix socket (`0700`/`0600`, default on Unix) or explicit loopback TCP (`127.0.0.1`); local `stdio` MCP (`snlite mcp`, planned) | Verified HTTPS (`mode: direct` with bearer/Ed25519) or `mode: mesh` (`ndx-netd` hybrid PQ broker `/ops/v1/`) |
| Control v2 `identity.edition` | `companion` bound into every `intent_digest` | `server` bound into every `intent_digest` |
| Dynamic triggers (`triggers.dynamic`) | `false` — dynamic trigger create/activate fail closed with `UNSUPPORTED` | Supported where enabled; proposals stage inactive and activate only after C3 approval |
| Outbound APIs & secrets | Explicit `outbound.origins` allowlist + private `.sentinel/secrets.json` + opaque `sn.secret.ref` | Operator-managed secrets, network policy, and scoped grants |
| Default authoring scope | Owned `agent.*` namespaces; `C2` allowed when `personal: true`, `environment: development`, and `isolation_verified: true` | `lab` requires explicit `grants`; `production` mutations require C3 human approval (and mesh authoring routes return `unsupported`) |

---

### 2. The Yin-Yang Execution Model

The Yin-Yang method assigns each half strictly to what it does best:

| Aspect | Yin — AI Harness (Non-Deterministic AI) | Yang — Sentinel Companion (Deterministic Runtime) |
|---|---|---|
| Core strength | Ambiguity resolution, intent discovery, synthesis, exception handling, authoring & refactoring | Exact repeatability, fast execution, structured persistence, schema/type invariants, durable audit trails |
| Primary artifacts | Conversational reasoning, plans, summaries, kit proposals | Native M7 Lua (`fl/*.lua`), event sidecars (`fl/*.yaml`), forms (`fm/*.yaml`), FCMS (`ct/*.md`), SQLite stores (`sn.db`), unit/integration tests |
| Token & latency profile | High marginal cost per repeated step; subject to context limits and stochastic drift | Near-zero marginal token cost per invocation; millisecond-to-second deterministic runtime |
| Authority boundary | Proposes operations on operator-configured aliases; never holds credentials, origins, or approval authority | Enforces `outbound.origins`, opaque `sn.secret.ref`, revision/ETag guards, Control v2 approvals, and durable execution receipts |
| Failure semantics | Probabilistic; may miscount, skip edge cases, or lose state across sessions | Deterministic tests (`sre validate` / `sre test`), typed failure statuses, restart-surviving `/v2/executions` receipts and logs |

#### The Standalone Survival Principle

A crystallized kit is never a wrapper around an AI assistant or an LLM callback. Every generated kit must remain ordinary, inspectable NDX Sentinel code that executes natively on `snlite` or `snprod` **after every AI harness is removed**.

- Flows in `fl/*.lua` export `return function(ctx)`, read structured inputs from `ctx.input`, and call capabilities strictly through `sn.*` (`sn.db`, `sn.http`, `sn.secret.ref`, `sn.json`).
- SQLite access uses parameterized `sn.db` queries inside native flows; integration code never opens a live Sentinel database directly.
- Form handlers subscribe to `kf.<kit>.<form>` via `fl/*.yaml` sidecars; manual flows require no sidecar.
- Shared pure logic lives in `lib/` so calculations can be unit-tested independently of live external calls.

#### Economic & Reliability Loop

1. **Explore in Yin:** The user describes a fuzzy or novel need. The AI harness reasons through ambiguity, inspects live Companion state, and designs the exact procedure.
2. **Crystallize into Yang:** Once the deterministic core is clear, the harness scaffolds, tests, and commits a native Sentinel kit in the user's Companion.
3. **Invoke Cheaply Forever:** On future requests — even from a different AI harness — Yin invokes the deterministic flow or store query instead of re-deriving logic in-context, spending tokens only on routing and final synthesis.
4. **Evolve Iteratively:** When requirements shift, Yin inspects execution logs, proposes revision-guarded edits, extends `test/*.yaml` / `test/*_test.lua`, obtains human C3 review, and commits the updated kit.

---

### 3. Crystallization Triggers and Agent Decision Contract

Agents (guided at runtime by a tight, self-contained playbook such as [`skills/crystallize/SKILL.md`](skills/crystallize/SKILL.md)) must distinguish between work that stays in Yin and work that should crystallize into Yang.

#### When to Crystallize vs. Stay in Yin

| Signal in user work | Stay in Yin (AI reasoning) | Crystallize into Yang (Sentinel Companion kit) |
|---|---|---|
| One-off brainstorm, prose drafting, open-ended advice | Yes — no deterministic asset needed | No |
| Procedure expected to run more than once with stable rules | Prototype once if ambiguous | **Yes** — scaffold a manual flow (`fl/*.lua`) with deterministic tests |
| Arithmetic, aggregation, filtering, or schema transformation over structured records | Never rely on LLM arithmetic for repeatable reports | **Yes** — move calculations into pure Lua (`lib/` + `fl/*.lua`) tested with `test/*.yaml` |
| Structured records that must survive across sessions or restarts | Ephemeral chat memory is insufficient | **Yes** — generate a parameterized SQLite store (`sentinel_store.create` + `sentinel_flow.summary`) |
| External company API / CRM lookup or enrichment | Never ask for secrets in chat or make ad-hoc HTTP calls | **Yes** — probe `outbound.http` / `outbound.secrets`, use `outbound.origins` + opaque `sn.secret.ref` |
| Human data entry via web UI | Chat prompts are brittle for multi-field intake | **Yes** — generate a native intake form (`fm/*.yaml`) + `kf.*` sidecar subscription |
| Repeatable audit trail or restart-durable receipt required | Chat transcripts are not execution ledgers | **Yes** — execute via Control v2 (`/v2/operations`, `/v2/executions`) with mandatory `operation_id` |
| Recurring unattended schedule or org-wide webhook | Do not stage dynamic triggers on Companion (`triggers.dynamic: false`) | Capture the deterministic flow in Companion first, then promote the kit to Sentinel Server (`snprod`) |

#### Mandatory Reuse-Before-Create Gate

To prevent ad-hoc kit sprawl and ensure the ops-base compounds:

1. Always inspect the active Companion first (`target`/`capabilities` → `sre.health` → `kit.list` → `flow.list`).
2. If an existing kit already solves the task, **invoke it** instead of creating a duplicate.
3. If an existing owned `agent.*` kit solves a closely related task, **extend or parameterize it** with regression tests before scaffolding a new kit.
4. Only scaffold a new `agent.*` kit when the domain, store lifecycle, or external-API boundary is genuinely distinct.

---

### 4. End-to-End Crystallization Contract (Hermes Baseline & Cross-Harness Convergence)

In the migrated Hermes baseline, every Yin-to-Yang transition executes through **eleven closed-schema tools**, **seven slash commands**, and **three reinforcing hooks** (`pre_tool_call`, `transform_tool_result`, `post_tool_call`). As Sentinel Companion adopts durable authoring proposals (`/v2/proposals`), Companion-owned trusted review, and lean native MCP (`snlite mcp`), every qualified harness executes the same logical contract through Sentinel's authoritative boundary.

#### Common Result Envelope (`ndx_sentinel/models.py`)

- Fields: `ok`, `target`, `operation`, `consequence`, `operation_id`, `execution_id`, `status`, `error_code`, `revision`, `data`, `warnings`, `truncated`.
- Failure statuses: `denied`, `approval_required`, `unsupported`, `conflict`, `failed`, `unknown_outcome`, `unavailable`, `stale_authority`.

#### Crystallization Pipeline

| Stage | Hermes Tools & Actions | Typical Class | Contract & Guarantees |
|---|---|---|---|
| **1. Discover & probe** | `sentinel_target` (`list`, `capabilities`), `sentinel_sre` (`health`, `status`), `sentinel_kit` (`list`), `sentinel_flow` (`list`), `sentinel_secret` (`refs`, `list`) | `C0` / `C1` | Read-only discovery on operator-configured aliases. Verify `outbound.http`, `outbound.secrets`, `triggers.dynamic`, and native proposal capabilities before proposing workflows. |
| **2. Initialize personal Companion (if needed)** | `/sentinel-init <alias>` or `sentinel_sre` (`init`) | `C2` | Runs `sre init --minimal --starter-kits=false` inside the operator-configured root with isolated credentials; never starts the server or fabricates `isolation_verified`. |
| **3. Scaffold & generate native artifacts** | `sentinel_kit` (`scaffold`), `sentinel_store` (`create`, `form`, `fcms`), `sentinel_flow` (`summary`) | `C2` (owned `agent.*` on isolated personal dev) | Scaffolds with `--no-commit`. Generates conventional Lua/YAML/Markdown and records provenance digests for trusted generated flows. |
| **4. Author or edit custom Lua** | `sentinel_source` (`get`, `create`, `write`) | `C1` (`get`), **`C3`** (`create`, `write`) | Arbitrary source writes can activate watchers or introduce unverified code, so `create` and `write` are always `C3`. `write` requires an explicit prior ETag and verified readback (and transitions to Companion `/v2/proposals` once advertised). |
| **5. Static validation & deterministic tests** | `sentinel_test` (`validate`, `test`, `audit`), `sentinel_flow` (`rehearse`) | `C1` (`validate`/`test`/`audit`), `C2`/`C3` (`rehearse`) | Runs `sre validate` and `sre test` (`test/*.yaml` + `test/*_test.lua` on disposable SQLite). Separate pure logic tests from live external calls. |
| **6. Human approval gate (for C3)** | Hermes: `/sentinel-review` → `/sentinel-approve` / `/sentinel-deny`; Companion-native (`P04`+): Companion trusted review UI/CLI | Human-only authority | Approval records single-use authorization only (`dispatched: false`). The caller resumes the identical frozen operation once. Plain-text chat replies and model tool calls never approve. |
| **7. Reload, initialize, & execute** | `sentinel_kit` (`reload`), `sentinel_store` (`init`, `insert`, `query`), `sentinel_flow` (`run`) | `C1` (`query`), `C2` (verified generated flow / owned `reload`/`init`/`insert`), **`C3`** (unverified flow / `drop`) | Every mutating dispatch records `planned → authorized → dispatched` before calling Sentinel. Unmodified generated flows stay `C2`; arbitrary/unverified flows require `C3`. |
| **8. Inspect & reconcile durability** | `sentinel_execution` (`operation`, `list`, `get`, `logs`, `reconcile`) | `C1` | Reads `/v2/operations/{id}`, `/v2/executions/{id}`, and `/v2/executions/{id}/logs`. Survives Companion restarts. On `unknown_outcome`, reconcile — never blindly repeat a mutation. |
| **9. Commit to local Git ops-base** | `sentinel_git` (`status`, `diff`, `log`, `add`, `commit`) | `C1` (reads), `C2` (`add`/`commit`) | Explicit owned paths and signed local commits only. Remote `push`, `pull`, `reset`, and deployment remain outside the tool contract. |

---

### 5. Control v2, Isolation, and Authority Architecture

#### Three Layers of Responsibility

1. **Harness integration (thin adapter):** Owns host registration, session/delegation discovery, concise behavioral guidance (`SKILL.md`), and human-facing presentation. Never invents policy or silently downgrades authority.
2. **Client-side defense-in-depth (`ndx_sentinel` for Hermes):** Enforces closed schemas, operator-owned target aliases, `ProfileRuntime` isolation (zero `os.environ` mutation), recursive redaction, ETag/provenance checks, and durable journaled dispatch.
3. **Sentinel runtime (`snlite` / `snprod` — authoritative boundary):** Independently enforces execution authority, Control v2 edition-bound `intent_digest` (`SHA-256([principal, edition, request])`), signed or Companion-native human C3 approvals, `outbound.origins`, opaque `sn.secret.ref`, and durable SQLite execution/proposal ledgers.

#### Multi-Harness Isolation & Approval Portability

- **Shared by design across a staff member's harnesses:** Companion instance (`snlite`), native kits, business SQLite stores, and Git-backed ops-base commits.
- **Isolated by default across harnesses & profiles:** Client credentials, host sessions, pending approval queues, and client operation journals.
- **Why approvals move upstream into Companion (`P04`):** Because `source.create` and `source.write` are `C3`, keeping human approvals inside Hermes slash commands blocks custom Lua authoring on MCP-only harnesses (Antigravity Desktop, ChatGPT Desktop). Moving durable authoring proposals (`/v2/proposals`) and trusted human review into Sentinel Companion gives every harness the exact same safe Yin-Yang authoring capability while shrinking every harness adapter.

---

### 6. The Corporate Ops-Base: Operations as a Complement to Knowledge

Organisations invest heavily in **corporate knowledge-bases** (wikis, docs, runbooks, RAG). A knowledge-base is **passive**: every time a person or AI assistant follows a wiki page, it must re-interpret prose, spend reasoning tokens, and risk executing steps inconsistently.

The Yin-Yang method builds its active counterpart: the **Corporate Ops-Base** — a Git-versioned library of tested, executable NDX Sentinel kits that encode *how the organisation actually runs*.

| Dimension | Corporate Knowledge-Base | Corporate Ops-Base (Sentinel Kits) |
|---|---|---|
| Medium | Prose, docs, wikis, SOPs, RAG embeddings | Native Sentinel kits (`fl/*.lua`, `fl/*.yaml`, `fm/*.yaml`, `ct/*.md`, `test/*`) |
| Nature | Passive — describes *how* to do work | Active — deterministically *performs* the work |
| Marginal cost per run | High (human time or repeated LLM reasoning tokens) | Near-zero marginal token cost; fast local/server Lua execution |
| Verification | Manual review; rots silently when APIs or rules change | Machine-checked via `sre validate` and `sre test` (`test/*.yaml`, `test/*_test.lua`) |
| Auditability | Unstructured notes or chat logs | Control v2 durable `operation_id`, `/v2/executions` receipts, logs, and signed Git history |
| Portability | Must be re-read by every employee or assistant | Runs identically on any staff Companion (`snlite`) or shared Server (`snprod`), across any AI harness or without one |

#### Three-Stage Accrual and Graduation Lifecycle

```mermaid
flowchart TD
    S1["Stage 1: Personal Capture (1:1 Staff Harnesses <-> Companion)\nAd-hoc agent.* kit -> sre validate & test -> signed local commit"]
    S2["Stage 2: Peer Reuse & Ops-Base Accrual (Git-Backed)\nHuman git push / PR review -> shared org kit repo -> adopted across staff Companions"]
    S3["Stage 3: Institutional Hardening & Server Graduation (snprod)\nCI/CD review -> shared Sentinel Server -> scheduled triggers, multi-user SLAs, direct/mesh access"]

    S1 -- "Proven locally & reviewed\nby human (outside plugin)" --> S2
    S2 -- "Needs shared state, cron/webhooks,\nor org-wide SLA" --> S3
    S2 -- "Pulled into other\nstaff Companions" --> S1
```

1. **Stage 1 — Personal Capture (1:1 Harnesses ↔ Companion):** A staff member hits a recurring task. Their assistant crystallizes an `agent.*` kit in their isolated Companion (`snlite`), writes deterministic tests, runs it with durable receipts, and records the files via signed local Git commit.
2. **Stage 2 — Peer Reuse and Curation (Git-Backed Ops-Base):** A human pushes proven kits through standard Git pull requests (outside plugin tool authority) into a shared organisational ops-base repo. Peers pull them into their Companions, where their assistants discover and invoke them immediately instead of reinventing logic.
3. **Stage 3 — Institutional Hardening and Server Graduation (`snlite` → `snprod`):** When an operation needs unattended schedules/webhooks (`triggers.dynamic`), shared multi-user state, or centralised production secrets, humans promote the exact same M7 kit via code review and CI/CD onto **Sentinel Server (`snprod`)**, accessed strictly through scoped `mode: direct` (HTTPS) or `mode: mesh` (`ndx-netd` PQ broker `/ops/v1/`).

#### Explicit Automation Boundary

Harness integrations stop at **local signed Git commits** inside the staff member's Companion workspace. Remote Git push/pull/reset, PR review, secret provisioning in `.sentinel/secrets.json`, `outbound.origins` policy updates, and promotion/deployment to Sentinel Server remain **human- and CI-governed outside the integration tool surface**.

---

### 7. Developer and Agent Invariants Checklist

1. **Standalone survival:** Generated kits run natively on `snlite` and `snprod` with zero dependency on Hermes, MCP, Python, or LLM callbacks.
2. **Reuse before create:** Agents inspect existing kits and flows before proposing a new `agent.*` kit.
3. **Tight runtime skill, deep offline spec:** Keep runtime skills (such as [`skills/crystallize/SKILL.md`](skills/crystallize/SKILL.md)) concise, imperative, and self-contained; keep multi-harness architecture and governance rationale in this specification.
4. **Probe capabilities, fail closed:** Check `/v2/capabilities` before proposing APIs, triggers, or native proposals; never silently downgrade failed native approval to a legacy mutation route.
5. **Preserve provenance boundaries:** Generated flows remain `C2` only while file bytes match recorded digests; arbitrary Lua authoring or unverified execution escalates to `C3`.
6. **Bind intent to principal and edition:** Every Control v2 mutation carries a mandatory `operation_id`, edition-bound `intent_digest`, and verified human approval for `C3`.
7. **Reconcile, never blindly retry:** On `unknown_outcome`, query `/v2/operations/{id}` or `/v2/executions/{id}`; never duplicate a dispatched mutation.
8. **Zero authority leakage to the model:** Origins, socket paths, filesystem roots, credentials, signing keys, and `isolation_verified` belong strictly to operator configuration.
9. **Stop at local signed Git commits:** Never expose autonomous Git push, remote sync, secret reads, self-approval, or Server deployment through integration tools.

### References

- [Product Contract (`PRD.md`)](PRD.md)
- [Roadmap (`ROADMAP.md`)](ROADMAP.md)
- [Native Runtime Architecture (`docs/architecture.md`)](docs/architecture.md)
- [Authority, Safety, and Honest Outcomes (`docs/safety.md`)](docs/safety.md)
- [Bundled Runtime Skill (`skills/crystallize/SKILL.md`)](skills/crystallize/SKILL.md)
- [ADR 0001 — Harness Integrations and Sentinel Authority Boundaries](docs/decisions/0001-harness-integrations-and-authority-boundaries.md)
- [ADR 0002 — NDX-IP Mesh Broker Transport](docs/decisions/0002-ndx-ip-mesh-broker-transport.md)

# Bundled Skill: ndx-sentinel:crystallize

<!-- ndx-ste-mode: procedure -->

Keep exploratory judgment inside Hermes.
Propose NDX Sentinel when a workflow needs one of these properties:

- A procedure repeats with predictable rules.
- Structured records need persistent SQL queries.
- Humans need a web intake form.
- A tested procedure runs on a schedule without model inference.

Discover configured aliases with `sentinel_target`.
Inspect health, kits, and flows before you create files.
Do not ask the model for origins, file paths, credentials, namespaces, or isolation flags.
Run `/sentinel-init <alias>` to initialize a new configured personal SRE.

Follow this workflow sequence:

1. Discover configured targets with `sentinel_target`.
2. Inspect health, kits, and flows.
3. Propose the kit structure to the user.
4. Scaffold an `agent.*` kit with `sentinel_kit`.
5. Generate stores, native forms, or FCMS Markdown with `sentinel_store`.
6. Add summary flows with `sentinel_flow`.
7. Use `sentinel_test` to run `sre validate` and `sre test`.
8. Rehearse on an isolated rehearsal target when available.
9. Request human review for any C3 action.
10. Reload the kit and initialize the store.
11. Run the flow, inspect execution logs, and test persistence across a restart.
12. Record the owned files with `sentinel_git`.

<!-- ndx-ste-mode: description -->

Generated files are native NDX Sentinel Lua, YAML, and Markdown files.
NDX Sentinel M7 Server (`snprod`) and Companion (`snlite`) run these kits without Hermes.
Each `fl/*.lua` file returns one function with `return function(ctx)`.
Read manual and form data from `ctx.input` and use `sn.*` for capabilities.
A manual flow needs no sidecar. A form handler subscribes to `kf.<kit>.<form>` in `fl/*.yaml`.
Store shared helpers in `lib/`.
Run integration steps from `test/*.yaml` and Lua assertions from `test/*_test.lua` with `sre test`.
Each case gets a disposable SQLite database.
Source edits require the ETag returned by a prior source read.

`validate`, `test`, and isolated `rehearse` provide different levels of assurance.
A normal flow run is not a dry run.
Unknown Lua code, destructive operations, production mutations, and trigger activation require human review.
Cron, event, and webhook proposals stay inactive until a human approves activation.

<!-- ndx-ste-mode: procedure -->

When a tool returns `approval_required`, show `/sentinel-review <operation_id>` to the user.
Ask the human to run `/sentinel-approve <operation_id>` in an authorized interactive command session.
After approval, retry the identical tool arguments once with that `operation_id`.

Do not attempt any of these forbidden actions:

- Approve an operation through a tool call.
- Invent a human principal.
- Change arguments after human review.
- Read or print a secret value.
- Bypass target or namespace restrictions.

When a tool returns `unknown_outcome`, reconcile the recorded execution ID instead of repeating the mutation.
Supply explicit owned paths to `sentinel_git` for `add` and `commit`.
Use the configured Git signing identity for every commit.
Do not attempt Git push, pull, reset, or deployment through this plugin.

<!-- ndx-ste-mode: description -->

Mesh supports only the operations exposed by the configured broker.
Report every limitation accurately.

### Connect a CRM on NDX Sentinel Companion

1. Ask which records the user wants and what should happen to them. Start with a read-only lookup.
2. Run `sentinel_target` with action `capabilities`. Require `outbound.http` and `outbound.secrets` to be true. Check `triggers.dynamic` before proposing a schedule. If false, explain that Companion cannot add dynamic schedules. Offer a manual run or a form event with a kit sidecar.
3. Ask the operator to allow only the CRM HTTPS origin in `outbound.origins` and in the bearer rule for `outbound.credentials.crm`. The operator stores the value under `crm` in private `.sentinel/secrets.json` and exposes only the name. Never request the value in chat or put it in Lua, fixtures, logs or Git.
4. Scaffold an owned kit. Use `sentinel_source` with action `create` and the reviewed origin. Pass the opaque reference directly to the HTTP client. Return only the fields the user needs.

```lua
return function(ctx)
  local response = sn.http.get("https://crm.example.test/invoices", {
    auth = sn.secret.ref("crm")
  })
  local invoices = sn.json.decode(response.body)
  return {count = #invoices}
end
```

5. Separate the calculation from the live lookup. Use `test_yaml` for deterministic steps with synthetic records and expected counts, including an empty list. Run validation and tests before a live request.
6. Show the user what will leave the machine and which records will change. For messaging, ask the user to run `/sentinel-review <operation_id>`. An authenticated operator can confirm with `/sentinel-approve <operation_id> <challenge>` within two minutes. A chat reply cannot approve anything.
7. Save the operation ID and execution ID. After an authorized restart, use `sentinel_execution` actions `operation`, `get` and `logs` to verify the same receipt and outcome. Never rerun a request to check whether it succeeded.

# Native Runtime Architecture

<!-- ndx-ste-mode: description -->

## Native runtime architecture

In the Hermes Agent plugin baseline, `register(ctx)` registers twelve tools under `sentinel` (including `sentinel_proposal` for `list`, `get`, `apply`, and `cancel` alongside `sentinel_execution`), seven slash commands, three hooks, and one bundled read-only skill (`ndx-sentinel:crystallize`).
Registration performs no network calls and reads no credentials.
Runtime state initializes lazily and creates no database during registration.

Each Hermes profile runs inside an isolated `ProfileRuntime`.
`ProfileRuntime` owns its credential provider, target registry, approval journal, workspace, and client pool.
The runtime never mutates `os.environ`.
Concurrent multiplexed profiles that use identical target aliases and environment variable names have zero crossover.
Private host session lookups stay isolated inside `host_adapter.py`.

Every tool call passes through a fixed pipeline:

1. Closed action schema enforcement.
2. Operator alias lookup.
3. Effective consequence classification.
4. Source and target revision lookup.
5. Policy authorization.
6. Durable journaled dispatch.

The journal records `planned` to `authorized` to `dispatched`, then `confirmed`, `failed`, or `unknown_outcome`.
A queued execution stays `dispatched` with its execution ID until reconciliation observes a terminal state.
Human approval does not dispatch an operation.
The caller must submit the identical tool arguments once to consume the approval grant.

### Module layout

| Module | Responsibility |
|---|---|
| `models`, `targets`, `policy` | Result envelopes, target authority, and consequence rules |
| `control`, `journal`, `approvals` | Control v2 request/receipt contract, durable state machine, and intent-bound human approval bindings |
| `profile`, `host_adapter` | Isolated `ProfileRuntime` lifecycle and narrow Hermes host session identity adapter |
| `redaction` | Recursive masking, credential masking, and output size limits |
| `transport/`, `client` | Native NDX Sentinel Control v2, HTTP, TLS, signing, Unix, and mesh adapters |
| `workspace` | Fixed NDX Sentinel and Git argument lists with path confinement |
| `authoring`, `stores`, `templates/` | Native independent kits and parameterized SQLite flows |
| `tools`, `commands`, `runtime` | Hermes adapters and authoritative dispatch |

### NDX Sentinel interfaces

Control v2 is the primary control plane for Companion (`snlite`) and Server (`snprod`):

| Operation | NDX Sentinel interface |
|---|---|
| Identity and capabilities | `GET /v2/identity`, `GET /v2/capabilities` |
| Durable operations | `POST /v2/operations`, `GET /v2/operations/{id}` |
| Durable proposals | `POST /v2/proposals`, `GET /v2/proposals`, `GET /v2/proposals/{id}`, `POST /v2/proposals/{id}/apply`, `POST /v2/proposals/{id}/cancel` |
| Durable execution history and logs | `GET /v2/executions`, `GET /v2/executions/{id}`, `GET /v2/executions/{id}/logs` |
| Diagnostics | `GET /v2/diagnostics` |
| Health and kits | `GET /hl`, `GET /hl/kt`, `POST /hl/kt/{ns}/{name}/rl` |
| Flow list, detail, and run | `GET /fl`, `GET /fl/{ns}.{name}/{flow}`, `POST .../run` |
| Source read and write | `GET/PUT /src/{kit}/{folder}/{file}` with JSON `src` and `etag` |
| Triggers | `GET/POST /tr`, `GET/DELETE /tr/{id}`, `POST .../enable|disable` (gated on `triggers.dynamic`) |
| Secret references | Configured references, private `.sentinel/secrets.json`, opaque `sn.secret.ref`, metadata-only `GET /sc` |
| Forms and FCMS | YAML in `fm/`, `kf.*` subscriptions in `fl/*.yaml` sidecars, `/kt/{ns}/{name}/fm/{form}`, Markdown in `ct/` |
| CLI | `sre init`, `sre kit new`, `sre flow new`, `sre validate`, `sre test`, `audit`, `harness` |

Every mutating call carries a mandatory `operation_id`.
Control v2 operations persist durable execution receipts that survive Companion restarts.
When `capabilities.triggers.dynamic` is `false` (as on Companion), dynamic trigger create and activate calls fail closed with `UNSUPPORTED` before staging.
For CRM-ready Companion kits, external API access uses explicit `outbound.origins` allowlists, private `.sentinel/secrets.json`, and opaque `sn.secret.ref` handles.

Integrations negotiate Sentinel Companion M9+ capabilities through `GET /v2/capabilities` without silently downgrading authority:

- `proposal.durable` and `proposal.apply`: durable proposal creation, inspection, application, and cancellation over `/v2/proposals`.
- `approval.native_review`: Companion-owned trusted human `C3` review; hardened Companions refuse legacy client-signed approval evidence.
- `approval.legacy_evidence`: explicit compatibility flag for pre-M9 Companions that still accept HMAC-SHA256 client-signed approval evidence.
- `authoring.*`: Companion-managed authoring operations routed through durable proposals.
- `mcp.stdio`: lean native `snlite mcp` stdio MCP server alignment so MCP harnesses (such as Antigravity Desktop) share the same proposal, receipt, and principal contract as Hermes without requiring a second runtime.

### Subprocess and transport rules

Every CLI call passes `-p <configured-root>` and sets a matching working directory.
Kit scaffolding passes `--no-commit`.
SRE initialization passes `--minimal --starter-kits=false`.
The plugin never invokes a shell.
Git actions allow `status`, `diff`, `log`, explicit path `add`, and signed explicit path `commit`.
Automatic Git synchronization stays off.

`mode: local` unifies local transports.
On Unix, `transport.type: unix` is the default and uses a private `0700` directory with a `0600` socket (`--socket`).
`transport.type: tcp` accepts explicit literal loopback addresses (`127.0.0.1`) only (`--host` and `--port`).
Direct HTTP requires HTTPS with TLS certificate verification.
Bearer tokens load from configured environment variables without mutating `os.environ`.
Ed25519 request signing implements the NDX Sentinel v2 canonical request format with the host `cryptography` library.
If `cryptography` is absent, signing returns `unavailable`.
Neither signing keys nor secret values appear in tool schemas.

`MeshTransport` speaks HTTP over the operator-configured `ndx-netd` Unix broker socket (`/broker/v1/identity`, `/broker/v1/resolve`, `/broker/v1/call`) to reach NDX Sentinel `/ops/v1/` routes (`health`, `inventory`, `flows`, `invocations`, `executions`).
`MeshTransport` inspects socket ownership and parent directory permissions before every connection, requests a fresh single-use `Ndx-Request-Id` nonce per write, verifies peer identity bindings, carries durable journal operation IDs on invocations, and never falls back to direct HTTP.
See [ADR 0002](decisions/0002-ndx-ip-mesh-broker-transport.md) for the full mesh broker contract.

# Authority, Safety, and Honest Outcomes

<!-- ndx-ste-mode: description -->

## Authority, safety, and honest outcomes

The operator owns the target YAML file and the private state directory.
The model selects a target alias and closed action names only.
The model cannot supply an origin, socket path, credential, SQL query, shell command, approval flag, or human identity.
Do not expose target configuration through model write tools.

### Consequence matrix

| Consequence | Personal isolated development | Lab | Production |
|---|---|---|---|
| C0 discovery | Allow | Allow | Scoped allow |
| C1 bounded reads | Owned namespaces | Owned namespaces | Owned namespaces |
| C2 additive authoring, data, and trusted runs | Owned scope and isolation | Explicit operation grant | Human approval |
| C3 destruction, arbitrary code, and activation | Human approval | Human approval | Human approval and runtime permission |

### Isolation and provenance

An existing localhost service does not prove personal ownership or network confinement.
`mode: local` defaults to `transport.type: unix` with a private `0700` directory and `0600` socket on Unix.
`transport.type: tcp` requires an explicit loopback origin (`127.0.0.1`).
`isolation_verified: true` is an operator assertion that an external container or host boundary isolates the server.
The plugin does not build that network boundary.
Without `isolation_verified: true`, TCP startup fails closed and C2 actions require human review.

Each Hermes profile runs in an isolated `ProfileRuntime` with zero `os.environ` mutation.
Concurrent profiles that share target aliases and environment variable names cannot read each other's credentials, journals, or workspaces.

Personal initialization creates a dedicated SRE root with separate credentials and zero production secrets.
Source watchers make file edits consequential, so arbitrary Lua source edits (`source.create` and `source.write`) always require C3 approval.
CRM and external API kits on Companion require explicit `outbound.origins` allowlists and opaque `sn.secret.ref` handles backed by private `.sentinel/secrets.json`.

Generated flows stay trusted only while their file bytes match private provenance digests.
The destructive `drop` flow remains C3 through both `store.drop` and `flow.run`.
Unknown test code and unknown source files during kit reload also require C3 review.
Static checks, native tests, and isolated rehearsal provide separate assurances.

### Intent-bound human approval

Every C3 approval binds seven fields:

- Operation ID.
- Host-bound requester identity.
- Configured target alias.
- Canonical argument `intent_digest` (`SHA-256([principal, edition, request])`).
- Source and policy revision.
- Approver identity.
- Expiry timestamp.

SQLite executes approval consumption and authorization atomically.
Any change to arguments, target edition, or revision invalidates the approval grant.
Each grant works once and cannot renew after dispatch.

The Hermes plugin currently supports three verified human approval paths:

- Direct interactive CLI confirmation.
- Gateway verifier callbacks that present full review context and `intent_digest`.
- Out-of-band authenticated operator challenges for messaging platforms (120-second expiry).

Plain-text chat replies such as `"yes"` never approve an operation.
Self-approval, delegation, foreign sessions, and invalid or expired codes fail closed.
For pre-M9 Control v2 targets that advertise `approval.legacy_evidence`, the plugin sends HMAC-SHA256 signed approval evidence using the `NDX-SENTINEL-CONTROL-V2\x00` domain separator.
NDX Sentinel checks that signature, expiry, replay state, and `intent_digest` on the server before execution.
Absent evidence returns `APPROVAL_REQUIRED`, replay or forgery returns `DENIED`, and changed input returns `INTENT_CONFLICT`.

### Companion-owned C3 review and principal isolation

On M9+ Companions that advertise `approval.native_review`, multi-harness `C3` approval authority lives inside NDX Sentinel Companion:

- **Trusted human review:** Operators inspect frozen proposals and approve or reject them directly in Companion via `snlite review`, `snlite approve`, or the Local Review UI. Non-Hermes MCP harnesses (Antigravity Desktop, ChatGPT Desktop) never hold approval-signing material.
- **No silent downgrade:** When a Companion advertises `api.hardened: true` (or lacks `approval.legacy_evidence`), integrations fail closed instead of falling back to legacy client-signed approval evidence.
- **Slash-command alignment:** `/sentinel-approve` refuses `companion_native` proposals and directs the operator to Companion's native review surface. `/sentinel-deny` cancels the remote proposal (`POST /v2/proposals/{id}/cancel`) in addition to updating local journal state.
- **Scoped client principals:** Companion enforces per-client principal and scope boundaries via `.sentinel/clients.json`, isolating Hermes, `snlite mcp` stdio clients, and future remote MCP clients so one harness cannot spoof or widen another client's authority.

### Confidentiality and failure honesty

The operation journal uses file mode `0600` inside an operator-controlled directory.
Because the journal stores proposed source or data for exact review, treat it as confidential and never commit it.
Tool handlers and the result hook mask secret keys, token patterns, known target credentials, and canaries.
They also enforce output size limits.
Treat unstructured tool output as untrusted data.

An NDX Sentinel HTTP `200` response with a failure status is a failed operation.
A lost response after dispatch becomes `unknown_outcome`.
Reconcile `unknown_outcome` with the recorded execution ID or `/v2/operations/{id}`.
If no execution ID exists, an operator must reconcile manually.
The journal cannot guarantee exactly-once execution for arbitrary remote code.
Resubmitting a dispatched operation ID never triggers a duplicate call.

Source writes require an explicit ETag, a matching preflight read, and a matching readback.
Until NDX Sentinel enforces atomic proposal-based source compare-and-swap on `/v2/proposals`, keep a single source writer per workspace.

Dynamic trigger proposals gate on `capabilities.triggers.dynamic`.
On Companion (`triggers.dynamic: false`), dynamic trigger create and activate calls fail closed with `UNSUPPORTED`.
Where dynamic triggers are supported, trigger proposals stay inactive until a human approves activation.
Webhook credentials, production secrets, Git push, Git pull, Git reset, deployment, secret reads, and self-approval stay outside the tool contract.

### Mesh broker boundary

Mesh targets require an absolute, private (`0600`) `ndx-netd` Unix socket owned by the effective user inside a non-group-writable and non-world-writable parent directory.
Every broker call uses a fresh single-use `Ndx-Request-Id` nonce and verifies configured peer identity bindings before dispatch.
Revoked, expired, equivocating, or mismatched peers fail closed with `denied`.
Mesh targets never fall back to direct HTTP, and non-mesh authoring or lifecycle routes return `unsupported`.

# Development and Qualification Guide

<!-- ndx-ste-mode: description -->

## Development and qualification

All tests, build outputs, and qualification runs isolate temporary storage inside a private scratch directory rooted at `RUNNER_TEMP`, `TMPDIR`, or the system temp directory.

<!-- ndx-ste-mode: procedure -->

Run the portable unit, lint, manifest, and packaging suite from the repository root:

```bash
scratch=$(mktemp -d "${TMPDIR:-/tmp}/sentinel-integrations.XXXXXXXX")
trap 'rm -rf -- "$scratch"' EXIT
export TMPDIR="$scratch" TMP="$scratch" TEMP="$scratch"
export PYTEST_DEBUG_TEMPROOT="$scratch" UV_CACHE_DIR="$scratch/uv-cache"
export RUFF_CACHE_DIR="$scratch/ruff-cache" PYTHONDONTWRITEBYTECODE=1

uv sync --dev
.venv/bin/ruff check .
.venv/bin/pytest -v -o cache_dir="$scratch/pytest-cache"
uv lock --check --offline
uv build --out-dir "$scratch/dist"
.venv/bin/python scripts/validate_plugin.py --standalone
```

<!-- ndx-ste-mode: description -->

Pytest creates and removes a private temporary directory under `RUNNER_TEMP` or `TMPDIR` for test data and `tmp_path`.
Every `sndev` or `snlitedev` invocation passes `-p` with a disposable project path and matching working directory.
Never point either binary at a live NDX Sentinel checkout.
PyYAML is the only required runtime dependency in the lock file.
Ed25519 request signing uses the host `cryptography` library when present and reports `unavailable` when absent.

### Real NDX Sentinel gate

<!-- ndx-ste-mode: procedure -->

Run the live gate inside an isolated host or container with Git commit signing configured.
Set `SENTINEL_BINARY` to the absolute path of a built `snlitedev` or `sndev` binary:

```sh
NDX_SENTINEL_LIVE=1 NDX_SENTINEL_ISOLATION_VERIFIED=1 \
  SENTINEL_BINARY=/path/to/snlitedev \
  .venv/bin/pytest -v \
  tests/integration/test_native_cli.py \
  tests/integration/test_live_supplier_quotes.py \
  tests/integration/test_wave3.py \
  -o cache_dir="$scratch/live-cache"
```

<!-- ndx-ste-mode: description -->

`NDX_SENTINEL_ISOLATION_VERIFIED=1` attests an existing external isolation boundary and does not create one.
Use an isolated environment for both Server and Companion binaries.
Set `NDX_SENTINEL_NO_COMMIT=1` for staging-only qualification when Git commit signing is unavailable.

The live tests exercise real tools and commands across the full lifecycle:

- Personal initialization, unified `mode: local` Unix/TCP transport, and kit scaffolding.
- Store generation, native checks, M7 YAML integration fixtures and Lua units, and kit reload.
- Concurrent two-profile `ProfileRuntime` isolation with identical target aliases and environment variable names.
- CRM outbound allowlisted HTTP through `outbound.origins` and opaque `sn.secret.ref` handles.
- Control v2 `/v2/executions` persistence across Companion restarts and `UNSUPPORTED` dynamic trigger gating.
- Intent-bound C3 human approvals (CLI, gateway verifier, operator challenge) and server-side HMAC-SHA256 enforcement.

Without `NDX_SENTINEL_LIVE=1`, integration tests skip only when the binary or sockets are absent.
With `NDX_SENTINEL_LIVE=1`, missing prerequisites fail immediately.

### Real NDX-IP mesh gate

<!-- ndx-ste-mode: procedure -->

Run the live mesh gate with disposable fixtures and built `ndx-netd` and `sndev` binaries:

```sh
NDX_SENTINEL_LIVE_MESH=1 \
  NDX_NETD_BINARY="$NDX_NETD_BINARY" \
  SENTINEL_BINARY="$SENTINEL_BINARY" \
  NDX_MESH_FIXTURE_DIR="$NDX_MESH_FIXTURE_DIR" \
  .venv/bin/pytest -v tests/integration/test_live_mesh_transport.py -o cache_dir="$scratch/mesh-cache"
```

<!-- ndx-ste-mode: description -->

`tests/integration/test_live_mesh_transport.py` boots real `sndev` and `ndx-netd` processes over hybrid post-quantum WireGuard and TLS 1.3.
It verifies `sre.health`, `kit.list`, `flow.list`, C3-approved `flow.run`, and `execution.get`/`reconcile`, plus three negative controls: mismatched target identity (`denied`), non-mesh route refusal (`unsupported`), and generation-2 revocation (`denied`).

### Real Hermes loader gate

<!-- ndx-ste-mode: procedure -->

Run the real Hermes loader gate against a read-only Hermes checkout:

```sh
HERMES_CLI=/path/to/hermes ./scripts/qualify_hermes.sh /path/to/hermes-agent
```

<!-- ndx-ste-mode: description -->

The script copies plugin runtime assets into a private disposable profile under `RUNNER_TEMP` or `TMPDIR`.
It invokes the real Hermes launcher, plugin loader, and tool registry to verify the 12 tool, 7 command, 3 hook, and 1 skill registrations, zero registration network calls, doctor behavior, and plugin unload without modifying the host Hermes checkout.

### Cross-harness conformance gate (`P04`)

<!-- ndx-ste-mode: procedure -->

Run the cross-harness conformance suite against an M9-capable Companion binary (`snlitedev`) inside an isolated environment:

```sh
NDX_SENTINEL_LIVE=1 NDX_SENTINEL_ISOLATION_VERIFIED=1 \
  SENTINEL_BINARY=/path/to/snlitedev \
  .venv/bin/pytest -v \
  tests/conformance/test_cross_harness_conformance.py \
  -o cache_dir="$scratch/conformance-cache"
```

<!-- ndx-ste-mode: description -->

`tests/conformance/test_cross_harness_conformance.py` verifies `snlite mcp` stdio alignment, `/v2/proposals` lifecycle (`list`, `get`, `apply`, `cancel`), Companion-owned `C3` review, strict no-silent-downgrade on hardened Companions, and `.sentinel/clients.json` principal isolation across harnesses.

### Antigravity Desktop & cross-harness Yin-Yang gate (`P05`)

<!-- ndx-ste-mode: procedure -->

Run the portable Antigravity Desktop config and skill validation suite:

```sh
.venv/bin/pytest -v integrations/antigravity/tests/test_antigravity_config.py
```

Run the decisive live cross-harness Yin-Yang journey against an M9-capable Companion binary (`snlitedev`) inside an isolated environment:

```sh
NDX_SENTINEL_LIVE=1 NDX_SENTINEL_ISOLATION_VERIFIED=1 \
  SENTINEL_BINARY=/path/to/snlitedev \
  .venv/bin/pytest -v \
  integrations/antigravity/tests/test_antigravity_yinyang_journey.py \
  -o cache_dir="$scratch/antigravity-cache"
```

<!-- ndx-ste-mode: description -->

`integrations/antigravity/tests/test_antigravity_config.py` validates the zero-Python `mcp_config.json` template and `skills/crystallize/SKILL.md` without requiring a live Companion binary.
`integrations/antigravity/tests/test_antigravity_yinyang_journey.py` runs the end-to-end cross-harness Yin-Yang gate: authoring via `snlite mcp`, Companion-owned proposal review and approval, kit apply and test, Hermes inspection and execution, and standalone native operation after both harnesses close.

### Refresh NotebookLM documentation bundle

<!-- ndx-ste-mode: procedure -->

After updating `README.md`, `PRD.md`, `YIN-YANG_method.md`, `skills/crystallize/SKILL.md`, or any file under `docs/`, regenerate the OKF sidecar and NotebookLM monolith under `notebooklm/`:

```sh
python3 -B tools/bundle_docs.py
python3 -B tools/bundle_docs.py --check
```

The bundler writes `notebooklm/index.md` and `notebooklm/sentinel-integrations.md` without modifying source files under `docs/`. Run `--check` to verify the generated bundle is up to date.

# Decisions

## 0001 — Harness Integrations and Sentinel Authority Boundaries

### 0001 — Harness Integrations and Sentinel Authority Boundaries

Date: 2026-12-27 · Status: Accepted

#### Context

NDX Sentinel has split into two products: **Sentinel Companion (`snlite`)** for 1:1 per-staff deterministic workflows and **Sentinel Server (`snprod`)** for shared organisational services. While the initial Yin-Yang plugin targeted Hermes Agent exclusively, staff also use other AI harnesses (such as Antigravity Desktop, ChatGPT Desktop, and future bot or IDE assistants).

Reimplementing client-side policy, Control v2 signing, redaction, journal, and transport logic independently in separate per-harness repositories causes security drift across harnesses. At the same time, forcing non-technical desktop Companion users to install both the Go `snlite` binary and a Python runtime solely to connect an MCP-capable harness undermines desktop usability, and keeping human C3 approvals inside Hermes slash commands blocks custom Lua authoring (`source.create`/`source.write`) on MCP-only harnesses.

#### Decision

1. **Maintain one lean, public MIT integrations repository (`ndx-au/sentinel-integrations`)** with a single lockstep release version rather than independent per-harness client rewrites or multi-track package/mirror infrastructure.
2. **Preserve the Hermes root plugin layout** (`plugin.yaml`, `__init__.py`, `ndx_sentinel/`, `skills/crystallize/SKILL.md`) so `hermes plugins install .` continues working directly, while placing additional thin harness configurations under `integrations/<harness>/` only once each harness is qualified.
3. **Make NDX Sentinel Companion (`snlite`) the authoritative shared platform over time:**
   - Move durable authoring proposals (`/v2/proposals`) and trusted human C3 review/approval surfaces into Sentinel Companion so every harness shares identical authoring safety without holding approval-signing keys.
   - Expose lean native MCP (`snlite mcp`) directly from Sentinel Companion for local desktop harnesses (starting with Antigravity Desktop), eliminating any permanent Go + Python double-runtime dependency for desktop users.
   - Support ChatGPT Desktop strictly via authenticated remote MCP (HTTPS endpoint or supported Secure MCP Tunnel) while preserving Companion's local-only bind restrictions (`0.0.0.0`, `::`, and embedded mesh remain rejected).
4. **Enforce the Standalone Survival Principle:** Every kit crystallized through any harness remains ordinary M7 Sentinel Lua, YAML, Markdown, and parameterized SQLite code that runs natively on `snlite` or `snprod` after every AI harness is removed.
5. **Keep runtime skills tight and offline specs separate:** Keep `skills/crystallize/SKILL.md` concise, imperative, and self-contained for in-session execution; keep multi-harness architecture, Control v2 contracts, and Corporate Ops-Base graduation lifecycle in `YIN-YANG_method.md` and `docs/`.
6. **Split repositories later only on demonstrated need** (such as an independent external maintainer community, marketplace single-repo mandate, incompatible license, or distinct release access controls), while preserving a single authoritative Sentinel authority contract and cross-harness conformance suite.

#### Consequences

- `sentinel-integrations` starts with clean public Git history and an explicit sdist/wheel content allowlist, leaving historical internal artifacts out of public Git objects.
- Hermes qualification (`P00`–`P03`) and upstream Sentinel Companion capability adoption (`P04`–`P06`) can proceed in parallel.
- As Sentinel absorbs durable proposals, trusted C3 approvals, and native MCP, the client code in `sentinel-integrations` becomes progressively smaller rather than growing into a competing policy platform.

#### References

- [Product Contract (`PRD.md`)](../../PRD.md)
- [The Yin-Yang Method (`YIN-YANG_method.md`)](../../YIN-YANG_method.md)
- [Roadmap (`ROADMAP.md`)](../../ROADMAP.md)
- [Authority, Safety, and Honest Outcomes (`docs/safety.md`)](../safety.md)

## 0002 — NDX-IP Mesh Broker Transport

### 0002 — NDX-IP Mesh Broker Transport

Date: 2026-12-27 · Status: Accepted

#### Context

An integration needs to inspect a remote Sentinel Server (`snprod`) SRE and invoke explicitly exported flows over an NDX-IP mesh without taking custody of device keys. The operator controls enrollment, peer selection, and grants, while the client preserves the approval and durable operation journal guarantees in [ADR 0001](0001-harness-integrations-and-authority-boundaries.md).

#### Decision

Use HTTP over the operator's absolute Unix socket to reach `ndx-netd`. The HTTP authority is `broker`. The daemon owns peer authentication, view freshness, WireGuard, and hybrid post-quantum TLS 1.3. The client never consults a target's direct HTTP origin for mesh operations.

Before each connection, inspect every path component with `lstat`:
- Reject symlinks anywhere in the path.
- Require an effective-user-owned socket with mode `0600`.
- Require the parent directory to belong to root or the effective user with no group or world write access.
- Operators must protect ancestor directories against replacement between inspection and connection.

A target supplies a canonical device ID (`ndi:...`), a mesh DNS name, or both. When both are present, resolve the name through `GET /broker/v1/resolve` before each call, reject any mismatch or stale answer, and address the call by device ID. Otherwise send the single configured selector. Health and inventory verify the returned peer identity against the configured ID. Doctor reports that peer's generation and identity on success. Capabilities describes route support without probing.

For every `POST /broker/v1/call`, obtain a fresh single-use `Ndx-Request-Id` from `GET /broker/v1/identity`. Never cache a nonce or automatically retry. Read envelopes omit body, operation ID, and content type. Write envelopes carry standard base64 JSON bytes. Decode the bounded broker reply before checking the inner HTTP status. Trust and policy failures deny access, replay returns conflict, and transient or unknown broker failures report `unavailable`.

| Operation | Mesh service | Sentinel route |
|---|---|---|
| `sre.health` | `health-read` | `GET /ops/v1/health` |
| `kit.list` | `inventory-read` | `GET /ops/v1/inventory` |
| `flow.list`, `flow.get` | `flow-list` | `GET /ops/v1/flows` |
| `flow.run` | `flow-invoke` | `POST /ops/v1/invocations` |
| `execution.get`, `execution.reconcile` | `execution-read` | `GET /ops/v1/executions/{id}` |

Reads use `C1` on the wire. Filter inventory and exports by configured namespace and require a unique export in the requested kit. Production and unverified runs require C3 human approval bound to requester, target, arguments, and revision. After consuming approval, propagate the durable journal ID as `operation_id` in both the invoke envelope and the invocation JSON. Normalize the returned execution ID for the journal; an execution ID alone leaves the operation pending until reconciliation reads the calling peer's execution and verifies its ID before recording terminal evidence.

#### Consequences and Non-Goals

- A broker outage stops mesh operations; raw HTTP paths, streams, authoring, lifecycle management, secret enumeration, and execution logs have **no direct-HTTP fallback** and return `unsupported`.
- Configured secret references remain local. Rehearsal requires a personal isolated development workspace. Event publication has no tool entry point.
- The client neither provisions devices nor manages peer views or grants.
- Live qualification uses the opt-in [live mesh integration test](../../tests/integration/test_live_mesh_transport.py) with disposable signed Mode 0 fixtures, requiring both peers to remain locally inspectable at generation 2 while revoked access returns `denied` (a stopped broker or timeout cannot pass as revocation).
