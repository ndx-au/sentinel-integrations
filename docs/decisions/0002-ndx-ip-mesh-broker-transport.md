# 0002 — NDX-IP Mesh Broker Transport

Date: 2026-12-27 · Status: Accepted

## Context

An integration needs to inspect a remote Sentinel Server (`snprod`) SRE and invoke explicitly exported flows over an NDX-IP mesh without taking custody of device keys. The operator controls enrollment, peer selection, and grants, while the client preserves the approval and durable operation journal guarantees in [ADR 0001](0001-harness-integrations-and-authority-boundaries.md).

## Decision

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

## Consequences and Non-Goals

- A broker outage stops mesh operations; raw HTTP paths, streams, authoring, lifecycle management, secret enumeration, and execution logs have **no direct-HTTP fallback** and return `unsupported`.
- Configured secret references remain local. Rehearsal requires a personal isolated development workspace. Event publication has no tool entry point.
- The client neither provisions devices nor manages peer views or grants.
- Live qualification uses the opt-in [live mesh integration test](../../tests/integration/test_live_mesh_transport.py) with disposable signed Mode 0 fixtures, requiring both peers to remain locally inspectable at generation 2 while revoked access returns `denied` (a stopped broker or timeout cannot pass as revocation).
