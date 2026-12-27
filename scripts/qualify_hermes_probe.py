"""Run only under the real Hermes launcher, inside qualify_hermes.sh's private profile."""

import inspect
import json
import os
import socket
from pathlib import Path

from hermes_cli.plugins import PluginManager
from hermes_cli.plugins_manifest import parse_manifest_file
from tools.registry import registry


def main():
    plugin = Path(os.environ["NDX_HERMES_PLUGIN"])
    home = Path(os.environ["HERMES_HOME"])
    scratch = Path(os.environ["TMPDIR"])
    assert home.is_relative_to(scratch) and plugin.is_relative_to(home)
    manager = PluginManager(owner_home=home)
    manifest = parse_manifest_file(plugin / "plugin.yaml", plugin, "user", "")
    assert manifest is not None
    originals = (
        socket.socket.connect,
        socket.socket.connect_ex,
        socket.create_connection,
        socket.getaddrinfo,
    )

    def forbidden(*args, **kwargs):
        raise AssertionError("Plugin registration attempted network access")

    socket.socket.connect = forbidden
    socket.socket.connect_ex = forbidden
    socket.create_connection = forbidden
    socket.getaddrinfo = forbidden
    try:
        manager._load_plugin(manifest)
        loaded = next(p for p in manager._plugins.values() if p.manifest.name == "ndx-sentinel")
        assert loaded.enabled and not loaded.error, loaded.error
        def sentinel_tools():
            params = inspect.signature(registry.get_all_entries).parameters
            entries = (
                registry.get_all_entries(scope=manager.scope_key)
                if "scope" in params
                else registry.get_all_entries()
            )
            return [e for e in entries if e.name.startswith("sentinel_")]

        tools = sentinel_tools()
        commands = {
            k: v for k, v in manager._plugin_commands.items() if v.get("plugin") == "ndx-sentinel"
        }
        assert len(tools) == 12, [e.name for e in tools]
        assert len(commands) == 7, list(commands)
        hooks = ("pre_tool_call", "transform_tool_result", "post_tool_call")
        assert all(len(manager.iter_hook_callbacks(h)) == 1 for h in hooks)
        assert "ndx-sentinel:crystallize" in manager._plugin_skills
        doctor = json.loads(commands["sentinel-doctor"]["handler"](""))
        assert doctor["doctor"]["tools"] == 12
        assert doctor["status"] == "denied"  # No targets in a clean profile.
        print(
            json.dumps(
                {
                    "tools": 12,
                    "commands": 7,
                    "hooks": 3,
                    "skill": "ndx-sentinel:crystallize",
                    "registration_network_calls": 0,
                    "doctor": "unconfigured target correctly denied",
                }
            )
        )
        assert manager.unload(manifest)
        assert "ndx-sentinel:crystallize" not in manager._plugin_skills
        assert not sentinel_tools()
    finally:
        (
            socket.socket.connect,
            socket.socket.connect_ex,
            socket.create_connection,
            socket.getaddrinfo,
        ) = originals


if __name__ == "__main__":
    main()
