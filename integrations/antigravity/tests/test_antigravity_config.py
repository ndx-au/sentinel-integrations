"""Portable unit tests for the Antigravity Desktop integration package."""

from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

import pytest
import yaml

PACKAGE_DIR = Path(__file__).resolve().parents[1]
MCP_CONFIG_PATH = PACKAGE_DIR / "mcp_config.json"
SKILL_PATH = PACKAGE_DIR / "skills" / "crystallize" / "SKILL.md"
README_PATH = PACKAGE_DIR / "README.md"

FORBIDDEN_PYTHON_TOKENS = ("python", "python3", "uv", "pip", "venv")

EXPECTED_MCP_TOOLS = (
    "sentinel_capabilities",
    "sentinel_kits_list",
    "sentinel_flows_list",
    "sentinel_source_read",
    "sentinel_secrets_list",
    "sentinel_proposal_create",
    "sentinel_proposal_get",
    "sentinel_proposal_list",
    "sentinel_proposal_apply",
    "sentinel_proposal_cancel",
    "sentinel_operation_get",
    "sentinel_executions_list",
    "sentinel_execution_logs",
    "sentinel_flow_run",
    "sentinel_sre_validate",
    "sentinel_sre_test",
)


def validate_mcp_config(config: dict[str, Any]) -> None:
    """Validate an Antigravity Desktop MCP config for zero-Python snlite mcp."""
    servers = config.get("mcpServers")
    if not isinstance(servers, dict) or "ndx-sentinel" not in servers:
        raise ValueError("mcpServers.ndx-sentinel entry is required")

    entry = servers["ndx-sentinel"]
    if not isinstance(entry, dict):
        raise ValueError("mcpServers.ndx-sentinel must be an object")

    command = entry.get("command")
    if command != "snlite":
        raise ValueError(f"command must be 'snlite', got {command!r}")

    args = entry.get("args")
    if not isinstance(args, list) or not all(isinstance(a, str) for a in args):
        raise ValueError("args must be a list of strings")

    # Enforce zero-Python runtime requirement across command and args.
    for token in [command, *args]:
        lowered = token.lower()
        for forbidden in FORBIDDEN_PYTHON_TOKENS:
            if forbidden == lowered or f"/{forbidden}" in lowered:
                raise ValueError(f"forbidden Python runtime reference: {token!r}")

    if "mcp" not in args:
        raise ValueError("args must invoke the 'mcp' subcommand")

    if "--socket" not in args:
        raise ValueError("args must include '--socket'")
    socket_idx = args.index("--socket")
    if socket_idx + 1 >= len(args) or not args[socket_idx + 1].endswith(".sentinel/control.sock"):
        raise ValueError("--socket must point to a '.sentinel/control.sock' path")

    if "--token-env" not in args:
        raise ValueError("args must include '--token-env'")
    token_env_idx = args.index("--token-env")
    if token_env_idx + 1 >= len(args):
        raise ValueError("--token-env must specify an environment variable name")
    token_env_name = args[token_env_idx + 1]

    env = entry.get("env")
    if not isinstance(env, dict) or token_env_name not in env:
        raise ValueError(f"env must define {token_env_name!r}")

    token_value = env[token_env_name]
    if not isinstance(token_value, str) or not (
        token_value.startswith("<") and token_value.endswith(">")
    ):
        raise ValueError(
            f"env.{token_env_name} must be a placeholder wrapped in '<...>', not a real token"
        )


def _parse_frontmatter(markdown: str) -> dict[str, Any]:
    lines = markdown.splitlines()
    assert lines and lines[0].strip() == "---", "SKILL.md must start with YAML frontmatter"
    end_idx = None
    for idx in range(1, len(lines)):
        if lines[idx].strip() == "---":
            end_idx = idx
            break
    assert end_idx is not None, "SKILL.md frontmatter must be closed with '---'"
    parsed = yaml.safe_load("\n".join(lines[1:end_idx]))
    assert isinstance(parsed, dict), "SKILL.md frontmatter must be a YAML mapping"
    return parsed


def test_mcp_config_schema_and_zero_python() -> None:
    config = json.loads(MCP_CONFIG_PATH.read_text(encoding="utf-8"))
    validate_mcp_config(config)

    entry = config["mcpServers"]["ndx-sentinel"]
    assert entry["command"] == "snlite"
    assert entry["args"][entry["args"].index("--token-env") + 1] == "SNLITE_MCP_TOKEN"
    assert entry["env"]["SNLITE_MCP_TOKEN"].startswith("<")
    assert entry["env"]["SNLITE_MCP_TOKEN"].endswith(">")


def test_known_bad_control_rejects_python_command() -> None:
    config = json.loads(MCP_CONFIG_PATH.read_text(encoding="utf-8"))
    bad_config = copy.deepcopy(config)
    bad_config["mcpServers"]["ndx-sentinel"]["command"] = "python3"

    with pytest.raises(ValueError, match="snlite"):
        validate_mcp_config(bad_config)


def test_known_bad_control_rejects_real_looking_bearer_token() -> None:
    config = json.loads(MCP_CONFIG_PATH.read_text(encoding="utf-8"))
    bad_config = copy.deepcopy(config)
    bad_config["mcpServers"]["ndx-sentinel"]["env"]["SNLITE_MCP_TOKEN"] = (
        "snlite_live_bearer_9f8a7b6c5d4e3f2a1b0c"
    )

    with pytest.raises(ValueError, match="placeholder"):
        validate_mcp_config(bad_config)


def test_crystallize_skill_frontmatter_and_contract() -> None:
    content = SKILL_PATH.read_text(encoding="utf-8")
    frontmatter = _parse_frontmatter(content)

    assert frontmatter.get("name") == "crystallize"
    assert isinstance(frontmatter.get("description"), str)
    assert frontmatter["description"].strip()

    for tool_name in EXPECTED_MCP_TOOLS:
        assert tool_name in content, f"SKILL.md must reference {tool_name}"

    assert "return function(ctx)" in content
    assert "sn.secret.ref" in content
    assert "snlite review --ui" in content
    assert "snlite approve" in content
    assert "/sentinel-approve" not in content
    assert "never attempt self-approval" in content.lower()


def test_readme_documents_zero_python_setup_and_troubleshooting() -> None:
    content = README_PATH.read_text(encoding="utf-8")

    assert "Zero-Python" in content
    assert "operator init" in content
    assert "client add" in content
    assert "review --ui" in content
    assert "Troubleshooting" in content
    assert "0700" in content
    assert "0600" in content
    assert "APPROVAL_REQUIRED" in content
    assert "SOURCE.CONFLICT" in content
    assert "client rotate" in content
    assert "client revoke" in content
