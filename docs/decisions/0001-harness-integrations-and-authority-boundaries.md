# 0001 — Harness Integrations and Sentinel Authority Boundaries

Date: 2026-12-27 · Status: Accepted

## Context

NDX Sentinel has split into two products: **Sentinel Companion (`snlite`)** for 1:1 per-staff deterministic workflows and **Sentinel Server (`snprod`)** for shared organisational services. While the initial Yin-Yang plugin targeted Hermes Agent exclusively, staff also use other AI harnesses (such as Antigravity Desktop, ChatGPT Desktop, and future bot or IDE assistants).

Reimplementing client-side policy, Control v2 signing, redaction, journal, and transport logic independently in separate per-harness repositories causes security drift across harnesses. At the same time, forcing non-technical desktop Companion users to install both the Go `snlite` binary and a Python runtime solely to connect an MCP-capable harness undermines desktop usability, and keeping human C3 approvals inside Hermes slash commands blocks custom Lua authoring (`source.create`/`source.write`) on MCP-only harnesses.

## Decision

1. **Maintain one lean, public MIT integrations repository (`ndx-au/sentinel-integrations`)** with a single lockstep release version rather than independent per-harness client rewrites or multi-track package/mirror infrastructure.
2. **Preserve the Hermes root plugin layout** (`plugin.yaml`, `__init__.py`, `ndx_sentinel/`, `skills/crystallize/SKILL.md`) so `hermes plugins install .` continues working directly, while placing additional thin harness configurations under `integrations/<harness>/` only once each harness is qualified.
3. **Make NDX Sentinel Companion (`snlite`) the authoritative shared platform over time:**
   - Move durable authoring proposals (`/v2/proposals`) and trusted human C3 review/approval surfaces into Sentinel Companion so every harness shares identical authoring safety without holding approval-signing keys.
   - Expose lean native MCP (`snlite mcp`) directly from Sentinel Companion for local desktop harnesses (starting with Antigravity Desktop), eliminating any permanent Go + Python double-runtime dependency for desktop users.
   - Support ChatGPT Desktop strictly via authenticated remote MCP (HTTPS endpoint or supported Secure MCP Tunnel) while preserving Companion's local-only bind restrictions (`0.0.0.0`, `::`, and embedded mesh remain rejected).
4. **Enforce the Standalone Survival Principle:** Every kit crystallized through any harness remains ordinary M7 Sentinel Lua, YAML, Markdown, and parameterized SQLite code that runs natively on `snlite` or `snprod` after every AI harness is removed.
5. **Keep runtime skills tight and offline specs separate:** Keep `skills/crystallize/SKILL.md` concise, imperative, and self-contained for in-session execution; keep multi-harness architecture, Control v2 contracts, and Corporate Ops-Base graduation lifecycle in `YIN-YANG_method.md` and `docs/`.
6. **Split repositories later only on demonstrated need** (such as an independent external maintainer community, marketplace single-repo mandate, incompatible license, or distinct release access controls), while preserving a single authoritative Sentinel authority contract and cross-harness conformance suite.

## Consequences

- `sentinel-integrations` starts with clean public Git history and an explicit sdist/wheel content allowlist, leaving historical internal artifacts out of public Git objects.
- Hermes qualification (`P00`–`P03`) and upstream Sentinel Companion capability adoption (`P04`–`P06`) can proceed in parallel.
- As Sentinel absorbs durable proposals, trusted C3 approvals, and native MCP, the client code in `sentinel-integrations` becomes progressively smaller rather than growing into a competing policy platform.

## References

- [Product Contract (`PRD.md`)](../../PRD.md)
- [The Yin-Yang Method (`YIN-YANG_method.md`)](../../YIN-YANG_method.md)
- [Roadmap (`ROADMAP.md`)](../../ROADMAP.md)
- [Authority, Safety, and Honest Outcomes (`docs/safety.md`)](../safety.md)
