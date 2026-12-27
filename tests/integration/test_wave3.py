"""Two simultaneous disposable Wave 2 profiles with separate destinations."""

import base64
import json
import os
import secrets
import socket
import threading
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from ndx_sentinel.approvals import HumanPrincipal
from ndx_sentinel.commands import command
from ndx_sentinel.models import SentinelError
from ndx_sentinel.runtime import ProfileRuntime
from ndx_sentinel.targets import Target, TargetRegistry
from ndx_sentinel.workspace import Workspace

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(
        os.getenv("NDX_SENTINEL_LIVE") != "1", reason="requires disposable Companion"
    ),
]
ENV = "SENTINEL_PERSONAL_TOKEN"


class Host:
    delegated = False
    session_id = "owner"

    def session_source(self):
        return "cli"

    def in_delegated_child(self, **kwargs):
        return self.delegated

    def ask_choice(self, question, choices):
        assert "intent_digest" in question
        return choices[0]


def test_concurrent_profiles(tmp_path):
    assert os.environ["NDX_SENTINEL_ISOLATION_VERIFIED"] == "1"
    before = os.getenv(ENV)
    runtimes = []
    for i in range(2):
        directory = tmp_path.parent / str(i)
        directory.mkdir(mode=0o700)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            endpoint = f"http://127.0.0.1:{listener.getsockname()[1]}"
        spec = (
            {"type": "unix", "socket": str(directory / "control.sock")}
            if i == 0
            else {"type": "tcp", "endpoint": endpoint}
        )
        target = Target(
            "personal",
            root=str(directory / "sre"),
            transport=spec,
            personal=True,
            isolation_verified=True,
            binary=os.environ["SENTINEL_BINARY"],
            credential_env=ENV,
        )
        runtimes.append(
            ProfileRuntime(
                TargetRegistry({"personal": target}),
                ctx=Host(),
                state_dir=directory / "journal",
            )
        )
    barrier = threading.Barrier(2, timeout=15)
    operations = [None, None]

    def exercise(i):
        runtime = runtimes[i]
        target = runtime.targets().get("personal")
        ws = Workspace(target)
        client = runtime.client_factory(target)

        def tool(tool, action, **kwargs):
            return runtime.handle("sentinel_" + tool, dict(action=action, **kwargs))

        def cmd(action, text, who="owner", channel="cli"):
            return json.loads(
                command(runtime, "sentinel-" + action)(text, session_key=who, platform=channel)
            )

        barrier.wait()
        assert tool("sre", "init")["ok"]
        assert tool("kit", "scaffold", kit="agent.crm")["ok"]
        state = Path(target.root) / ".sentinel"
        secret = secrets.token_hex(32)
        hits = []

        class CRM(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                hits.append(self.headers.get("Authorization") == "Bearer " + secret)
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps({"customer": i}).encode())

        with HTTPServer(("127.0.0.1", 0), CRM) as crm:
            origin = f"http://127.0.0.1:{crm.server_port}"

            def save(name, data):
                file = state / name
                file.touch(mode=0o600)
                file.write_text(json.dumps(data))

            config = json.loads((state / "config.json").read_text())
            config["outbound"] = dict(
                origins=[origin],
                allow_insecure_loopback=True,
                credentials={"crm": [dict(kind="bearer", origins=[origin])]},
            )
            save("config.json", config)
            save("secrets.json", {"crm": secret})
            save(
                "control.json",
                dict(
                    key=base64.b64encode(secrets.token_bytes(32)).decode(),
                    c3=["agent.crm/lookup"],
                ),
            )
            source = f'''return function(ctx)
if ctx.input.fixture then return {{customer=99}} end
local r=sn.http.get("{origin}",{{auth=sn.secret.ref("crm")}})
return sn.json.decode(r.body)
end'''
            create = dict(
                kit="agent.crm",
                name="lookup",
                text=source,
                test_yaml=(
                    "steps:\n- run: lookup\n  input: {fixture: true}\n"
                    "  expect: {result: {customer: 99}}\n"
                ),
            )
            plan = tool("source", "create", **create)
            op = plan["operation_id"]
            operations[i] = op
            barrier.wait()
            assert not cmd("approve", operations[1 - i])["ok"]
            assert cmd("approve", op)["ok"]
            assert tool("source", "create", **create, operation_id=op)["ok"]
            ws.cli("validate")
            ws.cli("test")
            worker = threading.Thread(target=crm.serve_forever, daemon=True)
            worker.start()
            started = False
            try:
                ws.cli("start")
                started = True
                barrier.wait()
                other = runtimes[1 - i]
                wrong = other.credentials.token(other.targets().get("personal"))
                assert not secrets.compare_digest(wrong, runtime.credentials.token(target))
                from ndx_sentinel.client import Client
                from ndx_sentinel.profile import CredentialProvider

                crossed = CredentialProvider()
                crossed.tokens[target.revision] = wrong
                with pytest.raises(SentinelError):
                    Client(target, credentials=crossed).identity()
                assert os.getenv(ENV) == before
                caps = tool("target", "capabilities")["data"]
                assert caps["outbound.http"] and caps["outbound.secrets"]
                assert cmd("doctor", "personal")["doctor"]["diagnostics"]["ledger"]
                assert (
                    tool("trigger", "activate", kit="agent.crm", name="weekly")["status"]
                    == "unsupported"
                )
                args = dict(
                    kit="agent.crm", name="lookup", input={"z": 1.0, "a": "<&>é", "small": 1e-7}
                )
                original = client.transport.request
                sent = []

                def capture(method, path, payload=None):
                    if method == "POST":
                        sent.append(payload)
                    return original(method, path, payload)

                client.transport.request = capture
                denied = tool("flow", "run", **args)["operation_id"]
                assert cmd("deny", denied)["ok"]
                assert not cmd("approve", denied)["ok"]
                assert not tool("flow", "run", operation_id=denied, **args)["ok"]
                for channel in ("cli", "gateway", "operator"):
                    plan = tool("flow", "run", **args)
                    assert plan["status"] == "approval_required", plan["warnings"]
                    op = plan["operation_id"]
                    assert not cmd("approve", op, "thief")["ok"]
                    runtime.ctx.delegated = True
                    assert not cmd("approve", op)["ok"]
                    runtime.ctx.delegated = False
                    if channel == "operator":
                        assert not cmd("approve", "yes", channel="chat")["ok"]
                        code = cmd("review", op, channel="chat")["challenge"]
                        assert not cmd("approve", op + " wrong", "operator")["ok"]
                        assert cmd("approve", op + " " + code, "operator")["ok"]
                        assert not cmd("approve", op + " " + code, "operator")["ok"]
                    elif channel == "gateway":

                        def verify(**kw):
                            assert kw["intent_digest"] == kw["review"]["intent_digest"]
                            assert kw["review"]["args"]["input"] == args["input"]
                            return HumanPrincipal(kw["requester"], "authenticated")

                        runtime.human_verifier = verify
                        assert cmd("approve", op, channel="gateway")["ok"]
                        runtime.human_verifier = None
                    else:
                        assert cmd("approve", op)["ok"]
                    changed = tool("flow", "run", operation_id=op, **{**args, "input": {}})
                    assert "INTENT_CONFLICT" in changed["warnings"][0]
                    done = tool("flow", "run", operation_id=op, **args)
                    assert done["ok"], done["warnings"]
                    assert done["data"]["result"]["customer"] == i
                    assert secret not in json.dumps(done)
                    assert sent[-1]["approval"]["channel"] == channel
                    assert done["data"]["intent_digest"] == runtime.journal.get(op)["intent_digest"]
                payload = sent[-1]

                def reject(body, expected):
                    response = original("POST", "/v2/operations", body)
                    assert response.data["err"] == expected

                reject(payload, "DENIED")
                reject(dict(payload, input={}), "INTENT_CONFLICT")
                unsigned = {k: v for k, v in payload.items() if k != "approval"}
                unsigned["operation_id"] = "fresh"
                reject(unsigned, "APPROVAL_REQUIRED")
                from ndx_sentinel.control import intent

                forged = dict(
                    payload["approval"],
                    operation_id="fresh",
                    intent_digest=intent(client.identity(), unsigned),
                    signature="0" * 64,
                )
                reject(dict(unsigned, approval=forged), "DENIED")
                from ndx_sentinel.control import sign

                expired = sign(
                    target,
                    {"id": "fresh", "intent_digest": forged["intent_digest"]},
                    dict(approver="operator", channel="cli", expiry=1),
                )
                reject(dict(unsigned, approval=expired), "DENIED")
                assert hits == [True] * 3
                ws.cli("stop")
                started = False
                ws.cli("start")
                started = True
                eid = done["execution_id"]
                assert client.operation(op)["id"] == eid
                assert client.execution(eid)["receipt"] == done["data"]["receipt"]
                assert isinstance(client.execution(eid, logs=True), list)
                assert len(client.catalog("execution")["executions"]) == 3
                with pytest.raises(SentinelError):
                    other.journal.get(op)
            finally:
                crm.shutdown()
                worker.join()
                if started:
                    ws.cli("stop")

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(exercise, range(2)))
