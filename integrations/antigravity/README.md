# NDX Sentinel Companion for Antigravity Desktop

Connect Antigravity Desktop directly to NDX Sentinel Companion (`snlite`) over native stdio MCP (`snlite mcp`).

**Zero-Python runtime:** This integration uses only the `snlite` binary. No Python interpreter, `uv`, `pip`, or virtualenv is required on the desktop host.

## Prerequisites

- `snlite` (NDX Sentinel Companion M9+ with `snlite mcp`, `operator init`, `client add`, and `review --ui`) on your `PATH`
- Antigravity Desktop with MCP server support

## Setup walkthrough

### 1. Initialize a Companion SRE in hardened mode

Create a dedicated Companion SRE directory:

```bash
snlite -p /path/to/your-companion-sre sre init --minimal --starter-kits=false
```

Enable hardened API mode in `/path/to/your-companion-sre/sre.yaml` (or your Companion config) so Companion enforces scoped client principals and native human `C3` review:

```yaml
api:
  hardened: true
```

### 2. Bootstrap the trusted human operator

Initialize the local operator identity that owns `C3` approval authority:

```bash
snlite -p /path/to/your-companion-sre operator init --operator owner
```

### 3. Enroll a dedicated Antigravity client principal

Register an isolated MCP client principal for Antigravity Desktop:

```bash
snlite -p /path/to/your-companion-sre client add antigravity --harness antigravity
```

Copy the returned bearer token. Companion stores client principal metadata in `.sentinel/clients.json` and keeps Antigravity isolated from other harnesses.

### 4. Start Companion on a private Unix socket

Start Companion listening on a private Unix domain socket inside the SRE's `.sentinel/` directory:

```bash
snlite -p /path/to/your-companion-sre harness start \
  --socket /path/to/your-companion-sre/.sentinel/control.sock
```

### 5. Configure Antigravity Desktop MCP and skill

Copy [`mcp_config.json`](mcp_config.json) into Antigravity Desktop's MCP configuration file, replacing `/path/to/your-companion-sre` with your SRE path and `<paste-scoped-client-token-from-snlite-client-add>` with the token from step 3:

```json
{
  "mcpServers": {
    "ndx-sentinel": {
      "command": "snlite",
      "args": [
        "-p",
        "/path/to/your-companion-sre",
        "mcp",
        "--socket",
        "/path/to/your-companion-sre/.sentinel/control.sock",
        "--token-env",
        "SNLITE_MCP_TOKEN"
      ],
      "env": {
        "SNLITE_MCP_TOKEN": "<paste-scoped-client-token-from-snlite-client-add>"
      }
    }
  }
}
```

Optionally install [`skills/crystallize/SKILL.md`](skills/crystallize/SKILL.md) into your Antigravity skills directory so the model follows the Yin-Yang crystallization workflow and M7 Lua conventions.

### 6. Review, approve, apply, and test `C3` proposals

When Antigravity proposes new or edited kit files via `sentinel_proposal_create`, Companion freezes the proposal for human review. Antigravity cannot self-approve.

Review and approve the proposal using Companion's trusted human review UI:

```bash
snlite -p /path/to/your-companion-sre review --ui
```

Or via the Companion CLI:

```bash
snlite -p /path/to/your-companion-sre review
snlite -p /path/to/your-companion-sre approve <proposal_id>
```

Once approved, tell Antigravity to apply the proposal (`sentinel_proposal_apply`), validate (`sentinel_sre_validate`), and run native tests (`sentinel_sre_test`).

## Troubleshooting

- **Socket permissions (`0700` / `0600`):** Companion requires the `.sentinel` directory to be `0700` and `control.sock` to be `0600`, owned by the current user. If `snlite mcp` refuses to connect, verify permissions with `ls -ld /path/to/your-companion-sre/.sentinel /path/to/your-companion-sre/.sentinel/control.sock`.
- **Token rotation and revocation:** If a token is exposed or needs replacement, rotate or revoke the client principal in Companion and update `SNLITE_MCP_TOKEN` in Antigravity's MCP config:
  ```bash
  snlite -p /path/to/your-companion-sre client rotate antigravity
  snlite -p /path/to/your-companion-sre client revoke antigravity
  ```
- **`APPROVAL_REQUIRED`:** Returned when `sentinel_proposal_apply` is called before a human operator approves the proposal. Open `snlite -p /path/to/your-companion-sre review --ui` (or run `snlite review` and `snlite approve <proposal_id>`), then retry `sentinel_proposal_apply`.
- **`SOURCE.CONFLICT`:** Returned when the target file changed after the proposal was created (stale ETag). Re-read the file with `sentinel_source_read`, create a new proposal with `sentinel_proposal_create`, and approve the updated proposal.
- **Standalone survival after closing Antigravity:** Quit Antigravity Desktop and verify your crystallized kit continues to run natively in Companion:
  ```bash
  snlite -p /path/to/your-companion-sre sre validate
  snlite -p /path/to/your-companion-sre sre test
  ```
