# Security Policy

## Scope

This policy covers `ndx-au/sentinel-integrations` — the Hermes Agent plugin, shared client policy/transport logic, and future thin harness integrations (such as Antigravity Desktop and ChatGPT Desktop configurations).

Security vulnerabilities in NDX Sentinel itself (`snlite` / `snprod` Control v2, execution runtime, or Lua sandbox) belong to the upstream NDX Sentinel project.

## Reporting a Vulnerability

Do **not** open a public GitHub issue for suspected security vulnerabilities, approval bypasses, credential leaks, or path/transport escapes.

Instead:
- Use GitHub Private Vulnerability Reporting on `ndx-au/sentinel-integrations` if enabled, or
- Contact the maintainers privately through NDX Pty Ltd (`ndx-au`) security channels with a minimal reproduction, affected version/commit, and impact assessment.

## Security Boundaries to Keep in Mind

- **Client-side defense-in-depth vs. server authority:** Integrations enforce closed schemas, operator-owned target registries, `ProfileRuntime` isolation, redaction, and intent-bound approvals, while NDX Sentinel independently validates execution authority on the server.
- **Operator-owned configuration:** Target registries, socket/origin paths, credentials, and `isolation_verified` flags must remain outside model-writable directories and outside Git.
- **No secret values in logs or repos:** Never include real API tokens, signing keys, private hostnames, or internal overlay addresses in issues, pull requests, or test fixtures. Use reserved example domains (`*.example.test`) and synthetic fixtures only.
