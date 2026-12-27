# The Yin-Yang Method: AI Harnesses, Sentinel Companion, and the Corporate Ops-Base

NDX Pty Ltd (`ndx-au`) · Agent & Developer Specification · [Product Contract](PRD.md) · [Architecture](docs/architecture.md) · [Safety](docs/safety.md)

## 1. Mission and Product Topology

NDX Sentinel is split into two distinct products (orthogonal to development and production builds):

- **NDX Sentinel Companion (`snlite`)** — a dedicated, personal deterministic runtime designed to pair 1:1 with an individual staff member's AI assistant(s) (Hermes Agent, Antigravity Desktop, ChatGPT Desktop, and future qualified harnesses).
- **NDX Sentinel Server (`snprod`)** — the shared organisational Sentinel runtime that hosts multi-user, scheduled, event-driven, and institutional workloads.

In a typical organisation, one or more **Sentinel Servers** execute shared business services, while **each staff member runs their AI harness(es) connected to a dedicated Sentinel Companion**.

As a staff member works day to day, their AI assistant should not re-derive repeatable procedures in LLM context over and over. Instead, the assistant proactively captures deterministic steps as ad-hoc native Sentinel kits and Lua flows inside the user's Companion runtime. Combining **non-deterministic AI (Yin)** with **deterministic Lua/SQLite/YAML execution (Yang)** yields hybrid capabilities that cut token consumption, speed up work, and eliminate prompt drift.

Over time, those kits do not vanish when a chat ends or when someone switches AI assistants. Committed to Git, tested, shared across peers, and selectively graduated onto Sentinel Server, they accumulate into a **Corporate Ops-Base** — an executable, versioned repository of corporate operations that complements the passive **Corporate Knowledge-Base**. **The enduring asset is the Sentinel application, its data, and its operational history; the AI harness is replaceable.**

```mermaid
flowchart LR
    subgraph Yin["Yin · Staff AI Harnesses (Non-Deterministic AI)"]
        H["Hermes Agent\n(Native Python plugin)"]
        A["Antigravity Desktop\n(Local MCP via snlite mcp)"]
        C["ChatGPT Desktop\n(Authenticated remote MCP)"]
    end

    subgraph Yang["Yang · Dedicated Staff Sentinel Companion (snlite)"]
        MCP["Control v2 / Lean Native MCP\nDurable proposals & trusted human C3 review"]
        RT["Deterministic Runtime\nLua + SQLite + YAML + outbound.origins"]
        MCP --> RT
    end

    OB[("Git-Backed Corporate Ops-Base\nVersioned, tested Sentinel kits")]
    SS["Shared Sentinel Server(s) (snprod)\nOrg-wide, scheduled, multi-user ops"]

    H --> MCP
    A --> MCP
    C -. "Authenticated remote\nMCP gateway / tunnel" .-> MCP
    RT -- "Signed local commits\n& human Git PRs" --> OB
    OB -- "Peer reuse across\nstaff Companions" --> RT
    OB -- "Code review & CI/CD\ngraduation" --> SS
    H -. "mode: direct (HTTPS) or\nmode: mesh (ndx-netd)" .-> SS
```

### Companion (`snlite`) vs. Server (`snprod`) Boundary

Both products execute the exact same M7 native kit format (`fl/*.lua`, `fl/*.yaml`, `fm/*.yaml`, `ct/*.md`, `lib/`, `test/*.yaml`, `test/*_test.lua`) and expose Control v2 (`/v2/*`), so kits authored on Companion are natively portable to Server without rewriting.

| Dimension | Sentinel Companion (`snlite`) | Sentinel Server (`snprod`) |
|---|---|---|
| Organisational cardinality | 1:1 dedicated per staff member | One or more shared servers per organisation |
| Primary role | Personal deterministic workspace, ad-hoc kit crystallization, local trackers, allowlisted API/CRM lookups | Shared multi-user services, scheduled/event-driven automation, institutional workflows |
| Local & remote transport | Private Unix socket (`0700`/`0600`, default on Unix) or explicit loopback TCP (`127.0.0.1`); local `stdio` MCP (`snlite mcp`, planned) | Verified HTTPS (`mode: direct` with bearer/Ed25519) or `mode: mesh` (`ndx-netd` hybrid PQ broker `/ops/v1/`) |
| Control v2 `identity.edition` | `companion` bound into every `intent_digest` | `server` bound into every `intent_digest` |
| Dynamic triggers (`triggers.dynamic`) | `false` — dynamic trigger create/activate fail closed with `UNSUPPORTED` | Supported where enabled; proposals stage inactive and activate only after C3 approval |
| Outbound APIs & secrets | Explicit `outbound.origins` allowlist + private `.sentinel/secrets.json` + opaque `sn.secret.ref` | Operator-managed secrets, network policy, and scoped grants |
| Default authoring scope | Owned `agent.*` namespaces; `C2` allowed when `personal: true`, `environment: development`, and `isolation_verified: true` | `lab` requires explicit `grants`; `production` mutations require C3 human approval (and mesh authoring routes return `unsupported`) |

---

## 2. The Yin-Yang Execution Model

The Yin-Yang method assigns each half strictly to what it does best:

| Aspect | Yin — AI Harness (Non-Deterministic AI) | Yang — Sentinel Companion (Deterministic Runtime) |
|---|---|---|
| Core strength | Ambiguity resolution, intent discovery, synthesis, exception handling, authoring & refactoring | Exact repeatability, fast execution, structured persistence, schema/type invariants, durable audit trails |
| Primary artifacts | Conversational reasoning, plans, summaries, kit proposals | Native M7 Lua (`fl/*.lua`), event sidecars (`fl/*.yaml`), forms (`fm/*.yaml`), FCMS (`ct/*.md`), SQLite stores (`sn.db`), unit/integration tests |
| Token & latency profile | High marginal cost per repeated step; subject to context limits and stochastic drift | Near-zero marginal token cost per invocation; millisecond-to-second deterministic runtime |
| Authority boundary | Proposes operations on operator-configured aliases; never holds credentials, origins, or approval authority | Enforces `outbound.origins`, opaque `sn.secret.ref`, revision/ETag guards, Control v2 approvals, and durable execution receipts |
| Failure semantics | Probabilistic; may miscount, skip edge cases, or lose state across sessions | Deterministic tests (`sre validate` / `sre test`), typed failure statuses, restart-surviving `/v2/executions` receipts and logs |

### The Standalone Survival Principle

A crystallized kit is never a wrapper around an AI assistant or an LLM callback. Every generated kit must remain ordinary, inspectable NDX Sentinel code that executes natively on `snlite` or `snprod` **after every AI harness is removed**.

- Flows in `fl/*.lua` export `return function(ctx)`, read structured inputs from `ctx.input`, and call capabilities strictly through `sn.*` (`sn.db`, `sn.http`, `sn.secret.ref`, `sn.json`).
- SQLite access uses parameterized `sn.db` queries inside native flows; integration code never opens a live Sentinel database directly.
- Form handlers subscribe to `kf.<kit>.<form>` via `fl/*.yaml` sidecars; manual flows require no sidecar.
- Shared pure logic lives in `lib/` so calculations can be unit-tested independently of live external calls.

### Economic & Reliability Loop

1. **Explore in Yin:** The user describes a fuzzy or novel need. The AI harness reasons through ambiguity, inspects live Companion state, and designs the exact procedure.
2. **Crystallize into Yang:** Once the deterministic core is clear, the harness scaffolds, tests, and commits a native Sentinel kit in the user's Companion.
3. **Invoke Cheaply Forever:** On future requests — even from a different AI harness — Yin invokes the deterministic flow or store query instead of re-deriving logic in-context, spending tokens only on routing and final synthesis.
4. **Evolve Iteratively:** When requirements shift, Yin inspects execution logs, proposes revision-guarded edits, extends `test/*.yaml` / `test/*_test.lua`, obtains human C3 review, and commits the updated kit.

---

## 3. Crystallization Triggers and Agent Decision Contract

Agents (guided at runtime by a tight, self-contained playbook such as [`skills/crystallize/SKILL.md`](skills/crystallize/SKILL.md)) must distinguish between work that stays in Yin and work that should crystallize into Yang.

### When to Crystallize vs. Stay in Yin

| Signal in user work | Stay in Yin (AI reasoning) | Crystallize into Yang (Sentinel Companion kit) |
|---|---|---|
| One-off brainstorm, prose drafting, open-ended advice | Yes — no deterministic asset needed | No |
| Procedure expected to run more than once with stable rules | Prototype once if ambiguous | **Yes** — scaffold a manual flow (`fl/*.lua`) with deterministic tests |
| Arithmetic, aggregation, filtering, or schema transformation over structured records | Never rely on LLM arithmetic for repeatable reports | **Yes** — move calculations into pure Lua (`lib/` + `fl/*.lua`) tested with `test/*.yaml` |
| Structured records that must survive across sessions or restarts | Ephemeral chat memory is insufficient | **Yes** — generate a parameterized SQLite store (`sentinel_store.create` + `sentinel_flow.summary`) |
| External company API / CRM lookup or enrichment | Never ask for secrets in chat or make ad-hoc HTTP calls | **Yes** — probe `outbound.http` / `outbound.secrets`, use `outbound.origins` + opaque `sn.secret.ref` |
| Human data entry via web UI | Chat prompts are brittle for multi-field intake | **Yes** — generate a native intake form (`fm/*.yaml`) + `kf.*` sidecar subscription |
| Repeatable audit trail or restart-durable receipt required | Chat transcripts are not execution ledgers | **Yes** — execute via Control v2 (`/v2/operations`, `/v2/executions`) with mandatory `operation_id` |
| Recurring unattended schedule or org-wide webhook | Do not stage dynamic triggers on Companion (`triggers.dynamic: false`) | Capture the deterministic flow in Companion first, then promote the kit to Sentinel Server (`snprod`) |

### Mandatory Reuse-Before-Create Gate

To prevent ad-hoc kit sprawl and ensure the ops-base compounds:

1. Always inspect the active Companion first (`target`/`capabilities` → `sre.health` → `kit.list` → `flow.list`).
2. If an existing kit already solves the task, **invoke it** instead of creating a duplicate.
3. If an existing owned `agent.*` kit solves a closely related task, **extend or parameterize it** with regression tests before scaffolding a new kit.
4. Only scaffold a new `agent.*` kit when the domain, store lifecycle, or external-API boundary is genuinely distinct.

---

## 4. End-to-End Crystallization Contract (Hermes Baseline & Cross-Harness Convergence)

In the migrated Hermes baseline, every Yin-to-Yang transition executes through **eleven closed-schema tools**, **seven slash commands**, and **three reinforcing hooks** (`pre_tool_call`, `transform_tool_result`, `post_tool_call`). As Sentinel Companion adopts durable authoring proposals (`/v2/proposals`), Companion-owned trusted review, and lean native MCP (`snlite mcp`), every qualified harness executes the same logical contract through Sentinel's authoritative boundary.

### Common Result Envelope (`ndx_sentinel/models.py`)

- Fields: `ok`, `target`, `operation`, `consequence`, `operation_id`, `execution_id`, `status`, `error_code`, `revision`, `data`, `warnings`, `truncated`.
- Failure statuses: `denied`, `approval_required`, `unsupported`, `conflict`, `failed`, `unknown_outcome`, `unavailable`, `stale_authority`.

### Crystallization Pipeline

| Stage | Hermes Tools & Actions | Typical Class | Contract & Guarantees |
|---|---|---|---|
| **1. Discover & probe** | `sentinel_target` (`list`, `capabilities`), `sentinel_sre` (`health`, `status`), `sentinel_kit` (`list`), `sentinel_flow` (`list`), `sentinel_secret` (`refs`, `list`) | `C0` / `C1` | Read-only discovery on operator-configured aliases. Verify `outbound.http`, `outbound.secrets`, `triggers.dynamic`, and native proposal capabilities before proposing workflows. |
| **2. Initialize personal Companion (if needed)** | `/sentinel-init <alias>` or `sentinel_sre` (`init`) | `C2` | Runs `sre init --minimal --starter-kits=false` inside the operator-configured root with isolated credentials; never starts the server or fabricates `isolation_verified`. |
| **3. Scaffold & generate native artifacts** | `sentinel_kit` (`scaffold`), `sentinel_store` (`create`, `form`, `fcms`), `sentinel_flow` (`summary`) | `C2` (owned `agent.*` on isolated personal dev) | Scaffolds with `--no-commit`. Generates conventional Lua/YAML/Markdown and records provenance digests for trusted generated flows. |
| **4. Author or edit custom Lua** | `sentinel_source` (`get`, `create`, `write`) | `C1` (`get`), **`C3`** (`create`, `write`) | Arbitrary source writes can activate watchers or introduce unverified code, so `create` and `write` are always `C3`. `write` requires an explicit prior ETag and verified readback (and transitions to Companion `/v2/proposals` once advertised). |
| **5. Static validation & deterministic tests** | `sentinel_test` (`validate`, `test`, `audit`), `sentinel_flow` (`rehearse`) | `C1` (`validate`/`test`/`audit`), `C2`/`C3` (`rehearse`) | Runs `sre validate` and `sre test` (`test/*.yaml` + `test/*_test.lua` on disposable SQLite). Separate pure logic tests from live external calls. |
| **6. Human approval gate (for C3)** | Hermes: `/sentinel-review` → `/sentinel-approve` / `/sentinel-deny`; Companion-native (`P04`+): Companion trusted review UI/CLI | Human-only authority | Approval records single-use authorization only (`dispatched: false`). The caller resumes the identical frozen operation once. Plain-text chat replies and model tool calls never approve. |
| **7. Reload, initialize, & execute** | `sentinel_kit` (`reload`), `sentinel_store` (`init`, `insert`, `query`), `sentinel_flow` (`run`) | `C1` (`query`), `C2` (verified generated flow / owned `reload`/`init`/`insert`), **`C3`** (unverified flow / `drop`) | Every mutating dispatch records `planned → authorized → dispatched` before calling Sentinel. Unmodified generated flows stay `C2`; arbitrary/unverified flows require `C3`. |
| **8. Inspect & reconcile durability** | `sentinel_execution` (`operation`, `list`, `get`, `logs`, `reconcile`) | `C1` | Reads `/v2/operations/{id}`, `/v2/executions/{id}`, and `/v2/executions/{id}/logs`. Survives Companion restarts. On `unknown_outcome`, reconcile — never blindly repeat a mutation. |
| **9. Commit to local Git ops-base** | `sentinel_git` (`status`, `diff`, `log`, `add`, `commit`) | `C1` (reads), `C2` (`add`/`commit`) | Explicit owned paths and signed local commits only. Remote `push`, `pull`, `reset`, and deployment remain outside the tool contract. |

---

## 5. Control v2, Isolation, and Authority Architecture

### Three Layers of Responsibility

1. **Harness integration (thin adapter):** Owns host registration, session/delegation discovery, concise behavioral guidance (`SKILL.md`), and human-facing presentation. Never invents policy or silently downgrades authority.
2. **Client-side defense-in-depth (`ndx_sentinel` for Hermes):** Enforces closed schemas, operator-owned target aliases, `ProfileRuntime` isolation (zero `os.environ` mutation), recursive redaction, ETag/provenance checks, and durable journaled dispatch.
3. **Sentinel runtime (`snlite` / `snprod` — authoritative boundary):** Independently enforces execution authority, Control v2 edition-bound `intent_digest` (`SHA-256([principal, edition, request])`), signed or Companion-native human C3 approvals, `outbound.origins`, opaque `sn.secret.ref`, and durable SQLite execution/proposal ledgers.

### Multi-Harness Isolation & Approval Portability

- **Shared by design across a staff member's harnesses:** Companion instance (`snlite`), native kits, business SQLite stores, and Git-backed ops-base commits.
- **Isolated by default across harnesses & profiles:** Client credentials, host sessions, pending approval queues, and client operation journals.
- **Why approvals move upstream into Companion (`P04`):** Because `source.create` and `source.write` are `C3`, keeping human approvals inside Hermes slash commands blocks custom Lua authoring on MCP-only harnesses (Antigravity Desktop, ChatGPT Desktop). Moving durable authoring proposals (`/v2/proposals`) and trusted human review into Sentinel Companion gives every harness the exact same safe Yin-Yang authoring capability while shrinking every harness adapter.

---

## 6. The Corporate Ops-Base: Operations as a Complement to Knowledge

Organisations invest heavily in **corporate knowledge-bases** (wikis, docs, runbooks, RAG). A knowledge-base is **passive**: every time a person or AI assistant follows a wiki page, it must re-interpret prose, spend reasoning tokens, and risk executing steps inconsistently.

The Yin-Yang method builds its active counterpart: the **Corporate Ops-Base** — a Git-versioned library of tested, executable NDX Sentinel kits that encode *how the organisation actually runs*.

| Dimension | Corporate Knowledge-Base | Corporate Ops-Base (Sentinel Kits) |
|---|---|---|
| Medium | Prose, docs, wikis, SOPs, RAG embeddings | Native Sentinel kits (`fl/*.lua`, `fl/*.yaml`, `fm/*.yaml`, `ct/*.md`, `test/*`) |
| Nature | Passive — describes *how* to do work | Active — deterministically *performs* the work |
| Marginal cost per run | High (human time or repeated LLM reasoning tokens) | Near-zero marginal token cost; fast local/server Lua execution |
| Verification | Manual review; rots silently when APIs or rules change | Machine-checked via `sre validate` and `sre test` (`test/*.yaml`, `test/*_test.lua`) |
| Auditability | Unstructured notes or chat logs | Control v2 durable `operation_id`, `/v2/executions` receipts, logs, and signed Git history |
| Portability | Must be re-read by every employee or assistant | Runs identically on any staff Companion (`snlite`) or shared Server (`snprod`), across any AI harness or without one |

### Three-Stage Accrual and Graduation Lifecycle

```mermaid
flowchart TD
    S1["Stage 1: Personal Capture (1:1 Staff Harnesses <-> Companion)\nAd-hoc agent.* kit -> sre validate & test -> signed local commit"]
    S2["Stage 2: Peer Reuse & Ops-Base Accrual (Git-Backed)\nHuman git push / PR review -> shared org kit repo -> adopted across staff Companions"]
    S3["Stage 3: Institutional Hardening & Server Graduation (snprod)\nCI/CD review -> shared Sentinel Server -> scheduled triggers, multi-user SLAs, direct/mesh access"]

    S1 -- "Proven locally & reviewed\nby human (outside plugin)" --> S2
    S2 -- "Needs shared state, cron/webhooks,\nor org-wide SLA" --> S3
    S2 -- "Pulled into other\nstaff Companions" --> S1
```

1. **Stage 1 — Personal Capture (1:1 Harnesses ↔ Companion):** A staff member hits a recurring task. Their assistant crystallizes an `agent.*` kit in their isolated Companion (`snlite`), writes deterministic tests, runs it with durable receipts, and records the files via signed local Git commit.
2. **Stage 2 — Peer Reuse and Curation (Git-Backed Ops-Base):** A human pushes proven kits through standard Git pull requests (outside plugin tool authority) into a shared organisational ops-base repo. Peers pull them into their Companions, where their assistants discover and invoke them immediately instead of reinventing logic.
3. **Stage 3 — Institutional Hardening and Server Graduation (`snlite` → `snprod`):** When an operation needs unattended schedules/webhooks (`triggers.dynamic`), shared multi-user state, or centralised production secrets, humans promote the exact same M7 kit via code review and CI/CD onto **Sentinel Server (`snprod`)**, accessed strictly through scoped `mode: direct` (HTTPS) or `mode: mesh` (`ndx-netd` PQ broker `/ops/v1/`).

### Explicit Automation Boundary

Harness integrations stop at **local signed Git commits** inside the staff member's Companion workspace. Remote Git push/pull/reset, PR review, secret provisioning in `.sentinel/secrets.json`, `outbound.origins` policy updates, and promotion/deployment to Sentinel Server remain **human- and CI-governed outside the integration tool surface**.

---

## 7. Developer and Agent Invariants Checklist

1. **Standalone survival:** Generated kits run natively on `snlite` and `snprod` with zero dependency on Hermes, MCP, Python, or LLM callbacks.
2. **Reuse before create:** Agents inspect existing kits and flows before proposing a new `agent.*` kit.
3. **Tight runtime skill, deep offline spec:** Keep runtime skills (such as [`skills/crystallize/SKILL.md`](skills/crystallize/SKILL.md)) concise, imperative, and self-contained; keep multi-harness architecture and governance rationale in this specification.
4. **Probe capabilities, fail closed:** Check `/v2/capabilities` before proposing APIs, triggers, or native proposals; never silently downgrade failed native approval to a legacy mutation route.
5. **Preserve provenance boundaries:** Generated flows remain `C2` only while file bytes match recorded digests; arbitrary Lua authoring or unverified execution escalates to `C3`.
6. **Bind intent to principal and edition:** Every Control v2 mutation carries a mandatory `operation_id`, edition-bound `intent_digest`, and verified human approval for `C3`.
7. **Reconcile, never blindly retry:** On `unknown_outcome`, query `/v2/operations/{id}` or `/v2/executions/{id}`; never duplicate a dispatched mutation.
8. **Zero authority leakage to the model:** Origins, socket paths, filesystem roots, credentials, signing keys, and `isolation_verified` belong strictly to operator configuration.
9. **Stop at local signed Git commits:** Never expose autonomous Git push, remote sync, secret reads, self-approval, or Server deployment through integration tools.

## References

- [Product Contract (`PRD.md`)](PRD.md)
- [Roadmap (`ROADMAP.md`)](ROADMAP.md)
- [Native Runtime Architecture (`docs/architecture.md`)](docs/architecture.md)
- [Authority, Safety, and Honest Outcomes (`docs/safety.md`)](docs/safety.md)
- [Bundled Runtime Skill (`skills/crystallize/SKILL.md`)](skills/crystallize/SKILL.md)
- [ADR 0001 — Harness Integrations and Sentinel Authority Boundaries](docs/decisions/0001-harness-integrations-and-authority-boundaries.md)
- [ADR 0002 — NDX-IP Mesh Broker Transport](docs/decisions/0002-ndx-ip-mesh-broker-transport.md)
