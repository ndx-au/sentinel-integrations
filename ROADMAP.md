# NDX Sentinel Integrations Roadmap

2026-12-27 · [Product Contract (PRD)](PRD.md) · [The Yin-Yang Method](YIN-YANG_method.md) · [ADR 0001](docs/decisions/0001-harness-integrations-and-authority-boundaries.md)

This roadmap governs the clean public `ndx-au/sentinel-integrations` repository from `P00` onward.
All phases start at roadmap level; at phase entry, compose GitHub workslices (`Pnn-Snn`), map live
issue URLs below, reconcile `ROADMAP.state.json`, log milestone `.progress/milestone/M###.###.*`
entries, and require independent phase-exit verification per [AGENTS.md](AGENTS.md).

## Dependency graph

```mermaid
flowchart LR
    P00["P00: Public Baseline Migration"]
    P01["P01: Hermes Functional Parity"]
    P02["P02: External Hermes Qualification"]
    P03["P03: Hermes Public Release"]
    P04["P04: Companion-Native Proposals & MCP"]
    P05["P05: Antigravity Desktop"]
    P06["P06: ChatGPT Desktop Remote MCP"]
    UP["Upstream: Sentinel companion-prd.md"]

    P00 --> P01
    P01 --> P02 --> P03
    P01 --> P04
    UP -.-> P04
    P04 --> P05
    P04 --> P06
```

`P02`–`P03` (Hermes external qualification and public release) and `P04`–`P06` (Companion-native
proposals/MCP and additional harnesses) can advance in parallel once `P01` passes.

## Milestones & phase overview

| Phase | Milestone | Outcome | Depends on | Status |
|---|---|---|---|---|
| `P00` | `M00` | Clean public baseline migration, portable CI, packaging allowlist, and Hermes loader verification | None | Complete (`#3`–`#5`, `#7`) |
| `P01` | `M01` | Hermes functional parity against real Sentinel Companion (`snlite`), Control v2, and NDX-IP mesh | `P00` | Complete (`#10`–`#12`) |
| `P02` | `M02` | External Hermes qualification: authorized remote HTTPS lab + live messaging gateway C3 approval | `P01` | Deferred (external lab unavailable; legacy messaging C3 planned for supersession by `P04`) |
| `P03` | `M03` | Hermes public release & productization: clean wheel/directory install, public docs, measured acceptance | `P01`, `P02` | Planned (roadmap-level) |
| `P04` | `M04` | Companion-native integration: adopt upstream `/v2/proposals`, Companion trusted C3 review, and lean `snlite mcp` | `P01`, Sentinel `companion-prd.md` | Complete (`#13`–`#16`) |
| `P05` | `M05` | Antigravity Desktop integration & cross-harness Yin-Yang qualification (Antigravity ↔ Companion ↔ Hermes) | `P04` | In progress (`#17`–`#19`) |
| `P06` | `M06` | ChatGPT Desktop authenticated remote MCP integration preserving Companion local-only network boundaries | `P04` | Planned (roadmap-level) |

---

## Phases

### P00 — Public baseline migration

- **Milestone and entry conditions:** `M00`; clean `ndx-au/sentinel-integrations` repository initialized with `ndx-dev` workflow files.
- **Outcome and scope:** Establish the migrated, public-hygiene-verified Hermes plugin baseline, public PRD/Yin-Yang/architecture/safety/development documentation, fresh public ADRs (`0001`–`0002`), NotebookLM bundler (`tools/bundle_docs.py`), explicit sdist/wheel content allowlist, and portable GitHub Actions CI. Covers PRD baseline and safety/hygiene invariants. Excludes live Sentinel server qualification (`P01`) and new harness integrations (`P04`+).
- **Exit gates:**
  1. Mechanical and agent public-hygiene audit confirms `SAFE TO PUBLISH` (zero internal hostnames, private paths, or secrets).
  2. `ruff check .`, full default `pytest`, `uv lock --check`, `uv build` (verified wheel + sdist allowlist), and `python3 -B tools/bundle_docs.py` pass on clean ephemeral runners.
  3. `scripts/validate_plugin.py --standalone`, `--require-hermes`, and `scripts/qualify_hermes.sh` pass with 11 tools, 7 commands, 3 hooks, 1 skill, and zero registration network calls.
  4. Independent phase-exit review verifies all gates and known-bad controls.
- **Workslice mappings:**
  - `P00-S01` — [#3](https://github.com/ndx-au/sentinel-integrations/issues/3) (deps: none) — Public-hygiene audit and known-bad leak control
  - `P00-S02` — [#4](https://github.com/ndx-au/sentinel-integrations/issues/4) (deps: none) — Automated lint, tests, packaging allowlist, doc bundle, and CI gate
  - `P00-S03` — [#5](https://github.com/ndx-au/sentinel-integrations/issues/5) (deps: none) — Standalone manifest check and real Hermes loader qualification
  - `P00-S04` — [#7](https://github.com/ndx-au/sentinel-integrations/issues/7) (deps: `P00-S01`, `P00-S02`, `P00-S03`) — Independent P00 phase-exit verification and roadmap state reconciliation

### P01 — Hermes functional parity

- **Milestone and entry conditions:** `M01`; `P00` complete; isolated disposable `snlitedev`/`sndev` and `ndx-netd` test binaries available.
- **Outcome and scope:** Re-establish full live qualification of the migrated Hermes plugin against real Sentinel Companion (`snlitedev`) and Server (`sndev`): unified `mode: local` Unix/TCP transport, concurrent two-profile `ProfileRuntime` isolation with zero `os.environ` mutation, CRM outbound allowlisted HTTP + opaque `sn.secret.ref`, Control v2 `/v2/executions` restart persistence, `UNSUPPORTED` dynamic trigger gating, intent-bound HMAC-SHA256 C3 approvals, and NDX-IP mesh broker `/ops/v1/` transport with revocation and identity-mismatch negative controls.
- **Exit gates:**
  1. Live Companion suites (`test_native_cli.py`, `test_live_supplier_quotes.py`, `test_wave3.py`) pass with `NDX_SENTINEL_LIVE=1` and `NDX_SENTINEL_ISOLATION_VERIFIED=1`.
  2. Live mesh suite (`test_live_mesh_transport.py`) passes with `NDX_SENTINEL_LIVE_MESH=1`, including mismatched target identity (`denied`), non-mesh route refusal (`unsupported`), and generation-2 revocation (`denied`).
  3. Independent review repeats decisive positive and known-bad controls at the final revision.
- **Workslice mappings:**
  - `P01-S01` — [#10](https://github.com/ndx-au/sentinel-integrations/issues/10) (deps: `P00`) — Live Sentinel Companion, Control v2, isolation, CRM, and C3 parity
  - `P01-S02` — [#11](https://github.com/ndx-au/sentinel-integrations/issues/11) (deps: `P00`) — Live NDX-IP mesh broker transport and revocation negative controls
  - `P01-S03` — [#12](https://github.com/ndx-au/sentinel-integrations/issues/12) (deps: `P01-S01`, `P01-S02`) — Independent P01 phase-exit verification and M01 closure

### P02 — External Hermes qualification

- **Milestone and entry conditions:** `M02`; `P01` complete; operator-provided authenticated remote HTTPS Sentinel Server lab target and live messaging gateway test environment available.
- **Outcome and scope:** Qualify the two external Hermes surfaces that cannot be closed by local fixtures alone:
  1. **Authorized remote HTTPS lab:** bearer authentication, Ed25519 v2 canonical request signing, strict TLS CA verification (`ca_file`), explicit `lab` operation grants, and scope negative controls against a real remote HTTPS Sentinel Server target.
  2. **Live messaging gateway C3 approval:** end-to-end human review and 120-second out-of-band operator challenge confirmation across a real messaging gateway, proving plain-text chat replies, delegation, replay, expiry, and tampered arguments fail closed. *(Note: if Companion-owned native review in `P04` supersedes Hermes-hosted messaging approval before `P02` runs, explicitly record that supersession in `P02` workslices rather than building a retiring path solely for legacy closure.)*
- **Exit gates:**
  1. Remote HTTPS lab suite passes positive and known-bad controls (bad TLS CA rejected, unsigned/forged Ed25519 rejected, ungranted lab C2 denied, production mutation requires approval).
  2. Live messaging gateway C3 journey passes positive approval and negative controls (plain chat `"yes"`, foreign session, replay, expiry, modified input).
  3. Independent verification reproduces decisive checks and records sanitized evidence.
- **Status note (2026-12-27):** Deferred pending an operator-provided authenticated remote HTTPS Sentinel Server lab target; legacy Hermes-hosted messaging C3 approval is planned to be superseded by Companion-owned native review in `P04` before `P02` executes.
- **Workslice mappings:** Roadmap-level (deferred; compose at `P02` entry).

### P03 — Hermes public release and productization

- **Milestone and entry conditions:** `M03`; `P01` and `P02` complete.
- **Outcome and scope:** Productize the Hermes plugin for public users: verify clean installation from built wheel and released directory archive (`hermes plugins install`), enforce wheel/sdist content allowlists in CI, complete a public documentation walkthrough (`README.md`, `PRD.md`, `YIN-YANG_method.md`, `docs/*.md`, `SECURITY.md`, `CONTRIBUTING.md`), measure end-to-end Hermes agent task success on synthetic business journeys, and publish the first tagged public release (`v2.x`).
- **Exit gates:**
  1. Clean fresh-profile install from both built wheel and released directory archive passes `hermes plugins validate` and smoke qualification without repo-local hacks.
  2. Public documentation walkthrough succeeds verbatim on a clean environment with zero private/host assumptions.
  3. Measured agent-task benchmark and independent release acceptance pass with a clean `SAFE TO PUBLISH` scan.
- **Workslice mappings:** Roadmap-level (compose at `P03` entry).

### P04 — Companion-native proposals, approvals, and lean MCP adoption

- **Milestone and entry conditions:** `M04`; `P01` complete; upstream Sentinel implements `companion-prd.md` (`/v2/proposals`, Companion-owned trusted human review, distinct client/operator principals, lean `snlite mcp`, and extended `/v2/capabilities`).
- **Outcome and scope:** Adopt Sentinel Companion as the single authoritative engine for durable authoring proposals, trusted human C3 approvals, and lean local MCP:
  1. Update Hermes (`ndx_sentinel/`) to negotiate `/v2/capabilities` (`proposal.durable`, `approval.native_review`, `authoring.*`) and route source/kit authoring and C3 review through Companion's native proposal lifecycle while retaining backwards-compatible HMAC flow approval where required.
  2. Establish the shared cross-harness conformance suite covering unknown actions, unverified requesters, C3 self-approval rejection, intent/revision invalidation, concurrent single-use apply, restart recovery, redaction, and cross-client isolation across both Hermes and `snlite mcp`.
- **Exit gates:**
  1. Hermes negotiates Companion-native proposals/approvals without silent downgrade to legacy mutation routes on hardened Companions.
  2. Cross-harness conformance suite passes identically through both the native Hermes plugin and `snlite mcp`.
  3. Legacy Hermes compatibility remains green against Companions advertising `approval.legacy_evidence: true` without `proposal.durable`.
- **Workslice mappings:**
  - `P04-S01` — [#13](https://github.com/ndx-au/sentinel-integrations/issues/13) (deps: `P01`, Sentinel `M9`) — Companion-native capability negotiation, `/v2/proposals` client, and `sentinel_proposal` tool
  - `P04-S02` — [#14](https://github.com/ndx-au/sentinel-integrations/issues/14) (deps: `P04-S01`) — Shared cross-harness conformance suite (Hermes plugin + `snlite mcp`)
  - `P04-S03` — [#15](https://github.com/ndx-au/sentinel-integrations/issues/15) (deps: `P04-S01`, `P04-S02`) — Legacy Companion compatibility proof, public docs, and NotebookLM bundle sync
  - `P04-S04` — [#16](https://github.com/ndx-au/sentinel-integrations/issues/16) (deps: `P04-S01`, `P04-S02`, `P04-S03`) — Independent `P04` phase-exit verification and `M04` closure

### P05 — Antigravity Desktop integration

- **Milestone and entry conditions:** `M05`; `P04` complete; Antigravity Desktop local `stdio` MCP environment available.
- **Outcome and scope:** Deliver the `integrations/antigravity/` package (`mcp_config.json` invoking `snlite mcp`, concise Yin-Yang/crystallize behavioral guidance, setup/troubleshooting docs, and integration tests) with zero permanent Python runtime dependency for desktop users.
- **Exit gates:**
  1. Decisive cross-harness Yin-Yang journey passes: a user asks Antigravity Desktop to create a custom CRM kit → Companion freezes the multi-file proposal and presents it in Companion's trusted human review UI → human approves → Sentinel applies and runs native tests → Hermes inspects and invokes the same kit → the kit executes natively after both harnesses close.
  2. Negative controls confirm Antigravity cannot self-approve, bypass revision/ETag guards, read raw secrets, or consume another client's proposal.
  3. Independent verification confirms clean installation and public documentation accuracy.
- **Workslice mappings:**
  - `P05-S01` — [#17](https://github.com/ndx-au/sentinel-integrations/issues/17) (deps: `P04`) — Deliver `integrations/antigravity/` package, skill, docs, and portable config checks
  - `P05-S02` — [#18](https://github.com/ndx-au/sentinel-integrations/issues/18) (deps: `P05-S01`) — Qualify decisive Antigravity–Companion Review UI–Hermes Yin-Yang journey and negative controls
  - `P05-S03` — [#19](https://github.com/ndx-au/sentinel-integrations/issues/19) (deps: `P05-S01`, `P05-S02`) — Independent `P05` phase-exit verification and `M05` closure

### P06 — ChatGPT Desktop remote MCP integration

- **Milestone and entry conditions:** `M06`; `P04` complete; supported authenticated remote MCP endpoint / Secure MCP Tunnel test environment and target ChatGPT plan available.
- **Outcome and scope:** Deliver `integrations/chatgpt/` documenting and qualifying authenticated remote MCP connectivity (HTTPS endpoint or supported tunnel/managed gateway) to Companion or Sentinel Server without weakening Companion's local-only bind boundary (`0.0.0.0` / `::` / embedded mesh remain rejected).
- **Exit gates:**
  1. Real supported ChatGPT environment completes an approved authoring and execution journey through authenticated remote MCP.
  2. Verified identity mapping prevents cross-user proposal/credential leakage; unsupported capabilities fail closed explicitly; Companion rejects wildcard binds.
  3. Independent verification reproduces positive and negative controls and confirms setup docs.
- **Workslice mappings:** Roadmap-level (compose at `P06` entry).

---

## Unnumbered candidate harnesses (deferred)

- **Dot** and **Grok Bot** remain unnumbered roadmap candidates until their concrete integration surfaces (MCP, webhook, messaging gateway, or native SDK), identity-verification guarantees, and deployment environments are qualified. No speculative adapters or empty directories are added before qualification.
