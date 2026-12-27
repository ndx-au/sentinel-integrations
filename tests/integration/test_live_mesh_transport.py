"""Opt-in Mode 0 qualification with operator-provisioned disposable credentials.

Each peer directory contains gen-1.cbor and gen-2.cbor. The broker uses device.json
(with its pin). Sentinel mesh state_path and pin_path reference files inside the SRE.
Optional meta.json keys broker_state, broker_gen1, broker_gen2, sentinel_gen1 and
sentinel_gen2 override filenames relative to the corresponding peer directory.
Generation two must revoke access while leaving the broker able to serve identity.
"""

import json
import os
import shutil
import subprocess
import tempfile
import time
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

import pytest

from ndx_sentinel.approvals import Approvals, HumanPrincipal
from ndx_sentinel.models import SentinelError
from ndx_sentinel.runtime import Runtime
from ndx_sentinel.targets import Target, TargetRegistry
from ndx_sentinel.transport.mesh import MeshTransport

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(os.getenv("NDX_SENTINEL_LIVE_MESH") != "1", reason="live mesh disabled"),
]


@contextmanager
def process(directory, *args):
    with subprocess.Popen(
        args,
        cwd=directory,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env={**os.environ, "HOME": str(directory.parent)},
    ) as child:
        try:
            yield child
        finally:
            child.terminate()
            try:
                child.wait(timeout=5)
            except subprocess.TimeoutExpired:
                child.kill()


def ready(probe, *children):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        assert all(p.poll() is None for p in children), "Mesh process exited during readiness"
        try:
            if probe():
                return
        except SentinelError as exc:
            if exc.status != "unavailable":
                raise
        time.sleep(0.25)
    pytest.fail("Mesh readiness deadline exceeded")


@pytest.fixture
def socket_dir():
    # gettempdir() can itself resolve to an overlong TMPDIR.
    parent = os.environ.get("TMPDIR")
    if not parent or len(os.fsencode(parent)) > 70:
        parent = tempfile.gettempdir()
    if len(os.fsencode(parent)) > 70:
        parent = "/tmp"
    directory = Path(tempfile.mkdtemp(prefix="nxm-", dir=parent))
    try:
        os.chmod(directory, 0o700)
        yield directory
    finally:
        shutil.rmtree(directory)


def test_live_mesh_transport(tmp_path, socket_dir):
    required = ("NDX_NETD_BINARY", "SENTINEL_BINARY", "NDX_MESH_FIXTURE_DIR")
    missing = [key for key in required if not os.getenv(key)]
    if missing:
        pytest.fail("Missing live mesh prerequisites: " + ", ".join(missing))
    netd, sndev, source = (Path(os.environ[k]).resolve(strict=True) for k in required)
    meta = json.loads((source / "meta.json").read_text())
    sre = shutil.copytree(source / "sentinel-sre", tmp_path / "sentinel-sre")
    broker = shutil.copytree(source / "broker", tmp_path / "broker")
    broker.chmod(0o700)
    socket = socket_dir / "netd.sock"
    ops = socket.with_name("ops.sock")
    config = sre / ".sentinel/config.json"
    settings = json.loads(config.read_text())
    mesh = settings["mesh"]
    assert mesh["enabled"] and mesh.get("mode", "embedded") in ("", "embedded")
    for key in ("state_path", "pin_path"):
        path = Path(mesh[key])
        if path.is_absolute():
            path = path.relative_to(source / "sentinel-sre")
        local = (sre / path).resolve(strict=True)
        assert local.is_relative_to(sre)
        mesh[key] = str(local)
    active = sre / "active.cbor"
    shutil.copyfile(sre / meta.get("sentinel_gen1", "gen-1.cbor"), active)
    mesh.update(bundle_path=str(active), ops_socket=str(ops))
    config.write_text(json.dumps(settings))
    target = Target(
        "mesh",
        mode="mesh",
        environment="production",
        socket=str(socket),
        identity=meta["sentinel_identity"],
        mesh_name=meta["sentinel_name"],
        namespaces=(meta["kit"].split(".")[0],),
    )
    registry = TargetRegistry({"mesh": target})
    runtime = Runtime(registry, state_dir=tmp_path / "journal", requester=lambda: "live-session")

    def call(tool, action, **kwargs):
        return runtime.handle("sentinel_" + tool, dict(action=action, target="mesh", **kwargs))

    def invoke():
        args = dict(kit=meta["kit"], name=meta["flow_name"])
        plan = call("flow", "run", **args)
        assert plan["status"] == "approval_required" and plan["consequence"] == "C3"
        op = plan["operation_id"]
        Approvals(runtime.journal).approve(op, HumanPrincipal("live-session", "fixture-reviewer"))
        return call("flow", "run", operation_id=op, **args)

    @contextmanager
    def generation(n):
        bundle = broker / meta.get(f"broker_gen{n}", f"gen-{n}.cbor")
        socket.unlink(missing_ok=True)
        with process(
            broker,
            netd,
            "serve",
            "--socket",
            socket,
            "--uid",
            str(os.geteuid()),
            "--state",
            broker / meta.get("broker_state", "device.json"),
            "--bundle",
            bundle,
        ) as daemon:

            def current():
                info, _ = MeshTransport(target).summary()
                assert info["device_id"] == meta["broker_identity"]
                return info["generation"] == n

            ready(current, daemon)
            yield daemon

    with process(sre, sndev, "harness", "start", "-p", sre) as harness:
        with generation(1) as daemon:
            ready(lambda: call("sre", "health")["ok"], harness, daemon)
            health = call("sre", "health")["data"]
            assert health["identity"] == target.identity and health["generation"] == 1
            assert meta["kit"] in [k["name"] for k in call("kit", "list")["data"]["kits"]]
            assert meta["export_name"] in [f["name"] for f in call("flow", "list")["data"]["flows"]]
            result = invoke()
            assert result["ok"] and result["execution_id"]
            eid = result["execution_id"]
            op = result["operation_id"]
            ready(
                lambda: (
                    call("execution", "get", execution_id=eid)["data"].get("status")
                    in {"completed", "success", "succeeded"}
                ),
                harness,
                daemon,
            )
            assert call("execution", "reconcile", operation_id=op)["data"]["state"] == "confirmed"
            assert meta["broker_identity"] != target.identity
            registry.targets["mesh"] = replace(target, identity=meta["broker_identity"])
            assert call("sre", "health")["status"] == "denied"
            registry.targets["mesh"] = target
            assert call("trigger", "list")["status"] == "unsupported"
            assert call("sre", "health")["ok"]

        # Sentinel watches the bundle file. Restart the Mode 0 broker with its
        # persisted pin and prove generation two is active before probing denial.
        candidate = sre / "next.cbor"
        shutil.copyfile(sre / meta.get("sentinel_gen2", "gen-2.cbor"), candidate)
        candidate.replace(active)
        with generation(2) as daemon:

            def sentinel_updated():
                result = subprocess.run(
                    [sndev, "mesh", "status", "-p", sre],
                    cwd=sre,
                    capture_output=True,
                    timeout=5,
                    env={**os.environ, "HOME": str(tmp_path)},
                )
                return result.returncode == 0 and json.loads(result.stdout)["generation"] == 2

            ready(sentinel_updated, harness, daemon)
            assert call("sre", "health")["status"] == "denied"
            assert invoke()["status"] == "denied"
