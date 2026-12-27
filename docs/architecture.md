---
title: "Native Runtime Architecture"
description: "Runtime contract, isolated ProfileRuntime model, module layout, Control v2 interfaces, and transport rules for sentinel-integrations."
type: Reference
tags: [ndx-sentinel, architecture, hermes, control-v2, mesh]
status: stable
---

<!-- ndx-ste-mode: description -->

# Native runtime architecture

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

## Module layout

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

## NDX Sentinel interfaces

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

## Subprocess and transport rules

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
