"""Small real-route adapter. HTTP 200 is not necessarily an operation success."""

import re
from urllib.parse import quote

from .control import operation
from .models import SentinelError
from .targets import Target, identifier
from .transport import checked
from .transport.http import DirectHttpTransport, LocalHttpTransport
from .transport.mesh import MeshTransport
from .transport.unix import UnixTransport


class Client:
    def __init__(self, target: Target, transport=None, *, credentials=None):
        adapters = {
            "local": UnixTransport if target.socket else LocalHttpTransport,
            "direct": DirectHttpTransport,
            "mesh": MeshTransport,
        }
        self.target = target
        self.transport = transport or adapters[target.mode](
            target, **({} if target.mode == "mesh" else {"credentials": credentials})
        )

    def request(self, method: str, path: str, payload=None):
        return checked(self.transport.request(method, path, payload))

    def mutate(self, method, path, payload, operation_id):
        if not operation_id:
            raise SentinelError("denied", "Mutation requires an operation ID")
        return checked(self.transport.request(method, path, payload, operation_id=operation_id))

    def owns_flow_id(self, flow_id):
        if not isinstance(flow_id, str):
            return False
        kit = flow_id.split(":")[0].replace("-", ".") if ":" in flow_id else flow_id.split("/")[0]
        return self.target.owns(kit)

    def mesh_identity(self, service, route):
        data = checked(self.transport.call(service, path="/ops/v1/" + route))
        if (
            not isinstance(data, dict)
            or not data.get("identity")
            or (self.target.identity and data["identity"] != self.target.identity)
        ):
            raise SentinelError("denied", "Mesh peer identity mismatch")
        if type(data.get("generation")) is not int or not isinstance(data["identity"], str):
            raise SentinelError("failed", "Invalid mesh health metadata")
        return data

    def health(self):
        if self.target.mode == "mesh":
            return self.mesh_identity("health-read", "health")
        return self.request("GET", "/v2/health/ready")

    def identity(self):
        data = self.request("GET", "/v2/identity")
        if not data.get("principal") or data.get("edition") not in {"server", "companion"}:
            raise SentinelError("denied", "Invalid Control identity")
        return data

    def capabilities(self):
        data = self.request("GET", "/v2/capabilities")
        if data.get("api_version") != "2":
            raise SentinelError("unsupported", "NDX Sentinel Control v2 required")
        return data

    def operation(self, op_id):
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", op_id):
            raise SentinelError("denied", "Invalid operation ID")
        return self.detail("/v2/operations/" + op_id, "operation_id", op_id)

    def detail(self, path, field, expected):
        response = self.transport.request("GET", path, None)
        data = response.data
        if response.status != 200 or not isinstance(data, dict) or "execution" not in data:
            data = checked(response)
        execution = data.get("execution", {})
        if not self.target.owns(execution.get("kit")) or execution.get(field) != expected:
            raise SentinelError(
                "denied", "Execution does not belong to the configured namespaces or ID"
            )
        return dict(execution, id=execution["execution_id"], receipt=data["receipt"])

    def catalog(self, kind):
        if self.target.mode == "mesh":
            if kind == "kit":
                data = self.mesh_identity("inventory-read", "inventory")
                kits = []
                entries = data.get("kits")
                if entries is not None and not isinstance(entries, list):
                    raise SentinelError("failed", "Invalid mesh kit list")
                for k in entries or []:
                    if self.target.owns(k):
                        ns, kn = k.split(".")
                        kits.append(dict(namespace=ns, kit_name=kn, name=k))
                return dict(
                    kits=kits,
                    name=data.get("name"),
                    identity=data["identity"],
                    generation=data.get("generation"),
                )
            if kind == "flow":
                flows = checked(self.transport.call("flow-list", path="/ops/v1/flows"))
                if flows is None:
                    flows = []
                if not isinstance(flows, list):
                    raise SentinelError("failed", "Invalid mesh flow list")
                return {
                    "flows": [
                        f for f in flows if isinstance(f, dict) and self.owns_flow_id(f.get("flow"))
                    ]
                }
            raise SentinelError("unsupported", "Unsupported mesh catalog")

        path, key = {
            "kit": ("/hl/kt", "kits"),
            "flow": ("/fl", "flows"),
            "execution": ("/v2/executions", "executions"),
            "trigger": ("/tr", "triggers"),
        }[kind]
        data = self.request("GET", path)
        entries = data.get(key, [])
        if kind == "execution":
            entries = [e for e in entries if self.target.owns(e.get("kit"))]
        elif kind == "kit":
            entries = [
                e
                for e in entries
                if self.target.owns(str(e.get("namespace", "")) + "." + str(e.get("kit_name", "")))
            ]
        else:
            field = {"flow": "id", "execution": "fid", "trigger": "flow"}[kind]
            entries = [e for e in entries if self.owns_flow_id(e.get(field))]
        return {key: entries}

    def flow(
        self,
        kit: str,
        name: str,
        *,
        run=False,
        params=None,
        operation_id=None,
        request=None,
        approval=None,
    ):
        if not self.target.owns(kit):
            raise SentinelError("denied", "Flow must belong to an authorized namespace")
        identifier(name)
        if self.target.mode == "mesh":
            if run and not operation_id:
                raise SentinelError("denied", "Mesh invocation requires a journal operation")
            prefixes = (kit + "/", kit.replace(".", "-") + ":")
            matches = [
                f
                for f in self.catalog("flow")["flows"]
                if f["flow"].startswith(prefixes)
                and (f["flow"] in {prefix + name for prefix in prefixes} or f.get("name") == name)
            ]
            if (
                len(matches) != 1
                or not isinstance(matches[0].get("name"), str)
                or not matches[0]["name"]
            ):
                raise SentinelError("denied", "Expected one authorized mesh export")
            if not run:
                return matches[0]
            data = checked(
                self.transport.call(
                    "flow-invoke",
                    action="invoke",
                    method="POST",
                    consequence=2,
                    path="/ops/v1/invocations",
                    operation_id=operation_id,
                    payload=dict(
                        operation_id=operation_id, name=matches[0]["name"], params=params or {}
                    ),
                )
            )
            return self.mesh_execution(data)
        path = f"/fl/{kit}/{name}"
        if not run:
            return self.request("GET", path)
        if not operation_id or (
            request
            and (
                request.get("operation_id") != operation_id
                or request.get("kit") != kit
                or request.get("flow") != name
            )
        ):
            raise SentinelError("denied", "A matching operation ID and flow are required")
        payload = request or operation(operation_id, kit, name, params, "C2")
        if approval:
            payload = {**payload, "approval": approval}
        data = self.request("POST", "/v2/operations", payload)
        execution = data["execution"]
        if (
            execution["operation_id"] != operation_id
            or execution["kit"] != kit
            or execution["flow"] != name
        ):
            raise SentinelError("unknown_outcome", "Unexpected execution receipt")
        return dict(execution, id=execution["execution_id"], receipt=data["receipt"])

    def source(self, path: str, *, text=None, etag=None, operation_id=None):
        route = "/src/" + quote(path, safe="/._-")
        if text is None:
            return self.request("GET", route)
        if not etag:
            raise SentinelError("conflict", "Read source first and supply its ETag")
        before = self.request("GET", route)
        if before.get("etag") != etag:
            raise SentinelError("conflict", "Source changed since it was read")
        result = self.mutate("PUT", route, {"src": text, "etag": etag}, operation_id)
        after = self.request("GET", route)
        if after.get("src") != text or result.get("etag") != after.get("etag"):
            raise SentinelError("unknown_outcome", "Source write could not be verified")
        return result

    @staticmethod
    def mesh_execution(data, expected=None):
        eid = data.get("execution_id") if isinstance(data, dict) else None
        if not isinstance(eid, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,128}", eid):
            raise SentinelError("failed", "Invalid mesh execution ID")
        if expected and expected != eid:
            raise SentinelError("denied", "Mesh execution mismatch")
        status = data.get("status", "pending")
        if not isinstance(status, str) or not status.strip():
            raise SentinelError("failed", "Invalid mesh execution status")
        status = status.strip().lower()
        return dict(id=eid, execution_id=eid, status=status)

    def execution(self, execution_id: str, *, logs=False):
        if (
            not execution_id
            or len(execution_id) > 128
            or any(
                c not in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-"
                for c in execution_id
            )
        ):
            raise SentinelError("denied", "Invalid execution ID")
        if self.target.mode == "mesh":
            if logs:
                raise SentinelError("unsupported", "Mesh logs unavailable")
            reply = self.transport.call("execution-read", path="/ops/v1/executions/" + execution_id)
            # A successful lookup can report a failed execution. Preserve that
            # evidence for the journal without accepting an error envelope.
            if (
                reply.status == 200
                and isinstance(reply.data, dict)
                and set(reply.data) == {"execution_id", "status"}
                and isinstance(reply.data.get("status"), str)
                and reply.data["status"].lower() in {"failed", "cancelled"}
            ):
                return self.mesh_execution(reply.data, execution_id)
            return self.mesh_execution(checked(reply), execution_id)
        path = "/v2/executions/" + execution_id
        detail = self.detail(path, "execution_id", execution_id)
        return (self.request("GET", path + "/logs").get("logs") or []) if logs else detail
