---
name: crystallize
description: Turn repeated deterministic tasks and structured information into native NDX Sentinel kits.
---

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

## Connect a CRM on NDX Sentinel Companion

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
