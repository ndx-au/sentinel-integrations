---
title: "Development and Qualification Guide"
description: "Portable unit tests, wheel and sdist verification, live NDX Sentinel Companion/Server gates, NDX-IP mesh qualification, Hermes loader checks, and NotebookLM doc bundling."
type: Guide
tags: [ndx-sentinel, development, qualification, testing, notebooklm]
status: stable
---

<!-- ndx-ste-mode: description -->

# Development and qualification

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

## Real NDX Sentinel gate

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

## Real NDX-IP mesh gate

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

## Real Hermes loader gate

<!-- ndx-ste-mode: procedure -->

Run the real Hermes loader gate against a read-only Hermes checkout:

```sh
HERMES_CLI=/path/to/hermes ./scripts/qualify_hermes.sh /path/to/hermes-agent
```

<!-- ndx-ste-mode: description -->

The script copies plugin runtime assets into a private disposable profile under `RUNNER_TEMP` or `TMPDIR`.
It invokes the real Hermes launcher, plugin loader, and tool registry to verify the 12 tool, 7 command, 3 hook, and 1 skill registrations, zero registration network calls, doctor behavior, and plugin unload without modifying the host Hermes checkout.

## Cross-harness conformance gate (`P04`)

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

## Antigravity Desktop & cross-harness Yin-Yang gate (`P05`)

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

## Refresh NotebookLM documentation bundle

<!-- ndx-ste-mode: procedure -->

After updating `README.md`, `PRD.md`, `YIN-YANG_method.md`, `skills/crystallize/SKILL.md`, or any file under `docs/`, regenerate the OKF sidecar and NotebookLM monolith under `notebooklm/`:

```sh
python3 -B tools/bundle_docs.py
python3 -B tools/bundle_docs.py --check
```

The bundler writes `notebooklm/index.md` and `notebooklm/sentinel-integrations.md` without modifying source files under `docs/`. Run `--check` to verify the generated bundle is up to date.
