# Contributing to `sentinel-integrations`

Contributions that improve reliability, security boundaries, documentation clarity, and cross-harness Yin-Yang compatibility are welcome.

## Development setup

1. Install Python 3.11+ and `uv`.
2. Sync dependencies and run the core checks:
   ```sh
   uv sync --dev
   .venv/bin/ruff check .
   .venv/bin/pytest -v
   .venv/bin/python scripts/validate_plugin.py --standalone
   ```
3. When editing documentation under `docs/`, `README.md`, `PRD.md`, or `YIN-YANG_method.md`, refresh the NotebookLM documentation bundle:
   ```sh
   python3 -B tools/bundle_docs.py
   ```

## Core invariants for every PR

- **Preserve standalone kit survival:** Generated Sentinel kits must run natively on `snlite` and `snprod` without any AI harness or Python runtime dependency.
- **Keep runtime skills tight:** Do not bloat `skills/crystallize/SKILL.md` with long architectural prose or external spec pointers; place architectural rationale in `YIN-YANG_method.md` or `docs/`.
- **Default-deny policy:** Never add arbitrary shell, arbitrary HTTP, arbitrary SQL, secret-value reads, model self-approval, autonomous Git push, or deployment actions to any tool schema.
- **Synthetic fixtures & public hygiene:** Use only synthetic fixtures and reserved example domains (`*.example.test`). Never commit private hostnames, local workstation paths, internal local-network or overlay URLs, or credentials.
- **Include negative controls:** Security and policy changes must include tests proving the known-bad case fails closed.
- **Workflow & ADRs:** Follow [AGENTS.md](AGENTS.md) for roadmap/workslice tracking, append-only `.progress/` session entries, and consequential decisions under `docs/decisions/`.
