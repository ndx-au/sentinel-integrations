---
title: "Authority, Safety, and Honest Outcomes"
description: "Consequence matrix, profile isolation, intent-bound human C3 approvals, redaction, and mesh broker security boundaries."
type: Reference
tags: [ndx-sentinel, safety, approvals, security, control-v2]
status: stable
---

<!-- ndx-ste-mode: description -->

# Authority, safety, and honest outcomes

The operator owns the target YAML file and the private state directory.
The model selects a target alias and closed action names only.
The model cannot supply an origin, socket path, credential, SQL query, shell command, approval flag, or human identity.
Do not expose target configuration through model write tools.

## Consequence matrix

| Consequence | Personal isolated development | Lab | Production |
|---|---|---|---|
| C0 discovery | Allow | Allow | Scoped allow |
| C1 bounded reads | Owned namespaces | Owned namespaces | Owned namespaces |
| C2 additive authoring, data, and trusted runs | Owned scope and isolation | Explicit operation grant | Human approval |
| C3 destruction, arbitrary code, and activation | Human approval | Human approval | Human approval and runtime permission |

## Isolation and provenance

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

## Intent-bound human approval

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

## Companion-owned C3 review and principal isolation

On M9+ Companions that advertise `approval.native_review`, multi-harness `C3` approval authority lives inside NDX Sentinel Companion:

- **Trusted human review:** Operators inspect frozen proposals and approve or reject them directly in Companion via `snlite review`, `snlite approve`, or the Local Review UI. Non-Hermes MCP harnesses (Antigravity Desktop, ChatGPT Desktop) never hold approval-signing material.
- **No silent downgrade:** When a Companion advertises `api.hardened: true` (or lacks `approval.legacy_evidence`), integrations fail closed instead of falling back to legacy client-signed approval evidence.
- **Slash-command alignment:** `/sentinel-approve` refuses `companion_native` proposals and directs the operator to Companion's native review surface. `/sentinel-deny` cancels the remote proposal (`POST /v2/proposals/{id}/cancel`) in addition to updating local journal state.
- **Scoped client principals:** Companion enforces per-client principal and scope boundaries via `.sentinel/clients.json`, isolating Hermes, `snlite mcp` stdio clients, and future remote MCP clients so one harness cannot spoof or widen another client's authority.

## Confidentiality and failure honesty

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

## Mesh broker boundary

Mesh targets require an absolute, private (`0600`) `ndx-netd` Unix socket owned by the effective user inside a non-group-writable and non-world-writable parent directory.
Every broker call uses a fresh single-use `Ndx-Request-Id` nonce and verifies configured peer identity bindings before dispatch.
Revoked, expired, equivocating, or mismatched peers fail closed with `denied`.
Mesh targets never fall back to direct HTTP, and non-mesh authoring or lifecycle routes return `unsupported`.
