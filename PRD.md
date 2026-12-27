# NDX Sentinel Integrations — Product Requirements Document

NDX Pty Ltd (`ndx-au`) · 2026-12-27 · Public MIT Specification

NDX Sentinel Integrations enables people to turn work performed with AI assistants into native,
deterministic, persistent NDX Sentinel applications that remain usable independently of the
originating assistant.

See [The Yin-Yang Method](YIN-YANG_method.md) for the mission, architecture, and agent contract
behind this product: the split between per-staff Sentinel Companion (`snlite`) and shared Sentinel
Server (`snprod`), crystallization triggers for capturing deterministic Lua kits to save tokens and
speed up work, Control v2 / `C0`–`C3` contract alignment, and how Git-versioned Companion kits
accumulate into a Corporate Ops-Base that complements the corporate knowledge-base.

## Core product requirements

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

## Supported and planned harnesses

| Harness | Integration model | Status |
|---|---|---|
| **Hermes Agent** (`>=1.0.3`) | Native Python directory plugin (`plugin.yaml`, `__init__.py`, 12 tools, 7 commands, 3 hooks, `ndx-sentinel:crystallize`) | Migrated baseline (`P00`–`P04`) |
| **Antigravity Desktop** | Local `stdio` MCP (`snlite mcp`) + thin configuration and skill (`integrations/antigravity/`: zero-Python `mcp_config.json`, `skills/crystallize/SKILL.md`, and setup docs) | Qualified (`P05`) |
| **ChatGPT Desktop** | Authenticated remote MCP (HTTPS endpoint or supported Secure MCP Tunnel) preserving Companion local-only bind rules | Planned (`P04`, `P06`) |
| **Dot / Grok Bot** | Candidate future harnesses | Deferred until protocols, SDKs, and identity guarantees are qualified |

## Current Hermes baseline contract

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

## Authority, isolation, and Control v2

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

## Cross-harness qualification bar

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
