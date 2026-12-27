"""Native assets and provenance. Generated flows require exact bytes at dispatch."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from string import Template

import yaml

from .models import SentinelError
from .targets import identifier
from .workspace import Workspace

TEMPLATES = Path(__file__).parent / "templates"


def kit_readme(kit):
    return (
        f"# {kit}\n\nNative NDX Sentinel M7 kit for Server (`snprod`) and Companion (`snlite`).\n\n"
        "Flows in `fl/*.lua` use `return function(ctx)`, `ctx.input` and `sn.*` capabilities. "
        "Manual flows need no sidecar. Form subscriptions live in `fl/*.yaml`. "
        "Keep shared Lua helpers in `lib/`.\n\n"
        "Run `sre validate` and `sre test` before activation. Integration cases in "
        "`test/*.yaml` and units in `test/*_test.lua` use disposable SQLite databases.\n"
    )


def sample_values(columns, index=1):
    return {
        c["name"]: index if c["type"] in {"integer", "real"} else f"Synthetic {index}"
        for c in columns
    }


def render(name: str, **values) -> str:
    return Template((TEMPLATES / name).read_text()).substitute(values)


class Authoring:
    def __init__(self, workspace: Workspace):
        self.ws = workspace
        self.meta_path = workspace.root / ".sentinel" / "generated.json"

    def metadata(self):
        return json.loads(self.meta_path.read_text()) if self.meta_path.exists() else {}

    def save_metadata(self, value):
        self.meta_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.meta_path.write_text(json.dumps(value, sort_keys=True))
        self.meta_path.chmod(0o600)

    def write_new(self, relative: str, text: str, *, trusted=False):
        path = self.ws.path(relative)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with path.open("x", encoding="utf-8", newline="") as file:
                file.write(text)
        except FileExistsError as exc:
            raise SentinelError(
                "conflict", "Asset already exists; read its revision first"
            ) from exc
        if relative.endswith(".yaml") or ("/test/" in relative and relative.endswith("_test.lua")):
            self.twin(relative)
        if trusted:
            meta = self.metadata()
            meta.setdefault("flows", {})[relative] = hashlib.sha256(text.encode()).hexdigest()
            self.save_metadata(meta)

    def twin(self, relative):
        # Server commits missing twins automatically, even with Git sync off.
        if not self.ws.path(relative + ".md").exists():
            self.write_new(
                relative + ".md",
                f"# {relative}\n\nRun NDX Sentinel `sre validate` and `sre test` "
                "after changes. Review triggers before activation.\n",
            )

    def flow(self, kit: str, name: str, source: str, steps: list[dict], *, sidecar=None):
        """Write the flow, skill twin, optional activation metadata and isolated case."""
        identifier(name)
        if not self.ws.path(f"{kit}/README.md").exists():
            self.write_new(f"{kit}/README.md", kit_readme(kit))
        self.write_new(f"{kit}/fl/{name}.lua", source, trusted=True)
        self.write_new(
            f"{kit}/fl/{name}.lua.md",
            f"# {name}\n\nNative NDX Sentinel flow. Validate and "
            "run its companion test before activation. Destruction requires review.\n",
        )
        if sidecar is not None:
            self.write_new(f"{kit}/fl/{name}.yaml", yaml.safe_dump(sidecar), trusted=True)
        self.write_new(
            f"{kit}/test/{name}.yaml",
            yaml.safe_dump({"steps": steps}, sort_keys=False),
            trusted=True,
        )

    def verified(self, kit: str, name: str) -> bool:
        path = f"{kit}/fl/{identifier(name)}.lua"
        file = self.ws.path(path)
        return (
            not name.endswith("_drop")
            and file.is_file()
            and self.metadata().get("flows", {}).get(path)
            == hashlib.sha256(file.read_bytes()).hexdigest()
        )

    def safe_workspace(self) -> bool:
        """Reject unknown, changed or missing executable assets and fixtures."""
        expected = self.metadata().get("flows", {})
        actual = {}
        for file in self.ws.root.rglob("*"):
            relative = file.relative_to(self.ws.root)
            if relative.parts[0] in {".sentinel", ".git"}:
                continue
            if file.is_symlink():
                return False
            if file.suffix == ".lua" or (
                file.suffix == ".yaml" and {"fl", "test"}.intersection(relative.parts[:-1])
            ):
                if not file.is_file():
                    return False
                actual[relative.as_posix()] = hashlib.sha256(file.read_bytes()).hexdigest()
        return actual == expected

    def scaffold(self, kit: str):
        if not self.ws.target.owns(kit):
            raise SentinelError("denied", "Kit must be in an owned namespace")
        result = self.ws.cli("kit_new", kit=kit)
        self.twin(f"{kit}/kit.yaml")
        self.write_new(f"{kit}/README.md", kit_readme(kit))
        return result

    def summary(self, kit: str, name: str, store: str):
        identifier(name)
        identifier(store)
        meta = self.metadata()
        if f"{kit}/{store}" not in meta.get("stores", {}):
            raise SentinelError("denied", "Summary requires a generated store")
        columns = meta["stores"][f"{kit}/{store}"]
        steps = [{"run": f"{store}_insert", "input": sample_values(columns, i)} for i in (1, 2)]
        steps.append({"run": name, "expect": {"result": {"count": 2}}})
        self.flow(kit, name, render("flows/summary.lua", store=store), steps)
        return {"flow": name}

    def content(self, kit: str, name: str, text: str):
        identifier(name)
        self.write_new(f"{kit}/ct/{name}.md", "---\ntitle: " + name + "\n---\n\n" + text)
        return {"path": f"{kit}/ct/{name}.md", "reload_required": True}

    def stage_trigger(self, kit: str, name: str, kind: str, flow: str, schedule: str):
        identifier(name)
        identifier(flow)
        if kind not in {"cron", "event", "webhook"}:
            raise SentinelError("denied", "Unknown trigger kind")
        proposal = {"flow": kit.replace(".", "-") + ":" + flow, "type": kind}
        proposal["schedule" if kind == "cron" else "pattern" if kind == "event" else "path"] = (
            schedule
        )
        # Unknown sentinel.yaml keys are not invented: keep proposals outside active config.
        self.write_new(
            f"{kit}/yl/{name}.yaml", yaml.safe_dump({"proposal": proposal, "active": False})
        )
        return {
            "proposal": proposal,
            "active": False,
            "note": "POST /tr activates immediately; explicit approved activate is required",
        }
