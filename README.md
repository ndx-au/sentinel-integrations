<!-- ndx-ste-mode: description -->

# sentinel-integrations

`sentinel-integrations` connects AI harnesses to NDX Sentinel Companion (`snlite`) and NDX Sentinel Server (`snprod`) using the [Yin-Yang Method](YIN-YANG_method.md).
NDX Pty Ltd (`ndx-au`) maintains this open-source (MIT) repository.

AI harnesses handle exploratory reasoning (Yin).
NDX Sentinel runs the resulting deterministic Lua, YAML, and SQLite applications (Yang) and stores structured data independently of any AI harness.
Over time, Git-versioned Companion kits accumulate into a Corporate Ops-Base that complements the corporate knowledge-base.

## Integration status

| Harness | Integration model | Status |
|---|---|---|
| **Hermes Agent** (`>=1.0.3`) | Native Python plugin (`plugin.yaml`, `__init__.py`, 12 tools, 7 commands, 3 hooks, `ndx-sentinel:crystallize`) | Migrated baseline (`P00`–`P04`) |
| **Antigravity Desktop** | Local `stdio` MCP (`snlite mcp`) + thin configuration and skill (`integrations/antigravity/`: zero-Python `mcp_config.json`, `skills/crystallize/SKILL.md`, and setup docs) | Qualified (`P05`) |
| **ChatGPT Desktop** | Authenticated remote MCP (HTTPS endpoint or supported tunnel) | Planned (`P04`, `P06`) |
| **Dot / Grok Bot** | Candidate future harnesses | Unnumbered until protocols and identity guarantees are qualified |

## Hermes Agent capabilities

The Hermes plugin provides four native surfaces:

- Twelve closed-schema action tools under `sentinel` for targets, SRE lifecycle, kits, source files, tests, flows, executions (`sentinel_execution`), durable proposals (`sentinel_proposal` with `list`, `get`, `apply`, and `cancel`), triggers, stores, secret references, and confined Git.
- Seven slash commands (`/sentinel`, `/sentinel-doctor`, `/sentinel-target`, `/sentinel-init`, `/sentinel-review`, `/sentinel-approve`, `/sentinel-deny`).
- Three hooks (`pre_tool_call`, `transform_tool_result`, `post_tool_call`) that reinforce handler policy checks.
- One bundled read-only skill named `ndx-sentinel:crystallize`.

NDX Sentinel M7 Server (`snprod`) and Companion (`snlite`) execute the exact same generated assets (`fl/*.lua`, `fl/*.yaml`, `fm/*.yaml`, `ct/*.md`, `test/*.yaml`, `test/*_test.lua`).
Control v2 (`/v2/identity`, `/v2/capabilities`, `/v2/operations`, `/v2/executions`, `/v2/proposals`, `/v2/diagnostics`) enforces mandatory `operation_id` propagation, restart-surviving execution receipts, and `UNSUPPORTED` gating for `triggers.dynamic: false` on Companion.
Hermes negotiates Companion-native `/v2/proposals` (`proposal.durable`, `proposal.apply`, `approval.native_review`, `authoring.*`) with strict no-silent-downgrade on hardened Companions, while preserving legacy `approval.legacy_evidence` HMAC-SHA256 approval compatibility for pre-M9 Companions.
No tool exposes raw shell execution, arbitrary HTTP, arbitrary SQL, secret-value reads, self-approval, Git remote sync, or Server deployment.

## Configure and load (Hermes Agent)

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

## Development and qualification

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

## Documentation and workflow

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

## Attribution

The bundled dotProgress specification and optional agent integration come from upstream revision `64c6d08`. Its MIT notice covers those materials. [Progress specification](.progress/README.md) · [Upstream](https://github.com/ndx-au/dotProgress) · [License](.progress/LICENSE)

This repository is licensed under the [MIT](LICENSE) license.
