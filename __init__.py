"""Native Hermes directory-plugin entry point; registration never contacts Sentinel."""

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from ndx_sentinel.commands import COMMANDS, command  # noqa: E402
from ndx_sentinel.runtime import Runtime  # noqa: E402
from ndx_sentinel.tools import SCHEMAS  # noqa: E402


def register(ctx):
    runtime = Runtime(ctx=ctx)
    for name, schema in SCHEMAS.items():
        ctx.register_tool(
            name=name, toolset="sentinel", schema=schema, handler=runtime.handler(name)
        )
    for name, hint in COMMANDS.items():
        ctx.register_command(
            name, command(runtime, name), description=f"Sentinel {name}", args_hint=hint
        )
    ctx.register_hook("pre_tool_call", runtime.pre_tool_call)
    ctx.register_hook("transform_tool_result", runtime.transform_tool_result)
    ctx.register_hook("post_tool_call", runtime.post_tool_call)
    ctx.register_skill(
        "crystallize",
        _ROOT / "skills" / "crystallize" / "SKILL.md",
        description="Turn repeated work into tested native Sentinel kits and stores.",
    )
