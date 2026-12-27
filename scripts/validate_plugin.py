#!/usr/bin/env python3
"""Validate the v2 manifest/registration; require a real Hermes CLI when requested."""

import argparse
import importlib.util
import shutil
import socket
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def standalone(root=ROOT):
    manifest = yaml.safe_load((root / "plugin.yaml").read_text())
    captured = {"tools": [], "commands": [], "hooks": [], "skills": []}

    class Context:
        def register_tool(self, *, name, toolset, schema, handler):
            assert toolset == "sentinel" and schema["parameters"]["additionalProperties"] is False
            captured["tools"].append(name)

        def register_command(self, name, handler, description="", args_hint=""):
            captured["commands"].append(name)

        def register_hook(self, name, callback):
            captured["hooks"].append(name)

        def register_skill(self, name, path, description=""):
            assert path.is_file()
            captured["skills"].append(name)

    spec = importlib.util.spec_from_file_location("ndx_plugin_validation", root / "__init__.py")
    module = importlib.util.module_from_spec(spec)
    original = socket.create_connection

    def forbidden(*args, **kwargs):
        raise AssertionError("Registration attempted network")

    socket.create_connection = forbidden
    try:
        spec.loader.exec_module(module)
        module.register(Context())
    finally:
        socket.create_connection = original
    assert list(map(len, captured.values())) == [11, 7, 3, 1]
    assert set(manifest["provides_tools"]) == set(captured["tools"])
    assert set(manifest["provides_hooks"]) == set(captured["hooks"])
    assert manifest["version"] == "2.0.0" and manifest["requires_env"] == []
    return captured


def require_hermes(root=ROOT, *, executable=None):
    cli = executable or shutil.which("hermes")
    if not cli:
        raise RuntimeError("Required real Hermes CLI is unavailable")
    completed = subprocess.run([cli, "plugins", "validate", str(root)], check=False)
    if completed.returncode:
        raise RuntimeError("Required real Hermes validation failed")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--standalone", action="store_true")
    parser.add_argument("--require-hermes", action="store_true")
    args = parser.parse_args()
    standalone()
    if args.require_hermes:
        require_hermes()
    print("v2 registration validated: 11 tools, 7 commands, 3 hooks, 1 skill")


if __name__ == "__main__":
    main()
