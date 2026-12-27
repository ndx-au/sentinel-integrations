---
name: crystallize
description: Crystallize repeated deterministic workflows into native NDX Sentinel Companion kits over snlite mcp with Companion-owned human C3 review.
---

Keep exploratory judgment inside Antigravity Desktop.
Propose an NDX Sentinel kit when a workflow repeats with predictable rules, needs persistent SQLite records (`sn.db`), calls an allowlisted HTTP API (`sn.http`), or must keep running after Antigravity closes.

## Closed MCP toolset

Use only the 16 closed tools exposed by `snlite mcp`:

- Discovery and read-only inspection: `sentinel_capabilities`, `sentinel_kits_list`, `sentinel_flows_list`, `sentinel_source_read`, `sentinel_secrets_list`
- Proposal lifecycle (`C3` authoring): `sentinel_proposal_create`, `sentinel_proposal_get`, `sentinel_proposal_list`, `sentinel_proposal_apply`, `sentinel_proposal_cancel`
- Operations, execution, and verification: `sentinel_operation_get`, `sentinel_executions_list`, `sentinel_execution_logs`, `sentinel_flow_run`, `sentinel_sre_validate`, `sentinel_sre_test`

Never assume harness slash commands, local shell execution, or direct filesystem edits to the SRE.

## Yin-Yang crystallization workflow

1. Call `sentinel_capabilities` first to confirm `approval.native_review`, outbound HTTP/secret availability, and trigger support.
2. Inspect existing kits (`sentinel_kits_list`), flows (`sentinel_flows_list`), and secret names (`sentinel_secrets_list`). Read existing files with `sentinel_source_read` before proposing edits so you capture the current ETag.
3. Propose kit files with `sentinel_proposal_create` (for `fl/*.lua`, `fl/*.yaml`, `lib/*.lua`, and `test/*.yaml`).
4. Stop and present the proposal ID and summary to the human operator. Ask the human to review and approve the `C3` proposal in Companion's trusted review surface (`snlite review --ui` or `snlite review` / `snlite approve <proposal_id>`).
5. After the human confirms approval, check status with `sentinel_proposal_get` (or `sentinel_proposal_list`) and apply the approved proposal with `sentinel_proposal_apply`. If rejected or superseded, cancel with `sentinel_proposal_cancel`.
6. Verify the applied kit with `sentinel_sre_validate` and `sentinel_sre_test`.
7. Run the flow with `sentinel_flow_run`, inspect `sentinel_executions_list`, `sentinel_execution_logs`, and reconcile any uncertain outcome with `sentinel_operation_get` instead of blindly retrying mutations.

## Native M7 Lua and test conventions

- Every `fl/*.lua` flow returns one function: `return function(ctx)`.
- Read manual or form inputs from `ctx.input`.
- Use `sn.db` for persistent SQLite queries and `sn.http` for outbound HTTPS calls to operator-allowlisted origins.
- Pass credentials only as opaque handles via `sn.secret.ref("<name>")` (using names discovered from `sentinel_secrets_list`).
- Put deterministic integration checks in `test/*.yaml` using synthetic fixtures and reserved example domains (`*.example.test`). Each test runs against a disposable SQLite database.

```lua
return function(ctx)
  local response = sn.http.get("https://api.example.test/items", {
    auth = sn.secret.ref("service_token")
  })
  local items = sn.json.decode(response.body)
  return { count = #items }
end
```

## Hard safety boundaries

- Never attempt self-approval or claim that a chat reply approves a `C3` proposal. Only the human operator can approve in Companion (`snlite review --ui` or `snlite approve`).
- Never request, read, print, or embed raw secret values in Lua, YAML, tests, or chat.
- Never fabricate ETags; if `SOURCE.CONFLICT` occurs, re-read with `sentinel_source_read` and submit a fresh proposal.
- Never invent origins, credentials, or human principals.
